import os

from pydantic import BaseModel

from app.order_decision_engine import AccountRiskConfig


SUPPORTED_PROFILES = {"rui", "user2", "user3"}


class ProfileConfig(BaseModel):
    profile_id: str
    risk: AccountRiskConfig
    simulation_only: bool = True
    live_enabled: bool = False


def get_profile_config(profile_id: str | None = None) -> ProfileConfig:
    normalized = (profile_id or "rui").strip().lower()
    if normalized not in SUPPORTED_PROFILES:
        normalized = "rui"

    prefix = f"PROFILE_{normalized.upper()}_"
    simulation_only = _env_bool(f"{prefix}SIMULATION_ONLY", True)
    live_enabled = _env_bool(f"{prefix}LIVE_ENABLED", False) and not simulation_only

    return ProfileConfig(
        profile_id=normalized,
        risk=AccountRiskConfig(
            account_capital=_env_float(f"{prefix}ACCOUNT_CAPITAL", 1000.0),
            max_leverage=_env_int(f"{prefix}MAX_LEVERAGE", 10),
            trial_risk_pct=_env_float(f"{prefix}TRIAL_RISK_PCT", 0.002),
            standard_risk_pct=_env_float(f"{prefix}STANDARD_RISK_PCT", 0.005),
            strong_risk_pct=_env_float(f"{prefix}STRONG_RISK_PCT", 0.01),
            max_single_risk_pct=_env_float(f"{prefix}MAX_SINGLE_RISK_PCT", 0.012),
        ),
        simulation_only=simulation_only,
        live_enabled=live_enabled,
    )


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}
