import json
import os
from pathlib import Path

from pydantic import BaseModel

from app.profile_config import get_profile_config


SUPPORTED_EXCHANGES = {"okx", "binance"}


class ExchangeCredentialInput(BaseModel):
    exchange: str
    api_key: str
    api_secret: str
    passphrase: str | None = None


class ExchangeCredentialStatus(BaseModel):
    profile_id: str
    exchange: str
    configured: bool
    api_key_masked: str | None = None
    passphrase_configured: bool = False


class LocalProfileSecretStore:
    def __init__(self, path: str | Path) -> None:
        self.path = Path(path)

    @classmethod
    def from_env(cls) -> "LocalProfileSecretStore":
        return cls(os.getenv("PROFILE_SECRET_STORE_PATH", ".local/profile_secrets.json"))

    def save(self, profile_id: str | None, credential: ExchangeCredentialInput) -> ExchangeCredentialStatus:
        normalized_profile = get_profile_config(profile_id).profile_id
        exchange = _normalize_exchange(credential.exchange)
        data = self._read()
        profile_data = data.setdefault(normalized_profile, {})
        profile_data[exchange] = {
            "api_key": credential.api_key,
            "api_secret": credential.api_secret,
            "passphrase": credential.passphrase,
        }
        self._write(data)
        return self.status(normalized_profile, exchange)

    def status(self, profile_id: str | None, exchange: str) -> ExchangeCredentialStatus:
        normalized_profile = get_profile_config(profile_id).profile_id
        normalized_exchange = _normalize_exchange(exchange)
        credential = self._read().get(normalized_profile, {}).get(normalized_exchange)
        if not credential:
            return ExchangeCredentialStatus(
                profile_id=normalized_profile,
                exchange=normalized_exchange,
                configured=False,
            )
        return ExchangeCredentialStatus(
            profile_id=normalized_profile,
            exchange=normalized_exchange,
            configured=bool(credential.get("api_key") and credential.get("api_secret")),
            api_key_masked=_mask_api_key(credential.get("api_key")),
            passphrase_configured=bool(credential.get("passphrase")),
        )

    def _read(self) -> dict:
        if not self.path.exists():
            return {}
        try:
            return json.loads(self.path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}

    def _write(self, data: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        try:
            os.chmod(self.path, 0o600)
        except OSError:
            pass


def _normalize_exchange(exchange: str) -> str:
    normalized = exchange.strip().lower()
    if normalized not in SUPPORTED_EXCHANGES:
        raise ValueError("exchange 只支持 okx 或 binance")
    return normalized


def _mask_api_key(api_key: str | None) -> str | None:
    if not api_key:
        return None
    if len(api_key) <= 8:
        return f"{api_key[:2]}...{api_key[-2:]}"
    return f"{api_key[:4]}...{api_key[-4:]}"
