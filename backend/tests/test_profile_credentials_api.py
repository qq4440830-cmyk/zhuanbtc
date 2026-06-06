from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app
from app.profile_secrets import LocalProfileSecretStore


client = TestClient(app)


def setup_function():
    main_module.profile_secret_store = LocalProfileSecretStore(":memory-test-not-used:")


def test_profile_credential_status_endpoint_returns_unconfigured(tmp_path):
    main_module.profile_secret_store = LocalProfileSecretStore(tmp_path / "secrets.json")

    response = client.get("/api/profiles/user2/exchange-credentials", params={"exchange": "okx"})

    assert response.status_code == 200
    payload = response.json()
    assert payload == {
        "profile_id": "user2",
        "exchange": "okx",
        "configured": False,
        "api_key_masked": None,
        "passphrase_configured": False,
    }


def test_save_profile_credentials_endpoint_masks_secret(tmp_path):
    main_module.profile_secret_store = LocalProfileSecretStore(tmp_path / "secrets.json")

    response = client.put(
        "/api/profiles/user3/exchange-credentials",
        json={
            "exchange": "binance",
            "api_key": "BINANCE-KEY-987654",
            "api_secret": "do-not-return-me",
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["profile_id"] == "user3"
    assert payload["exchange"] == "binance"
    assert payload["configured"] is True
    assert payload["api_key_masked"] == "BINA...7654"
    assert "do-not-return-me" not in response.text
