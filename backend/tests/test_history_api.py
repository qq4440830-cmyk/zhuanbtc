from fastapi.testclient import TestClient

import app.main as main_module
from app.main import app
from app.models import (
    DecisionSnapshot,
    DecisionSnapshotCreate,
    DirectionBreakdown,
    HistoryPerformance,
    HistoryPerformanceItem,
    HistorySummary,
    JudgmentLibrary,
    JudgmentLesson,
)


client = TestClient(app)


class FakeHistoryService:
    last_profile_id: str | None = None

    def list_snapshots(self, limit: int = 20, profile_id: str | None = None):
        self.last_profile_id = profile_id
        return [
            DecisionSnapshot(
                id=3,
                created_at="2026-06-06T21:45:00",
                payload=DecisionSnapshotCreate(
                    coin="BTC",
                    timeframe="15m",
                    direction="继续观察",
                    confidence=56,
                    bull_summary="多头理由有限",
                    bear_summary="空头偏强",
                    adjudicator_summary="先观察",
                    signal_direction="观望",
                    signal_price=61118.6,
                    entry_low=None,
                    entry_high=None,
                    stop_loss=None,
                    target_price=None,
                ),
            )
        ][:limit]

    def build_summary(self, profile_id: str | None = None):
        self.last_profile_id = profile_id
        return HistorySummary(
            profile_id=profile_id,
            total_snapshots=3,
            average_confidence=61.33,
            average_confidence_by_coin={"BTC": 61.33},
            direction_breakdown=DirectionBreakdown(manual=1, blocked=1, observe=1),
            latest_coin="BTC",
            latest_timeframe="15m",
            latest_direction="继续观察",
        )

    def build_performance(self, limit: int = 20, profile_id: str | None = None):
        self.last_profile_id = profile_id
        return HistoryPerformance(
            profile_id=profile_id,
            total_snapshots=3,
            base_capital_usd=100.0,
            evaluable_snapshots=2,
            winning_snapshots=1,
            losing_snapshots=1,
            target_hits=1,
            stop_hits=0,
            open_signals=1,
            settled_snapshots=1,
            unresolved_snapshots=1,
            settled_win_rate=100.0,
            win_rate=50.0,
            average_move_pct=0.65,
            items=[
                HistoryPerformanceItem(
                    snapshot_id=3,
                    profile_id=profile_id or "rui",
                    coin="BTC",
                    timeframe="15m",
                    created_at="2026-06-06T21:45:00",
                    final_verdict="建议手动下单",
                    signal_direction="偏多",
                    signal_price=61118.6,
                    reference_price=61515.0,
                    move_pct=0.65,
                    status="盈利中",
                    outcome="已到止盈",
                    target_distance_pct=-0.1,
                    stop_distance_pct=1.2,
                    current_pnl_usd_100=0.65,
                    projected_profit_usd_100=3.0,
                    projected_loss_usd_100=-1.5,
                    risk_reward_ratio=2.0,
                    settlement_state="已结算",
                    settled_pnl_usd_100=3.0,
                )
            ],
        )

    def build_judgment_library(self, limit: int = 200, profile_id: str | None = None):
        self.last_profile_id = profile_id
        return JudgmentLibrary(
            profile_id=profile_id,
            total_groups=1,
            low_hit_rate_groups=1,
            needs_data_review=True,
            needs_model_review=True,
            lessons=[
                JudgmentLesson(
                    coin="BTC",
                    timeframe="15m",
                    signal_direction="偏多",
                    total_signals=3,
                    settled_signals=2,
                    target_hits=0,
                    stop_hits=2,
                    hit_rate=0.0,
                    review_status="优先复盘",
                    lesson="BTC 15m 的做多近期止损偏多，说明数据采集链路或 AI 判断逻辑可能存在偏差。",
                    action_hint="优先检查新闻、盘口、持仓和趋势证据是否缺失。",
                )
            ],
        )


def setup_function():
    main_module.history_service = FakeHistoryService()


def test_history_snapshots_endpoint_returns_recent_decisions():
    response = client.get("/api/history/snapshots", params={"limit": 1})

    assert response.status_code == 200
    payload = response.json()
    assert len(payload) == 1
    assert payload[0]["id"] == 3
    assert payload[0]["payload"]["coin"] == "BTC"


def test_history_summary_endpoint_returns_aggregate_stats():
    response = client.get("/api/history/summary")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_snapshots"] == 3
    assert payload["average_confidence"] == 61.33
    assert payload["direction_breakdown"]["manual"] == 1
    assert payload["latest_coin"] == "BTC"


def test_history_performance_endpoint_returns_paper_performance():
    response = client.get("/api/history/performance")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_snapshots"] == 3
    assert payload["evaluable_snapshots"] == 2
    assert payload["winning_snapshots"] == 1
    assert payload["win_rate"] == 50.0
    assert payload["items"][0]["status"] == "盈利中"
    assert payload["base_capital_usd"] == 100.0
    assert payload["target_hits"] == 1
    assert payload["settled_snapshots"] == 1
    assert payload["settled_win_rate"] == 100.0
    assert payload["items"][0]["outcome"] == "已到止盈"
    assert payload["items"][0]["risk_reward_ratio"] == 2.0
    assert payload["items"][0]["settlement_state"] == "已结算"


def test_judgment_library_endpoint_returns_lessons():
    response = client.get("/api/history/judgment-library")

    assert response.status_code == 200
    payload = response.json()
    assert payload["total_groups"] == 1
    assert payload["low_hit_rate_groups"] == 1
    assert payload["needs_data_review"] is True
    assert payload["lessons"][0]["review_status"] == "优先复盘"
