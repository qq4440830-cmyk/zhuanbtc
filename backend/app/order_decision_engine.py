from pydantic import BaseModel

from app.evidence_engine import EvidencePacket
from app.signal_engine import Signal


class AccountRiskConfig(BaseModel):
    account_capital: float
    max_leverage: int = 10
    trial_risk_pct: float = 0.002
    standard_risk_pct: float = 0.005
    strong_risk_pct: float = 0.01
    max_single_risk_pct: float = 0.012


class PositionPlan(BaseModel):
    max_loss_usd: float
    notional_usd: float
    margin_usd: float
    quantity: float
    leverage: int


class TakeProfitTarget(BaseModel):
    r_multiple: float
    price: float
    close_pct: float


class OrderDecision(BaseModel):
    side: str
    permission: str
    risk_score: int
    opportunity_score: int
    entry_price: float | None = None
    stop_loss: float | None = None
    take_profit_plan: list[TakeProfitTarget] = []
    position: PositionPlan | None = None
    reasons: list[str]


def build_order_decision(
    signal: Signal,
    evidence: EvidencePacket,
    judgment_context: list[str],
    config: AccountRiskConfig,
) -> OrderDecision:
    side = _side_from_direction(signal.direction)
    entry_price = _entry_price(signal.entry)
    stop_loss = _first_number(signal.stop)
    target_price = _first_number(signal.target)

    risk_score = _risk_score(signal, evidence, judgment_context)
    opportunity_score = _opportunity_score(signal, evidence, judgment_context, side)
    reasons = _reasons(signal, evidence, judgment_context, risk_score, opportunity_score)

    if side == "flat":
        return OrderDecision(
            side=side,
            permission="blocked",
            risk_score=risk_score,
            opportunity_score=opportunity_score,
            reasons=["当前没有明确多空方向，禁止为了交易而交易。", *reasons],
        )

    if entry_price is None or stop_loss is None or target_price is None:
        return OrderDecision(
            side=side,
            permission="blocked",
            risk_score=risk_score,
            opportunity_score=opportunity_score,
            entry_price=entry_price,
            stop_loss=stop_loss,
            reasons=["缺少完整入场/止损/止盈，不能计算真实仓位。", *reasons],
        )

    stop_distance_pct = abs(entry_price - stop_loss) / entry_price if entry_price else 0.0
    if stop_distance_pct <= 0:
        return OrderDecision(
            side=side,
            permission="blocked",
            risk_score=risk_score,
            opportunity_score=opportunity_score,
            entry_price=entry_price,
            stop_loss=stop_loss,
            reasons=["止损距离无效，不能开单。", *reasons],
        )

    permission = _permission(signal, risk_score, opportunity_score, judgment_context)
    if permission == "blocked":
        return OrderDecision(
            side=side,
            permission=permission,
            risk_score=risk_score,
            opportunity_score=opportunity_score,
            entry_price=entry_price,
            stop_loss=stop_loss,
            reasons=reasons,
        )

    risk_pct = _risk_pct_for_permission(permission, config)
    position = _position_plan(
        account_capital=config.account_capital,
        max_leverage=config.max_leverage,
        risk_pct=risk_pct,
        entry_price=entry_price,
        stop_loss=stop_loss,
    )
    return OrderDecision(
        side=side,
        permission=permission,
        risk_score=risk_score,
        opportunity_score=opportunity_score,
        entry_price=entry_price,
        stop_loss=stop_loss,
        take_profit_plan=_take_profit_plan(side, entry_price, stop_loss, permission),
        position=position,
        reasons=reasons,
    )


def _side_from_direction(direction: str) -> str:
    if direction == "偏多":
        return "long"
    if direction == "偏空":
        return "short"
    return "flat"


def _permission(signal: Signal, risk_score: int, opportunity_score: int, judgment_context: list[str]) -> str:
    if signal.confidence < 60 or opportunity_score < 45 or risk_score >= 85:
        return "blocked"
    if _has_priority_review(judgment_context):
        return "trial"
    if opportunity_score >= 78 and risk_score <= 45:
        return "strong"
    if opportunity_score >= 62 and risk_score <= 52:
        return "standard"
    return "trial"


def _risk_score(signal: Signal, evidence: EvidencePacket, judgment_context: list[str]) -> int:
    score = 30
    risk_add = {"偏低": 0, "中等": 12, "中高": 24, "高": 42}
    score += risk_add.get(signal.risk, 16)

    funding = evidence.contract_metrics.funding_rate if evidence.contract_metrics else None
    if funding is not None and abs(funding) > 0.0005:
        score += 10
    if any("多周期冲突" in item for item in judgment_context):
        score += 18
    if any("优先复盘" in item for item in judgment_context):
        score += 16

    binance = evidence.external_markets.get("binance", {})
    side = _side_from_direction(signal.direction)
    liquidation_pressure = _optional_float(binance.get("liquidation_pressure"))
    total_liquidation_usd = _optional_float(binance.get("total_liquidation_usd")) or 0.0
    if liquidation_pressure is not None and total_liquidation_usd >= 50_000:
        if _liquidation_pressure_against_side(liquidation_pressure, side):
            score += 14
        elif abs(liquidation_pressure) >= 0.55:
            score += 6

    order_flow_imbalance = _optional_float(binance.get("order_flow_imbalance"))
    largest_trade_usd = _optional_float(binance.get("largest_trade_usd")) or 0.0
    if order_flow_imbalance is not None and largest_trade_usd >= 50_000:
        if _order_flow_against_side(order_flow_imbalance, side):
            score += 10

    return max(0, min(100, score))


def _opportunity_score(signal: Signal, evidence: EvidencePacket, judgment_context: list[str], side: str) -> int:
    score = int(signal.confidence)
    if any("多周期共振" in item for item in judgment_context):
        score += 8
    if _supports_side(evidence.order_book_imbalance, side):
        score += 5

    binance = evidence.external_markets.get("binance", {})
    if _supports_side(_optional_float(binance.get("order_book_imbalance")), side):
        score += 4
    taker_ratio = _optional_float(binance.get("taker_buy_sell_ratio"))
    if taker_ratio is not None:
        if side == "long" and taker_ratio > 1.1:
            score += 4
        elif side == "short" and taker_ratio < 0.9:
            score += 4

    liquidation_pressure = _optional_float(binance.get("liquidation_pressure"))
    total_liquidation_usd = _optional_float(binance.get("total_liquidation_usd")) or 0.0
    if liquidation_pressure is not None and total_liquidation_usd >= 50_000:
        if _liquidation_pressure_supports_side(liquidation_pressure, side):
            score += 5
        elif _liquidation_pressure_against_side(liquidation_pressure, side):
            score -= 8

    order_flow_imbalance = _optional_float(binance.get("order_flow_imbalance"))
    if order_flow_imbalance is not None:
        if _order_flow_supports_side(order_flow_imbalance, side):
            score += 6
        elif _order_flow_against_side(order_flow_imbalance, side):
            score -= 6

    if any("优先复盘" in item for item in judgment_context):
        score -= 12
    return max(0, min(100, score))


def _liquidation_pressure_supports_side(liquidation_pressure: float, side: str) -> bool:
    if side == "long":
        return liquidation_pressure > 0.45
    if side == "short":
        return liquidation_pressure < -0.45
    return False


def _liquidation_pressure_against_side(liquidation_pressure: float, side: str) -> bool:
    if side == "long":
        return liquidation_pressure < -0.45
    if side == "short":
        return liquidation_pressure > 0.45
    return False


def _order_flow_supports_side(order_flow_imbalance: float, side: str) -> bool:
    if side == "long":
        return order_flow_imbalance > 0.18
    if side == "short":
        return order_flow_imbalance < -0.18
    return False


def _order_flow_against_side(order_flow_imbalance: float, side: str) -> bool:
    if side == "long":
        return order_flow_imbalance < -0.18
    if side == "short":
        return order_flow_imbalance > 0.18
    return False


def _supports_side(value: float | None, side: str) -> bool:
    if value is None:
        return False
    if side == "long":
        return value > 0.12
    if side == "short":
        return value < -0.12
    return False


def _has_priority_review(judgment_context: list[str]) -> bool:
    return any("优先复盘" in item for item in judgment_context)


def _risk_pct_for_permission(permission: str, config: AccountRiskConfig) -> float:
    if permission == "strong":
        return min(config.strong_risk_pct, config.max_single_risk_pct)
    if permission == "standard":
        return min(config.standard_risk_pct, config.max_single_risk_pct)
    return min(config.trial_risk_pct, config.max_single_risk_pct)


def _position_plan(account_capital: float, max_leverage: int, risk_pct: float, entry_price: float, stop_loss: float) -> PositionPlan:
    stop_distance_pct = abs(entry_price - stop_loss) / entry_price
    max_loss_usd = account_capital * risk_pct
    notional_usd = max_loss_usd / stop_distance_pct
    margin_usd = notional_usd / max_leverage
    quantity = notional_usd / entry_price
    return PositionPlan(
        max_loss_usd=round(max_loss_usd, 4),
        notional_usd=round(notional_usd, 4),
        margin_usd=round(margin_usd, 4),
        quantity=round(quantity, 8),
        leverage=max_leverage,
    )


def _take_profit_plan(side: str, entry_price: float, stop_loss: float, permission: str) -> list[TakeProfitTarget]:
    risk_unit = abs(entry_price - stop_loss)
    second_r = 2.5 if permission == "strong" else 2.0
    return [
        TakeProfitTarget(r_multiple=1.0, price=_target_price(side, entry_price, risk_unit, 1.0), close_pct=0.4),
        TakeProfitTarget(r_multiple=second_r, price=_target_price(side, entry_price, risk_unit, second_r), close_pct=0.4),
        TakeProfitTarget(r_multiple=3.0, price=_target_price(side, entry_price, risk_unit, 3.0), close_pct=0.2),
    ]


def _target_price(side: str, entry_price: float, risk_unit: float, r_multiple: float) -> float:
    if side == "short":
        return round(entry_price - risk_unit * r_multiple, 6)
    return round(entry_price + risk_unit * r_multiple, 6)


def _entry_price(entry: str) -> float | None:
    numbers = _numbers(entry)
    if not numbers:
        return None
    if len(numbers) == 1:
        return numbers[0]
    return sum(numbers[:2]) / 2


def _first_number(value: str) -> float | None:
    numbers = _numbers(value)
    return numbers[0] if numbers else None


def _numbers(value: str) -> list[float]:
    numbers: list[str] = []
    current: list[str] = []
    for char in value:
        if char.isdigit() or char in {".", ","}:
            current.append(char)
        elif current:
            numbers.append("".join(current))
            current = []
    if current:
        numbers.append("".join(current))

    parsed: list[float] = []
    for item in numbers:
        try:
            parsed.append(float(item.replace(",", "")))
        except ValueError:
            continue
    return parsed


def _optional_float(value) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _reasons(
    signal: Signal,
    evidence: EvidencePacket,
    judgment_context: list[str],
    risk_score: int,
    opportunity_score: int,
) -> list[str]:
    reasons = [
        f"AI 方向={signal.direction}，置信度={signal.confidence}%。",
        f"风险评分={risk_score}，机会评分={opportunity_score}。",
        f"OKX 盘口失衡 {evidence.order_book_imbalance:+.2f}。",
    ]
    if evidence.external_market_context != "暂无外部市场参照":
        reasons.append(f"外部参照：{evidence.external_market_context}")
    if _has_priority_review(judgment_context):
        reasons.append("历史教训：同类组合已进入优先复盘，仓位只能按试单处理，避免重复放大亏损。")
    reasons.extend(judgment_context[:2])
    return reasons
