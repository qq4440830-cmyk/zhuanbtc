import time

import pytest

from app.liquidation_monitor import BinanceLiquidationMonitor, RollingLiquidationStore


def force_order_payload(symbol: str, side: str, quantity: str, average_price: str, event_time: int | None = None):
    timestamp = event_time if event_time is not None else int(time.time() * 1000)
    return {
        "e": "forceOrder",
        "E": timestamp,
        "o": {
            "s": symbol,
            "S": side,
            "q": quantity,
            "p": average_price,
            "ap": average_price,
            "X": "FILLED",
            "T": timestamp,
        },
    }


def test_rolling_liquidation_store_summarizes_long_and_short_pressure():
    store = RollingLiquidationStore(window_seconds=900)
    store.add_payload(force_order_payload("BTCUSDT", "SELL", "0.5", "100"))
    store.add_payload(force_order_payload("BTCUSDT", "BUY", "0.1", "100"))

    summary = store.summary("BTC")

    assert summary.coin == "BTC"
    assert summary.event_count == 2
    assert summary.long_liquidation_usd == 50
    assert summary.short_liquidation_usd == 10
    assert summary.total_liquidation_usd == 60
    assert summary.largest_event_usd == 50
    assert summary.pressure == pytest.approx(-0.6667)
    assert summary.dominant_side == "long"


def test_rolling_liquidation_store_prunes_old_events():
    now_ms = int(time.time() * 1000)
    store = RollingLiquidationStore(window_seconds=1)
    store.add_payload(force_order_payload("BTCUSDT", "SELL", "1", "100", event_time=now_ms - 5000))
    store.add_payload(force_order_payload("BTCUSDT", "BUY", "2", "100", event_time=now_ms))

    summary = store.summary("BTC")

    assert summary.event_count == 1
    assert summary.long_liquidation_usd == 0
    assert summary.short_liquidation_usd == 200
    assert summary.pressure == 1
    assert summary.dominant_side == "short"


def test_binance_liquidation_monitor_uses_selected_symbol_streams_only():
    store = RollingLiquidationStore()
    monitor = BinanceLiquidationMonitor(store, ["BTC", "ETH"])

    assert monitor.stream_url() == "wss://fstream.binance.com/market/stream?streams=btcusdt@forceOrder/ethusdt@forceOrder"
