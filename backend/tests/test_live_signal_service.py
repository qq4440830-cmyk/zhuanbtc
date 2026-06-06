import pytest

from app.live_signal_service import LiveSignalService
from app.market_signal_engine import Candle, ContractMetrics
from app.models import DecisionSnapshotCreate
from app.repositories import InMemoryDecisionRepository


class FakeOkxClient:
    def __init__(self, candles: list[Candle] | None = None, error: Exception | None = None) -> None:
        self.candles = candles or []
        self.error = error

    def fetch_candles(self, coin: str, timeframe: str, limit: int = 100) -> list[Candle]:
        if self.error:
            raise self.error
        return self.candles

    def fetch_contract_metrics(self, coin: str) -> ContractMetrics:
        if self.error:
            raise self.error
        return ContractMetrics(funding_rate=0.0001, open_interest=12000, open_interest_currency="BTC", volume_24h=90000)

    def fetch_order_book_summary(self, coin: str, depth: int = 20) -> dict[str, float]:
        if self.error:
            raise self.error
        return {"bid_depth": 1200.0, "ask_depth": 800.0, "imbalance": 0.2}

    def fetch_last_price(self, coin: str) -> float | None:
        if self.error:
            raise self.error
        return 94.0


class FakeBinanceClient:
    def fetch_contract_metrics(self, coin: str) -> ContractMetrics:
        return ContractMetrics(funding_rate=0.0002, open_interest=14000, open_interest_currency=coin, volume_24h=190000)

    def fetch_last_price(self, coin: str) -> float | None:
        return 110.5

    def fetch_order_book_summary(self, coin: str, depth: int = 20) -> dict[str, float]:
        return {"bid_depth": 1400.0, "ask_depth": 600.0, "imbalance": 0.4}

    def fetch_global_long_short_ratio(self, coin: str, period: str = "15m"):
        from app.binance_client import BinanceLongShortRatio

        return BinanceLongShortRatio(symbol=f"{coin}USDT", long_short_ratio=1.8, long_account=0.64, short_account=0.36)

    def fetch_taker_buy_sell_volume(self, coin: str, period: str = "15m"):
        from app.binance_client import BinanceTakerBuySellVolume

        return BinanceTakerBuySellVolume(symbol=f"{coin}USDT", buy_sell_ratio=1.25, buy_volume=250.0, sell_volume=200.0)

    def fetch_order_flow_summary(self, coin: str, limit: int = 100, large_trade_threshold_usd: float = 50_000):
        from app.binance_client import BinanceOrderFlowSummary

        return BinanceOrderFlowSummary(
            symbol=f"{coin}USDT",
            trade_count=4,
            active_buy_notional_usd=120_000,
            active_sell_notional_usd=80_000,
            buy_sell_ratio=1.5,
            imbalance=0.2,
            large_trade_count=1,
            large_buy_notional_usd=75_000,
            large_sell_notional_usd=0,
            largest_trade_usd=75_000,
            dominant_side="buy",
        )


def make_candles() -> list[Candle]:
    closes = [100, 101, 102, 103, 104, 106, 108, 110]
    return [
        Candle(timestamp=str(index), open=close - 1, high=close + 2, low=close - 2, close=close, volume=100)
        for index, close in enumerate(closes)
    ]


def test_live_signal_service_builds_signal_from_okx_candles():
    service = LiveSignalService(okx_client=FakeOkxClient(candles=make_candles()))

    signal = service.get_signal("BTC", "15m")

    assert signal.direction == "偏多"
    assert signal.price == "110.00"
    assert signal.bull_case
    assert signal.bear_case
    assert signal.final_verdict == "禁止下单"
    assert signal.news_context != "暂无事件输入"
    assert signal.wrong_way_plan is not None
    assert signal.order_plan is not None
    assert signal.order_plan["side"] == "long"
    assert signal.order_plan["permission"] in {"trial", "standard", "strong", "blocked"}


def test_live_signal_service_uses_profile_risk_config(monkeypatch):
    monkeypatch.setenv("PROFILE_USER2_ACCOUNT_CAPITAL", "2000")
    monkeypatch.setenv("PROFILE_USER2_MAX_LEVERAGE", "5")
    service = LiveSignalService(okx_client=FakeOkxClient(candles=make_candles()), binance_client=FakeBinanceClient())

    signal = service.get_signal("BTC", "15m", profile_id="user2")

    assert signal.order_plan is not None
    if signal.order_plan["position"]:
        assert signal.order_plan["position"]["leverage"] == 5


def test_live_signal_service_adds_binance_external_market_reference():
    service = LiveSignalService(okx_client=FakeOkxClient(candles=make_candles()), binance_client=FakeBinanceClient())

    signal = service.get_signal("BTC", "15m")

    assert any("Binance" in source for source in signal.reference_sources)
    assert any("盘口失衡" in source for source in signal.reference_sources)
    assert any("多空比" in source for source in signal.reference_sources)
    assert any("主动买卖比" in source for source in signal.reference_sources)
    assert any("订单流" in source for source in signal.reference_sources)
    assert any("大单" in source for source in signal.reference_sources)


def test_live_signal_service_prefers_order_flow_store_over_direct_fetch():
    from app.binance_client import BinanceOrderFlowSummary
    from app.order_flow_collector import OrderFlowStore

    store = OrderFlowStore()
    store.set_summary(
        "BTC",
        BinanceOrderFlowSummary(
            symbol="BTCUSDT",
            trade_count=2,
            active_buy_notional_usd=10_000,
            active_sell_notional_usd=90_000,
            imbalance=-0.8,
            large_trade_count=1,
            large_sell_notional_usd=80_000,
            largest_trade_usd=80_000,
            dominant_side="sell",
        ),
    )
    service = LiveSignalService(
        okx_client=FakeOkxClient(candles=make_candles()),
        binance_client=FakeBinanceClient(),
        order_flow_store=store,
    )

    signal = service.get_signal("BTC", "15m")

    assert signal.market_brief["order_flow_imbalance"] == -0.8
    assert signal.market_brief["active_sell_notional_usd"] == 90_000


def test_live_signal_service_uses_live_price_for_judgment_lessons():
    repository = InMemoryDecisionRepository()
    for price in (100.0, 101.0):
        repository.create_snapshot(
            DecisionSnapshotCreate(
                profile_id="rui",
                coin="BTC",
                timeframe="15m",
                direction="建议手动下单",
                confidence=72,
                bull_summary="当时多头理由",
                bear_summary="当时空头反驳",
                adjudicator_summary="当时裁决",
                signal_direction="偏多",
                signal_price=price,
                entry_low=price,
                entry_high=price,
                stop_loss=96.0,
                target_price=108.0,
            )
        )
    service = LiveSignalService(
        okx_client=FakeOkxClient(candles=make_candles()),
        repository=repository,
        binance_client=FakeBinanceClient(),
    )

    context = service._build_judgment_context("BTC", "15m", "偏多", profile_id="rui")

    assert any("优先复盘" in item for item in context)


def test_live_signal_service_falls_back_to_mock_signal_when_okx_fails():
    service = LiveSignalService(okx_client=FakeOkxClient(error=RuntimeError("network failed")))

    signal = service.get_signal("BTC", "15m")

    assert signal.price == "68,420"
    assert signal.direction == "偏多"


def test_live_signal_service_keeps_validation_errors_visible():
    service = LiveSignalService(okx_client=FakeOkxClient(error=RuntimeError("network failed")))

    with pytest.raises(ValueError, match="不支持的币种"):
        service.get_signal("DOGE", "15m")


def test_live_signal_service_returns_candles_for_charting():
    service = LiveSignalService(okx_client=FakeOkxClient(candles=make_candles()))

    candles = service.get_candles("ETH", "5m", limit=8)

    assert len(candles) == 8
    assert candles[0].time == 0
    assert candles[-1].close == 110


def test_live_signal_service_exposes_agent_mode():
    service = LiveSignalService(okx_client=FakeOkxClient(candles=make_candles()))

    assert service.agent_mode == "stub"
