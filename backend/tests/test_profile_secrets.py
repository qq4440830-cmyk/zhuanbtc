from app.profile_secrets import ExchangeCredentialInput, LocalProfileSecretStore


def test_secret_store_masks_credentials_and_never_returns_secret(tmp_path):
    store = LocalProfileSecretStore(tmp_path / "profile_secrets.json")

    status = store.save(
        "user2",
        ExchangeCredentialInput(
            exchange="okx",
            api_key="OKX-API-KEY-123456",
            api_secret="super-secret",
            passphrase="trade-passphrase",
        ),
    )

    assert status.profile_id == "user2"
    assert status.exchange == "okx"
    assert status.configured is True
    assert status.api_key_masked == "OKX-...3456"
    assert status.passphrase_configured is True
    assert "super-secret" not in status.model_dump_json()

    loaded_status = store.status("user2", "okx")

    assert loaded_status.configured is True
    assert loaded_status.api_key_masked == "OKX-...3456"
    assert "trade-passphrase" not in loaded_status.model_dump_json()


def test_secret_store_keeps_profiles_isolated(tmp_path):
    store = LocalProfileSecretStore(tmp_path / "profile_secrets.json")
    store.save(
        "rui",
        ExchangeCredentialInput(exchange="binance", api_key="RUI-KEY-0001", api_secret="rui-secret"),
    )

    assert store.status("rui", "binance").configured is True
    assert store.status("user2", "binance").configured is False
    assert store.status("rui", "okx").configured is False


def test_secret_store_unknown_profile_falls_back_to_rui(tmp_path):
    store = LocalProfileSecretStore(tmp_path / "profile_secrets.json")
    status = store.save(
        "unknown",
        ExchangeCredentialInput(exchange="okx", api_key="RUI-KEY-9999", api_secret="secret"),
    )

    assert status.profile_id == "rui"
    assert store.status("rui", "okx").configured is True
