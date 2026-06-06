import asyncio

from app.binance_client import BinanceOrderFlowSummary
from app.order_flow_collector import BinanceOrderFlowCollector, OrderFlowStore


class FakeBinanceClient:
    def __init__(self, error: Exception | None = None) -> None:
        self.error = error
        self.calls: list[tuple[str, int, float]] = []

    def fetch_order_flow_summary(self, coin: str, limit: int = 100, large_trade_threshold_usd: float = 50_000):
        self.calls.append((coin, limit, large_trade_threshold_usd))
        if self.error:
            raise self.error
        return BinanceOrderFlowSummary(
            symbol=f"{coin}USDT",
            trade_count=3,
            active_buy_notional_usd=120_000,
            active_sell_notional_usd=60_000,
            imbalance=0.3333,
            large_trade_count=1,
            largest_trade_usd=70_000,
            dominant_side="buy",
        )


def test_order_flow_store_saves_latest_summary_by_coin():
    store = OrderFlowStore()
    summary = BinanceOrderFlowSummary(symbol="BTCUSDT", trade_count=2)

    store.set_summary("btc", summary)

    assert store.get_summary("BTC") == summary
    assert store.get_summary("ETH") is None


def test_order_flow_collector_collects_selected_coins_once():
    store = OrderFlowStore()
    client = FakeBinanceClient()
    collector = BinanceOrderFlowCollector(store, client, ["BTC", "ETH"], interval_seconds=60, trade_limit=88, large_trade_threshold_usd=25_000)

    asyncio.run(collector.collect_once())

    assert client.calls == [("BTC", 88, 25_000), ("ETH", 88, 25_000)]
    assert store.get_summary("BTC").active_buy_notional_usd == 120_000
    assert store.get_summary("ETH").largest_trade_usd == 70_000


def test_order_flow_collector_keeps_running_shape_when_binance_fails():
    store = OrderFlowStore()
    collector = BinanceOrderFlowCollector(store, FakeBinanceClient(error=RuntimeError("network")), ["BTC"])

    asyncio.run(collector.collect_once())

    summary = store.get_summary("BTC")
    assert summary is not None
    assert summary.trade_count == 0
    assert summary.symbol == "BTCUSDT"
