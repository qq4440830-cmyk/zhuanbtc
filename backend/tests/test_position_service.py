from app.models import DecisionSnapshot, DecisionSnapshotCreate, SimulatedPositionCreate
from app.position_service import PositionService
from app.repositories import InMemoryDecisionRepository
from app.signal_engine import Signal


def test_create_simulated_position_from_snapshot_and_evaluate_profit():
    repository = InMemoryDecisionRepository()
    snapshot = repository.create_snapshot(
        DecisionSnapshotCreate(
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
        )
    )

    service = PositionService(repository, price_loader=lambda coin: 60600.0 if coin == "BTC" else None)
    position = service.create_from_snapshot(snapshot.id, capital=200, leverage=10)
    reports = service.list_reports(limit=5)

    assert position.payload.side == "long"
    assert position.payload.entry_price == 59800.0
    assert reports[0].position_id == position.id
    assert reports[0].status == "盈利中"
    assert reports[0].pnl_usd > 0


def test_create_simulated_position_uses_short_side_for_bearish_snapshot():
    repository = InMemoryDecisionRepository()
    snapshot = repository.create_snapshot(
        DecisionSnapshotCreate(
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
        )
    )

    service = PositionService(repository, price_loader=lambda coin: 1538.0 if coin == "ETH" else None)
    position = service.create_from_snapshot(snapshot.id, capital=300, leverage=5)
    report = service.list_reports(limit=1)[0]

    assert position.payload.side == "short"
    assert position.payload.entry_price == 1560.0
    assert report.status == "盈利中"
    assert report.current_price == 1538.0


def test_create_simulated_position_rejects_cross_profile_snapshot():
    repository = InMemoryDecisionRepository()
    snapshot = repository.create_snapshot(
        DecisionSnapshotCreate(
            profile_id="rui",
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
        )
    )
    service = PositionService(repository, price_loader=lambda coin: 60600.0)

    try:
        service.create_from_snapshot(snapshot.id, capital=200, leverage=10, profile_id="user2")
    except ValueError as exc:
        assert "不属于当前用户" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_create_simulated_position_rejects_neutral_snapshot():
    repository = InMemoryDecisionRepository()
    snapshot = repository.create_snapshot(
        DecisionSnapshotCreate(
            coin="SOL",
            timeframe="1h",
            direction="继续观察",
            confidence=55,
            bull_summary="多头理由一般",
            bear_summary="空头理由一般",
            adjudicator_summary="先观望",
            signal_direction="观望",
            signal_price=120.0,
            entry_low=None,
            entry_high=None,
            stop_loss=None,
            target_price=None,
        )
    )

    service = PositionService(repository, price_loader=lambda coin: 121.0)

    try:
        service.create_from_snapshot(snapshot.id, capital=100, leverage=3)
    except ValueError as exc:
        assert "不能创建模拟仓位" in str(exc)
    else:
        raise AssertionError("expected ValueError")


def test_create_simulated_position_from_signal_plan(monkeypatch):
    monkeypatch.setenv("PROFILE_USER2_ACCOUNT_CAPITAL", "2500")
    monkeypatch.setenv("PROFILE_USER2_MAX_LEVERAGE", "5")
    repository = InMemoryDecisionRepository()
    service = PositionService(repository, price_loader=lambda coin: 60600.0)
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction="偏多",
        confidence=78,
        price="60,000",
        entry="59,800 - 60,000",
        stop="59,100",
        target="61,800",
        risk="中等",
        action="可关注",
        reasons=["测试信号"],
        bull_case="多头理由",
        bear_case="空头理由",
        final_verdict="建议手动下单",
        order_plan={
            "side": "long",
            "permission": "standard",
            "entry_price": 59900.0,
            "stop_loss": 59100.0,
            "take_profit_plan": [{"price": 60700.0, "r_multiple": 1.0, "close_pct": 0.4}],
            "position": {"leverage": 5, "max_loss_usd": 7.5, "notional_usd": 500, "margin_usd": 100, "quantity": 0.01},
        },
    )

    position = service.create_from_signal_plan(signal, profile_id="user2")

    assert position.payload.profile_id == "user2"
    assert position.payload.capital == 2500
    assert position.payload.leverage == 5
    assert position.payload.entry_price == 59900.0
    assert position.payload.take_profit == 60700.0
    assert repository.list_snapshots()[0].payload.profile_id == "user2"
    assert repository.list_snapshots()[0].payload.signal_direction == "偏多"


def test_position_reports_can_filter_by_profile():
    repository = InMemoryDecisionRepository()
    service = PositionService(repository, price_loader=lambda coin: 60600.0 if coin == "BTC" else 1538.0)
    snapshot = repository.create_snapshot(
        DecisionSnapshotCreate(
            profile_id="rui",
            coin="BTC",
            timeframe="15m",
            direction="建议手动下单",
            confidence=72,
            bull_summary="多头理由：支撑有效",
            bear_summary="空头反驳：上方阻力强",
            adjudicator_summary="裁决依据：轻仓试单",
            signal_direction="偏多",
            signal_price=60000,
            entry_low=59800,
            entry_high=60000,
            stop_loss=59000,
            target_price=62000,
        )
    )
    repository.create_position(
        SimulatedPositionCreate(
            snapshot_id=snapshot.id,
            coin="BTC",
            side="long",
            capital=1000,
            leverage=5,
            entry_price=60000,
            stop_loss=59000,
            take_profit=62000,
            profile_id="rui",
        )
    )
    repository.create_position(
        SimulatedPositionCreate(
            snapshot_id=2,
            coin="ETH",
            side="short",
            capital=2000,
            leverage=5,
            entry_price=1600,
            stop_loss=1620,
            take_profit=1540,
            profile_id="user2",
        )
    )

    reports = service.list_reports(limit=10, profile_id="user2")

    assert len(reports) == 1
    assert reports[0].coin == "ETH"
    assert reports[0].profile_id == "user2"

    rui_reports = service.list_reports(limit=10, profile_id="rui")
    assert rui_reports[0].bull_summary == "多头理由：支撑有效"
    assert rui_reports[0].bear_summary == "空头反驳：上方阻力强"
    assert rui_reports[0].adjudicator_summary == "裁决依据：轻仓试单"
    assert "当时理由" in rui_reports[0].review_note


def test_create_simulated_position_from_signal_plan_rejects_blocked_plan():
    service = PositionService(InMemoryDecisionRepository())
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction="观望",
        confidence=55,
        price="60,000",
        entry="等待",
        stop="-",
        target="-",
        risk="中等",
        action="等待",
        reasons=["测试信号"],
        order_plan={"side": "flat", "permission": "blocked"},
    )

    try:
        service.create_from_signal_plan(signal)
    except ValueError as exc:
        assert "未通过风险许可" in str(exc)
    else:
        raise AssertionError("expected ValueError")
