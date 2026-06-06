from app.profile_config import ProfileConfig, get_profile_config


def test_default_profile_config_is_simulation_only():
    profile = get_profile_config("rui")

    assert isinstance(profile, ProfileConfig)
    assert profile.profile_id == "rui"
    assert profile.risk.account_capital == 1000
    assert profile.risk.max_leverage == 10
    assert profile.simulation_only is True
    assert profile.live_enabled is False


def test_profile_config_reads_environment_overrides(monkeypatch):
    monkeypatch.setenv("PROFILE_USER2_ACCOUNT_CAPITAL", "2500")
    monkeypatch.setenv("PROFILE_USER2_MAX_LEVERAGE", "5")
    monkeypatch.setenv("PROFILE_USER2_TRIAL_RISK_PCT", "0.001")
    monkeypatch.setenv("PROFILE_USER2_STANDARD_RISK_PCT", "0.003")
    monkeypatch.setenv("PROFILE_USER2_STRONG_RISK_PCT", "0.006")

    profile = get_profile_config("user2")

    assert profile.profile_id == "user2"
    assert profile.risk.account_capital == 2500
    assert profile.risk.max_leverage == 5
    assert profile.risk.trial_risk_pct == 0.001
    assert profile.risk.standard_risk_pct == 0.003
    assert profile.risk.strong_risk_pct == 0.006
    assert profile.simulation_only is True


def test_unknown_profile_falls_back_to_rui():
    profile = get_profile_config("unknown")

    assert profile.profile_id == "rui"
