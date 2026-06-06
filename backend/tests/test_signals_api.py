from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app
from app.signal_engine import get_signal


client = TestClient(app)


class FakeLiveSignalService:
    agent_mode = "stub"
    last_profile_id: str | None = None

    def get_signal(self, coin: str, timeframe: str, profile_id: str | None = None):
        self.last_profile_id = profile_id
        return get_signal(coin, timeframe)

    def get_candles(self, coin: str, timeframe: str, limit: int = 48):
        return [
            {
                "time": 1710000000,
                "open": 101.0,
                "high": 104.0,
                "low": 100.0,
                "close": 103.0,
            },
            {
                "time": 1710000300,
                "open": 103.0,
                "high": 106.0,
                "low": 102.0,
                "close": 105.0,
            },
        ]

    def build_ai_help(
        self,
        *,
        coin: str,
        timeframe: str,
        side: str,
        capital: float,
        leverage: int,
        quantity: float,
        entry_price: float | None = None,
        stop_loss: float | None = None,
        take_profit: float | None = None,
    ):
        return {
            "coin": coin,
            "timeframe": timeframe,
            "side": side,
            "current_price": 61234.5,
            "entry_price": entry_price or 61000.0,
            "quantity": quantity,
            "capital": capital,
            "leverage": leverage,
            "coin_value_usd": 61234.5 * quantity,
            "notional_usd": 61000.0 * quantity,
            "unrealized_pnl_usd": 23.45,
            "unrealized_pnl_pct": 11.72,
            "max_stop_loss": stop_loss or 60500.0,
            "target_price": take_profit or 62000.0,
            "risk_level": "中",
            "action": "分批减仓",
            "higher_timeframe": "1h",
            "higher_timeframe_bias": "bearish",
            "judgment_warning": "优先复盘：BTC 15m 做多样本偏弱。",
            "reasons": ["盘口承压偏空。", "大周期方向与当前持仓相反。"],
            "notes": ["本金保护优先", "禁止补仓摊平"],
        }


def setup_function():
    main_module.live_signal_service = FakeLiveSignalService()


def test_health_reports_service_ready():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "ai-futures-backend",
        "agent_mode": "stub",
        "order_flow_collector": "disabled",
        "liquidation_monitor": "disabled",
    }


def test_signal_endpoint_returns_ai_direction_for_coin_and_timeframe():
    response = client.get("/api/signals/BTC", params={"timeframe": "15m"})

    assert response.status_code == 200
    payload = response.json()
    assert payload["coin"] == "BTC"
    assert payload["pair"] == "BTCUSDT"
    assert payload["timeframe"] == "15m"
    assert payload["direction"] == "偏多"
    assert payload["confidence"] == 72
    assert payload["action"] == "等待回踩"
    assert payload["risk"] == "中等"
    assert payload["entry"] == "68,120 - 68,520"
    assert len(payload["reasons"]) == 3
    assert "bull_case" in payload
    assert "bear_case" in payload
    assert "final_verdict" in payload


def test_signal_endpoint_passes_profile_to_live_service():
    response = client.get("/api/signals/BTC", params={"timeframe": "15m", "profile": "user2"})

    assert response.status_code == 200
    assert main_module.live_signal_service.last_profile_id == "user2"


def test_signal_endpoint_rejects_unknown_timeframe():
    response = client.get("/api/signals/BTC", params={"timeframe": "2m"})

    assert response.status_code == 400
    assert "不支持的周期" in response.json()["detail"]


def test_signal_endpoint_rejects_unknown_coin():
    response = client.get("/api/signals/DOGE", params={"timeframe": "15m"})

    assert response.status_code == 400
    assert "不支持的币种" in response.json()["detail"]


def test_candles_endpoint_returns_chart_data():
    response = client.get("/api/candles/BTC", params={"timeframe": "5m", "limit": 2})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 2
    assert payload[0]["time"] == 1710000000
    assert payload[1]["close"] == 105.0


def test_ai_help_endpoint_returns_wrong_direction_analysis():
    response = client.post(
        "/api/ai-help/wrong-way",
        json={
            "coin": "BTC",
            "timeframe": "15m",
            "side": "long",
            "capital": 200,
            "leverage": 10,
            "quantity": 1.0,
            "entry_price": 61000,
            "stop_loss": 60500,
            "take_profit": 62000,
        },
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["coin"] == "BTC"
    assert payload["action"] == "分批减仓"
    assert payload["risk_level"] == "中"
    assert payload["higher_timeframe"] == "1h"
    assert payload["judgment_warning"]
    assert payload["reasons"]
