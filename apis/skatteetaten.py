import json
import logging
from pathlib import Path

import requests

from apis.base_client import BaseAPIClient
from auth.maskinporten import MaskinportenAuth
from models.company import APIResult, KravSummary

logger = logging.getLogger(__name__)


class SkatteetatenKravClient:
    """Klient for Skatteetaten - Krav og Betalinger API.

    Henter utestående krav og betalinger for et selskap (organisasjonsnivå).
    """

    def __init__(self, auth: MaskinportenAuth, config: dict, output_dir: str = "output"):
        env = config["environment"]
        base_url = config["endpoints"]["skatteetaten_krav"][env]
        scope = config["scopes"]["krav_og_betalinger"]
        self.client = BaseAPIClient(auth, base_url, scope)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def get_krav_og_betalinger(self, org_number: str) -> APIResult:
        """Henter krav og betalinger for gitt organisasjonsnummer."""
        try:
            response = self.client.get(
                f"/lovfestetrevisjon/{org_number}/aapnekrav"
            )

            if response.status_code == 404:
                return APIResult(
                    org_number=org_number,
                    api_name="krav_og_betalinger",
                    success=True,
                    data={"status": "404"},
                )

            response.raise_for_status()
            data = response.json()

            self._dump_json(org_number, data)

            return APIResult(
                org_number=org_number,
                api_name="krav_og_betalinger",
                success=True,
                data=data,
                krav_summary=self._parse_krav(data),
            )

        except requests.RequestException as e:
            logger.error("Feil ved oppslag krav/betalinger for %s: %s", org_number, e)
            return APIResult(
                org_number=org_number,
                api_name="krav_og_betalinger",
                success=False,
                error_message=str(e),
            )

    def _dump_json(self, org_number: str, data: dict):
        """Lagrer rå JSON-respons til fil."""
        filepath = self.output_dir / f"krav_{org_number}.json"
        try:
            with open(filepath, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)
            logger.info("JSON-respons lagret: %s", filepath)
        except OSError as e:
            logger.error("Kunne ikke lagre JSON for %s: %s", org_number, e)

    @staticmethod
    def _get_spraak_tekst(obj: dict, field_name: str = "spraakTekst") -> str:
        """Henter tekst fra spraakTekst-liste, foretrekker norsk bokmål."""
        tekster = obj.get(field_name, [])
        result = ""
        for st in tekster:
            result = st.get("tekst", "")
            if st.get("spraak", "").startswith(("nb", "no")):
                break
        return result

    @staticmethod
    def _parse_krav(data: dict) -> list[KravSummary]:
        """Parser krav fra API-responsen til KravSummary-objekter."""
        summaries = []
        for krav in data.get("aapentKravMedGjenstaaendeBeloep", []):
            beskrivelse = SkatteetatenKravClient._get_spraak_tekst(
                krav.get("kravbeskrivelse", {})
            )

            # Hent kravperiode-beskrivelse (f.eks. "2023/02")
            periode_obj = krav.get("kravperiode", {})
            periode_tekst = SkatteetatenKravClient._get_spraak_tekst(
                periode_obj.get("periodeBeskrivelse", {})
            )

            # Samle forfallsdatoer
            forfallsdatoer = [
                f.get("forfallsdato", "")
                for f in krav.get("kravforfall", [])
                if f.get("forfallsdato")
            ]

            summaries.append(KravSummary(
                part_identifikator=krav.get("partIdentifikator", ""),
                kravidentifikator=krav.get("kravidentifikator", ""),
                kravtype=krav.get("kravtype", ""),
                kravgruppe=krav.get("kravgruppe", ""),
                kravbeskrivelse=beskrivelse,
                opprinnelig_beloep=float(krav.get("opprinneligBeloep", 0)),
                gjenstaaende_beloep=float(krav.get("gjenstaaendeBeloep", 0)),
                stipulerte_renter=float(krav.get("stipulerteRenter", 0)),
                kravperiode=periode_tekst,
                kravperiode_aar=periode_obj.get("aar", ""),
                kravperiode_fra=periode_obj.get("fraDato", ""),
                kravperiode_til=periode_obj.get("tilDato", ""),
                opprettelsesdato=krav.get("opprettelsesdatoForKrav", ""),
                forfallsdatoer=forfallsdatoer,
            ))
        return summaries


class SkatteetatenMvaClient:
    """Klient for Skatteetaten - MVA (merverdiavgift) API.

    Henter MVA-meldingsopplysninger for et selskap (organisasjonsnivå).
    """

    def __init__(self, auth: MaskinportenAuth, config: dict):
        env = config["environment"]
        base_url = config["endpoints"]["skatteetaten_mva"][env]
        scope = config["scopes"]["mva"]
        self.client = BaseAPIClient(auth, base_url, scope)

    def get_mva_opplysninger(self, org_number: str, termin: str = "") -> APIResult:
        """Henter MVA-opplysninger for gitt organisasjonsnummer.

        Args:
            org_number: Organisasjonsnummer
            termin: MVA-termin, f.eks. "2024-01" (valgfri, henter siste hvis tom)
        """
        try:
            path = f"/api/mva/grunnlagsdata/v2/{org_number}"
            params = {}
            if termin:
                params["termin"] = termin

            response = self.client.get(path, params=params if params else None)

            if response.status_code == 404:
                return APIResult(
                    org_number=org_number,
                    api_name="mva",
                    success=True,
                    data={"status": "Ingen MVA-data funnet"},
                )

            response.raise_for_status()
            data = response.json()

            return APIResult(
                org_number=org_number,
                api_name="mva",
                success=True,
                data=data,
            )

        except requests.RequestException as e:
            logger.error("Feil ved oppslag MVA for %s: %s", org_number, e)
            return APIResult(
                org_number=org_number,
                api_name="mva",
                success=False,
                error_message=str(e),
            )
