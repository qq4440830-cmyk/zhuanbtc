import asyncio
from contextlib import suppress
from typing import Iterable

from app.binance_client import BinanceClient, BinanceOrderFlowSummary, binance_symbol_for_coin


class OrderFlowStore:
    def __init__(self) -> None:
        self._summaries: dict[str, BinanceOrderFlowSummary] = {}

    def set_summary(self, coin: str, summary: BinanceOrderFlowSummary) -> None:
        self._summaries[coin.upper()] = summary

    def get_summary(self, coin: str) -> BinanceOrderFlowSummary | None:
        return self._summaries.get(coin.upper())


class BinanceOrderFlowCollector:
    def __init__(
        self,
        store: OrderFlowStore,
        binance_client: BinanceClient,
        coins: Iterable[str],
        interval_seconds: float = 15.0,
        trade_limit: int = 120,
        large_trade_threshold_usd: float = 50_000,
    ) -> None:
        self.store = store
        self.binance_client = binance_client
        self.coins = [coin.upper() for coin in coins]
        self.interval_seconds = interval_seconds
        self.trade_limit = trade_limit
        self.large_trade_threshold_usd = large_trade_threshold_usd
        self._task: asyncio.Task | None = None
        self._stop_event: asyncio.Event | None = None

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
            await self.collect_once()
            try:
                await asyncio.wait_for(self._wait_until_stop(), timeout=self.interval_seconds)
            except asyncio.TimeoutError:
                pass

    async def collect_once(self) -> None:
        for coin in self.coins:
            if self._should_stop():
                return
            try:
                summary = await asyncio.to_thread(
                    self.binance_client.fetch_order_flow_summary,
                    coin,
                    self.trade_limit,
                    self.large_trade_threshold_usd,
                )
                self.store.set_summary(coin, summary)
            except Exception:
                fallback = self.store.get_summary(coin)
                if fallback is None:
                    self.store.set_summary(coin, _empty_summary(coin))

    async def _wait_until_stop(self) -> None:
        if self._stop_event:
            await self._stop_event.wait()

    def _should_stop(self) -> bool:
        return bool(self._stop_event and self._stop_event.is_set())


def _empty_summary(coin: str) -> BinanceOrderFlowSummary:
    return BinanceOrderFlowSummary(symbol=binance_symbol_for_coin(coin), trade_count=0)
