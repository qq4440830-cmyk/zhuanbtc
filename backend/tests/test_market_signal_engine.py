from app.market_signal_engine import Candle, ContractMetrics, build_signal_from_candles


def make_candles(closes: list[float]) -> list[Candle]:
    return [
        Candle(
            timestamp=str(index),
            open=close - 1,
            high=close + 2,
            low=close - 2,
            close=close,
            volume=100 + index,
        )
        for index, close in enumerate(closes)
    ]


def test_build_signal_from_rising_candles_returns_bullish_direction():
    candles = make_candles([100, 101, 102, 103, 104, 106, 108, 110])

    signal = build_signal_from_candles("BTC", "15m", candles)

    assert signal.direction == "偏多"
    assert signal.confidence >= 65
    assert signal.action in {"可关注", "等待回踩"}
    assert signal.price == "110.00"
    assert len(signal.reasons) == 3


def test_build_signal_from_falling_candles_returns_bearish_direction():
    candles = make_candles([110, 108, 106, 104, 102, 100, 98, 96])

    signal = build_signal_from_candles("BTC", "15m", candles)

    assert signal.direction == "偏空"
    assert signal.confidence >= 65
    assert signal.stop != "-"
    assert signal.target != "-"


def test_build_signal_from_flat_candles_returns_wait_direction():
    candles = make_candles([100, 100.2, 99.9, 100.1, 100.0, 100.2, 99.8, 100.0])

    signal = build_signal_from_candles("BTC", "15m", candles)

    assert signal.direction == "观望"
    assert signal.confidence < 65
    assert signal.entry == "等待更明确数据"


def test_build_signal_includes_contract_metrics_when_available():
    candles = make_candles([100, 101, 102, 103, 104, 106, 108, 110])
    metrics = ContractMetrics(
        funding_rate=0.00012,
        open_interest=12845.5,
        open_interest_currency="BTC",
        volume_24h=98234.2,
    )

    signal = build_signal_from_candles("BTC", "15m", candles, metrics=metrics)

    assert signal.funding_rate == "0.0120%"
    assert signal.open_interest == "12,845.50 BTC"
    assert signal.volume_24h == "98,234.20"
    assert any("资金费率" in reason for reason in signal.reasons)
