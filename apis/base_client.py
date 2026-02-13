import logging
import time

import requests

from auth.maskinporten import MaskinportenAuth

logger = logging.getLogger(__name__)


class BaseAPIClient:
    """Felles HTTP-klient med Maskinporten-autentisering, retry og feilhåndtering."""

    MAX_RETRIES = 3
    RETRY_BACKOFF = 2  # sekunder, dobles per forsok

    def __init__(self, auth: MaskinportenAuth, base_url: str, scope: str):
        self.auth = auth
        self.base_url = base_url.rstrip("/")
        self.scope = scope
        self.session = requests.Session()

    def get(self, path: str, params: dict | None = None) -> requests.Response:
        """Utfor GET-request med autentisering og retry-logikk."""
        url = f"{self.base_url}{path}"
        for attempt in range(self.MAX_RETRIES):
            token = self.auth.get_token(self.scope)
            headers = {
                "Authorization": f"Bearer {token}",
                "Accept": "application/json",
            }
            try:
                response = self.session.get(url, headers=headers, params=params, timeout=30)
                if response.status_code in (429, 503) and attempt < self.MAX_RETRIES - 1:
                    wait = self.RETRY_BACKOFF * (2**attempt)
                    logger.warning("HTTP %d fra %s, venter %ds for retry", response.status_code, url, wait)
                    time.sleep(wait)
                    continue
                return response
            except requests.RequestException as e:
                if attempt < self.MAX_RETRIES - 1:
                    wait = self.RETRY_BACKOFF * (2**attempt)
                    logger.warning("Nettverksfeil mot %s: %s, venter %ds", url, e, wait)
                    time.sleep(wait)
                    continue
                raise

        # Skal ikke nås, men for sikkerhets skyld
        raise requests.RequestException(f"Mislyktes etter {self.MAX_RETRIES} forsok mot {url}")

    def get_json(self, path: str, params: dict | None = None) -> dict:
        """GET-request som returnerer JSON. Kaster HTTPError ved feil."""
        response = self.get(path, params)
        response.raise_for_status()
        return response.json()
