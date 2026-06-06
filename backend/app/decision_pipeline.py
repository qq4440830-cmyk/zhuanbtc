from pydantic import BaseModel

from app.agent_client import AgentClient
from app.evidence_engine import EvidencePacket
from app.models import DecisionSnapshotCreate
from app.repositories import InMemoryDecisionRepository
from app.signal_engine import Signal


class PipelineResult(BaseModel):
    final_direction: str
    confidence: int
    bull_summary: str
    bear_summary: str
    adjudicator_summary: str
    auditor_summary: str = ""


class DecisionPipeline:
    def __init__(
        self,
        repository: InMemoryDecisionRepository,
        agent_client: AgentClient,
    ) -> None:
        self.repository = repository
        self.agent_client = agent_client

    def run(self, evidence: EvidencePacket, signal: Signal | None = None, profile_id: str = "rui") -> PipelineResult:
        return self._run_internal(evidence=evidence, signal=signal, judgment_context=None, profile_id=profile_id)

    def _run_internal(
        self,
        *,
        evidence: EvidencePacket,
        signal: Signal | None,
        judgment_context: list[str] | None,
        profile_id: str,
    ) -> PipelineResult:
        bull = self.agent_client.run_role("bull", evidence, judgment_context)
        bear = self.agent_client.run_role("bear", evidence, judgment_context)
        adjudicator = self.agent_client.run_role("adjudicator", evidence, judgment_context)
        auditor = self.agent_client.run_role("auditor", evidence, judgment_context)

        final_direction = self._initial_direction_from_evidence(evidence.market_bias)
        if adjudicator.action in {"建议手动下单", "继续观察", "禁止下单"}:
            final_direction = adjudicator.action
        final_direction, audit_note = self._apply_auditor_review(final_direction, auditor.action)

        signal_price = self._parse_first_number(signal.price) if signal else self._latest_close(evidence)
        entry_low, entry_high = self._parse_range(signal.entry) if signal else (None, None)
        stop_loss = self._parse_first_number(signal.stop) if signal else None
        target_price = self._parse_first_number(signal.target) if signal else None
        final_direction, adjudicator_summary = self._apply_guardrails(
            final_direction=final_direction,
            adjudicator_summary=f"{adjudicator.summary} {audit_note}".strip(),
            signal=signal,
            stop_loss=stop_loss,
            target_price=target_price,
            judgment_context=judgment_context or [],
        )

        if evidence.timeframe != "1m":
            self.repository.create_snapshot(
                DecisionSnapshotCreate(
                    profile_id=profile_id,
                    coin=evidence.coin,
                    timeframe=evidence.timeframe,
                    direction=final_direction,
                    confidence=adjudicator.confidence,
                    bull_summary=bull.summary,
                    bear_summary=bear.summary,
                    adjudicator_summary=adjudicator_summary,
                    signal_direction=signal.direction if signal else "观望",
                    signal_price=signal_price,
                    entry_low=entry_low,
                    entry_high=entry_high,
                    stop_loss=stop_loss,
                    target_price=target_price,
                )
            )

        return PipelineResult(
            final_direction=final_direction,
            confidence=adjudicator.confidence,
            bull_summary=bull.summary,
            bear_summary=bear.summary,
            adjudicator_summary=adjudicator_summary,
            auditor_summary=auditor.summary,
        )

    def run_with_history_context(
        self,
        evidence: EvidencePacket,
        signal: Signal | None = None,
        judgment_context: list[str] | None = None,
        profile_id: str = "rui",
    ) -> PipelineResult:
        return self._run_internal(evidence=evidence, signal=signal, judgment_context=judgment_context, profile_id=profile_id)

    def _initial_direction_from_evidence(self, market_bias: str) -> str:
        if market_bias == "bullish":
            return "建议手动下单"
        if market_bias == "bearish":
            return "禁止下单"
        return "继续观察"

    def _apply_auditor_review(self, final_direction: str, auditor_action: str | None) -> tuple[str, str]:
        if auditor_action not in {"建议手动下单", "继续观察", "禁止下单"}:
            return final_direction, ""
        if final_direction == "建议手动下单" and auditor_action in {"继续观察", "禁止下单"}:
            return auditor_action, f"执行前复核：复核智能体将裁决降级为 {auditor_action}。"
        if final_direction == "继续观察" and auditor_action == "禁止下单":
            return "禁止下单", "执行前复核：复核智能体将观察信号降级为禁止下单。"
        if final_direction in {"继续观察", "禁止下单"} and auditor_action == "建议手动下单":
            return final_direction, "执行前复核：复核智能体不能把更保守裁决升级为放行。"
        return final_direction, ""

    def _apply_guardrails(
        self,
        final_direction: str,
        adjudicator_summary: str,
        signal: Signal | None,
        stop_loss: float | None,
        target_price: float | None,
        judgment_context: list[str],
    ) -> tuple[str, str]:
        if signal is None:
            return final_direction, adjudicator_summary

        note: str | None = None
        guarded_direction = final_direction

        if signal.direction == "观望":
            guarded_direction = "继续观察"
            note = "当前信号本身偏观望，风控不放行执行。"
        elif signal.confidence < 60:
            guarded_direction = "继续观察"
            note = "当前信号置信度偏低，风控要求继续观察。"
        elif signal.risk == "高":
            guarded_direction = "禁止下单"
            note = "当前波动和风险过高，风控禁止下单。"
        elif stop_loss is None or target_price is None:
            guarded_direction = "继续观察"
            note = "当前信号缺少完整止损或止盈，风控要求继续观察。"
        elif any("多周期冲突" in item for item in judgment_context):
            guarded_direction = "继续观察"
            note = "短周期方向和更大周期不一致，风控要求等多周期重新站到一边。"
        elif any("优先复盘" in item for item in judgment_context):
            guarded_direction = "继续观察"
            note = "历史教训库提示当前组合近期错误偏多，风控要求优先复盘，先别重复犯错。"

        if note:
            return guarded_direction, f"{adjudicator_summary} 风控补充：{note}"

        return guarded_direction, adjudicator_summary

    def _latest_close(self, evidence: EvidencePacket) -> float:
        return evidence.candles[-1].close

    def _parse_range(self, value: str) -> tuple[float | None, float | None]:
        numbers = self._extract_numbers(value)
        if not numbers:
            return (None, None)
        if len(numbers) == 1:
            return (numbers[0], numbers[0])
        return (numbers[0], numbers[1])

    def _parse_first_number(self, value: str) -> float | None:
        numbers = self._extract_numbers(value)
        return numbers[0] if numbers else None

    def _extract_numbers(self, value: str) -> list[float]:
        numbers: list[str] = []
        current: list[str] = []
        for char in value:
            if char.isdigit() or char in {".", ","}:
                current.append(char)
            elif current:
                numbers.append("".join(current))
                current = []
        if current:
            numbers.append("".join(current))

        parsed: list[float] = []
        for item in numbers:
            try:
                parsed.append(float(item.replace(",", "")))
            except ValueError:
                continue
        return parsed
