from app.history_service import HistoryService
from app.models import DecisionSnapshot, DecisionSnapshotCreate


class FakeRepository:
    def __init__(self, snapshots):
        self._snapshots = snapshots

    def list_snapshots(self):
        return self._snapshots


def test_build_performance_marks_target_hit_for_long_signal():
    service = HistoryService(
        FakeRepository(
            [
                DecisionSnapshot(
                    id=1,
                    created_at="2026-06-06T09:00:00",
                    payload=DecisionSnapshotCreate(
                        coin="BTC",
                        timeframe="15m",
                        direction="建议手动下单",
                        confidence=72,
                        bull_summary="多头观点",
                        bear_summary="空头观点",
                        adjudicator_summary="裁决观点",
                        signal_direction="偏多",
                        signal_price=60000.0,
                        entry_low=59800.0,
                        entry_high=60000.0,
                        stop_loss=59100.0,
                        target_price=61800.0,
                    ),
                )
            ]
        ),
        price_loader=lambda coin: 61950.0,
    )

    result = service.build_performance(limit=5)

    assert result.target_hits == 1
    assert result.stop_hits == 0
    assert result.open_signals == 0
    assert result.items[0].outcome == "已到止盈"
    assert result.items[0].status == "盈利中"
    assert result.base_capital_usd == 100
    assert result.settled_snapshots == 1
    assert result.unresolved_snapshots == 0
    assert result.settled_win_rate == 100.0
    assert result.items[0].projected_profit_usd_100 == 3.0
    assert result.items[0].projected_loss_usd_100 == -1.5
    assert result.items[0].risk_reward_ratio == 2.0
    assert result.items[0].settlement_state == "已结算"
    assert result.items[0].settled_pnl_usd_100 == 3.0
    assert result.items[0].entry_price == 60000.0
    assert result.items[0].entry_low == 59800.0
    assert result.items[0].entry_high == 60000.0
    assert result.items[0].stop_loss == 59100.0
    assert result.items[0].take_profit == 61800.0


def test_build_performance_marks_stop_hit_for_short_signal():
    service = HistoryService(
        FakeRepository(
            [
                DecisionSnapshot(
                    id=2,
                    created_at="2026-06-06T09:05:00",
                    payload=DecisionSnapshotCreate(
                        coin="ETH",
                        timeframe="5m",
                        direction="禁止下单",
                        confidence=68,
                        bull_summary="多头偏弱",
                        bear_summary="空头偏强",
                        adjudicator_summary="禁止追单",
                        signal_direction="偏空",
                        signal_price=1550.0,
                        entry_low=1550.0,
                        entry_high=1560.0,
                        stop_loss=1570.0,
                        target_price=1510.0,
                    ),
                )
            ]
        ),
        price_loader=lambda coin: 1575.0,
    )

    result = service.build_performance(limit=5)

    assert result.target_hits == 0
    assert result.stop_hits == 1
    assert result.items[0].outcome == "已到止损"
    assert result.items[0].status == "亏损中"
    assert result.items[0].settlement_state == "已结算"
    assert result.items[0].settled_pnl_usd_100 == -1.29
    assert result.items[0].entry_price == 1550.0
    assert result.items[0].stop_loss == 1570.0
    assert result.items[0].take_profit == 1510.0
    assert result.items[0].bull_summary == "多头偏弱"
    assert result.items[0].bear_summary == "空头偏强"
    assert result.items[0].adjudicator_summary == "禁止追单"
    assert "亏损复盘" in result.items[0].review_note
    assert "当时多头理由：多头偏弱" in result.items[0].review_note


def test_history_service_filters_by_profile_id():
    service = HistoryService(
        FakeRepository(
            [
                DecisionSnapshot(
                    id=1,
                    created_at="2026-06-06T09:00:00",
                    payload=DecisionSnapshotCreate(
                        profile_id="rui",
                        coin="BTC",
                        timeframe="15m",
                        direction="建议手动下单",
                        confidence=72,
                        bull_summary="rui 多头观点",
                        bear_summary="rui 空头观点",
                        adjudicator_summary="rui 裁决观点",
                        signal_direction="偏多",
                        signal_price=60000.0,
                        entry_low=59800.0,
                        entry_high=60000.0,
                        stop_loss=59100.0,
                        target_price=61800.0,
                    ),
                ),
                DecisionSnapshot(
                    id=2,
                    created_at="2026-06-06T09:05:00",
                    payload=DecisionSnapshotCreate(
                        profile_id="user2",
                        coin="ETH",
                        timeframe="5m",
                        direction="禁止下单",
                        confidence=68,
                        bull_summary="user2 多头观点",
                        bear_summary="user2 空头观点",
                        adjudicator_summary="user2 裁决观点",
                        signal_direction="偏空",
                        signal_price=1550.0,
                        entry_low=1550.0,
                        entry_high=1560.0,
                        stop_loss=1570.0,
                        target_price=1510.0,
                    ),
                ),
            ]
        ),
        price_loader=lambda coin: 1575.0 if coin == "ETH" else 61950.0,
    )

    snapshots = service.list_snapshots(limit=10, profile_id="user2")
    summary = service.build_summary(profile_id="user2")
    performance = service.build_performance(limit=10, profile_id="user2")
    library = service.build_judgment_library(limit=10, profile_id="user2")

    assert [snapshot.payload.profile_id for snapshot in snapshots] == ["user2"]
    assert summary.profile_id == "user2"
    assert summary.total_snapshots == 1
    assert summary.latest_coin == "ETH"
    assert performance.profile_id == "user2"
    assert performance.total_snapshots == 1
    assert performance.items[0].profile_id == "user2"
    assert performance.items[0].bull_summary == "user2 多头观点"
    assert library.profile_id == "user2"
    assert library.total_groups == 1


def test_history_service_filters_out_one_minute_snapshots():
    service = HistoryService(
        FakeRepository(
            [
                DecisionSnapshot(
                    id=9,
                    created_at="2026-06-06T09:01:00",
                    payload=DecisionSnapshotCreate(
                        coin="BTC",
                        timeframe="1m",
                        direction="继续观察",
                        confidence=50,
                        bull_summary="1m bull",
                        bear_summary="1m bear",
                        adjudicator_summary="1m hold",
                        signal_direction="偏多",
                        signal_price=60000.0,
                        entry_low=59800.0,
                        entry_high=60000.0,
                        stop_loss=59100.0,
                        target_price=61800.0,
                    ),
                ),
                DecisionSnapshot(
                    id=10,
                    created_at="2026-06-06T09:05:00",
                    payload=DecisionSnapshotCreate(
                        coin="ETH",
                        timeframe="5m",
                        direction="禁止下单",
                        confidence=68,
                        bull_summary="多头偏弱",
                        bear_summary="空头偏强",
                        adjudicator_summary="禁止追单",
                        signal_direction="偏空",
                        signal_price=1550.0,
                        entry_low=1550.0,
                        entry_high=1560.0,
                        stop_loss=1570.0,
                        target_price=1510.0,
                    ),
                ),
            ]
        ),
        price_loader=lambda coin: 1538.0,
    )

    snapshots = service.list_snapshots(limit=10)
    summary = service.build_summary()
    performance = service.build_performance(limit=10)

    assert len(snapshots) == 1
    assert snapshots[0].payload.timeframe == "5m"
    assert summary.total_snapshots == 1
    assert performance.total_snapshots == 1
    assert performance.unresolved_snapshots == 1


def test_build_judgment_library_surfaces_low_hit_rate_groups():
    service = HistoryService(
        FakeRepository(
            [
                DecisionSnapshot(
                    id=1,
                    created_at="2026-06-06T09:00:00",
                    payload=DecisionSnapshotCreate(
                        coin="BTC",
                        timeframe="15m",
                        direction="建议手动下单",
                        confidence=71,
                        bull_summary="多头观点",
                        bear_summary="空头观点",
                        adjudicator_summary="裁决观点",
                        signal_direction="偏多",
                        signal_price=60000.0,
                        entry_low=59800.0,
                        entry_high=60050.0,
                        stop_loss=59400.0,
                        target_price=61200.0,
                    ),
                ),
                DecisionSnapshot(
                    id=2,
                    created_at="2026-06-06T10:00:00",
                    payload=DecisionSnapshotCreate(
                        coin="BTC",
                        timeframe="15m",
                        direction="建议手动下单",
                        confidence=69,
                        bull_summary="多头观点",
                        bear_summary="空头观点",
                        adjudicator_summary="裁决观点",
                        signal_direction="偏多",
                        signal_price=61000.0,
                        entry_low=60800.0,
                        entry_high=61100.0,
                        stop_loss=60400.0,
                        target_price=62200.0,
                    ),
                ),
                DecisionSnapshot(
                    id=3,
                    created_at="2026-06-06T11:00:00",
                    payload=DecisionSnapshotCreate(
                        coin="BTC",
                        timeframe="15m",
                        direction="建议手动下单",
                        confidence=67,
                        bull_summary="多头观点",
                        bear_summary="空头观点",
                        adjudicator_summary="裁决观点",
                        signal_direction="偏多",
                        signal_price=60500.0,
                        entry_low=60300.0,
                        entry_high=60600.0,
                        stop_loss=59950.0,
                        target_price=61850.0,
                    ),
                ),
            ]
        ),
        price_loader=lambda coin: 59000.0,
    )

    library = service.build_judgment_library(limit=10)

    assert library.total_groups == 1
    assert library.low_hit_rate_groups == 1
    assert library.needs_data_review is True
    assert library.needs_model_review is True
    assert library.lessons[0].review_status == "优先复盘"
    assert "数据采集链路或 AI 判断逻辑可能存在偏差" in library.lessons[0].lesson
