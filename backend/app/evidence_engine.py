from typing import Any

from pydantic import BaseModel

from app.market_signal_engine import Candle, ContractMetrics


class EvidencePacket(BaseModel):
    coin: str
    timeframe: str
    candles: list[Candle]
    contract_metrics: ContractMetrics | None = None
    order_book: dict[str, float]
    news: list[dict[str, Any]]
    market_bias: str
    order_book_imbalance: float
    news_context: str
    external_markets: dict[str, dict[str, Any]] = {}
    external_market_context: str = "暂无外部市场参照"
    trend_summary: str


def build_evidence_packet(
    coin: str,
    timeframe: str,
    candles: list[Candle],
    metrics: ContractMetrics | None,
    order_book: dict[str, float],
    news: list[dict[str, Any]],
    external_markets: dict[str, dict[str, Any]] | None = None,
) -> EvidencePacket:
    if not candles:
        raise ValueError("candles must not be empty")

    ordered_candles = sorted(candles, key=lambda candle: int(candle.timestamp))
    first_close = ordered_candles[0].close
    latest_close = ordered_candles[-1].close
    price_change_pct = ((latest_close - first_close) / first_close) * 100 if first_close else 0.0
    imbalance = float(order_book.get("imbalance", 0.0))

    if price_change_pct > 0 and imbalance > 0:
        market_bias = "bullish"
    elif price_change_pct < 0 and imbalance < 0:
        market_bias = "bearish"
    else:
        market_bias = "neutral"

    news_context = _build_news_context(news)
    external_market_context = _build_external_market_context(
        latest_close=latest_close,
        external_markets=external_markets or {},
    )
    trend_summary = (
        f"{coin.upper()} {timeframe} close moved from {first_close:.2f} "
        f"to {latest_close:.2f} ({price_change_pct:+.2f}%)."
    )

    return EvidencePacket(
        coin=coin.upper(),
        timeframe=timeframe,
        candles=ordered_candles,
        contract_metrics=metrics,
        order_book=order_book,
        news=news,
        market_bias=market_bias,
        order_book_imbalance=imbalance,
        news_context=news_context,
        external_markets=external_markets or {},
        external_market_context=external_market_context,
        trend_summary=trend_summary,
    )


def _build_news_context(news: list[dict[str, Any]]) -> str:
    if not news:
        return "暂无事件输入"

    parts: list[str] = []
    for item in news:
        sentiment = str(item.get("sentiment") or "neutral")
        title = str(item.get("title") or item.get("headline") or item.get("summary") or "未命名事件")
        parts.append(f"{sentiment}: {title}")
    return " | ".join(parts)


def _build_external_market_context(latest_close: float, external_markets: dict[str, dict[str, Any]]) -> str:
    if not external_markets:
        return "暂无外部市场参照"

    parts: list[str] = []
    for name, values in external_markets.items():
        label = _external_market_label(name)
        last_price = _optional_float(values.get("last_price"))
        funding_rate = _optional_float(values.get("funding_rate"))
        open_interest = _optional_float(values.get("open_interest"))
        volume_24h = _optional_float(values.get("volume_24h"))
        order_book_imbalance = _optional_float(values.get("order_book_imbalance"))
        long_short_ratio = _optional_float(values.get("long_short_ratio"))
        long_account = _optional_float(values.get("long_account"))
        short_account = _optional_float(values.get("short_account"))
        taker_buy_sell_ratio = _optional_float(values.get("taker_buy_sell_ratio"))
        order_flow_imbalance = _optional_float(values.get("order_flow_imbalance"))
        active_buy_notional_usd = _optional_float(values.get("active_buy_notional_usd"))
        active_sell_notional_usd = _optional_float(values.get("active_sell_notional_usd"))
        large_trade_count = _optional_float(values.get("large_trade_count"))
        large_buy_notional_usd = _optional_float(values.get("large_buy_notional_usd"))
        large_sell_notional_usd = _optional_float(values.get("large_sell_notional_usd"))
        largest_trade_usd = _optional_float(values.get("largest_trade_usd"))
        liquidation_pressure = _optional_float(values.get("liquidation_pressure"))
        long_liquidation_usd = _optional_float(values.get("long_liquidation_usd"))
        short_liquidation_usd = _optional_float(values.get("short_liquidation_usd"))
        largest_liquidation_usd = _optional_float(values.get("largest_liquidation_usd"))

        details: list[str] = []
        if last_price is not None and latest_close:
            spread_pct = ((last_price - latest_close) / latest_close) * 100
            details.append(f"价差 {spread_pct:+.2f}%")
        if funding_rate is not None:
            details.append(f"资金费率 {funding_rate * 100:.4f}%")
        if open_interest is not None:
            details.append(f"持仓量 {open_interest:,.2f}")
        if volume_24h is not None:
            details.append(f"24H成交额 {volume_24h:,.2f}")
        if order_book_imbalance is not None:
            details.append(f"盘口失衡 {order_book_imbalance:+.2f}")
        if long_short_ratio is not None:
            account_detail = ""
            if long_account is not None and short_account is not None:
                account_detail = f"（多 {long_account * 100:.1f}% / 空 {short_account * 100:.1f}%）"
            details.append(f"多空比 {long_short_ratio:.2f}{account_detail}")
        if taker_buy_sell_ratio is not None:
            details.append(f"主动买卖比 {taker_buy_sell_ratio:.2f}")
        if active_buy_notional_usd is not None or active_sell_notional_usd is not None:
            buy_value = active_buy_notional_usd or 0.0
            sell_value = active_sell_notional_usd or 0.0
            details.append(f"订单流 主买${buy_value:,.0f} / 主卖${sell_value:,.0f}")
        if order_flow_imbalance is not None:
            details.append(f"订单流失衡 {order_flow_imbalance:+.2f}")
        if large_trade_count is not None and large_trade_count > 0:
            details.append(
                f"大单 {large_trade_count:.0f}笔（买${large_buy_notional_usd or 0:,.0f} / 卖${large_sell_notional_usd or 0:,.0f}）"
            )
        if largest_trade_usd is not None and largest_trade_usd > 0:
            details.append(f"最大成交单 ${largest_trade_usd:,.0f}")
        if long_liquidation_usd is not None or short_liquidation_usd is not None:
            long_value = long_liquidation_usd or 0.0
            short_value = short_liquidation_usd or 0.0
            details.append(f"强平 多头${long_value:,.0f} / 空头${short_value:,.0f}")
        if liquidation_pressure is not None:
            details.append(f"强平压力 {liquidation_pressure:+.2f}")
        if largest_liquidation_usd is not None and largest_liquidation_usd > 0:
            details.append(f"最大强平单 ${largest_liquidation_usd:,.0f}")
        parts.append(f"{label}：" + ("，".join(details) if details else "有数据但无可用摘要"))

    return " | ".join(parts)


def _external_market_label(name: str) -> str:
    labels = {"binance": "Binance"}
    return labels.get(name.lower(), name)


def _optional_float(value: Any) -> float | None:
    if value in (None, ""):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None
