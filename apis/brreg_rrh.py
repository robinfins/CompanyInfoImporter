import logging

import requests

from apis.base_client import BaseAPIClient
from auth.maskinporten import MaskinportenAuth
from models.company import APIResult, BeneficialOwner

logger = logging.getLogger(__name__)


class BrregRRHClient:
    """Klient for Bronnøysundregistrene - Reelle Rettighetshavere API.

    Henter opplysninger om reelle rettighetshavere for et selskap
    basert på organisasjonsnummer.
    """

    def __init__(self, auth: MaskinportenAuth, config: dict):
        env = config["environment"]
        base_url = config["endpoints"]["brreg_rrh"][env]
        scope = config["scopes"]["brreg_rrh"]
        self.client = BaseAPIClient(auth, base_url, scope)

    def get_beneficial_owners(self, org_number: str) -> APIResult:
        """Henter reelle rettighetshavere for gitt organisasjonsnummer.

        Returnerer APIResult med liste over rettighetshavere.
        HTTP 404 betyr at selskapet ikke er registreringspliktig (ikke en feil).
        """
        try:
            response = self.client.get(f"/v1/virksomheter/{org_number}")

            if response.status_code == 404:
                return APIResult(
                    org_number=org_number,
                    api_name="reelle_rettighetshavere",
                    success=True,
                    data={"status": "Ikke registreringspliktig"},
                )

            response.raise_for_status()
            data = response.json()
            owners = self._parse_owners(data)

            return APIResult(
                org_number=org_number,
                api_name="reelle_rettighetshavere",
                success=True,
                data=data,
                beneficial_owners=owners,
            )

        except requests.RequestException as e:
            logger.error("Feil ved oppslag RRH for %s: %s", org_number, e)
            return APIResult(
                org_number=org_number,
                api_name="reelle_rettighetshavere",
                success=False,
                error_message=str(e),
            )

    @staticmethod
    def _parse_owners(data: dict) -> list[BeneficialOwner]:
        """Parser rettighetshavere fra API-respons."""
        owners = []
        for rh in data.get("reelleRettighetshavere", []):
            person = rh.get("person", {})
            name_parts = person.get("navn", {})
            full_name = " ".join(
                filter(None, [name_parts.get("fornavn", ""), name_parts.get("etternavn", "")])
            )

            positions = rh.get("posisjonerIVirksomheten", [])
            position_type = ""
            position_size = ""
            if positions:
                pos = positions[0]
                position_type = pos.get("type", "")
                position_size = pos.get("stoerrelse", "")

            owners.append(
                BeneficialOwner(
                    name=full_name,
                    birth_date=person.get("foedselsdato", ""),
                    citizenship=", ".join(person.get("statsborgerskap", [])),
                    residency=person.get("bostedsland", ""),
                    position_type=position_type,
                    position_size=position_size,
                )
            )
        return owners
