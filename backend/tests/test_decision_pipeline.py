from app.agent_client import StubAgentClient
from app.agent_schemas import RoleDecision
from app.decision_pipeline import DecisionPipeline
from app.evidence_engine import EvidencePacket
from app.market_signal_engine import Candle
from app.models import DecisionSnapshotCreate, SimulatedPositionCreate
from app.repositories import InMemoryDecisionRepository
from app.signal_engine import Signal


class ActionAgentClient:
    mode = "test"

    def __init__(self, adjudicator_action: str, auditor_action: str | None = None) -> None:
        self.adjudicator_action = adjudicator_action
        self.auditor_action = auditor_action
        self.roles: list[str] = []

    def run_role(self, role: str, evidence: EvidencePacket, lessons_context: list[str] | None = None) -> RoleDecision:
        self.roles.append(role)
        if role == "adjudicator":
            return RoleDecision(
                role=role,
                summary="裁决认为当前不能追单。",
                confidence=68,
                evidence_points=["追价证据不足"],
                action=self.adjudicator_action,
            )
        if role == "auditor":
            return RoleDecision(
                role=role,
                summary="复核认为裁决证据仍需再确认。",
                confidence=66,
                evidence_points=["复核证据不足"],
                action=self.auditor_action,
            )
        return RoleDecision(
            role=role,
            summary=f"{role} 测试观点。",
            confidence=70,
            evidence_points=["测试证据"],
        )


def test_pipeline_runs_three_roles_and_persists_snapshot():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=StubAgentClient())
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000900000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[{"title": "ETF inflow remains positive", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: ETF inflow remains positive",
        trend_summary="BTC 15m close moved from 68000.00 to 68550.00 (+0.81%).",
    )

    result = pipeline.run(evidence)
    snapshots = repository.list_snapshots()

    assert result.final_direction == "建议手动下单"
    assert result.confidence == 70
    assert len(snapshots) == 1
    assert snapshots[0].payload.coin == "BTC"
    assert snapshots[0].payload.timeframe == "15m"
    assert snapshots[0].payload.direction == "建议手动下单"
    assert snapshots[0].payload.confidence == 70
    assert "多头认为" in snapshots[0].payload.bull_summary
    assert "空头" in snapshots[0].payload.bear_summary
    assert "裁决认为" in snapshots[0].payload.adjudicator_summary


def test_pipeline_persists_snapshot_profile_id():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=StubAgentClient())
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000900000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="暂无事件输入",
        trend_summary="BTC 15m close moved higher.",
    )

    pipeline.run(evidence, profile_id="user2")

    assert repository.list_snapshots()[0].payload.profile_id == "user2"


def test_pipeline_persists_evaluable_signal_levels_when_signal_is_provided():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=StubAgentClient())
    evidence = EvidencePacket(
        coin="ETH",
        timeframe="5m",
        candles=[
            Candle(timestamp="1710000000000", open=3200, high=3220, low=3190, close=3202, volume=1000),
            Candle(timestamp="1710000300000", open=3202, high=3250, low=3200, close=3240, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 900.0, "ask_depth": 700.0, "imbalance": 0.125},
        news=[{"title": "ETH momentum improving", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.125,
        news_context="bullish: ETH momentum improving",
        trend_summary="ETH 5m close moved from 3202.00 to 3240.00 (+1.19%).",
    )
    signal = Signal(
        coin="ETH",
        pair="ETHUSDT",
        timeframe="5m",
        direction="偏多",
        confidence=74,
        price="3,240.00",
        entry="3,215.00 - 3,240.00",
        stop="3,180.00",
        target="3,310.00 / 3,360.00",
        risk="中等",
        action="等待回踩",
        reasons=["测试用信号。"],
    )

    pipeline.run(evidence, signal=signal)
    snapshot = repository.list_snapshots()[0].payload

    assert snapshot.signal_direction == "偏多"
    assert snapshot.signal_price == 3240.0
    assert snapshot.entry_low == 3215.0
    assert snapshot.entry_high == 3240.0
    assert snapshot.stop_loss == 3180.0
    assert snapshot.target_price == 3310.0


def test_pipeline_guardrail_blocks_low_confidence_signal():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=StubAgentClient())
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000900000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[{"title": "ETF inflow remains positive", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: ETF inflow remains positive",
        trend_summary="BTC 15m close moved from 68000.00 to 68550.00 (+0.81%).",
    )
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction="偏多",
        confidence=58,
        price="68,550.00",
        entry="68,200.00 - 68,500.00",
        stop="67,900.00",
        target="69,200.00",
        risk="中等",
        action="等待确认",
        reasons=["测试用低置信度信号。"],
    )

    result = pipeline.run(evidence, signal=signal)
    snapshot = repository.list_snapshots()[0].payload

    assert result.final_direction == "继续观察"
    assert snapshot.direction == "继续观察"
    assert "置信度偏低" in result.adjudicator_summary


def test_pipeline_uses_adjudicator_action_before_guardrails():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=ActionAgentClient("继续观察"))
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000900000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[{"title": "ETF inflow remains positive", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: ETF inflow remains positive",
        trend_summary="BTC 15m close moved from 68000.00 to 68550.00 (+0.81%).",
    )
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction="偏多",
        confidence=74,
        price="68,550.00",
        entry="68,200.00 - 68,500.00",
        stop="67,900.00",
        target="69,200.00",
        risk="中等",
        action="等待确认",
        reasons=["测试裁决动作。"],
    )

    result = pipeline.run(evidence, signal=signal)
    snapshot = repository.list_snapshots()[0].payload

    assert result.final_direction == "继续观察"
    assert snapshot.direction == "继续观察"


def test_pipeline_runs_auditor_and_allows_only_downgrade_before_execution():
    repository = InMemoryDecisionRepository()
    agent_client = ActionAgentClient("建议手动下单", auditor_action="继续观察")
    pipeline = DecisionPipeline(repository=repository, agent_client=agent_client)
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000900000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[{"title": "ETF inflow remains positive", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: ETF inflow remains positive",
        trend_summary="BTC 15m close moved from 68000.00 to 68550.00 (+0.81%).",
    )
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction="偏多",
        confidence=74,
        price="68,550.00",
        entry="68,200.00 - 68,500.00",
        stop="67,900.00",
        target="69,200.00",
        risk="中等",
        action="等待确认",
        reasons=["测试复核降级。"],
    )

    result = pipeline.run(evidence, signal=signal)

    assert agent_client.roles == ["bull", "bear", "adjudicator", "auditor"]
    assert result.final_direction == "继续观察"
    assert result.auditor_summary == "复核认为裁决证据仍需再确认。"
    assert "执行前复核" in result.adjudicator_summary


def test_pipeline_does_not_allow_auditor_to_upgrade_blocked_decision():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(
        repository=repository,
        agent_client=ActionAgentClient("禁止下单", auditor_action="建议手动下单"),
    )
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000900000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[{"title": "ETF inflow remains positive", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: ETF inflow remains positive",
        trend_summary="BTC 15m close moved from 68000.00 to 68550.00 (+0.81%).",
    )
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction="偏多",
        confidence=74,
        price="68,550.00",
        entry="68,200.00 - 68,500.00",
        stop="67,900.00",
        target="69,200.00",
        risk="中等",
        action="等待确认",
        reasons=["测试复核不能升级。"],
    )

    result = pipeline.run(evidence, signal=signal)

    assert result.final_direction == "禁止下单"
    assert "不能把更保守裁决升级为放行" in result.adjudicator_summary


def test_pipeline_guardrail_blocks_high_risk_signal():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=StubAgentClient())
    evidence = EvidencePacket(
        coin="SOL",
        timeframe="5m",
        candles=[
            Candle(timestamp="1710000000000", open=160, high=166, low=159, close=165, volume=1000),
            Candle(timestamp="1710000060000", open=165, high=168, low=161, close=167, volume=1600),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 900.0, "imbalance": 0.14},
        news=[{"title": "SOL short-term squeeze", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.14,
        news_context="bullish: SOL short-term squeeze",
        trend_summary="SOL 5m close moved from 160.00 to 167.00 (+4.37%).",
    )
    signal = Signal(
        coin="SOL",
        pair="SOLUSDT",
        timeframe="5m",
        direction="偏多",
        confidence=76,
        price="167.00",
        entry="166.00 - 167.00",
        stop="162.00",
        target="171.00",
        risk="高",
        action="轻仓快进快出",
        reasons=["测试用高风险信号。"],
    )

    result = pipeline.run(evidence, signal=signal)
    snapshot = repository.list_snapshots()[0].payload

    assert result.final_direction == "禁止下单"
    assert snapshot.direction == "禁止下单"
    assert "风险过高" in result.adjudicator_summary


def test_pipeline_guardrail_uses_judgment_library_to_force_review():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=StubAgentClient())
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000900000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[{"title": "ETF inflow remains positive", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: ETF inflow remains positive",
        trend_summary="BTC 15m close moved from 68000.00 to 68550.00 (+0.81%).",
    )
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction="偏多",
        confidence=74,
        price="68,550.00",
        entry="68,200.00 - 68,500.00",
        stop="67,900.00",
        target="69,200.00",
        risk="中等",
        action="等待确认",
        reasons=["测试历史教训约束。"],
    )

    result = pipeline.run_with_history_context(
        evidence,
        signal=signal,
        judgment_context=["优先复盘：BTC 15m 的做多近期止损偏多。动作建议：先别重复犯错。"],
    )

    snapshot = repository.list_snapshots()[0].payload

    assert result.final_direction == "继续观察"
    assert snapshot.direction == "继续观察"
    assert "历史教训库提示当前组合近期错误偏多" in result.adjudicator_summary


def test_pipeline_guardrail_blocks_multi_timeframe_conflict():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=StubAgentClient())
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000900000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[{"title": "ETF inflow remains positive", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: ETF inflow remains positive",
        trend_summary="BTC 15m close moved from 68000.00 to 68550.00 (+0.81%).",
    )
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction="偏多",
        confidence=74,
        price="68,550.00",
        entry="68,200.00 - 68,500.00",
        stop="67,900.00",
        target="69,200.00",
        risk="中等",
        action="等待确认",
        reasons=["测试多周期冲突约束。"],
    )

    result = pipeline.run_with_history_context(
        evidence,
        signal=signal,
        judgment_context=["多周期冲突：当前 15m 是 偏多，但更大周期 1h 是 偏空。"],
    )

    snapshot = repository.list_snapshots()[0].payload

    assert result.final_direction == "继续观察"
    assert snapshot.direction == "继续观察"
    assert "更大周期不一致" in result.adjudicator_summary


def test_pipeline_does_not_persist_one_minute_snapshot():
    repository = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repository=repository, agent_client=StubAgentClient())
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="1m",
        candles=[
            Candle(timestamp="1710000000000", open=68000, high=68200, low=67900, close=68000, volume=1000),
            Candle(timestamp="1710000060000", open=68000, high=68600, low=67980, close=68550, volume=1200),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2},
        news=[{"title": "ETF inflow remains positive", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: ETF inflow remains positive",
        trend_summary="BTC 1m close moved from 68000.00 to 68550.00 (+0.81%).",
    )
    signal = Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="1m",
        direction="偏多",
        confidence=72,
        price="68,550.00",
        entry="68,200.00 - 68,500.00",
        stop="67,900.00",
        target="69,200.00",
        risk="中等",
        action="等待确认",
        reasons=["测试用1分钟信号。"],
    )

    pipeline.run(evidence, signal=signal)

    assert repository.list_snapshots() == []


def test_in_memory_decision_repository_persists_snapshots_and_positions():
    repository = InMemoryDecisionRepository()

    snapshot_payload = DecisionSnapshotCreate(
        coin="BTC",
        timeframe="15m",
        direction="偏多",
        confidence=72,
        bull_summary="多头认为短周期结构继续抬高。",
        bear_summary="空头认为上方阻力仍然密集。",
        adjudicator_summary="裁决先按偏多预案观察回踩。",
        signal_direction="偏多",
        signal_price=68420.0,
        entry_low=68120.0,
        entry_high=68520.0,
        stop_loss=67760.0,
        target_price=69180.0,
    )
    snapshot = repository.create_snapshot(snapshot_payload)
    position_payload = SimulatedPositionCreate(
        snapshot_id=snapshot.id,
        coin="BTC",
        side="long",
        capital=1000.0,
        leverage=5,
        entry_price=68420.0,
        stop_loss=67600.0,
        take_profit=69800.0,
    )
    position = repository.create_position(position_payload)

    assert snapshot.id == 1
    assert position.id == 1
    assert repository.list_snapshots() == [snapshot]
    assert repository.list_positions() == [position]
    assert repository.list_snapshots()[0].payload == snapshot_payload
    assert repository.list_positions()[0].payload == position_payload


def test_external_mutation_does_not_pollute_repository_state():
    repository = InMemoryDecisionRepository()
    snapshot = repository.create_snapshot(
        DecisionSnapshotCreate(
            coin="BTC",
            timeframe="15m",
            direction="偏多",
            confidence=72,
            bull_summary="多头认为短周期结构继续抬高。",
            bear_summary="空头认为上方阻力仍然密集。",
            adjudicator_summary="裁决先按偏多预案观察回踩。",
            signal_direction="偏多",
            signal_price=68420.0,
            entry_low=68120.0,
            entry_high=68520.0,
            stop_loss=67760.0,
            target_price=69180.0,
        )
    )
    repository.create_position(
        SimulatedPositionCreate(
            snapshot_id=snapshot.id,
            coin="BTC",
            side="long",
            capital=1000.0,
            leverage=5,
            entry_price=68420.0,
            stop_loss=67600.0,
            take_profit=69800.0,
        )
    )

    snapshots = repository.list_snapshots()
    positions = repository.list_positions()
    snapshots[0].payload.direction = "偏空"
    positions[0].payload.take_profit = 65000.0

    assert repository.list_snapshots()[0].payload.direction == "偏多"
    assert repository.list_positions()[0].payload.take_profit == 69800.0
