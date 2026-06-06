import httpx
import pytest

from app.okx_client import OkxClient, OkxClientError, okx_bar_for_timeframe, okx_inst_id_for_coin


def test_okx_inst_id_for_coin_uses_usdt_swap_contract():
    assert okx_inst_id_for_coin("BTC") == "BTC-USDT-SWAP"
    assert okx_inst_id_for_coin("eth") == "ETH-USDT-SWAP"


def test_okx_bar_for_timeframe_maps_internal_keys_to_okx_values():
    assert okx_bar_for_timeframe("15m") == "15m"
    assert okx_bar_for_timeframe("1h") == "1H"
    assert okx_bar_for_timeframe("1d") == "1D"


def test_fetch_candles_parses_okx_market_response():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v5/market/candles"
        assert request.url.params["instId"] == "BTC-USDT-SWAP"
        assert request.url.params["bar"] == "15m"
        assert request.url.params["limit"] == "2"
        return httpx.Response(
            200,
            json={
                "code": "0",
                "msg": "",
                "data": [
                    ["1710000060000", "101", "110", "100", "108", "12", "1200", "1200", "1"],
                    ["1710000000000", "100", "105", "95", "101", "10", "1000", "1000", "1"],
                ],
            },
        )

    client = OkxClient(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    candles = client.fetch_candles("BTC", "15m", limit=2)

    assert len(candles) == 2
    assert candles[0].close == 108
    assert candles[0].volume == 12
    assert candles[1].open == 100


def test_fetch_candles_raises_when_okx_returns_error_code():
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"code": "51000", "msg": "bad request", "data": []})

    client = OkxClient(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    with pytest.raises(OkxClientError, match="OKX API error"):
        client.fetch_candles("BTC", "15m", limit=2)


def test_fetch_contract_metrics_combines_funding_open_interest_and_ticker():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v5/public/funding-rate":
            assert request.url.params["instId"] == "BTC-USDT-SWAP"
            return httpx.Response(
                200,
                json={"code": "0", "data": [{"fundingRate": "0.00012"}]},
            )
        if request.url.path == "/api/v5/public/open-interest":
            assert request.url.params["instType"] == "SWAP"
            assert request.url.params["instId"] == "BTC-USDT-SWAP"
            return httpx.Response(
                200,
                json={"code": "0", "data": [{"oi": "12845.5", "oiCcy": "321.25"}]},
            )
        if request.url.path == "/api/v5/market/ticker":
            assert request.url.params["instId"] == "BTC-USDT-SWAP"
            return httpx.Response(
                200,
                json={"code": "0", "data": [{"volCcy24h": "98234.2"}]},
            )
        raise AssertionError(f"Unexpected path: {request.url.path}")

    client = OkxClient(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    metrics = client.fetch_contract_metrics("BTC")

    assert metrics.funding_rate == 0.00012
    assert metrics.open_interest == 321.25
    assert metrics.open_interest_currency == "BTC"
    assert metrics.volume_24h == 98234.2


def test_binance_client_fetches_futures_candles_and_metrics():
    from app.binance_client import BinanceClient, binance_symbol_for_coin

    assert binance_symbol_for_coin("btc") == "BTCUSDT"

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/fapi/v1/klines":
            assert request.url.params["symbol"] == "BTCUSDT"
            assert request.url.params["interval"] == "15m"
            assert request.url.params["limit"] == "2"
            return httpx.Response(
                200,
                json=[
                    [1710000000000, "100", "105", "95", "101", "10", 1710000899999, "1000", 1, "5", "500", "0"],
                    [1710000900000, "101", "110", "100", "108", "12", 1710001799999, "1200", 1, "6", "600", "0"],
                ],
            )
        if request.url.path == "/fapi/v1/premiumIndex":
            return httpx.Response(200, json={"lastFundingRate": "0.0001", "markPrice": "108.5"})
        if request.url.path == "/fapi/v1/openInterest":
            return httpx.Response(200, json={"openInterest": "54321.5"})
        if request.url.path == "/fapi/v1/ticker/24hr":
            return httpx.Response(200, json={"quoteVolume": "987654321.25", "lastPrice": "108.6"})
        raise AssertionError(f"Unexpected path: {request.url.path}")

    client = BinanceClient(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    candles = client.fetch_candles("BTC", "15m", limit=2)
    metrics = client.fetch_contract_metrics("BTC")
    last_price = client.fetch_last_price("BTC")

    assert candles[0].timestamp == "1710000000000"
    assert candles[1].close == 108
    assert metrics.funding_rate == 0.0001
    assert metrics.open_interest == 54321.5
    assert metrics.open_interest_currency == "BTC"
    assert metrics.volume_24h == 987654321.25
    assert last_price == 108.5


def test_binance_client_fetches_order_book_and_money_flow_features():
    from app.binance_client import BinanceClient

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/fapi/v1/depth":
            assert request.url.params["symbol"] == "BTCUSDT"
            assert request.url.params["limit"] == "20"
            return httpx.Response(
                200,
                json={
                    "lastUpdateId": 1027024,
                    "bids": [["100", "2.0"], ["99", "1.0"]],
                    "asks": [["101", "1.0"], ["102", "1.0"]],
                },
            )
        if request.url.path == "/futures/data/globalLongShortAccountRatio":
            assert request.url.params["symbol"] == "BTCUSDT"
            assert request.url.params["period"] == "15m"
            assert request.url.params["limit"] == "1"
            return httpx.Response(
                200,
                json=[
                    {
                        "symbol": "BTCUSDT",
                        "longShortRatio": "1.9559",
                        "longAccount": "0.6617",
                        "shortAccount": "0.3382",
                        "timestamp": "1583139900000",
                    }
                ],
            )
        if request.url.path == "/futures/data/takerlongshortRatio":
            assert request.url.params["symbol"] == "BTCUSDT"
            assert request.url.params["period"] == "15m"
            assert request.url.params["limit"] == "1"
            return httpx.Response(
                200,
                json=[
                    {
                        "buySellRatio": "1.3104",
                        "buyVol": "343.9290",
                        "sellVol": "248.5030",
                        "timestamp": "1583139900000",
                    }
                ],
            )
        raise AssertionError(f"Unexpected path: {request.url.path}")

    client = BinanceClient(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    order_book = client.fetch_order_book_summary("BTC", depth=20)
    long_short = client.fetch_global_long_short_ratio("BTC", period="15m")
    taker_flow = client.fetch_taker_buy_sell_volume("BTC", period="15m")

    assert order_book == {"bid_depth": 3.0, "ask_depth": 2.0, "imbalance": 0.2}
    assert long_short.long_short_ratio == 1.9559
    assert long_short.long_account == 0.6617
    assert long_short.short_account == 0.3382
    assert taker_flow.buy_sell_ratio == 1.3104
    assert taker_flow.buy_volume == 343.929
    assert taker_flow.sell_volume == 248.503


def test_binance_client_fetches_aggregate_trades_and_order_flow_summary():
    from app.binance_client import BinanceClient

    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/fapi/v1/aggTrades"
        assert request.url.params["symbol"] == "BTCUSDT"
        assert request.url.params["limit"] == "3"
        return httpx.Response(
            200,
            json=[
                {"a": 1, "p": "100", "q": "700", "T": 1710000000000, "m": False},
                {"a": 2, "p": "100", "q": "300", "T": 1710000001000, "m": True},
                {"a": 3, "p": "100", "q": "50", "T": 1710000002000, "m": False},
            ],
        )

    client = BinanceClient(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    trades = client.fetch_aggregate_trades("BTC", limit=3)
    summary = client.fetch_order_flow_summary("BTC", limit=3, large_trade_threshold_usd=50_000)

    assert trades[0].taker_side == "buy"
    assert trades[1].taker_side == "sell"
    assert trades[0].notional_usd == 70_000
    assert summary.trade_count == 3
    assert summary.active_buy_notional_usd == 75_000
    assert summary.active_sell_notional_usd == 30_000
    assert summary.buy_sell_ratio == 2.5
    assert summary.imbalance == pytest.approx(0.4286)
    assert summary.large_trade_count == 1
    assert summary.large_buy_notional_usd == 70_000
    assert summary.large_sell_notional_usd == 0
    assert summary.largest_trade_usd == 70_000
    assert summary.dominant_side == "buy"


def test_binance_client_parses_liquidation_event():
    from app.binance_client import parse_liquidation_event

    event = parse_liquidation_event(
        {
            "e": "forceOrder",
            "E": 1568014460893,
            "o": {
                "s": "BTCUSDT",
                "S": "SELL",
                "q": "0.014",
                "p": "9910",
                "ap": "9900",
                "X": "FILLED",
                "T": 1568014460888,
            },
        }
    )

    assert event.symbol == "BTCUSDT"
    assert event.order_side == "SELL"
    assert event.liquidated_side == "long"
    assert event.quantity == 0.014
    assert event.average_price == 9900
    assert event.notional_usd == pytest.approx(138.6)
