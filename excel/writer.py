import logging

import openpyxl
from openpyxl.styles import Font, PatternFill

from models.company import APIResult

logger = logging.getLogger(__name__)

HEADER_FONT = Font(bold=True)
HEADER_FILL = PatternFill(start_color="D9E1F2", end_color="D9E1F2", fill_type="solid")
ERROR_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")


class ExcelWriter:
    """Skriver API-resultater tilbake til Excel-filen.

    Hovedark: Krav/betalinger og MVA-data fylles i kolonner ved siden av org.nr.
    Eget ark: Reelle rettighetshavere (kan ha flere per selskap).
    """

    def __init__(self, filepath: str):
        self.filepath = filepath
        self.wb = openpyxl.load_workbook(filepath)
        self.ws = self.wb.active

    def write_krav_results(self, results: dict[str, APIResult], start_col: int = 2):
        """Skriver krav og betalinger til hovedarket.

        Args:
            results: Dict med org_number -> APIResult
            start_col: Kolonne å starte skriving fra (2 = B)
        """
        headers = [
            "Krav - Status",
            "Krav - Totalt utestående",
            "Krav - Detaljer",
        ]
        self._write_headers(self.ws, headers, start_col)

        for org_num, result in results.items():
            row = self._find_row(org_num)
            if row is None:
                continue

            if not result.success:
                self.ws.cell(row=row, column=start_col, value=f"FEIL: {result.error_message}")
                self.ws.cell(row=row, column=start_col).fill = ERROR_FILL
                continue

            data = result.data
            if data.get("status") == "Ingen krav funnet":
                self.ws.cell(row=row, column=start_col, value="Ingen krav funnet")
                continue

            # Ekstraher nøkkeldata fra krav og betalinger
            self.ws.cell(row=row, column=start_col, value="Data hentet")

            total = self._sum_outstanding(result)
            self.ws.cell(row=row, column=start_col + 1, value=total)

            details = self._format_krav_details(result)
            self.ws.cell(row=row, column=start_col + 2, value=details)

        return start_col + len(headers)

    def write_mva_results(self, results: dict[str, APIResult], start_col: int = 5):
        """Skriver MVA-data til hovedarket."""
        headers = [
            "MVA - Status",
            "MVA - Detaljer",
        ]
        self._write_headers(self.ws, headers, start_col)

        for org_num, result in results.items():
            row = self._find_row(org_num)
            if row is None:
                continue

            if not result.success:
                self.ws.cell(row=row, column=start_col, value=f"FEIL: {result.error_message}")
                self.ws.cell(row=row, column=start_col).fill = ERROR_FILL
                continue

            data = result.data
            if data.get("status") == "Ingen MVA-data funnet":
                self.ws.cell(row=row, column=start_col, value="Ingen MVA-data funnet")
                continue

            self.ws.cell(row=row, column=start_col, value="Data hentet")
            details = self._format_mva_details(data)
            self.ws.cell(row=row, column=start_col + 1, value=details)

        return start_col + len(headers)

    def write_rrh_results(self, results: dict[str, APIResult]):
        """Skriver reelle rettighetshavere til eget ark."""
        sheet_name = "Reelle Rettighetshavere"
        if sheet_name in self.wb.sheetnames:
            del self.wb[sheet_name]
        ws = self.wb.create_sheet(sheet_name)

        headers = [
            "Organisasjonsnummer",
            "Status",
            "Navn",
            "Fodselsdato",
            "Statsborgerskap",
            "Bostedsland",
            "Posisjonstype",
            "Posisjonsstorrelse",
        ]
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=1, column=col_idx, value=header)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL

        row = 2
        for org_num, result in results.items():
            if not result.success:
                ws.cell(row=row, column=1, value=org_num)
                ws.cell(row=row, column=2, value=f"FEIL: {result.error_message}")
                ws.cell(row=row, column=2).fill = ERROR_FILL
                row += 1
                continue

            if result.data.get("status") == "Ikke registreringspliktig":
                ws.cell(row=row, column=1, value=org_num)
                ws.cell(row=row, column=2, value="Ikke registreringspliktig")
                row += 1
                continue

            if not result.beneficial_owners:
                ws.cell(row=row, column=1, value=org_num)
                ws.cell(row=row, column=2, value="Ingen rettighetshavere registrert")
                row += 1
                continue

            for owner in result.beneficial_owners:
                ws.cell(row=row, column=1, value=org_num)
                ws.cell(row=row, column=2, value="OK")
                ws.cell(row=row, column=3, value=owner.name)
                ws.cell(row=row, column=4, value=owner.birth_date)
                ws.cell(row=row, column=5, value=owner.citizenship)
                ws.cell(row=row, column=6, value=owner.residency)
                ws.cell(row=row, column=7, value=owner.position_type)
                ws.cell(row=row, column=8, value=owner.position_size)
                row += 1

    def save(self):
        """Lagrer Excel-filen."""
        self.wb.save(self.filepath)
        logger.info("Excel-fil lagret: %s", self.filepath)

    def _find_row(self, org_number: str) -> int | None:
        """Finner radnummer for gitt org.nr i kolonne A."""
        for row in self.ws.iter_rows(min_row=2, max_col=1, values_only=False):
            cell = row[0]
            if cell.value and str(cell.value).strip() == org_number:
                return cell.row
        return None

    def _write_headers(self, ws, headers: list[str], start_col: int):
        """Skriver header-rad med formatering."""
        for i, header in enumerate(headers):
            cell = ws.cell(row=1, column=start_col + i, value=header)
            cell.font = HEADER_FONT
            cell.fill = HEADER_FILL

    @staticmethod
    def _sum_outstanding(result: APIResult) -> str:
        """Summerer utestående beløp fra krav-data."""
        try:
            if not result.krav_summary:
                return "0.00 NOK"
            total = sum(k.gjenstaaende_beloep for k in result.krav_summary)
            return f"{total:,.2f} NOK"
        except (TypeError, ValueError):
            return "Kunne ikke beregne"

    @staticmethod
    def _format_krav_details(result: APIResult) -> str:
        """Formaterer krav-detaljer til lesbar tekst."""
        try:
            krav_list = result.krav_summary
            if not krav_list:
                return "Ingen aktive krav"
            parts = []
            for krav in krav_list[:10]:  # Begrens til 10 for lesbarhet
                label = krav.kravbeskrivelse or krav.kravtype or "Ukjent"
                parts.append(f"{label}: {krav.gjenstaaende_beloep:,.2f}")
            text = "; ".join(parts)
            if len(krav_list) > 10:
                text += f" (+ {len(krav_list) - 10} flere)"
            return text
        except (TypeError, KeyError):
            return "Feil ved formatering"

    @staticmethod
    def _format_mva_details(data: dict) -> str:
        """Formaterer MVA-detaljer til lesbar tekst."""
        try:
            # Tilpass til faktisk API-respons-struktur
            if isinstance(data, dict):
                parts = []
                for key, value in list(data.items())[:10]:
                    parts.append(f"{key}: {value}")
                return "; ".join(parts)
            return str(data)
        except (TypeError, KeyError):
            return str(data)
