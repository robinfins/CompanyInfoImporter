import logging
import time
import uuid

import jwt
import requests
from cryptography.hazmat.primitives.serialization import load_pem_private_key

logger = logging.getLogger(__name__)


class MaskinportenAuth:
    """Autentisering mot Maskinporten via JWT Bearer Grant (RFC 7523).

    Henter access_token som brukes som Bearer-token mot API-ene.
    Tokens caches per scope og fornyes automatisk før utlop.
    """

    def __init__(self, config: dict):
        self.client_id = config["maskinporten"]["client_id"]
        self.kid = config["maskinporten"]["kid"]
        self._private_key = self._load_key(config["maskinporten"]["private_key_path"])

        env = config["environment"]
        self.token_url = config["endpoints"]["maskinporten"][env]
        self.audience = config["endpoints"]["maskinporten_aud"][env]

        # Cache: scope -> (access_token, expiry_timestamp)
        self._token_cache: dict[str, tuple[str, float]] = {}

    @staticmethod
    def _load_key(path: str):
        """Laster privat RSA-nokkel fra PEM-fil (PKCS#8)."""
        with open(path, "rb") as f:
            return load_pem_private_key(f.read(), password=None)

    def get_token(self, scope: str) -> str:
        """Henter gyldig access_token for gitt scope. Bruker cache hvis mulig."""
        cached = self._token_cache.get(scope)
        if cached:
            token, expiry = cached
            if time.time() < expiry - 30:  # 30s buffer
                return token

        access_token, expires_in = self._request_token(scope)
        self._token_cache[scope] = (access_token, time.time() + expires_in)
        logger.info("Hentet nytt Maskinporten-token for scope: %s (utloper om %ds)", scope, expires_in)
        return access_token

    def _request_token(self, scope: str) -> tuple[str, int]:
        """Bygger JWT grant, sender til Maskinporten, returnerer (access_token, expires_in)."""
        now = int(time.time())
        payload = {
            "aud": self.audience,
            "iss": self.client_id,
            "scope": scope,
            "iat": now,
            "exp": now + 120,
            "jti": str(uuid.uuid4()),
        }
        headers = {"kid": self.kid}
        grant = jwt.encode(payload, self._private_key, algorithm="RS256", headers=headers)

        response = requests.post(
            self.token_url,
            data={
                "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
                "assertion": grant,
            },
            timeout=30,
        )
        response.raise_for_status()
        data = response.json()
        return data["access_token"], data.get("expires_in", 120)
