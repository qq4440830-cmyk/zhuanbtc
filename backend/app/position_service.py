from collections.abc import Callable

from app.models import PositionReport, SimulatedPosition, SimulatedPositionCreate
from app.profile_config import get_profile_config
from app.signal_engine import Signal
from app.simulation_engine import evaluate_position


class PositionService:
    def __init__(self, repository, price_loader: Callable[[str], float | None] | None = None) -> None:
        self.repository = repository
        self.price_loader = price_loader

    def create_from_snapshot(self, snapshot_id: int, capital: float, leverage: int, profile_id: str = "rui") -> SimulatedPosition:
        profile = get_profile_config(profile_id)
        snapshot = self.repository.get_snapshot(snapshot_id)
        if snapshot is None:
            raise ValueError("找不到对应的历史判断快照")

        payload = snapshot.payload
        if payload.profile_id != profile.profile_id:
            raise ValueError("这个历史判断不属于当前用户，不能创建模拟仓位")

        if payload.signal_direction == "偏多":
            side = "long"
            entry_price = payload.entry_low or payload.signal_price
        elif payload.signal_direction == "偏空":
            side = "short"
            entry_price = payload.entry_high or payload.signal_price
        else:
            raise ValueError("当前快照没有明确方向，不能创建模拟仓位")

        if payload.stop_loss is None or payload.target_price is None:
            raise ValueError("当前快照缺少止损或止盈参数，不能创建模拟仓位")

        return self.repository.create_position(
            SimulatedPositionCreate(
                snapshot_id=snapshot_id,
                coin=payload.coin,
                side=side,
                capital=capital,
                leverage=leverage,
                entry_price=entry_price,
                stop_loss=payload.stop_loss,
                take_profit=payload.target_price,
                profile_id=profile.profile_id,
            )
        )

    def create_from_signal_plan(self, signal: Signal, profile_id: str = "rui") -> SimulatedPosition:
        order_plan = signal.order_plan or {}
        permission = order_plan.get("permission")
        if permission not in {"trial", "standard", "strong"}:
            raise ValueError("当前开单计划未通过风险许可，不能创建模拟仓位")

        side = order_plan.get("side")
        if side not in {"long", "short"}:
            raise ValueError("当前开单计划没有明确多空方向，不能创建模拟仓位")

        position = order_plan.get("position")
        if not position:
            raise ValueError("当前开单计划缺少仓位参数，不能创建模拟仓位")

        entry_price = order_plan.get("entry_price")
        stop_loss = order_plan.get("stop_loss")
        take_profit_plan = order_plan.get("take_profit_plan") or []
        take_profit = take_profit_plan[0].get("price") if take_profit_plan else None
        if entry_price is None or stop_loss is None or take_profit is None:
            raise ValueError("当前开单计划缺少入场、止损或止盈参数，不能创建模拟仓位")

        profile = get_profile_config(profile_id)
        snapshot = self.repository.create_snapshot(
            _snapshot_payload_from_signal(signal, profile.profile_id)
        )
        return self.repository.create_position(
            SimulatedPositionCreate(
                snapshot_id=snapshot.id,
                coin=signal.coin,
                side=side,
                capital=profile.risk.account_capital,
                leverage=int(position.get("leverage") or profile.risk.max_leverage),
                entry_price=float(entry_price),
                stop_loss=float(stop_loss),
                take_profit=float(take_profit),
                profile_id=profile.profile_id,
            )
        )

    def list_reports(self, limit: int = 20, profile_id: str | None = None) -> list[PositionReport]:
        positions = self.repository.list_positions()
        if profile_id:
            positions = [position for position in positions if position.payload.profile_id == profile_id]
        positions = positions[:limit]
        price_cache: dict[str, float | None] = {}
        reports: list[PositionReport] = []

        for position in positions:
            payload = position.payload
            snapshot = self.repository.get_snapshot(payload.snapshot_id)
            bull_summary = snapshot.payload.bull_summary if snapshot else ""
            bear_summary = snapshot.payload.bear_summary if snapshot else ""
            adjudicator_summary = snapshot.payload.adjudicator_summary if snapshot else ""
            if self.price_loader:
                if payload.coin not in price_cache:
                    price_cache[payload.coin] = self.price_loader(payload.coin)
                current_price = price_cache[payload.coin]
            else:
                current_price = None

            if current_price is None:
                reports.append(
                    PositionReport(
                        position_id=position.id,
                        snapshot_id=payload.snapshot_id,
                        coin=payload.coin,
                        profile_id=payload.profile_id,
                        side=payload.side,
                        capital=payload.capital,
                        leverage=payload.leverage,
                        entry_price=payload.entry_price,
                        stop_loss=payload.stop_loss,
                        take_profit=payload.take_profit,
                        status="缺少现价",
                        bull_summary=bull_summary,
                        bear_summary=bear_summary,
                        adjudicator_summary=adjudicator_summary,
                        review_note=self._position_review_note(
                            status="缺少现价",
                            side=payload.side,
                            bull_summary=bull_summary,
                            bear_summary=bear_summary,
                            adjudicator_summary=adjudicator_summary,
                        ),
                    )
                )
                continue

            evaluation = evaluate_position(
                side=payload.side,
                capital=payload.capital,
                leverage=payload.leverage,
                entry_price=payload.entry_price,
                mark_price=current_price,
            )
            reports.append(
                PositionReport(
                    position_id=position.id,
                    snapshot_id=payload.snapshot_id,
                    coin=payload.coin,
                    profile_id=payload.profile_id,
                    side=payload.side,
                    capital=payload.capital,
                    leverage=payload.leverage,
                    entry_price=payload.entry_price,
                    current_price=round(current_price, 4),
                    stop_loss=payload.stop_loss,
                    take_profit=payload.take_profit,
                    pnl_usd=round(float(evaluation["pnl_usd"]), 2),
                    pnl_pct=round(float(evaluation["pnl_pct"]), 2),
                    status=str(evaluation["status"]),
                    bull_summary=bull_summary,
                    bear_summary=bear_summary,
                    adjudicator_summary=adjudicator_summary,
                    review_note=self._position_review_note(
                        status=str(evaluation["status"]),
                        side=payload.side,
                        bull_summary=bull_summary,
                        bear_summary=bear_summary,
                        adjudicator_summary=adjudicator_summary,
                    ),
                )
            )

        return reports

    def _position_review_note(
        self,
        *,
        status: str,
        side: str,
        bull_summary: str,
        bear_summary: str,
        adjudicator_summary: str,
    ) -> str:
        direction_label = "开多" if side == "long" else "开空" if side == "short" else side
        if "亏" in status:
            return (
                f"当前{direction_label}处于亏损，先复盘当时开单理由。"
                f"多头理由：{bull_summary or '未记录'}；空头反驳：{bear_summary or '未记录'}；"
                f"裁决依据：{adjudicator_summary or '未记录'}。同类信号后续需要降低仓位或提高开单门槛。"
            )
        if "盈" in status:
            return f"当前{direction_label}处于盈利，保留当时理由作为正样本，但仍需按止盈计划分批执行。"
        return f"当前{direction_label}暂无明确盈亏结论，继续观察当时理由是否被市场验证。"


def _snapshot_payload_from_signal(signal: Signal, profile_id: str = "rui"):
    from app.models import DecisionSnapshotCreate

    entry_values = _numbers(signal.entry)
    return DecisionSnapshotCreate(
        profile_id=profile_id,
        coin=signal.coin,
        timeframe=signal.timeframe,
        direction=signal.final_verdict or signal.action,
        confidence=signal.confidence,
        bull_summary=signal.bull_case or "当前信号未返回多头摘要",
        bear_summary=signal.bear_case or "当前信号未返回空头摘要",
        adjudicator_summary=signal.final_verdict or "当前信号未返回裁决摘要",
        signal_direction=signal.direction,
        signal_price=_numbers(signal.price)[0] if _numbers(signal.price) else 0.0,
        entry_low=entry_values[0] if entry_values else None,
        entry_high=entry_values[1] if len(entry_values) > 1 else entry_values[0] if entry_values else None,
        stop_loss=_numbers(signal.stop)[0] if _numbers(signal.stop) else None,
        target_price=_numbers(signal.target)[0] if _numbers(signal.target) else None,
    )


def _numbers(value: str) -> list[float]:
    matches: list[str] = []
    current: list[str] = []
    for char in value:
        if char.isdigit() or char in {".", ","}:
            current.append(char)
        elif current:
            matches.append("".join(current))
            current = []
    if current:
        matches.append("".join(current))

    parsed: list[float] = []
    for item in matches:
        try:
            parsed.append(float(item.replace(",", "")))
        except ValueError:
            continue
    return parsed
