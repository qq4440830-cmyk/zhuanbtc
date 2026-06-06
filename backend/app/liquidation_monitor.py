import asyncio
import json
import time
from collections import defaultdict, deque
from contextlib import suppress
from typing import Iterable

from pydantic import BaseModel

from app.binance_client import BinanceLiquidationEvent, binance_symbol_for_coin, parse_liquidation_event


BINANCE_FUTURES_MARKET_WS_BASE = "wss://fstream.binance.com/market"


class LiquidationPressure(BaseModel):
    coin: str
    window_seconds: int
    event_count: int
    long_liquidation_usd: float = 0.0
    short_liquidation_usd: float = 0.0
    total_liquidation_usd: float = 0.0
    largest_event_usd: float = 0.0
    pressure: float = 0.0
    dominant_side: str = "none"


class RollingLiquidationStore:
    def __init__(self, window_seconds: int = 900, max_events_per_symbol: int = 200) -> None:
        self.window_seconds = window_seconds
        self.max_events_per_symbol = max_events_per_symbol
        self._events: dict[str, deque[BinanceLiquidationEvent]] = defaultdict(lambda: deque(maxlen=max_events_per_symbol))

    def add_payload(self, payload: dict) -> BinanceLiquidationEvent:
        event = parse_liquidation_event(payload)
        self.add_event(event)
        return event

    def add_event(self, event: BinanceLiquidationEvent) -> None:
        symbol = event.symbol.upper()
        if not symbol:
            return
        events = self._events[symbol]
        events.append(event)
        self._prune(symbol)

    def summary(self, coin: str) -> LiquidationPressure:
        symbol = binance_symbol_for_coin(coin)
        self._prune(symbol)
        events = list(self._events.get(symbol, []))

        long_liquidation_usd = 0.0
        short_liquidation_usd = 0.0
        largest_event_usd = 0.0
        for event in events:
            notional = event.notional_usd or 0.0
            largest_event_usd = max(largest_event_usd, notional)
            if event.liquidated_side == "long":
                long_liquidation_usd += notional
            elif event.liquidated_side == "short":
                short_liquidation_usd += notional

        total = long_liquidation_usd + short_liquidation_usd
        pressure = ((short_liquidation_usd - long_liquidation_usd) / total) if total else 0.0
        dominant_side = _dominant_side(long_liquidation_usd, short_liquidation_usd)

        return LiquidationPressure(
            coin=coin.upper(),
            window_seconds=self.window_seconds,
            event_count=len(events),
            long_liquidation_usd=round(long_liquidation_usd, 2),
            short_liquidation_usd=round(short_liquidation_usd, 2),
            total_liquidation_usd=round(total, 2),
            largest_event_usd=round(largest_event_usd, 2),
            pressure=round(pressure, 4),
            dominant_side=dominant_side,
        )

    def _prune(self, symbol: str) -> None:
        events = self._events.get(symbol.upper())
        if not events:
            return
        cutoff_ms = int(time.time() * 1000) - self.window_seconds * 1000
        while events and _event_time_ms(events[0]) < cutoff_ms:
            events.popleft()


class BinanceLiquidationMonitor:
    def __init__(
        self,
        store: RollingLiquidationStore,
        coins: Iterable[str],
        reconnect_delay_seconds: float = 5.0,
    ) -> None:
        self.store = store
        self.coins = [coin.upper() for coin in coins]
        self.reconnect_delay_seconds = reconnect_delay_seconds
        self._stop_event: asyncio.Event | None = None
        self._task: asyncio.Task | None = None

    def stream_url(self) -> str:
        streams = "/".join(f"{binance_symbol_for_coin(coin).lower()}@forceOrder" for coin in self.coins)
        return f"{BINANCE_FUTURES_MARKET_WS_BASE}/stream?streams={streams}"

    def start(self) -> None:
        if self._task and not self._task.done():
            return
        self._stop_event = asyncio.Event()
        self._task = asyncio.create_task(self.run_forever())

    async def stop(self) -> None:
        if self._stop_event:
            self._stop_event.set()
        if self._task:
            self._task.cancel()
            with suppress(asyncio.CancelledError):
                await self._task
        self._task = None
        self._stop_event = None

    async def run_forever(self) -> None:
        while not self._should_stop():
            try:
                await self._consume_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                await asyncio.sleep(self.reconnect_delay_seconds)

    async def _consume_once(self) -> None:
        import websockets

        async with websockets.connect(self.stream_url(), ping_interval=180, ping_timeout=600) as websocket:
            async for raw_message in websocket:
                if self._should_stop():
                    break
                payload = json.loads(raw_message)
                data = payload.get("data", payload) if isinstance(payload, dict) else {}
                if isinstance(data, dict):
                    self.store.add_payload(data)

    def _should_stop(self) -> bool:
        return bool(self._stop_event and self._stop_event.is_set())


def _dominant_side(long_liquidation_usd: float, short_liquidation_usd: float) -> str:
    if long_liquidation_usd <= 0 and short_liquidation_usd <= 0:
        return "none"
    if long_liquidation_usd > short_liquidation_usd * 1.2:
        return "long"
    if short_liquidation_usd > long_liquidation_usd * 1.2:
        return "short"
    return "mixed"


def _event_time_ms(event: BinanceLiquidationEvent) -> int:
    for value in (event.trade_time, event.event_time):
        if value:
            with suppress(ValueError):
                return int(value)
    return int(time.time() * 1000)
