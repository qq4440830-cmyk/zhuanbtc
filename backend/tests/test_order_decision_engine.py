from app.evidence_engine import build_evidence_packet
from app.market_signal_engine import Candle, ContractMetrics
from app.order_decision_engine import AccountRiskConfig, build_order_decision
from app.signal_engine import Signal


def make_signal(
    *,
    direction: str = "偏多",
    confidence: int = 74,
    risk: str = "中等",
    entry: str = "100 - 102",
    stop: str = "98",
    target: str = "108",
) -> Signal:
    return Signal(
        coin="BTC",
        pair="BTCUSDT",
        timeframe="15m",
        direction=direction,
        confidence=confidence,
        price="101",
        entry=entry,
        stop=stop,
        target=target,
        risk=risk,
        action="可关注",
        reasons=["测试信号"],
    )


def make_evidence(*, imbalance: float = 0.25, external_markets: dict | None = None):
    return build_evidence_packet(
        "BTC",
        "15m",
        [
            Candle(timestamp="1", open=100, high=101, low=99, close=100, volume=10),
            Candle(timestamp="2", open=100, high=106, low=100, close=105, volume=14),
        ],
        ContractMetrics(funding_rate=0.0001, open_interest=1000, open_interest_currency="BTC", volume_24h=10000),
        {"bid_depth": 12.5, "ask_depth": 7.5, "imbalance": imbalance},
        [],
        external_markets=external_markets or {},
    )


def test_bearish_signal_can_create_short_candidate_instead_of_blocking():
    signal = make_signal(direction="偏空", confidence=76, entry="100 - 102", stop="104", target="94")
    evidence = make_evidence(imbalance=-0.22)

    decision = build_order_decision(signal, evidence, [], AccountRiskConfig(account_capital=1000, max_leverage=10))

    assert decision.side == "short"
    assert decision.permission in {"standard", "strong"}
    assert decision.position is not None
    assert decision.position.notional_usd > 0
    assert decision.stop_loss == 104
    assert decision.take_profit_plan[0].price < decision.entry_price


def test_high_quality_signal_gets_standard_or_strong_position_size_from_risk_budget():
    signal = make_signal(direction="偏多", confidence=82, entry="100 - 100", stop="98", target="106", risk="偏低")
    evidence = make_evidence(
        imbalance=0.3,
        external_markets={
            "binance": {
                "order_book_imbalance": 0.28,
                "taker_buy_sell_ratio": 1.35,
                "long_short_ratio": 1.2,
            }
        },
    )

    decision = build_order_decision(signal, evidence, ["多周期共振：15m 和 1h 都支持 偏多。"], AccountRiskConfig(account_capital=1000, max_leverage=10))

    assert decision.side == "long"
    assert decision.permission in {"standard", "strong"}
    assert decision.position is not None
    assert decision.position.max_loss_usd == 10
    assert decision.position.notional_usd == 500
    assert decision.position.quantity == 5
    assert decision.take_profit_plan[0].r_multiple == 1
    assert decision.take_profit_plan[1].r_multiple >= 2


def test_risky_but_directional_signal_is_trial_not_permanent_observe():
    signal = make_signal(direction="偏多", confidence=68, risk="中高", entry="100 - 100", stop="97", target="105")
    evidence = make_evidence(imbalance=0.18)

    decision = build_order_decision(signal, evidence, [], AccountRiskConfig(account_capital=1000, max_leverage=10))

    assert decision.side == "long"
    assert decision.permission == "trial"
    assert decision.position is not None
    assert decision.position.max_loss_usd == 2


def test_missing_trade_levels_blocks_position_size():
    signal = make_signal(direction="偏多", confidence=72, entry="等待更明确数据", stop="-", target="-")
    evidence = make_evidence(imbalance=0.2)

    decision = build_order_decision(signal, evidence, [], AccountRiskConfig(account_capital=1000, max_leverage=10))

    assert decision.permission == "blocked"
    assert decision.position is None
    assert any("缺少完整入场/止损/止盈" in reason for reason in decision.reasons)


def test_liquidation_pressure_penalizes_same_side_entry():
    signal = make_signal(direction="偏多", confidence=78, entry="100 - 100", stop="98", target="106", risk="偏低")
    clean_evidence = make_evidence(imbalance=0.25)
    stressed_evidence = make_evidence(
        imbalance=0.25,
        external_markets={
            "binance": {
                "liquidation_pressure": -0.7,
                "total_liquidation_usd": 120_000,
                "long_liquidation_usd": 102_000,
                "short_liquidation_usd": 18_000,
            }
        },
    )

    clean = build_order_decision(signal, clean_evidence, [], AccountRiskConfig(account_capital=1000, max_leverage=10))
    stressed = build_order_decision(signal, stressed_evidence, [], AccountRiskConfig(account_capital=1000, max_leverage=10))

    assert stressed.risk_score > clean.risk_score
    assert stressed.opportunity_score < clean.opportunity_score


def test_large_order_flow_penalizes_opposite_side_entry():
    signal = make_signal(direction="偏多", confidence=78, entry="100 - 100", stop="98", target="106", risk="偏低")
    clean_evidence = make_evidence(imbalance=0.25)
    stressed_evidence = make_evidence(
        imbalance=0.25,
        external_markets={
            "binance": {
                "order_flow_imbalance": -0.42,
                "largest_trade_usd": 90_000,
                "active_buy_notional_usd": 60_000,
                "active_sell_notional_usd": 150_000,
            }
        },
    )

    clean = build_order_decision(signal, clean_evidence, [], AccountRiskConfig(account_capital=1000, max_leverage=10))
    stressed = build_order_decision(signal, stressed_evidence, [], AccountRiskConfig(account_capital=1000, max_leverage=10))

    assert stressed.risk_score > clean.risk_score
    assert stressed.opportunity_score < clean.opportunity_score


def test_priority_review_history_downgrades_size_to_trial():
    signal = make_signal(direction="偏多", confidence=88, entry="100 - 100", stop="98", target="108", risk="偏低")
    evidence = make_evidence(
        imbalance=0.3,
        external_markets={
            "binance": {
                "order_book_imbalance": 0.32,
                "taker_buy_sell_ratio": 1.42,
                "order_flow_imbalance": 0.35,
                "largest_trade_usd": 120_000,
            }
        },
    )

    decision = build_order_decision(
        signal,
        evidence,
        ["优先复盘：BTC 15m 做多近期止损偏多，动作建议：提高这个组合的开单门槛。"],
        AccountRiskConfig(account_capital=1000, max_leverage=10),
    )

    assert decision.side == "long"
    assert decision.permission == "trial"
    assert decision.position is not None
    assert decision.position.max_loss_usd == 2
    assert any("历史教训" in reason for reason in decision.reasons)
