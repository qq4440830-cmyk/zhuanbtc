import json
import os
from typing import Protocol

import httpx

from app.agent_schemas import RoleDecision
from app.evidence_engine import EvidencePacket


class AgentClient(Protocol):
    def run_role(self, role: str, evidence: EvidencePacket, lessons_context: list[str] | None = None) -> RoleDecision: ...


class StubAgentClient:
    mode = "stub"

    def run_role(self, role: str, evidence: EvidencePacket, lessons_context: list[str] | None = None) -> RoleDecision:
        if role == "bull":
            return self._build_bull_case(evidence, lessons_context or [])
        if role == "bear":
            return self._build_bear_case(evidence, lessons_context or [])
        if role == "adjudicator":
            return self._build_adjudicator_case(evidence, lessons_context or [])
        if role == "auditor":
            return self._build_auditor_case(evidence, lessons_context or [])

        return RoleDecision(
            role=role,
            summary=f"{role} 角色暂未定义。",
            confidence=50,
            evidence_points=[
                evidence.trend_summary,
                f"盘口失衡 {evidence.order_book_imbalance:+.2f}",
                evidence.news_context,
            ],
        )

    def _build_bull_case(self, evidence: EvidencePacket, lessons_context: list[str]) -> RoleDecision:
        confidence = 58
        points = [evidence.trend_summary, f"盘口失衡 {evidence.order_book_imbalance:+.2f}", evidence.news_context]
        lesson_note = self._lesson_note(lessons_context)

        if evidence.market_bias == "bullish":
            confidence = 72
            summary = (
                f"多头认为 {evidence.coin} 在 {evidence.timeframe} 周期里仍有延续上行条件，"
                "短线结构和盘口买盘更占优。"
            )
        elif evidence.order_book_imbalance > 0:
            confidence = 64
            summary = (
                f"多头认为 {evidence.coin} 虽未完全走强，但买盘承接还在，"
                "更适合等回踩确认而不是直接放弃。"
            )
        else:
            summary = (
                f"多头能给出的理由比较有限，{evidence.coin} 当前更多是等待更强确认，"
                "而不是激进追多。"
            )

        if lesson_note:
            summary = f"{summary} 历史教训：{lesson_note}"

        return RoleDecision(role="bull", summary=summary, confidence=confidence, evidence_points=points)

    def _build_bear_case(self, evidence: EvidencePacket, lessons_context: list[str]) -> RoleDecision:
        confidence = 58
        points = [evidence.trend_summary, f"盘口失衡 {evidence.order_book_imbalance:+.2f}", evidence.news_context]
        lesson_note = self._lesson_note(lessons_context)

        if evidence.market_bias == "bearish":
            confidence = 72
            summary = (
                f"空头认为 {evidence.coin} 在 {evidence.timeframe} 周期内承压明显，"
                "价格动能和盘口卖压都偏向下行。"
            )
        elif evidence.order_book_imbalance < 0:
            confidence = 64
            summary = (
                f"空头认为 {evidence.coin} 目前反弹质量一般，卖盘没有明显退潮，"
                "更适合等待反抽后的空头确认。"
            )
        else:
            summary = (
                f"空头当前理由也不算特别硬，{evidence.coin} 更像是弱震荡，"
                "并不是非常干净的做空窗口。"
            )

        if lesson_note:
            summary = f"{summary} 历史教训：{lesson_note}"

        return RoleDecision(role="bear", summary=summary, confidence=confidence, evidence_points=points)

    def _build_adjudicator_case(self, evidence: EvidencePacket, lessons_context: list[str]) -> RoleDecision:
        points = [evidence.trend_summary, f"盘口失衡 {evidence.order_book_imbalance:+.2f}", evidence.news_context]
        lesson_note = self._lesson_note(lessons_context)

        if evidence.market_bias == "bullish":
            summary = (
                f"裁决认为当前证据更偏向多头，但仍应优先等待入场区间确认，"
                "避免情绪性追高。"
            )
            confidence = 70
        elif evidence.market_bias == "bearish":
            summary = (
                f"裁决认为当前证据偏空，短线更需要防守，"
                "如果没有高质量反弹，优先考虑继续观察或限制开仓。"
            )
            confidence = 70
        else:
            summary = (
                f"裁决认为当前多空证据都不够强，{evidence.coin} 更适合继续观察，"
                "等更明确结构再放行。"
            )
            confidence = 56

        if lesson_note:
            summary = f"{summary} 历史教训提示：{lesson_note}"

        return RoleDecision(role="adjudicator", summary=summary, confidence=confidence, evidence_points=points)

    def _build_auditor_case(self, evidence: EvidencePacket, lessons_context: list[str]) -> RoleDecision:
        points = [evidence.trend_summary, evidence.external_market_context, f"盘口失衡 {evidence.order_book_imbalance:+.2f}"]
        lesson_note = self._lesson_note(lessons_context)

        if evidence.market_bias == "neutral" or lesson_note:
            action = "继续观察"
            summary = (
                "复核智能体认为当前证据还需要再次确认，尤其要检查多周期、历史教训和外部市场参照是否一致。"
            )
        else:
            action = None
            summary = "复核智能体暂未发现裁决存在明显证据漏洞，保持原裁决方向，但不替代风控。"

        if lesson_note:
            summary = f"{summary} 历史教训复核：{lesson_note}"

        return RoleDecision(role="auditor", summary=summary, confidence=62, evidence_points=points, action=action)

    def _lesson_note(self, lessons_context: list[str]) -> str:
        return lessons_context[0] if lessons_context else ""


class OpenAICompatibleAgentClient:
    mode = "remote"

    def __init__(
        self,
        base_url: str,
        api_key: str,
        model: str,
        http_client: httpx.Client | None = None,
        timeout: float = 20.0,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.http_client = http_client or httpx.Client(timeout=timeout)
        self.timeout = timeout
        self.fallback = StubAgentClient()

    def run_role(self, role: str, evidence: EvidencePacket, lessons_context: list[str] | None = None) -> RoleDecision:
        try:
            prompt = self._build_prompt(role, evidence, lessons_context or [])
            response = self.http_client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "temperature": 0.2,
                    "messages": [
                        {"role": "system", "content": self._system_prompt(role)},
                        {"role": "user", "content": prompt},
                    ],
                },
            )
            response.raise_for_status()
            content = response.json()["choices"][0]["message"]["content"]
            parsed = self._parse_content(content)
            return RoleDecision(
                role=role,
                summary=str(parsed.get("summary") or self.fallback.run_role(role, evidence, lessons_context).summary),
                confidence=int(parsed.get("confidence") or 60),
                evidence_points=self._normalize_points(parsed.get("evidence_points"), evidence),
                action=self._normalize_action(parsed.get("action")),
            )
        except Exception:
            return self.fallback.run_role(role, evidence, lessons_context)

    def _system_prompt(self, role: str) -> str:
        role_map = {
            "bull": "你是量化交易团队里的多头分析师。你只能从做多角度发言，但必须服从实时证据，不能硬编理由。",
            "bear": "你是量化交易团队里的空头分析师。你只能从做空角度发言，但必须服从实时证据，不能硬编理由。",
            "adjudicator": "你是量化交易团队里的最终裁决角色。你不能站队，只能根据证据判断哪边更站得住，并给出审慎结论。",
            "auditor": "你是量化交易团队里的执行前复核智能体。你负责检查多空和裁决是否引用了真实证据，不能凭空升级为放行，只能保持或降级风险。",
        }
        return (
            role_map.get(role, "你是量化交易系统里的分析角色。")
            + "请用中文输出严格 JSON："
            + '{"summary":"一句话总结","confidence":65,"action":"继续观察","evidence_points":["证据1","证据2","证据3"]}'
        )

    def _build_prompt(self, role: str, evidence: EvidencePacket, lessons_context: list[str]) -> str:
        metric_text = "无"
        if evidence.contract_metrics:
            metric_text = (
                f"资金费率={evidence.contract_metrics.funding_rate}, "
                f"持仓量={evidence.contract_metrics.open_interest}, "
                f"24H成交额={evidence.contract_metrics.volume_24h}"
            )
        lessons_text = "；".join(lessons_context) if lessons_context else "暂无历史教训"

        return (
            f"角色={role}\n"
            f"币种={evidence.coin}\n"
            f"周期={evidence.timeframe}\n"
            f"市场偏向={evidence.market_bias}\n"
            f"趋势摘要={evidence.trend_summary}\n"
            f"盘口失衡={evidence.order_book_imbalance:+.4f}\n"
            f"新闻背景={evidence.news_context}\n"
            f"外部市场参照={evidence.external_market_context}\n"
            f"合约指标={metric_text}\n"
            f"历史教训={lessons_text}\n"
            f"订单簿摘要={json.dumps(evidence.order_book, ensure_ascii=False)}\n"
            "要求：必须结合实时证据，说清楚当前理由是否足够硬。如果证据不足，要明确承认。"
            "action 只能是：建议手动下单、继续观察、禁止下单。bull/bear 可以按单边观点建议，adjudicator 必须审慎裁决。"
        )

    def _parse_content(self, content: str) -> dict:
        text = content.strip()
        if text.startswith("```"):
            lines = text.splitlines()
            text = "\n".join(line for line in lines if not line.startswith("```")).strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            start = text.find("{")
            end = text.rfind("}")
            if start != -1 and end != -1 and end > start:
                return json.loads(text[start : end + 1])
            raise

    def _normalize_points(self, points, evidence: EvidencePacket) -> list[str]:
        if isinstance(points, list) and all(isinstance(item, str) for item in points) and points:
            return points[:5]
        return [
            evidence.trend_summary,
            f"盘口失衡 {evidence.order_book_imbalance:+.2f}",
            evidence.news_context,
        ]

    def _normalize_action(self, action) -> str | None:
        if not isinstance(action, str):
            return None
        cleaned = action.strip()
        allowed_actions = {"建议手动下单", "继续观察", "禁止下单"}
        if cleaned in allowed_actions:
            return cleaned
        if cleaned in {"手动下单", "允许下单", "开仓", "做多", "做空"}:
            return "建议手动下单"
        if cleaned in {"观望", "等待", "等待确认", "暂不下单"}:
            return "继续观察"
        if cleaned in {"禁止", "不下单", "停止", "风控禁止"}:
            return "禁止下单"
        return None


def build_agent_client_from_env() -> AgentClient:
    base_url = os.getenv("AGENT_LLM_BASE_URL")
    api_key = os.getenv("AGENT_LLM_API_KEY")
    model = os.getenv("AGENT_LLM_MODEL")
    timeout_raw = os.getenv("AGENT_LLM_TIMEOUT", "20")

    if not base_url or not api_key or not model:
        return StubAgentClient()

    try:
        timeout = float(timeout_raw)
    except ValueError:
        timeout = 20.0

    return OpenAICompatibleAgentClient(
        base_url=base_url,
        api_key=api_key,
        model=model,
        timeout=timeout,
    )
