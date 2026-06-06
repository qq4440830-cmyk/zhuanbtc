import httpx

from app.evidence_engine import EvidencePacket
from app.market_signal_engine import Candle


def test_stub_agent_client_returns_role_decision_for_supported_roles():
    from app.agent_client import StubAgentClient
    from app.agent_schemas import RoleDecision

    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1", open=100, high=102, low=99, close=101, volume=10),
            Candle(timestamp="2", open=101, high=103, low=100, close=102, volume=10),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1.0, "ask_depth": 1.0, "imbalance": 0.0},
        news=[],
        market_bias="neutral",
        order_book_imbalance=0.0,
        news_context="暂无事件输入",
        trend_summary="BTC 15m close moved from 68000.00 to 68000.00 (+0.00%).",
    )
    client = StubAgentClient()

    for role in ("bull", "bear", "adjudicator"):
        decision = client.run_role(role, evidence)

        assert isinstance(decision, RoleDecision)
        assert decision.role == role
        assert isinstance(decision.summary, str)
        assert decision.summary
        assert isinstance(decision.confidence, int)
        assert isinstance(decision.evidence_points, list)
        assert all(isinstance(item, str) for item in decision.evidence_points)


def test_stub_agent_client_generates_evidence_based_bull_and_adjudicator_output():
    from app.agent_client import StubAgentClient

    evidence = EvidencePacket(
        coin="BTC",
        timeframe="5m",
        candles=[
            Candle(timestamp="1", open=100, high=104, low=99, close=103, volume=10),
            Candle(timestamp="2", open=103, high=106, low=102, close=105, volume=10),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 12.0, "ask_depth": 8.0, "imbalance": 0.2},
        news=[{"title": "比特币短线重新走强", "sentiment": "bullish"}],
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="bullish: 比特币短线重新走强",
        trend_summary="BTC 5m close moved from 100.00 to 105.00 (+5.00%).",
    )

    client = StubAgentClient()
    bull = client.run_role("bull", evidence)
    adjudicator = client.run_role("adjudicator", evidence)

    assert "多头认为" in bull.summary
    assert bull.confidence >= 70
    assert "裁决认为" in adjudicator.summary
    assert adjudicator.confidence >= 70


def test_openai_compatible_agent_client_parses_json_response():
    from app.agent_client import OpenAICompatibleAgentClient

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"summary":"多头认为当前买盘承接更强。","confidence":74,"evidence_points":["趋势偏多","盘口买强卖弱","新闻情绪中性"]}'
                        }
                    }
                ]
            },
        )

    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1", open=100, high=102, low=99, close=101, volume=10),
            Candle(timestamp="2", open=101, high=103, low=100, close=102, volume=10),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1.0, "ask_depth": 1.0, "imbalance": 0.1},
        news=[],
        market_bias="bullish",
        order_book_imbalance=0.1,
        news_context="暂无事件输入",
        trend_summary="BTC 15m close moved from 101.00 to 102.00 (+0.99%).",
    )
    client = OpenAICompatibleAgentClient(
        base_url="https://example.com/v1",
        api_key="test-key",
        model="test-model",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    decision = client.run_role("bull", evidence)

    assert decision.role == "bull"
    assert decision.confidence == 74
    assert "多头认为" in decision.summary
    assert len(decision.evidence_points) == 3


def test_openai_compatible_agent_client_parses_adjudicator_action():
    from app.agent_client import OpenAICompatibleAgentClient

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"summary":"裁决认为追多证据不足，先等回踩确认。","confidence":67,"action":"继续观察","evidence_points":["短线已拉升","盘口追价不足"]}'
                        }
                    }
                ]
            },
        )

    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1", open=100, high=102, low=99, close=101, volume=10),
            Candle(timestamp="2", open=101, high=103, low=100, close=102, volume=10),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1.0, "ask_depth": 1.0, "imbalance": 0.1},
        news=[],
        market_bias="bullish",
        order_book_imbalance=0.1,
        news_context="暂无事件输入",
        trend_summary="BTC 15m close moved from 101.00 to 102.00 (+0.99%).",
    )
    client = OpenAICompatibleAgentClient(
        base_url="https://example.com/v1",
        api_key="test-key",
        model="test-model",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    decision = client.run_role("adjudicator", evidence)

    assert decision.action == "继续观察"


def test_openai_compatible_agent_client_sends_external_market_context():
    from app.agent_client import OpenAICompatibleAgentClient

    seen_prompt = ""

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal seen_prompt
        body = request.read().decode()
        seen_prompt = body
        return httpx.Response(
            200,
            json={
                "choices": [
                    {
                        "message": {
                            "content": '{"summary":"裁决参考了跨交易所数据。","confidence":66,"action":"继续观察","evidence_points":["Binance 价差较小"]}'
                        }
                    }
                ]
            },
        )

    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        candles=[
            Candle(timestamp="1", open=100, high=102, low=99, close=101, volume=10),
            Candle(timestamp="2", open=101, high=103, low=100, close=102, volume=10),
        ],
        contract_metrics=None,
        order_book={"bid_depth": 1.0, "ask_depth": 1.0, "imbalance": 0.1},
        news=[],
        market_bias="bullish",
        order_book_imbalance=0.1,
        news_context="暂无事件输入",
        external_markets={"binance": {"last_price": 102.2}},
        external_market_context="Binance：价差 +0.20%",
        trend_summary="BTC 15m close moved from 101.00 to 102.00 (+0.99%).",
    )
    client = OpenAICompatibleAgentClient(
        base_url="https://example.com/v1",
        api_key="test-key",
        model="test-model",
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )

    client.run_role("adjudicator", evidence)

    assert "外部市场参照" in seen_prompt
    assert "Binance" in seen_prompt


def test_build_agent_client_from_env_returns_stub_when_missing_required_env(monkeypatch):
    from app.agent_client import StubAgentClient, build_agent_client_from_env

    monkeypatch.delenv("AGENT_LLM_BASE_URL", raising=False)
    monkeypatch.delenv("AGENT_LLM_API_KEY", raising=False)
    monkeypatch.delenv("AGENT_LLM_MODEL", raising=False)

    client = build_agent_client_from_env()

    assert isinstance(client, StubAgentClient)


def test_build_agent_client_from_env_returns_openai_compatible_client(monkeypatch):
    from app.agent_client import OpenAICompatibleAgentClient, build_agent_client_from_env

    monkeypatch.setenv("AGENT_LLM_BASE_URL", "https://example.com/v1")
    monkeypatch.setenv("AGENT_LLM_API_KEY", "key")
    monkeypatch.setenv("AGENT_LLM_MODEL", "model")

    client = build_agent_client_from_env()

    assert isinstance(client, OpenAICompatibleAgentClient)
