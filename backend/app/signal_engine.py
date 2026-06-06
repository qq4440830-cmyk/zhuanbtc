from typing import Any, Literal

from pydantic import BaseModel


SupportedCoin = Literal["BTC", "ETH", "SOL", "BNB", "XRP"]
SupportedTimeframe = Literal["1m", "5m", "15m", "30m", "1h", "4h", "1d"]


class Signal(BaseModel):
    coin: str
    pair: str
    timeframe: str
    direction: str
    confidence: int
    price: str
    entry: str
    stop: str
    target: str
    risk: str
    action: str
    reasons: list[str]
    funding_rate: str = "-"
    open_interest: str = "-"
    volume_24h: str = "-"
    news_context: str = "暂无事件输入"
    bull_case: str = ""
    bear_case: str = ""
    final_verdict: str = ""
    auditor_case: str = ""
    reference_sources: list[str] = []
    wrong_way_plan: dict[str, Any] | None = None
    order_plan: dict[str, Any] | None = None
    market_brief: dict[str, Any] | None = None


SUPPORTED_COINS = {"BTC", "ETH", "SOL", "BNB", "XRP"}
SUPPORTED_TIMEFRAMES = {"1m", "5m", "15m", "30m", "1h", "4h", "1d"}


SIGNALS: dict[str, dict[str, Signal]] = {
    "BTC": {
        "1m": Signal(
            coin="BTC",
            pair="BTCUSDT",
            timeframe="1m",
            direction="观望",
            confidence=52,
            price="68,420",
            entry="等待 68,500 放量突破",
            stop="-",
            target="-",
            risk="高",
            action="不追单",
            reasons=["1分钟波动太快，连续假突破较多。", "成交量没有同步放大，AI 暂时过滤。", "适合等待 5分钟结构确认后再看。"],
        ),
        "5m": Signal(
            coin="BTC",
            pair="BTCUSDT",
            timeframe="5m",
            direction="偏多",
            confidence=64,
            price="68,420",
            entry="68,260 - 68,460",
            stop="68,030",
            target="68,860",
            risk="中高",
            action="轻仓关注",
            reasons=["5分钟重新站上短均线。", "回踩低点逐步抬高。", "但上方阻力近，仓位不宜过大。"],
        ),
        "15m": Signal(
            coin="BTC",
            pair="BTCUSDT",
            timeframe="15m",
            direction="偏多",
            confidence=72,
            price="68,420",
            entry="68,120 - 68,520",
            stop="67,760",
            target="69,180 / 70,050",
            risk="中等",
            action="等待回踩",
            reasons=["15分钟趋势结构偏多。", "资金费率温和，没有明显过热。", "67,850 附近有两次承接。"],
        ),
        "30m": Signal(
            coin="BTC",
            pair="BTCUSDT",
            timeframe="30m",
            direction="偏多",
            confidence=76,
            price="68,420",
            entry="68,000 - 68,380",
            stop="67,520",
            target="69,500",
            risk="中等",
            action="可关注",
            reasons=["30分钟上升通道保持完整。", "成交量配合度较好。", "只要不跌破 67,520，偏多逻辑仍成立。"],
        ),
        "1h": Signal(
            coin="BTC",
            pair="BTCUSDT",
            timeframe="1h",
            direction="偏多",
            confidence=78,
            price="68,420",
            entry="68,120 - 68,520",
            stop="67,760",
            target="69,180 / 70,050",
            risk="中等",
            action="可关注",
            reasons=["1小时重新站回 EMA21。", "多空比小幅偏多但未拥挤。", "AI 判断回踩后继续上行概率更高。"],
        ),
        "4h": Signal(
            coin="BTC",
            pair="BTCUSDT",
            timeframe="4h",
            direction="观望",
            confidence=58,
            price="68,420",
            entry="等待 69,200 突破",
            stop="-",
            target="-",
            risk="中等",
            action="等确认",
            reasons=["4小时仍在箱体中部。", "当前位置追多追空都不划算。", "突破 69,200 或跌破 67,500 后方向更清楚。"],
        ),
        "1d": Signal(
            coin="BTC",
            pair="BTCUSDT",
            timeframe="1d",
            direction="偏多",
            confidence=69,
            price="68,420",
            entry="66,800 - 68,000",
            stop="65,900",
            target="72,000",
            risk="中等",
            action="低吸思路",
            reasons=["日线大结构仍偏多。", "趋势没有出现明显破坏。", "更适合回调分批，而不是短线追高。"],
        ),
    }
}


def get_signal(coin: str, timeframe: str) -> Signal:
    normalized_coin = coin.upper()
    if normalized_coin not in SUPPORTED_COINS:
        raise ValueError(f"不支持的币种：{coin}")
    if timeframe not in SUPPORTED_TIMEFRAMES:
        raise ValueError(f"不支持的周期：{timeframe}")

    coin_signals = SIGNALS.get(normalized_coin)
    if coin_signals and timeframe in coin_signals:
        return coin_signals[timeframe]

    return Signal(
        coin=normalized_coin,
        pair=f"{normalized_coin}USDT",
        timeframe=timeframe,
        direction="观望",
        confidence=55,
        price="-",
        entry="等待更明确数据",
        stop="-",
        target="-",
        risk="中等",
        action="等待",
        reasons=["该币种当前周期暂无强信号。", "AI 会先过滤低质量机会。", "等待成交量和趋势结构进一步确认。"],
    )
