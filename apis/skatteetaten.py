import logging

import requests

from apis.base_client import BaseAPIClient
from auth.maskinporten import MaskinportenAuth
from models.company import APIResult

logger = logging.getLogger(__name__)


class SkatteetatenKravClient:
    """Klient for Skatteetaten - Krav og Betalinger API.

    Henter utestående krav og betalinger for et selskap (organisasjonsnivå).
    """

    def __init__(self, auth: MaskinportenAuth, config: dict):
        env = config["environment"]
        base_url = config["endpoints"]["skatteetaten_krav"][env]
        scope = config["scopes"]["krav_og_betalinger"]
        self.client = BaseAPIClient(auth, base_url, scope)

    def get_krav_og_betalinger(self, org_number: str) -> APIResult:
        """Henter krav og betalinger for gitt organisasjonsnummer."""
        try:
            response = self.client.get(
                f"/api/innkreving/kravogbetalinger/v1/finans/{org_number}/oppgave"
            )

            if response.status_code == 404:
                return APIResult(
                    org_number=org_number,
                    api_name="krav_og_betalinger",
                    success=True,
                    data={"status": "Ingen krav funnet"},
                )

            response.raise_for_status()
            data = response.json()

            return APIResult(
                org_number=org_number,
                api_name="krav_og_betalinger",
                success=True,
                data=data,
            )

        except requests.RequestException as e:
            logger.error("Feil ved oppslag krav/betalinger for %s: %s", org_number, e)
            return APIResult(
                org_number=org_number,
                api_name="krav_og_betalinger",
                success=False,
                error_message=str(e),
            )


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
