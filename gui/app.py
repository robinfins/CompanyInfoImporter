import json
import logging
import queue
import threading
import tkinter as tk
from tkinter import filedialog, scrolledtext, ttk

import yaml

from apis.brreg_rrh import BrregRRHClient
from apis.skatteetaten import SkatteetatenKravClient, SkatteetatenMvaClient
from auth.maskinporten import MaskinportenAuth
from excel.reader import read_companies
from excel.writer import ExcelWriter

logger = logging.getLogger(__name__)


class App(tk.Tk):
    """Hovedvindu for ProsjektRoland API-oppslag."""

    def __init__(self, config: dict):
        super().__init__()
        self.title("ProsjektRoland - API Oppslag")
        self.geometry("700x600")
        self.resizable(True, True)
        self.config_data = config
        self.msg_queue: queue.Queue = queue.Queue()
        self._is_running = False

        self._build_ui()
        self._poll_queue()

    def _build_ui(self):
        # --- Fil-valg ---
        file_frame = ttk.LabelFrame(self, text="Excel-fil", padding=10)
        file_frame.pack(fill="x", padx=10, pady=(10, 5))

        self.file_var = tk.StringVar()
        ttk.Entry(file_frame, textvariable=self.file_var, state="readonly").pack(
            side="left", fill="x", expand=True, padx=(0, 5)
        )
        ttk.Button(file_frame, text="Velg fil...", command=self._select_file).pack(side="right")

        # --- Miljo-valg ---
        env_frame = ttk.LabelFrame(self, text="Miljo", padding=10)
        env_frame.pack(fill="x", padx=10, pady=5)

        self.env_var = tk.StringVar(value=self.config_data.get("environment", "test"))
        ttk.Radiobutton(env_frame, text="Test", variable=self.env_var, value="test").pack(
            side="left", padx=(0, 20)
        )
        ttk.Radiobutton(env_frame, text="Produksjon", variable=self.env_var, value="prod").pack(
            side="left"
        )

        # --- API-valg (avkrysning) ---
        api_frame = ttk.LabelFrame(self, text="API-oppslag", padding=10)
        api_frame.pack(fill="x", padx=10, pady=5)

        self.check_krav = tk.BooleanVar(value=True)
        self.check_mva = tk.BooleanVar(value=True)
        self.check_rrh = tk.BooleanVar(value=True)

        ttk.Checkbutton(
            api_frame, text="Krav og betalinger (Skatteetaten)", variable=self.check_krav
        ).pack(anchor="w")
        ttk.Checkbutton(
            api_frame, text="MVA-opplysninger (Skatteetaten)", variable=self.check_mva
        ).pack(anchor="w")
        ttk.Checkbutton(
            api_frame, text="Reelle rettighetshavere (Bronnøysund)", variable=self.check_rrh
        ).pack(anchor="w")

        # --- Start-knapp ---
        self.start_btn = ttk.Button(self, text="Start oppslag", command=self._start_processing)
        self.start_btn.pack(pady=10)

        # --- Fremdrift ---
        progress_frame = ttk.Frame(self)
        progress_frame.pack(fill="x", padx=10)

        self.progress_var = tk.DoubleVar(value=0)
        self.progress_bar = ttk.Progressbar(
            progress_frame, variable=self.progress_var, maximum=100
        )
        self.progress_bar.pack(fill="x", side="left", expand=True, padx=(0, 10))

        self.progress_label = ttk.Label(progress_frame, text="0/0")
        self.progress_label.pack(side="right")

        # --- Logg ---
        log_frame = ttk.LabelFrame(self, text="Logg", padding=5)
        log_frame.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        self.log_text = scrolledtext.ScrolledText(log_frame, height=15, state="disabled")
        self.log_text.pack(fill="both", expand=True)

    def _select_file(self):
        filepath = filedialog.askopenfilename(
            title="Velg Excel-fil",
            filetypes=[("Excel-filer", "*.xlsx"), ("Alle filer", "*.*")],
        )
        if filepath:
            self.file_var.set(filepath)

    def _log(self, message: str):
        """Legg til melding i logg-køen (trådsikkert)."""
        self.msg_queue.put(("log", message))

    def _log_json(self, api_name: str, org: str, data: dict):
        """Logger JSON-respons formatert i GUI-loggen."""
        try:
            formatted = json.dumps(data, indent=2, ensure_ascii=False)
            self._log(f"  [{api_name}] JSON-respons for {org}:\n{formatted}")
        except (TypeError, ValueError):
            self._log(f"  [{api_name}] Respons for {org}: {data}")

    def _update_progress(self, current: int, total: int):
        """Oppdater fremdriftslinje (trådsikkert)."""
        self.msg_queue.put(("progress", current, total))

    def _poll_queue(self):
        """Henter meldinger fra køen og oppdaterer GUI."""
        while not self.msg_queue.empty():
            try:
                msg = self.msg_queue.get_nowait()
                if msg[0] == "log":
                    self.log_text.configure(state="normal")
                    self.log_text.insert("end", msg[1] + "\n")
                    self.log_text.see("end")
                    self.log_text.configure(state="disabled")
                elif msg[0] == "progress":
                    current, total = msg[1], msg[2]
                    pct = (current / total * 100) if total > 0 else 0
                    self.progress_var.set(pct)
                    self.progress_label.config(text=f"{current}/{total}")
                elif msg[0] == "done":
                    self._is_running = False
                    self.start_btn.config(state="normal")
            except queue.Empty:
                break
        self.after(100, self._poll_queue)

    def _start_processing(self):
        """Starter API-oppslag i bakgrunnstråd."""
        filepath = self.file_var.get()
        if not filepath:
            self._log("Velg en Excel-fil forst!")
            return

        if self._is_running:
            return

        self._is_running = True
        self.start_btn.config(state="disabled")
        self.progress_var.set(0)
        self.progress_label.config(text="0/0")

        # Oppdater config med valgt miljo
        self.config_data["environment"] = self.env_var.get()

        thread = threading.Thread(target=self._run_lookups, args=(filepath,), daemon=True)
        thread.start()

    def _run_lookups(self, filepath: str):
        """Hovedlogikk for API-oppslag. Kjorer i bakgrunnstråd."""
        try:
            self._log(f"Leser Excel-fil: {filepath}")
            companies = read_companies(filepath)
            if not companies:
                self._log("Ingen selskaper funnet i filen!")
                self.msg_queue.put(("done",))
                return

            self._log(f"Funnet {len(companies)} selskaper")

            # Initialiser autentisering
            self._log("Initialiserer Maskinporten-autentisering...")
            auth = MaskinportenAuth(self.config_data)

            # Initialiser klienter basert på brukervalg
            krav_client = SkatteetatenKravClient(auth, self.config_data) if self.check_krav.get() else None
            mva_client = SkatteetatenMvaClient(auth, self.config_data) if self.check_mva.get() else None
            rrh_client = BrregRRHClient(auth, self.config_data) if self.check_rrh.get() else None

            # Tell totalt antall operasjoner
            apis_selected = sum([
                self.check_krav.get(),
                self.check_mva.get(),
                self.check_rrh.get(),
            ])
            total_ops = len(companies) * apis_selected
            current_op = 0

            # Resultater
            krav_results: dict = {}
            mva_results: dict = {}
            rrh_results: dict = {}

            for company in companies:
                org = company.org_number

                if krav_client:
                    current_op += 1
                    self._update_progress(current_op, total_ops)
                    self._log(f"[{current_op}/{total_ops}] Krav/betalinger: {org}")
                    krav_results[org] = krav_client.get_krav_og_betalinger(org)
                    if krav_results[org].success:
                        self._log_json("Krav/betalinger", org, krav_results[org].data)
                    else:
                        self._log(f"  FEIL: {krav_results[org].error_message}")

                if mva_client:
                    current_op += 1
                    self._update_progress(current_op, total_ops)
                    self._log(f"[{current_op}/{total_ops}] MVA: {org}")
                    mva_results[org] = mva_client.get_mva_opplysninger(org)
                    if mva_results[org].success:
                        self._log_json("MVA", org, mva_results[org].data)
                    else:
                        self._log(f"  FEIL: {mva_results[org].error_message}")

                if rrh_client:
                    current_op += 1
                    self._update_progress(current_op, total_ops)
                    self._log(f"[{current_op}/{total_ops}] Reelle rettighetshavere: {org}")
                    rrh_results[org] = rrh_client.get_beneficial_owners(org)
                    if rrh_results[org].success:
                        self._log_json("RRH", org, rrh_results[org].data)
                    else:
                        self._log(f"  FEIL: {rrh_results[org].error_message}")

            # Skriv resultater til Excel
            self._log("Skriver resultater til Excel...")
            writer = ExcelWriter(filepath)

            next_col = 2
            if krav_results:
                next_col = writer.write_krav_results(krav_results, start_col=next_col)
            if mva_results:
                writer.write_mva_results(mva_results, start_col=next_col)
            if rrh_results:
                writer.write_rrh_results(rrh_results)

            writer.save()
            self._log(f"Ferdig! Resultater lagret i: {filepath}")

        except FileNotFoundError as e:
            self._log(f"Filen ble ikke funnet: {e}")
        except yaml.YAMLError as e:
            self._log(f"Konfigurasjonsfeil: {e}")
        except Exception as e:
            self._log(f"Uventet feil: {e}")
            logger.exception("Uventet feil under oppslag")
        finally:
            self.msg_queue.put(("done",))
