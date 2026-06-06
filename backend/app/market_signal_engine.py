from pydantic import BaseModel

from app.signal_engine import Signal


class Candle(BaseModel):
    timestamp: str
    open: float
    high: float
    low: float
    close: float
    volume: float


class ChartCandle(BaseModel):
    time: int
    open: float
    high: float
    low: float
    close: float


class ContractMetrics(BaseModel):
    funding_rate: float | None = None
    open_interest: float | None = None
    open_interest_currency: str | None = None
    volume_24h: float | None = None


def format_price(value: float) -> str:
    if value >= 100:
        return f"{value:,.2f}"
    if value >= 1:
        return f"{value:.3f}"
    return f"{value:.5f}"


def format_optional_number(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value:,.2f}"


def format_funding_rate(value: float | None) -> str:
    if value is None:
        return "-"
    return f"{value * 100:.4f}%"


def format_open_interest(metrics: ContractMetrics | None) -> str:
    if not metrics or metrics.open_interest is None:
        return "-"
    suffix = f" {metrics.open_interest_currency}" if metrics.open_interest_currency else ""
    return f"{metrics.open_interest:,.2f}{suffix}"


def build_signal_from_candles(
    coin: str,
    timeframe: str,
    candles: list[Candle],
    metrics: ContractMetrics | None = None,
) -> Signal:
    if len(candles) < 5:
        raise ValueError("K线数量不足，无法判断方向")

    ordered = sorted(candles, key=lambda candle: int(candle.timestamp))
    latest = ordered[-1]
    recent = ordered[-5:]
    previous = ordered[-8:-5] if len(ordered) >= 8 else ordered[:-5]

    first_close = recent[0].close
    last_close = latest.close
    momentum_pct = ((last_close - first_close) / first_close) * 100
    recent_avg = sum(candle.close for candle in recent) / len(recent)
    previous_avg = sum(candle.close for candle in previous) / len(previous) if previous else recent_avg
    trend_pct = ((recent_avg - previous_avg) / previous_avg) * 100 if previous_avg else 0
    recent_high = max(candle.high for candle in recent)
    recent_low = min(candle.low for candle in recent)
    volatility_pct = ((recent_high - recent_low) / last_close) * 100 if last_close else 0

    strength = abs(momentum_pct) + abs(trend_pct)
    confidence = min(88, max(50, int(52 + strength * 8)))

    if momentum_pct > 0.35 and trend_pct >= 0:
        direction = "偏多"
        action = "可关注" if confidence >= 70 else "等待回踩"
        entry = f"{format_price(recent_low)} - {format_price(last_close)}"
        stop = format_price(recent_low * 0.995)
        target = format_price(last_close + (last_close - recent_low) * 1.4)
        reasons = [
            f"{timeframe} 最近K线收盘价整体抬高。",
            f"近5根K线涨幅约 {momentum_pct:.2f}%，短线动能偏多。",
            "AI 仍要求回踩确认，避免在短线拉升后追高。",
        ]
    elif momentum_pct < -0.35 and trend_pct <= 0:
        direction = "偏空"
        action = "反弹观察" if confidence >= 70 else "等待确认"
        entry = f"{format_price(last_close)} - {format_price(recent_high)}"
        stop = format_price(recent_high * 1.005)
        target = format_price(last_close - (recent_high - last_close) * 1.4)
        reasons = [
            f"{timeframe} 最近K线收盘价整体走低。",
            f"近5根K线跌幅约 {abs(momentum_pct):.2f}%，短线动能偏空。",
            "AI 优先等待反弹到压力区，而不是低位追空。",
        ]
    else:
        direction = "观望"
        confidence = min(confidence, 62)
        action = "等待"
        entry = "等待更明确数据"
        stop = "-"
        target = "-"
        reasons = [
            f"{timeframe} 当前涨跌幅不足以形成清晰方向。",
            f"近5根K线波动区间约 {volatility_pct:.2f}%，信号质量一般。",
            "低置信度阶段先过滤，避免无效交易。",
        ]

    if metrics and metrics.funding_rate is not None:
        funding_note = f"资金费率 {format_funding_rate(metrics.funding_rate)}"
        if abs(metrics.funding_rate) > 0.0005:
            funding_note += "，合约情绪偏拥挤。"
            confidence = max(50, confidence - 4)
        else:
            funding_note += "，暂未明显过热。"
        reasons[-1] = funding_note

    risk = "高" if volatility_pct > 2.5 else "中等" if volatility_pct > 0.8 else "偏低"

    return Signal(
        coin=coin.upper(),
        pair=f"{coin.upper()}USDT",
        timeframe=timeframe,
        direction=direction,
        confidence=confidence,
        price=format_price(last_close),
        entry=entry,
        stop=stop,
        target=target,
        risk=risk,
        action=action,
        reasons=reasons,
        funding_rate=format_funding_rate(metrics.funding_rate if metrics else None),
        open_interest=format_open_interest(metrics),
        volume_24h=format_optional_number(metrics.volume_24h if metrics else None),
    )


def build_chart_candles(candles: list[Candle]) -> list[ChartCandle]:
    ordered = sorted(candles, key=lambda candle: int(candle.timestamp))
    return [
        ChartCandle(
            time=int(int(candle.timestamp) / 1000),
            open=candle.open,
            high=candle.high,
            low=candle.low,
            close=candle.close,
        )
        for candle in ordered
    ]
