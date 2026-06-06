import httpx
from pydantic import BaseModel

from app.market_signal_engine import Candle, ContractMetrics


BINANCE_FUTURES_BASE_URL = "https://fapi.binance.com"


class BinanceClientError(RuntimeError):
    pass


class BinanceLongShortRatio(BaseModel):
    symbol: str
    long_short_ratio: float | None = None
    long_account: float | None = None
    short_account: float | None = None
    timestamp: str | None = None


class BinanceTakerBuySellVolume(BaseModel):
    symbol: str
    buy_sell_ratio: float | None = None
    buy_volume: float | None = None
    sell_volume: float | None = None
    timestamp: str | None = None


class BinanceAggregateTrade(BaseModel):
    symbol: str
    aggregate_trade_id: int | None = None
    price: float
    quantity: float
    notional_usd: float
    taker_side: str
    is_buyer_maker: bool
    trade_time: str | None = None


class BinanceOrderFlowSummary(BaseModel):
    symbol: str
    trade_count: int
    active_buy_volume: float = 0.0
    active_sell_volume: float = 0.0
    active_buy_notional_usd: float = 0.0
    active_sell_notional_usd: float = 0.0
    buy_sell_ratio: float | None = None
    imbalance: float = 0.0
    large_trade_count: int = 0
    large_buy_notional_usd: float = 0.0
    large_sell_notional_usd: float = 0.0
    largest_trade_usd: float = 0.0
    dominant_side: str = "mixed"


class BinanceLiquidationEvent(BaseModel):
    symbol: str
    order_side: str
    liquidated_side: str
    quantity: float
    price: float | None = None
    average_price: float | None = None
    notional_usd: float | None = None
    status: str | None = None
    event_time: str | None = None
    trade_time: str | None = None


def binance_symbol_for_coin(coin: str) -> str:
    return f"{coin.upper()}USDT"


class BinanceClient:
    def __init__(self, http_client: httpx.Client | None = None) -> None:
        self.http_client = http_client or httpx.Client(base_url=BINANCE_FUTURES_BASE_URL, timeout=10.0)

    def fetch_candles(self, coin: str, timeframe: str, limit: int = 100) -> list[Candle]:
        payload = self._get_binance_data(
            "/fapi/v1/klines",
            {
                "symbol": binance_symbol_for_coin(coin),
                "interval": timeframe,
                "limit": str(limit),
            },
        )
        return [
            Candle(
                timestamp=str(row[0]),
                open=float(row[1]),
                high=float(row[2]),
                low=float(row[3]),
                close=float(row[4]),
                volume=float(row[5]),
            )
            for row in payload
        ]

    def fetch_contract_metrics(self, coin: str) -> ContractMetrics:
        symbol = binance_symbol_for_coin(coin)
        premium = self._get_binance_data("/fapi/v1/premiumIndex", {"symbol": symbol})
        open_interest = self._get_binance_data("/fapi/v1/openInterest", {"symbol": symbol})
        ticker = self._get_binance_data("/fapi/v1/ticker/24hr", {"symbol": symbol})

        return ContractMetrics(
            funding_rate=_optional_float(premium.get("lastFundingRate")),
            open_interest=_optional_float(open_interest.get("openInterest")),
            open_interest_currency=coin.upper(),
            volume_24h=_optional_float(ticker.get("quoteVolume") or ticker.get("volume")),
        )

    def fetch_last_price(self, coin: str) -> float | None:
        symbol = binance_symbol_for_coin(coin)
        premium = self._get_binance_data("/fapi/v1/premiumIndex", {"symbol": symbol})
        return _optional_float(premium.get("markPrice"))

    def fetch_order_book_summary(self, coin: str, depth: int = 20) -> dict[str, float]:
        payload = self._get_binance_data(
            "/fapi/v1/depth",
            {
                "symbol": binance_symbol_for_coin(coin),
                "limit": str(depth),
            },
        )
        bid_depth = sum(float(level[1]) for level in payload.get("bids", []))
        ask_depth = sum(float(level[1]) for level in payload.get("asks", []))
        total_depth = bid_depth + ask_depth
        imbalance = (bid_depth - ask_depth) / total_depth if total_depth else 0.0
        return {
            "bid_depth": bid_depth,
            "ask_depth": ask_depth,
            "imbalance": imbalance,
        }

    def fetch_global_long_short_ratio(self, coin: str, period: str = "15m") -> BinanceLongShortRatio:
        symbol = binance_symbol_for_coin(coin)
        payload = self._get_binance_data(
            "/futures/data/globalLongShortAccountRatio",
            {
                "symbol": symbol,
                "period": period,
                "limit": "1",
            },
        )
        row = payload[0] if payload else {}
        return BinanceLongShortRatio(
            symbol=symbol,
            long_short_ratio=_optional_float(row.get("longShortRatio")),
            long_account=_optional_float(row.get("longAccount")),
            short_account=_optional_float(row.get("shortAccount")),
            timestamp=str(row.get("timestamp")) if row.get("timestamp") is not None else None,
        )

    def fetch_taker_buy_sell_volume(self, coin: str, period: str = "15m") -> BinanceTakerBuySellVolume:
        symbol = binance_symbol_for_coin(coin)
        payload = self._get_binance_data(
            "/futures/data/takerlongshortRatio",
            {
                "symbol": symbol,
                "period": period,
                "limit": "1",
            },
        )
        row = payload[0] if payload else {}
        return BinanceTakerBuySellVolume(
            symbol=symbol,
            buy_sell_ratio=_optional_float(row.get("buySellRatio")),
            buy_volume=_optional_float(row.get("buyVol")),
            sell_volume=_optional_float(row.get("sellVol")),
            timestamp=str(row.get("timestamp")) if row.get("timestamp") is not None else None,
        )

    def fetch_aggregate_trades(self, coin: str, limit: int = 100) -> list[BinanceAggregateTrade]:
        symbol = binance_symbol_for_coin(coin)
        payload = self._get_binance_data(
            "/fapi/v1/aggTrades",
            {
                "symbol": symbol,
                "limit": str(limit),
            },
        )
        return [parse_aggregate_trade(symbol, row) for row in payload]

    def fetch_order_flow_summary(
        self,
        coin: str,
        limit: int = 100,
        large_trade_threshold_usd: float = 50_000,
    ) -> BinanceOrderFlowSummary:
        symbol = binance_symbol_for_coin(coin)
        trades = self.fetch_aggregate_trades(coin, limit=limit)
        return summarize_aggregate_trades(symbol, trades, large_trade_threshold_usd=large_trade_threshold_usd)

    def _get_binance_data(self, path: str, params: dict[str, str]):
        response = self.http_client.get(f"{BINANCE_FUTURES_BASE_URL}{path}", params=params)
        response.raise_for_status()
        payload = response.json()
        if isinstance(payload, dict) and payload.get("code") not in (None, 0):
            raise BinanceClientError(f"Binance API error: {payload.get('msg') or payload.get('code')}")
        return payload


def _optional_float(value: str | float | int | None) -> float | None:
    if value in (None, ""):
        return None
    return float(value)


def parse_liquidation_event(payload: dict) -> BinanceLiquidationEvent:
    order = payload.get("o") or {}
    symbol = str(order.get("s") or "")
    order_side = str(order.get("S") or "")
    quantity = _optional_float(order.get("q")) or 0.0
    price = _optional_float(order.get("p"))
    average_price = _optional_float(order.get("ap"))
    notional_price = average_price if average_price is not None else price
    liquidated_side = _liquidated_side_from_force_order(order_side)
    return BinanceLiquidationEvent(
        symbol=symbol,
        order_side=order_side,
        liquidated_side=liquidated_side,
        quantity=quantity,
        price=price,
        average_price=average_price,
        notional_usd=quantity * notional_price if notional_price is not None else None,
        status=str(order.get("X")) if order.get("X") is not None else None,
        event_time=str(payload.get("E")) if payload.get("E") is not None else None,
        trade_time=str(order.get("T")) if order.get("T") is not None else None,
    )


def parse_aggregate_trade(symbol: str, row: dict) -> BinanceAggregateTrade:
    price = _optional_float(row.get("p")) or 0.0
    quantity = _optional_float(row.get("q")) or 0.0
    is_buyer_maker = bool(row.get("m"))
    return BinanceAggregateTrade(
        symbol=symbol.upper(),
        aggregate_trade_id=_optional_int(row.get("a")),
        price=price,
        quantity=quantity,
        notional_usd=price * quantity,
        taker_side="sell" if is_buyer_maker else "buy",
        is_buyer_maker=is_buyer_maker,
        trade_time=str(row.get("T")) if row.get("T") is not None else None,
    )


def summarize_aggregate_trades(
    symbol: str,
    trades: list[BinanceAggregateTrade],
    large_trade_threshold_usd: float = 50_000,
) -> BinanceOrderFlowSummary:
    active_buy_volume = 0.0
    active_sell_volume = 0.0
    active_buy_notional_usd = 0.0
    active_sell_notional_usd = 0.0
    large_buy_notional_usd = 0.0
    large_sell_notional_usd = 0.0
    large_trade_count = 0
    largest_trade_usd = 0.0

    for trade in trades:
        largest_trade_usd = max(largest_trade_usd, trade.notional_usd)
        if trade.taker_side == "buy":
            active_buy_volume += trade.quantity
            active_buy_notional_usd += trade.notional_usd
            if trade.notional_usd >= large_trade_threshold_usd:
                large_trade_count += 1
                large_buy_notional_usd += trade.notional_usd
        elif trade.taker_side == "sell":
            active_sell_volume += trade.quantity
            active_sell_notional_usd += trade.notional_usd
            if trade.notional_usd >= large_trade_threshold_usd:
                large_trade_count += 1
                large_sell_notional_usd += trade.notional_usd

    total_notional = active_buy_notional_usd + active_sell_notional_usd
    buy_sell_ratio = active_buy_notional_usd / active_sell_notional_usd if active_sell_notional_usd else None
    imbalance = ((active_buy_notional_usd - active_sell_notional_usd) / total_notional) if total_notional else 0.0
    dominant_side = _dominant_order_flow_side(active_buy_notional_usd, active_sell_notional_usd)

    return BinanceOrderFlowSummary(
        symbol=symbol.upper(),
        trade_count=len(trades),
        active_buy_volume=round(active_buy_volume, 8),
        active_sell_volume=round(active_sell_volume, 8),
        active_buy_notional_usd=round(active_buy_notional_usd, 2),
        active_sell_notional_usd=round(active_sell_notional_usd, 2),
        buy_sell_ratio=round(buy_sell_ratio, 4) if buy_sell_ratio is not None else None,
        imbalance=round(imbalance, 4),
        large_trade_count=large_trade_count,
        large_buy_notional_usd=round(large_buy_notional_usd, 2),
        large_sell_notional_usd=round(large_sell_notional_usd, 2),
        largest_trade_usd=round(largest_trade_usd, 2),
        dominant_side=dominant_side,
    )


def _liquidated_side_from_force_order(order_side: str) -> str:
    if order_side.upper() == "SELL":
        return "long"
    if order_side.upper() == "BUY":
        return "short"
    return "unknown"


def _optional_int(value: str | int | None) -> int | None:
    if value in (None, ""):
        return None
    return int(value)


def _dominant_order_flow_side(active_buy_notional_usd: float, active_sell_notional_usd: float) -> str:
    if active_buy_notional_usd <= 0 and active_sell_notional_usd <= 0:
        return "mixed"
    if active_buy_notional_usd > active_sell_notional_usd * 1.2:
        return "buy"
    if active_sell_notional_usd > active_buy_notional_usd * 1.2:
        return "sell"
    return "mixed"
