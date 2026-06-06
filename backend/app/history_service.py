from collections.abc import Callable

from app.models import (
    DecisionSnapshot,
    DirectionBreakdown,
    JudgmentLesson,
    JudgmentLibrary,
    HistoryPerformance,
    HistoryPerformanceItem,
    HistorySummary,
)
from app.profile_config import get_profile_config


class HistoryService:
    BASE_CAPITAL_USD = 100.0

    def __init__(self, repository, price_loader: Callable[[str], float | None] | None = None) -> None:
        self.repository = repository
        self.price_loader = price_loader

    def list_snapshots(self, limit: int = 20, profile_id: str | None = None) -> list[DecisionSnapshot]:
        return self._tracked_snapshots(profile_id=profile_id)[:limit]

    def build_summary(self, profile_id: str | None = None) -> HistorySummary:
        snapshots = self._tracked_snapshots(profile_id=profile_id)
        normalized_profile_id = self._normalized_profile_id(profile_id)
        if not snapshots:
            return HistorySummary(
                profile_id=normalized_profile_id,
                total_snapshots=0,
                average_confidence=0.0,
                average_confidence_by_coin={},
                direction_breakdown=DirectionBreakdown(),
            )

        total_confidence = sum(snapshot.payload.confidence for snapshot in snapshots)
        by_coin: dict[str, list[int]] = {}
        breakdown = DirectionBreakdown()

        for snapshot in snapshots:
            payload = snapshot.payload
            by_coin.setdefault(payload.coin, []).append(payload.confidence)
            self._count_direction(payload.direction, breakdown)

        latest = snapshots[0].payload

        return HistorySummary(
            profile_id=normalized_profile_id,
            total_snapshots=len(snapshots),
            average_confidence=round(total_confidence / len(snapshots), 2),
            average_confidence_by_coin={
                coin: round(sum(confidences) / len(confidences), 2)
                for coin, confidences in by_coin.items()
            },
            direction_breakdown=breakdown,
            latest_coin=latest.coin,
            latest_timeframe=latest.timeframe,
            latest_direction=latest.direction,
        )

    def build_performance(self, limit: int = 20, profile_id: str | None = None) -> HistoryPerformance:
        snapshots = self._tracked_snapshots(profile_id=profile_id)[:limit]
        normalized_profile_id = self._normalized_profile_id(profile_id)
        items: list[HistoryPerformanceItem] = []
        evaluable_moves: list[float] = []
        winning = 0
        losing = 0
        target_hits = 0
        stop_hits = 0
        open_signals = 0
        settled_snapshots = 0
        unresolved_snapshots = 0
        price_cache: dict[str, float | None] = {}

        for snapshot in snapshots:
            payload = snapshot.payload
            if payload.signal_direction not in {"偏多", "偏空"}:
                items.append(
                    HistoryPerformanceItem(
                        snapshot_id=snapshot.id,
                        profile_id=payload.profile_id,
                        coin=payload.coin,
                        timeframe=payload.timeframe,
                        created_at=snapshot.created_at,
                        final_verdict=payload.direction,
                        bull_summary=payload.bull_summary,
                        bear_summary=payload.bear_summary,
                        adjudicator_summary=payload.adjudicator_summary,
                        signal_direction=payload.signal_direction,
                        signal_price=payload.signal_price,
                        entry_price=payload.signal_price,
                        entry_low=payload.entry_low,
                        entry_high=payload.entry_high,
                        stop_loss=payload.stop_loss,
                        take_profit=payload.target_price,
                        status="观望信号",
                        outcome="未开方向",
                        current_pnl_usd_100=None,
                        review_note="未开方向，仅记录当时观察理由，不进入亏损复盘。",
                    )
                )
                continue

            if self.price_loader:
                if payload.coin not in price_cache:
                    price_cache[payload.coin] = self.price_loader(payload.coin)
                reference_price = price_cache[payload.coin]
            else:
                reference_price = None
            if reference_price is None or payload.signal_price <= 0:
                items.append(
                    HistoryPerformanceItem(
                        snapshot_id=snapshot.id,
                        profile_id=payload.profile_id,
                        coin=payload.coin,
                        timeframe=payload.timeframe,
                        created_at=snapshot.created_at,
                        final_verdict=payload.direction,
                        bull_summary=payload.bull_summary,
                        bear_summary=payload.bear_summary,
                        adjudicator_summary=payload.adjudicator_summary,
                        signal_direction=payload.signal_direction,
                        signal_price=payload.signal_price,
                        entry_price=payload.signal_price,
                        entry_low=payload.entry_low,
                        entry_high=payload.entry_high,
                        stop_loss=payload.stop_loss,
                        take_profit=payload.target_price,
                        status="缺少参考价",
                        outcome="缺少参考价",
                        current_pnl_usd_100=None,
                        review_note="缺少参考价，暂时不能判断这次开单理由是否有效。",
                    )
                )
                continue

            move_pct = ((reference_price - payload.signal_price) / payload.signal_price) * 100
            if payload.signal_direction == "偏空":
                move_pct *= -1

            move_pct = round(move_pct, 2)
            outcome = self._build_outcome(payload.signal_direction, reference_price, payload.stop_loss, payload.target_price)
            if outcome == "已到止盈":
                target_hits += 1
                settled_snapshots += 1
                status = "盈利中"
                settlement_state = "已结算"
            elif outcome == "已到止损":
                stop_hits += 1
                settled_snapshots += 1
                status = "亏损中"
                settlement_state = "已结算"
            else:
                open_signals += 1
                unresolved_snapshots += 1
                status = "盈利中" if move_pct > 0 else "亏损中" if move_pct < 0 else "持平"
                settlement_state = "未结算"
            if move_pct > 0:
                winning += 1
            elif move_pct < 0:
                losing += 1
            evaluable_moves.append(move_pct)
            target_distance_pct = self._distance_pct(reference_price, payload.target_price, payload.signal_direction, toward="target")
            stop_distance_pct = self._distance_pct(reference_price, payload.stop_loss, payload.signal_direction, toward="stop")
            projected_profit_usd_100 = self._projected_pnl_for_base_capital(payload.signal_price, payload.target_price, payload.signal_direction)
            projected_loss_usd_100 = self._projected_pnl_for_base_capital(payload.signal_price, payload.stop_loss, payload.signal_direction)
            risk_reward_ratio = self._risk_reward_ratio(projected_profit_usd_100, projected_loss_usd_100)
            settled_pnl_usd_100 = self._settled_pnl(outcome, projected_profit_usd_100, projected_loss_usd_100)
            review_note = self._review_note(
                outcome=outcome,
                signal_direction=payload.signal_direction,
                bull_summary=payload.bull_summary,
                bear_summary=payload.bear_summary,
                adjudicator_summary=payload.adjudicator_summary,
            )
            items.append(
                HistoryPerformanceItem(
                    snapshot_id=snapshot.id,
                    profile_id=payload.profile_id,
                    coin=payload.coin,
                    timeframe=payload.timeframe,
                    created_at=snapshot.created_at,
                    final_verdict=payload.direction,
                    bull_summary=payload.bull_summary,
                    bear_summary=payload.bear_summary,
                    adjudicator_summary=payload.adjudicator_summary,
                    signal_direction=payload.signal_direction,
                    signal_price=payload.signal_price,
                    entry_price=payload.signal_price,
                    entry_low=payload.entry_low,
                    entry_high=payload.entry_high,
                    stop_loss=payload.stop_loss,
                    take_profit=payload.target_price,
                    reference_price=round(reference_price, 4),
                    move_pct=move_pct,
                    status=status,
                    outcome=outcome,
                    target_distance_pct=target_distance_pct,
                    stop_distance_pct=stop_distance_pct,
                    current_pnl_usd_100=round(self.BASE_CAPITAL_USD * move_pct / 100, 2),
                    projected_profit_usd_100=projected_profit_usd_100,
                    projected_loss_usd_100=projected_loss_usd_100,
                    risk_reward_ratio=risk_reward_ratio,
                    settlement_state=settlement_state,
                    settled_pnl_usd_100=settled_pnl_usd_100,
                    review_note=review_note,
                )
            )

        evaluable = len(evaluable_moves)
        settled_win_rate = round((target_hits / settled_snapshots) * 100, 2) if settled_snapshots else 0.0
        return HistoryPerformance(
            profile_id=normalized_profile_id,
            total_snapshots=len(snapshots),
            base_capital_usd=self.BASE_CAPITAL_USD,
            evaluable_snapshots=evaluable,
            winning_snapshots=winning,
            losing_snapshots=losing,
            target_hits=target_hits,
            stop_hits=stop_hits,
            open_signals=open_signals,
            settled_snapshots=settled_snapshots,
            unresolved_snapshots=unresolved_snapshots,
            settled_win_rate=settled_win_rate,
            win_rate=round((winning / evaluable) * 100, 2) if evaluable else 0.0,
            average_move_pct=round(sum(evaluable_moves) / evaluable, 2) if evaluable else 0.0,
            items=items,
        )

    def build_judgment_library(self, limit: int = 200, profile_id: str | None = None) -> JudgmentLibrary:
        performance = self.build_performance(limit=limit, profile_id=profile_id)
        grouped: dict[tuple[str, str, str], list[HistoryPerformanceItem]] = {}

        for item in performance.items:
            key = (item.coin, item.timeframe, item.signal_direction)
            grouped.setdefault(key, []).append(item)

        lessons: list[JudgmentLesson] = []

        for (coin, timeframe, signal_direction), items in grouped.items():
            if signal_direction not in {"偏多", "偏空"}:
                continue

            settled_items = [item for item in items if item.settlement_state == "已结算"]
            target_hits = sum(1 for item in settled_items if item.outcome == "已到止盈")
            stop_hits = sum(1 for item in settled_items if item.outcome == "已到止损")
            settled_signals = len(settled_items)
            hit_rate = round((target_hits / settled_signals) * 100, 2) if settled_signals else 0.0

            review_status, lesson, action_hint = self._lesson_for_group(
                coin=coin,
                timeframe=timeframe,
                signal_direction=signal_direction,
                total_signals=len(items),
                settled_signals=settled_signals,
                target_hits=target_hits,
                stop_hits=stop_hits,
                hit_rate=hit_rate,
            )

            lessons.append(
                JudgmentLesson(
                    coin=coin,
                    timeframe=timeframe,
                    signal_direction=signal_direction,
                    total_signals=len(items),
                    settled_signals=settled_signals,
                    target_hits=target_hits,
                    stop_hits=stop_hits,
                    hit_rate=hit_rate,
                    review_status=review_status,
                    lesson=lesson,
                    action_hint=action_hint,
                )
            )

        lessons.sort(key=lambda item: (item.review_status != "优先复盘", item.hit_rate, -item.stop_hits, -item.total_signals))

        low_hit_rate_groups = sum(1 for item in lessons if item.review_status == "优先复盘")
        return JudgmentLibrary(
            profile_id=performance.profile_id,
            total_groups=len(lessons),
            low_hit_rate_groups=low_hit_rate_groups,
            needs_data_review=low_hit_rate_groups > 0,
            needs_model_review=low_hit_rate_groups > 0,
            lessons=lessons,
        )

    def _tracked_snapshots(self, profile_id: str | None = None) -> list[DecisionSnapshot]:
        normalized_profile_id = self._normalized_profile_id(profile_id)
        snapshots = [
            snapshot
            for snapshot in self.repository.list_snapshots()
            if snapshot.payload.timeframe != "1m"
        ]
        if normalized_profile_id:
            snapshots = [snapshot for snapshot in snapshots if snapshot.payload.profile_id == normalized_profile_id]
        return snapshots

    def _normalized_profile_id(self, profile_id: str | None) -> str | None:
        if profile_id is None:
            return None
        return get_profile_config(profile_id).profile_id

    def _build_outcome(
        self,
        signal_direction: str,
        reference_price: float,
        stop_loss: float | None,
        target_price: float | None,
    ) -> str:
        if signal_direction == "偏多":
            if target_price is not None and reference_price >= target_price:
                return "已到止盈"
            if stop_loss is not None and reference_price <= stop_loss:
                return "已到止损"
        elif signal_direction == "偏空":
            if target_price is not None and reference_price <= target_price:
                return "已到止盈"
            if stop_loss is not None and reference_price >= stop_loss:
                return "已到止损"
        return "进行中"

    def _distance_pct(
        self,
        reference_price: float,
        boundary_price: float | None,
        signal_direction: str,
        toward: str,
    ) -> float | None:
        if boundary_price is None or reference_price <= 0:
            return None

        if signal_direction == "偏多":
            raw = ((boundary_price - reference_price) / reference_price) * 100
        elif signal_direction == "偏空":
            raw = ((reference_price - boundary_price) / reference_price) * 100
        else:
            return None

        if toward == "stop":
            raw *= -1
        return round(raw, 2)

    def _projected_pnl_for_base_capital(
        self,
        signal_price: float,
        boundary_price: float | None,
        signal_direction: str,
    ) -> float | None:
        if boundary_price is None or signal_price <= 0:
            return None

        move_pct = ((boundary_price - signal_price) / signal_price) * 100
        if signal_direction == "偏空":
            move_pct *= -1

        return round(self.BASE_CAPITAL_USD * move_pct / 100, 2)

    def _risk_reward_ratio(self, projected_profit_usd_100: float | None, projected_loss_usd_100: float | None) -> float | None:
        if projected_profit_usd_100 is None or projected_loss_usd_100 is None or projected_loss_usd_100 == 0:
            return None
        return round(abs(projected_profit_usd_100 / projected_loss_usd_100), 2)

    def _settled_pnl(self, outcome: str, projected_profit_usd_100: float | None, projected_loss_usd_100: float | None) -> float | None:
        if outcome == "已到止盈":
            return projected_profit_usd_100
        if outcome == "已到止损":
            return projected_loss_usd_100
        return None

    def _review_note(
        self,
        *,
        outcome: str,
        signal_direction: str,
        bull_summary: str,
        bear_summary: str,
        adjudicator_summary: str,
    ) -> str:
        direction_label = "做多" if signal_direction == "偏多" else "做空" if signal_direction == "偏空" else "观望"
        if outcome == "已到止损":
            return (
                f"亏损复盘：这次{direction_label}已经触发止损，必须回看开单理由。"
                f"当时多头理由：{bull_summary or '无'}；空头反驳：{bear_summary or '无'}；"
                f"裁决依据：{adjudicator_summary or '无'}。后续同类信号要提高门槛，避免重复犯错。"
            )
        if outcome == "已到止盈":
            return f"盈利复盘：这次{direction_label}已经触发止盈，可保留当时理由作为有效样本。"
        return f"进行中复盘：这次{direction_label}尚未结算，继续观察当时理由是否被市场验证。"

    def _lesson_for_group(
        self,
        *,
        coin: str,
        timeframe: str,
        signal_direction: str,
        total_signals: int,
        settled_signals: int,
        target_hits: int,
        stop_hits: int,
        hit_rate: float,
    ) -> tuple[str, str, str]:
        direction_label = "做多" if signal_direction == "偏多" else "做空"

        if settled_signals < 2:
            return (
                "继续积累",
                f"{coin} {timeframe} 的 {direction_label}样本还不够，暂时先积累更多教训，不急着下结论。",
                "继续收集样本，同时保留当前止损纪律。",
            )

        if hit_rate < 40 or stop_hits > target_hits:
            return (
                "优先复盘",
                f"{coin} {timeframe} 的 {direction_label}近期止损偏多，说明数据采集链路或 AI 判断逻辑可能存在偏差，不能继续机械重复同类判断。",
                "优先检查新闻、盘口、持仓和趋势证据是否缺失，再提高这个组合的开单门槛。",
            )

        if hit_rate < 60:
            return (
                "谨慎使用",
                f"{coin} {timeframe} 的 {direction_label}有一定命中，但稳定性还不够，适合轻仓或等待更完整证据后再出手。",
                "保留这个判断方向，但增加风控过滤和更严格的入场确认。",
            )

        return (
            "可继续跟踪",
            f"{coin} {timeframe} 的 {direction_label}近期表现相对稳定，可以继续跟踪，但仍要持续吸收新的历史教训。",
            "继续记录成功和失败原因，让后续判断越来越像自己的经验库。",
        )

    def _count_direction(self, direction: str, breakdown: DirectionBreakdown) -> None:
        if direction == "偏多":
            breakdown.long += 1
        elif direction == "偏空":
            breakdown.short += 1
        elif direction == "观望":
            breakdown.wait += 1
        elif direction == "建议手动下单":
            breakdown.manual += 1
        elif direction == "禁止下单":
            breakdown.blocked += 1
        elif direction == "继续观察":
            breakdown.observe += 1
