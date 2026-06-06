from app.agent_client import AgentClient, build_agent_client_from_env
from app.binance_client import BinanceClient
from app.decision_pipeline import DecisionPipeline
from app.evidence_engine import build_evidence_packet
from app.history_service import HistoryService
from app.liquidation_monitor import RollingLiquidationStore
from app.market_signal_engine import ChartCandle, build_chart_candles, build_signal_from_candles
from app.models import AiHelpResponse
from app.news_feed import NewsFeed
from app.okx_client import OkxClient
from app.order_flow_collector import OrderFlowStore
from app.order_decision_engine import build_order_decision
from app.profile_config import get_profile_config
from app.repositories import InMemoryDecisionRepository
from app.signal_engine import Signal, get_signal
from app.simulation_engine import analyze_wrong_direction


class LiveSignalService:
    def __init__(
        self,
        okx_client: OkxClient | None = None,
        repository: InMemoryDecisionRepository | None = None,
        agent_client: AgentClient | None = None,
        news_feed: NewsFeed | None = None,
        binance_client: BinanceClient | None = None,
        liquidation_store: RollingLiquidationStore | None = None,
        order_flow_store: OrderFlowStore | None = None,
    ) -> None:
        self.okx_client = okx_client or OkxClient()
        self.binance_client = binance_client or BinanceClient()
        self.liquidation_store = liquidation_store or RollingLiquidationStore()
        self.order_flow_store = order_flow_store or OrderFlowStore()
        self.repository = repository or InMemoryDecisionRepository()
        self.agent_client = agent_client or build_agent_client_from_env()
        self.news_feed = news_feed or NewsFeed()
        self.pipeline = DecisionPipeline(repository=self.repository, agent_client=self.agent_client)
        self.history_service = HistoryService(
            self.repository,
            price_loader=lambda coin: self.okx_client.fetch_last_price(coin),
        )

    @property
    def agent_mode(self) -> str:
        return getattr(self.agent_client, "mode", "unknown")

    def get_signal(self, coin: str, timeframe: str, profile_id: str | None = None) -> Signal:
        try:
            profile = get_profile_config(profile_id)
            candles = self.okx_client.fetch_candles(coin, timeframe, limit=100)
            metrics = self.okx_client.fetch_contract_metrics(coin)
            order_book = self.okx_client.fetch_order_book_summary(coin)
            news = self.news_feed.get_items(coin, timeframe)
            signal = build_signal_from_candles(coin, timeframe, candles, metrics=metrics)
            external_markets = self._build_external_markets(coin)
            evidence = build_evidence_packet(coin, timeframe, candles, metrics, order_book, news, external_markets=external_markets)
            judgment_context = self._build_judgment_context(coin, timeframe, signal.direction, profile_id=profile.profile_id)
            multi_timeframe_context = self._build_multi_timeframe_context(coin, timeframe, signal.direction)
            judgment_context = judgment_context + multi_timeframe_context
            pipeline_result = self.pipeline.run_with_history_context(
                evidence,
                signal=signal,
                judgment_context=judgment_context,
                profile_id=profile.profile_id,
            )
            wrong_way_plan = self._build_wrong_way_plan(signal, evidence)
            order_plan = build_order_decision(
                signal,
                evidence,
                judgment_context,
                profile.risk,
            )
            order_plan_payload = order_plan.model_dump()
            order_plan_payload.update(
                {
                    "profile_id": profile.profile_id,
                    "simulation_only": profile.simulation_only,
                    "live_enabled": profile.live_enabled,
                }
            )
            reference_sources = self._build_reference_sources(evidence, judgment_context)
            market_brief = self._build_market_brief(evidence)
            return signal.model_copy(
                update={
                    "news_context": evidence.news_context,
                    "bull_case": pipeline_result.bull_summary,
                    "bear_case": pipeline_result.bear_summary,
                    "final_verdict": pipeline_result.final_direction,
                    "auditor_case": pipeline_result.auditor_summary,
                    "reference_sources": reference_sources,
                    "wrong_way_plan": wrong_way_plan,
                    "order_plan": order_plan_payload,
                    "market_brief": market_brief,
                }
            )
        except ValueError:
            raise
        except Exception:
            return get_signal(coin, timeframe)

    def _build_judgment_context(
        self,
        coin: str,
        timeframe: str,
        signal_direction: str,
        *,
        exact_only: bool = False,
        profile_id: str | None = None,
    ) -> list[str]:
        library = self.history_service.build_judgment_library(limit=200, profile_id=profile_id)
        relevant = [
            lesson
            for lesson in library.lessons
            if lesson.coin == coin and lesson.timeframe == timeframe and lesson.signal_direction == signal_direction
        ]
        if not relevant and not exact_only:
            relevant = [lesson for lesson in library.lessons if lesson.coin == coin and lesson.timeframe == timeframe]

        return [
            f"{lesson.review_status}：{lesson.lesson} 动作建议：{lesson.action_hint}"
            for lesson in relevant[:2]
        ]

    def _build_reference_sources(self, evidence, judgment_context: list[str]) -> list[str]:
        sources = [
            "SP参考逻辑：TradingAgents 多角色汇总（多头 / 空头 / 裁决）",
            "SP参考逻辑：Agency Agents 辩论式开单判断",
            "SP参考逻辑：OpenBB 式多源市场整合（当前落地为 OKX 行情 + 合约指标 + 新闻）",
            "SP参考逻辑：Polymarket Assistant 式指标整理（盘口 / 资金费率 / 持仓 / 成交额）",
            "SP参考逻辑：多周期一致性过滤",
            "SP参考来源：CoinDesk 行业新闻输入",
        ]
        if evidence.news_context and evidence.news_context != "暂无事件输入":
            sources.append(f"当前事件摘要：{evidence.news_context}")
        if evidence.external_market_context and evidence.external_market_context != "暂无外部市场参照":
            sources.append(f"SP参考逻辑：Binance Collector 式跨交易所参照：{evidence.external_market_context}")
        for lesson in judgment_context:
            sources.append(f"SP延伸能力：历史教训库 / 判断库：{lesson}")

        deduped: list[str] = []
        for source in sources:
            if source not in deduped:
                deduped.append(source)
        return deduped

    def _build_market_brief(self, evidence) -> dict:
        binance = evidence.external_markets.get("binance", {})
        return {
            "funding_rate": evidence.contract_metrics.funding_rate if evidence.contract_metrics else None,
            "funding_payer": _funding_payer(evidence.contract_metrics.funding_rate if evidence.contract_metrics else None),
            "okx_order_book_imbalance": evidence.order_book_imbalance,
            "binance_order_book_imbalance": binance.get("order_book_imbalance"),
            "long_short_ratio": binance.get("long_short_ratio"),
            "long_account": binance.get("long_account"),
            "short_account": binance.get("short_account"),
            "taker_buy_sell_ratio": binance.get("taker_buy_sell_ratio"),
            "order_flow_imbalance": binance.get("order_flow_imbalance"),
            "active_buy_notional_usd": binance.get("active_buy_notional_usd"),
            "active_sell_notional_usd": binance.get("active_sell_notional_usd"),
            "large_trade_count": binance.get("large_trade_count"),
            "large_buy_notional_usd": binance.get("large_buy_notional_usd"),
            "large_sell_notional_usd": binance.get("large_sell_notional_usd"),
            "largest_trade_usd": binance.get("largest_trade_usd"),
            "liquidation_pressure": binance.get("liquidation_pressure"),
            "long_liquidation_usd": binance.get("long_liquidation_usd"),
            "short_liquidation_usd": binance.get("short_liquidation_usd"),
            "largest_liquidation_usd": binance.get("largest_liquidation_usd"),
            "liquidation_event_count": binance.get("liquidation_event_count"),
        }

    def _build_external_markets(self, coin: str) -> dict[str, dict[str, float | None]]:
        try:
            metrics = self.binance_client.fetch_contract_metrics(coin)
            last_price = self.binance_client.fetch_last_price(coin)
            order_book = self.binance_client.fetch_order_book_summary(coin)
            long_short = self.binance_client.fetch_global_long_short_ratio(coin)
            taker_flow = self.binance_client.fetch_taker_buy_sell_volume(coin)
            order_flow = self.order_flow_store.get_summary(coin)
            if order_flow is None:
                order_flow = self.binance_client.fetch_order_flow_summary(coin, limit=100)
        except Exception:
            return {}

        liquidation = self.liquidation_store.summary(coin)

        return {
            "binance": {
                "last_price": last_price,
                "funding_rate": metrics.funding_rate,
                "open_interest": metrics.open_interest,
                "volume_24h": metrics.volume_24h,
                "order_book_imbalance": order_book.get("imbalance"),
                "bid_depth": order_book.get("bid_depth"),
                "ask_depth": order_book.get("ask_depth"),
                "long_short_ratio": long_short.long_short_ratio,
                "long_account": long_short.long_account,
                "short_account": long_short.short_account,
                "taker_buy_sell_ratio": taker_flow.buy_sell_ratio,
                "taker_buy_volume": taker_flow.buy_volume,
                "taker_sell_volume": taker_flow.sell_volume,
                "order_flow_imbalance": order_flow.imbalance,
                "active_buy_notional_usd": order_flow.active_buy_notional_usd,
                "active_sell_notional_usd": order_flow.active_sell_notional_usd,
                "large_trade_count": order_flow.large_trade_count,
                "large_buy_notional_usd": order_flow.large_buy_notional_usd,
                "large_sell_notional_usd": order_flow.large_sell_notional_usd,
                "largest_trade_usd": order_flow.largest_trade_usd,
                "order_flow_dominant_side": order_flow.dominant_side,
                "liquidation_pressure": liquidation.pressure,
                "long_liquidation_usd": liquidation.long_liquidation_usd,
                "short_liquidation_usd": liquidation.short_liquidation_usd,
                "total_liquidation_usd": liquidation.total_liquidation_usd,
                "largest_liquidation_usd": liquidation.largest_event_usd,
                "liquidation_event_count": liquidation.event_count,
                "liquidation_dominant_side": liquidation.dominant_side,
            }
        }

    def _build_multi_timeframe_context(self, coin: str, timeframe: str, signal_direction: str) -> list[str]:
        higher_timeframe = self._higher_timeframe_for(timeframe)
        if higher_timeframe == timeframe:
            return []

        higher_candles = self.okx_client.fetch_candles(coin, higher_timeframe, limit=80)
        higher_metrics = self.okx_client.fetch_contract_metrics(coin)
        higher_signal = build_signal_from_candles(coin, higher_timeframe, higher_candles, metrics=higher_metrics)

        if signal_direction == "观望" or higher_signal.direction == "观望":
            return [f"多周期参考：当前 {timeframe} 或更大周期 {higher_timeframe} 仍偏观望，先别强行放大单边观点。"]

        if signal_direction != higher_signal.direction:
            return [f"多周期冲突：当前 {timeframe} 是 {signal_direction}，但更大周期 {higher_timeframe} 是 {higher_signal.direction}。"]

        return [f"多周期共振：当前 {timeframe} 和更大周期 {higher_timeframe} 都支持 {signal_direction}。"]

    def get_candles(self, coin: str, timeframe: str, limit: int = 48) -> list[ChartCandle]:
        fallback_signal = get_signal(coin, timeframe)
        try:
            candles = self.okx_client.fetch_candles(coin, timeframe, limit=limit)
            return build_chart_candles(candles)
        except ValueError:
            raise
        except Exception:
            return self._build_fallback_chart(fallback_signal)

    def build_ai_help(
        self,
        *,
        coin: str,
        timeframe: str,
        side: str,
        capital: float,
        leverage: int,
        quantity: float,
        entry_price: float | None = None,
        stop_loss: float | None = None,
        take_profit: float | None = None,
    ) -> AiHelpResponse:
        normalized_coin = coin.upper()
        if side not in {"long", "short"}:
            raise ValueError("side 只支持 long 或 short")
        current_price = self.okx_client.fetch_last_price(normalized_coin)
        if current_price is None:
            raise ValueError("暂时拿不到当前价格，稍后再试")

        metrics = self.okx_client.fetch_contract_metrics(normalized_coin)
        order_book = self.okx_client.fetch_order_book_summary(normalized_coin)
        higher_timeframe = self._higher_timeframe_for(timeframe)
        higher_candles = self.okx_client.fetch_candles(normalized_coin, higher_timeframe, limit=80)
        higher_signal = build_signal_from_candles(normalized_coin, higher_timeframe, higher_candles, metrics=metrics)
        higher_bias = self._direction_to_bias(higher_signal.direction)

        effective_entry = entry_price or current_price
        effective_stop = stop_loss or self._default_stop_for_side(side, current_price)
        market = {
            "order_book_imbalance": order_book["imbalance"],
            "open_interest_change": 0.18 if metrics.open_interest > 0 else 0.0,
            "higher_timeframe_bias": higher_bias,
            "funding_rate": metrics.funding_rate,
        }
        position = {
            "side": side,
            "entry_price": effective_entry,
            "mark_price": current_price,
            "stop_loss": effective_stop,
            "capital": capital,
            "leverage": leverage,
            "quantity": quantity,
        }
        plan = analyze_wrong_direction(position, market)
        unrealized_pnl = self._quantity_pnl(side, quantity, effective_entry, current_price)
        unrealized_pnl_pct = round((unrealized_pnl / capital) * 100, 2) if capital else 0.0
        judgment_context = self._build_judgment_context(
            normalized_coin,
            timeframe,
            "偏多" if side == "long" else "偏空",
            exact_only=True,
        )
        judgment_warning = judgment_context[0] if judgment_context else None

        notes = list(plan["notes"])
        if judgment_warning:
            notes.append(f"历史提醒：{judgment_warning}")

        return AiHelpResponse(
            coin=normalized_coin,
            timeframe=timeframe,
            side=side,
            current_price=round(current_price, 4),
            entry_price=round(effective_entry, 4),
            quantity=quantity,
            capital=capital,
            leverage=leverage,
            coin_value_usd=round(quantity * current_price, 2),
            notional_usd=round(quantity * effective_entry, 2),
            unrealized_pnl_usd=round(unrealized_pnl, 2),
            unrealized_pnl_pct=unrealized_pnl_pct,
            max_stop_loss=effective_stop,
            target_price=take_profit,
            risk_level=str(plan["risk_level"]),
            action=str(plan["action"]),
            higher_timeframe=higher_timeframe,
            higher_timeframe_bias=higher_bias,
            judgment_warning=judgment_warning,
            reasons=list(plan["reasons"]),
            notes=notes,
        )

    def _build_fallback_chart(self, signal: Signal) -> list[ChartCandle]:
        try:
            base_price = float(signal.price.replace(",", ""))
        except ValueError:
            base_price = 100.0

        drift = 0.004 if signal.direction == "偏多" else -0.004 if signal.direction == "偏空" else 0.001
        candles: list[ChartCandle] = []
        current = base_price * (1 - drift * 8)

        for index in range(18):
            close = current * (1 + drift / 2)
            high = max(current, close) * 1.002
            low = min(current, close) * 0.998
            candles.append(
                ChartCandle(
                    time=1_710_000_000 + index * 300,
                    open=round(current, 5),
                    high=round(high, 5),
                    low=round(low, 5),
                    close=round(close, 5),
                )
            )
            current = close

        return candles

    def _build_wrong_way_plan(self, signal: Signal, evidence) -> dict[str, str | list[str]] | None:
        entry_price = self._parse_first_number(signal.entry) or self._parse_first_number(signal.price)
        stop_loss = self._parse_first_number(signal.stop)
        mark_price = self._parse_first_number(signal.price)
        if entry_price is None or stop_loss is None or mark_price is None:
            return None

        side = "long" if signal.direction == "偏多" else "short" if signal.direction == "偏空" else "flat"
        if side == "flat":
            return None

        market = {
            "order_book_imbalance": evidence.order_book_imbalance,
            "open_interest_change": 0.18 if evidence.contract_metrics and evidence.contract_metrics.open_interest else 0.0,
            "higher_timeframe_bias": evidence.market_bias,
        }
        position = {
            "side": side,
            "entry_price": entry_price,
            "mark_price": mark_price,
            "stop_loss": stop_loss,
            "capital": 200,
            "leverage": 10,
        }
        return analyze_wrong_direction(position, market)

    def _parse_first_number(self, value: str) -> float | None:
        digits = []
        current = []
        for char in value:
            if char.isdigit() or char in {".", ","}:
                current.append(char)
            elif current:
                digits.append("".join(current))
                current = []
        if current:
            digits.append("".join(current))
        if not digits:
            return None
        try:
            return float(digits[0].replace(",", ""))
        except ValueError:
            return None

    def _higher_timeframe_for(self, timeframe: str) -> str:
        mapping = {
            "1m": "15m",
            "5m": "1h",
            "15m": "1h",
            "30m": "4h",
            "1h": "4h",
            "4h": "1d",
            "1d": "1d",
        }
        return mapping.get(timeframe, "1h")

    def _direction_to_bias(self, direction: str) -> str:
        if direction == "偏多":
            return "bullish"
        if direction == "偏空":
            return "bearish"
        return "neutral"

    def _default_stop_for_side(self, side: str, current_price: float) -> float:
        if side == "short":
            return round(current_price * 1.012, 4)
        return round(current_price * 0.988, 4)

    def _quantity_pnl(self, side: str, quantity: float, entry_price: float, current_price: float) -> float:
        move = current_price - entry_price
        if side == "short":
            move *= -1
        return quantity * move


def _funding_payer(funding_rate: float | None) -> str:
    if funding_rate is None:
        return "unknown"
    if funding_rate > 0:
        return "longs_pay_shorts"
    if funding_rate < 0:
        return "shorts_pay_longs"
    return "none"
