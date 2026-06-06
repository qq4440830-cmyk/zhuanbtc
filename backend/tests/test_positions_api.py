from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app
from app.models import (
    PositionReport,
    SimulatedPosition,
    SimulatedPositionCreate,
)


client = TestClient(app)


class FakePositionService:
    def create_from_snapshot(self, snapshot_id: int, capital: float, leverage: int, profile_id: str = "rui"):
        return SimulatedPosition(
            id=11,
            payload=SimulatedPositionCreate(
                snapshot_id=snapshot_id,
                coin="BTC",
                profile_id=profile_id,
                side="long",
                capital=capital,
                leverage=leverage,
                entry_price=59800.0,
                stop_loss=59100.0,
                take_profit=61800.0,
            ),
        )

    def create_from_signal_plan(self, signal, profile_id: str = "rui"):
        return SimulatedPosition(
            id=12,
            payload=SimulatedPositionCreate(
                snapshot_id=10,
                coin=signal.coin,
                profile_id=profile_id,
                side="short",
                capital=1000,
                leverage=5,
                entry_price=60000.0,
                stop_loss=60600.0,
                take_profit=59400.0,
            ),
        )

    def list_reports(self, limit: int = 20, profile_id: str | None = None):
        rows = [
            PositionReport(
                position_id=11,
                snapshot_id=9,
                coin="BTC",
                profile_id="rui",
                side="long",
                capital=200.0,
                leverage=10,
                entry_price=59800.0,
                current_price=60600.0,
                stop_loss=59100.0,
                take_profit=61800.0,
                pnl_usd=26.76,
                pnl_pct=13.38,
                status="盈利中",
            ),
            PositionReport(
                position_id=12,
                snapshot_id=10,
                coin="ETH",
                profile_id="user2",
                side="short",
                capital=1000.0,
                leverage=5,
                entry_price=1600.0,
                current_price=1550.0,
                stop_loss=1620.0,
                take_profit=1500.0,
                pnl_usd=31.25,
                pnl_pct=3.12,
                status="盈利中",
            ),
        ]
        if profile_id:
            rows = [row for row in rows if row.profile_id == profile_id]
        return rows[:limit]


def setup_function():
    main_module.position_service = FakePositionService()
    main_module.live_signal_service = FakeLiveSignalService()


class FakeLiveSignalService:
    def get_signal(self, coin: str, timeframe: str, profile_id: str | None = None):
        from app.signal_engine import Signal

        return Signal(
            coin=coin,
            pair=f"{coin}USDT",
            timeframe=timeframe,
            direction="偏空",
            confidence=76,
            price="60,000",
            entry="60,000 - 60,200",
            stop="60,600",
            target="59,400",
            risk="中等",
            action="可关注",
            reasons=["测试信号"],
            order_plan={"permission": "standard", "side": "short"},
        )


def test_create_position_endpoint_creates_paper_position():
    response = client.post(
        "/api/positions/simulate",
        json={"snapshot_id": 9, "capital": 200, "leverage": 10},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == 11
    assert payload["payload"]["coin"] == "BTC"
    assert payload["payload"]["side"] == "long"
    assert payload["payload"]["profile_id"] == "rui"


def test_create_position_from_signal_endpoint_creates_paper_position():
    response = client.post(
        "/api/positions/simulate-from-signal",
        json={"coin": "BTC", "timeframe": "15m", "profile": "user2"},
    )

    assert response.status_code == 200
    payload = response.json()
    assert payload["id"] == 12
    assert payload["payload"]["profile_id"] == "user2"
    assert payload["payload"]["side"] == "short"


def test_list_positions_endpoint_returns_reports():
    response = client.get("/api/positions", params={"limit": 1})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["position_id"] == 11
    assert payload[0]["profile_id"] == "rui"
    assert payload[0]["status"] == "盈利中"


def test_list_positions_endpoint_filters_by_profile():
    response = client.get("/api/positions", params={"limit": 10, "profile": "user2"})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["position_id"] == 12
    assert payload[0]["profile_id"] == "user2"
