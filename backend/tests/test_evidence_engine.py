import httpx
import pytest

from app.market_signal_engine import Candle, ContractMetrics
from app.okx_client import OkxClient


def test_fetch_order_book_summary_computes_depth_and_imbalance():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/v5/market/books"
        assert request.url.params["instId"] == "BTC-USDT-SWAP"
        assert request.url.params["sz"] == "20"
        return httpx.Response(
            200,
            json={
                "code": "0",
                "data": [
                    {
                        "bids": [["68000", "1.5", "0", "1"], ["67999", "2.0", "0", "1"]],
                        "asks": [["68001", "1.0", "0", "1"], ["68002", "0.5", "0", "1"]],
                    }
                ],
            },
        )

    client = OkxClient(http_client=httpx.Client(transport=httpx.MockTransport(handler)))

    summary = client.fetch_order_book_summary("BTC")

    assert summary == {
        "bid_depth": 3.5,
        "ask_depth": 1.5,
        "imbalance": 0.4,
    }


def test_build_evidence_packet_merges_market_news_and_order_book_context():
    from app.evidence_engine import EvidencePacket, build_evidence_packet

    candles = [
        Candle(timestamp="1710000000000", open=68000, high=68200, low=67950, close=68100, volume=12),
        Candle(timestamp="1710000900000", open=68100, high=68400, low=68080, close=68350, volume=15),
        Candle(timestamp="1710001800000", open=68350, high=68600, low=68300, close=68550, volume=18),
    ]
    metrics = ContractMetrics(
        funding_rate=0.0004,
        open_interest=321.25,
        open_interest_currency="BTC",
        volume_24h=98234.2,
    )
    order_book = {
        "bid_depth": 12.5,
        "ask_depth": 8.0,
        "imbalance": 0.2195,
    }
    news = [
        {"title": "ETF inflow stays positive", "summary": "Macro demand remains firm", "sentiment": "bullish"},
        {"title": "US payrolls due later today", "summary": "Volatility event risk ahead", "sentiment": "neutral"},
    ]

    packet = build_evidence_packet("BTC", "15m", candles, metrics, order_book, news)

    assert isinstance(packet, EvidencePacket)
    assert packet.coin == "BTC"
    assert packet.timeframe == "15m"
    assert packet.market_bias == "bullish"
    assert packet.order_book_imbalance == order_book["imbalance"]
    assert packet.news_context == "bullish: ETF inflow stays positive | neutral: US payrolls due later today"
    assert packet.trend_summary == "BTC 15m close moved from 68100.00 to 68550.00 (+0.66%)."
    assert packet.contract_metrics.open_interest == 321.25
    assert packet.order_book["bid_depth"] == 12.5
    assert packet.news[0]["title"] == "ETF inflow stays positive"


def test_build_evidence_packet_includes_external_market_context():
    from app.evidence_engine import build_evidence_packet

    packet = build_evidence_packet(
        "BTC",
        "15m",
        [
            Candle(timestamp="1", open=100, high=101, low=99, close=100, volume=10),
            Candle(timestamp="2", open=100, high=105, low=100, close=104, volume=12),
        ],
        ContractMetrics(funding_rate=0.0001, open_interest=1000, open_interest_currency="BTC", volume_24h=10_000),
        {"bid_depth": 12.5, "ask_depth": 7.5, "imbalance": 0.25},
        [],
        external_markets={
            "binance": {
                "last_price": 104.2,
                "funding_rate": 0.0002,
                "open_interest": 1200,
                "volume_24h": 20_000,
            }
        },
    )

    assert packet.external_markets["binance"]["last_price"] == 104.2
    assert "Binance" in packet.external_market_context
    assert "价差" in packet.external_market_context


def test_build_evidence_packet_includes_liquidation_context():
    from app.evidence_engine import build_evidence_packet

    packet = build_evidence_packet(
        "BTC",
        "15m",
        [
            Candle(timestamp="1", open=100, high=101, low=99, close=100, volume=10),
            Candle(timestamp="2", open=100, high=105, low=100, close=104, volume=12),
        ],
        ContractMetrics(funding_rate=0.0001, open_interest=1000, open_interest_currency="BTC", volume_24h=10_000),
        {"bid_depth": 12.5, "ask_depth": 7.5, "imbalance": 0.25},
        [],
        external_markets={
            "binance": {
                "liquidation_pressure": -0.72,
                "long_liquidation_usd": 85_000,
                "short_liquidation_usd": 12_000,
                "largest_liquidation_usd": 40_000,
            }
        },
    )

    assert "强平 多头$85,000 / 空头$12,000" in packet.external_market_context
    assert "强平压力 -0.72" in packet.external_market_context
    assert "最大强平单 $40,000" in packet.external_market_context


def test_build_evidence_packet_raises_clear_error_when_candles_are_missing():
    from app.evidence_engine import build_evidence_packet

    with pytest.raises(ValueError, match="candles"):
        build_evidence_packet(
            "BTC",
            "15m",
            [],
            None,
            {"bid_depth": 0.0, "ask_depth": 0.0, "imbalance": 0.0},
            [],
        )


def test_build_evidence_packet_uses_empty_news_fallback_copy():
    from app.evidence_engine import build_evidence_packet

    packet = build_evidence_packet(
        "BTC",
        "15m",
        [Candle(timestamp="1710000000000", open=68000, high=68200, low=67950, close=68100, volume=12)],
        None,
        {"bid_depth": 1.0, "ask_depth": 1.0, "imbalance": 0.0},
        [],
    )

    assert packet.news_context == "暂无事件输入"
