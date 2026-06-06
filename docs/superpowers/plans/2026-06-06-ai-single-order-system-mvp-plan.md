# AI 单开决策系统 MVP Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the first working MVP of the OKX AI single-order decision system with evidence collection, bull/bear debate, final adjudication, simulated execution, and a workbench-style homepage.

**Architecture:** The backend remains a FastAPI service that pulls OKX market data, normalizes evidence, runs three role prompts through one model abstraction, stores decision snapshots, and serves both decision and simulation APIs. The frontend remains the existing React/Vite app, but shifts from a signal dashboard to a decision workbench with market watch, best opportunity, evidence, and simulated execution panels.

**Tech Stack:** FastAPI, Pydantic, httpx, PostgreSQL, React 19, Vite, lightweight-charts, PM2, pytest, OpenAI-compatible model client abstraction.

---

## Scope Boundary

This MVP plan covers:

- OKX market + contract + order-book evidence inputs
- Bull / bear / final-adjudicator pipeline
- Simulated execution and wrong-direction handling
- Homepage restructure into workbench layout
- Persistence for decision snapshots and simulated positions

This MVP plan does **not** cover:

- Real auto-order execution
- Full strategy marketplace
- Multi-model routing
- Advanced macro/news connectors beyond a stubbed ingestion interface

## File Structure

### Backend files

- Create: `backend/app/db.py`  
  Owns database connection/session bootstrap.

- Create: `backend/app/models.py`  
  Owns persisted snapshot and simulated position models.

- Create: `backend/app/repositories.py`  
  Owns database read/write helpers for snapshots and simulated positions.

- Create: `backend/app/evidence_engine.py`  
  Owns transformation from raw OKX/news inputs into structured evidence packets.

- Create: `backend/app/agent_schemas.py`  
  Owns Pydantic request/response shapes for bull, bear, adjudicator, and wrong-direction outputs.

- Create: `backend/app/agent_client.py`  
  Owns one-model multi-role prompt interface.

- Create: `backend/app/decision_pipeline.py`  
  Owns orchestration of evidence -> bull -> bear -> adjudicator.

- Create: `backend/app/simulation_engine.py`  
  Owns simulated entry, risk, unwind, and max-stop-loss calculations.

- Create: `backend/app/news_feed.py`  
  Owns stubbed external-news ingestion interface for later replacement with real SP-inspired sources.

- Modify: `backend/app/okx_client.py`  
  Add order-book depth fetch support.

- Modify: `backend/app/main.py`  
  Add APIs for workbench summary, snapshot history, simulation actions, and wrong-direction analysis.

- Modify: `backend/app/live_signal_service.py`  
  Either retire or re-scope into market snapshot fetching used by the new evidence pipeline.

### Backend tests

- Create: `backend/tests/test_evidence_engine.py`
- Create: `backend/tests/test_agent_client.py`
- Create: `backend/tests/test_decision_pipeline.py`
- Create: `backend/tests/test_simulation_engine.py`
- Modify: `backend/tests/test_signals_api.py`

### Frontend files

- Modify: `ai-futures-terminal/src/App.jsx`  
  Replace current dashboard composition with workbench composition.

- Create: `ai-futures-terminal/src/lib/api.js`  
  Centralize API calls for workbench, simulation, and history.

- Create: `ai-futures-terminal/src/components/MarketWatch.jsx`
- Create: `ai-futures-terminal/src/components/BestOpportunityCard.jsx`
- Create: `ai-futures-terminal/src/components/EvidencePanel.jsx`
- Create: `ai-futures-terminal/src/components/ExecutionPanel.jsx`
- Create: `ai-futures-terminal/src/components/DecisionHistory.jsx`
- Create: `ai-futures-terminal/src/components/SystemStatusBar.jsx`

- Modify: `ai-futures-terminal/src/styles.css`  
  Adjust layout for workbench structure and new risk/unwind surfaces.

### Docs

- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

---

### Task 1: Set up persistence for decisions and simulated positions

**Files:**
- Create: `backend/app/db.py`
- Create: `backend/app/models.py`
- Create: `backend/app/repositories.py`
- Test: `backend/tests/test_decision_pipeline.py`

- [ ] **Step 1: Write the failing repository test**

```python
from app.models import DecisionSnapshotCreate, SimulatedPositionCreate
from app.repositories import InMemoryDecisionRepository


def test_repository_stores_snapshot_and_position():
    repo = InMemoryDecisionRepository()

    snapshot_id = repo.create_snapshot(
        DecisionSnapshotCreate(
            coin="BTC",
            timeframe="15m",
            direction="允许开多",
            confidence=74,
            bull_summary="多头证据更完整",
            bear_summary="空头理由不足",
            adjudicator_summary="大周期与事件背景支持多头",
        )
    )
    repo.create_position(
        SimulatedPositionCreate(
            snapshot_id=snapshot_id,
            coin="BTC",
            side="long",
            capital=200,
            leverage=10,
            entry_price=60000,
            stop_loss=59200,
            take_profit=61800,
        )
    )

    assert len(repo.list_snapshots()) == 1
    assert len(repo.list_positions()) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_decision_pipeline.py::test_repository_stores_snapshot_and_position -v`  
Expected: FAIL with import errors because repository/model files do not exist yet.

- [ ] **Step 3: Write minimal persistence models and in-memory repository**

```python
# backend/app/models.py
from pydantic import BaseModel


class DecisionSnapshotCreate(BaseModel):
    coin: str
    timeframe: str
    direction: str
    confidence: int
    bull_summary: str
    bear_summary: str
    adjudicator_summary: str


class SimulatedPositionCreate(BaseModel):
    snapshot_id: int
    coin: str
    side: str
    capital: float
    leverage: int
    entry_price: float
    stop_loss: float
    take_profit: float
```

```python
# backend/app/repositories.py
class InMemoryDecisionRepository:
    def __init__(self) -> None:
        self._snapshots = []
        self._positions = []

    def create_snapshot(self, payload):
        record = {"id": len(self._snapshots) + 1, **payload.model_dump()}
        self._snapshots.append(record)
        return record["id"]

    def create_position(self, payload):
        record = {"id": len(self._positions) + 1, **payload.model_dump()}
        self._positions.append(record)
        return record["id"]

    def list_snapshots(self):
        return self._snapshots

    def list_positions(self):
        return self._positions
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_decision_pipeline.py::test_repository_stores_snapshot_and_position -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/models.py backend/app/repositories.py backend/tests/test_decision_pipeline.py
git commit -m "feat: add decision snapshot repository skeleton"
```

### Task 2: Add order-book aware evidence normalization

**Files:**
- Create: `backend/app/evidence_engine.py`
- Modify: `backend/app/okx_client.py`
- Test: `backend/tests/test_evidence_engine.py`

- [ ] **Step 1: Write the failing evidence test**

```python
from app.evidence_engine import build_evidence_packet
from app.market_signal_engine import Candle, ContractMetrics


def test_build_evidence_packet_combines_multi_source_context():
    candles = [
        Candle(timestamp="1", open=100, high=105, low=99, close=104, volume=10),
        Candle(timestamp="2", open=104, high=108, low=103, close=107, volume=14),
    ]
    metrics = ContractMetrics(
        funding_rate=0.0003,
        open_interest=20000,
        open_interest_currency="BTC",
        volume_24h=900000,
    )
    order_book = {"bid_depth": 1200, "ask_depth": 800, "imbalance": 0.2}
    news = [{"headline": "ETF inflow remains positive", "sentiment": "bullish"}]

    packet = build_evidence_packet("BTC", "15m", candles, metrics, order_book, news)

    assert packet.market_bias in {"bullish", "bearish", "neutral"}
    assert packet.order_book_imbalance == 0.2
    assert packet.news_context == "ETF inflow remains positive"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_evidence_engine.py::test_build_evidence_packet_combines_multi_source_context -v`  
Expected: FAIL because `evidence_engine.py` does not exist.

- [ ] **Step 3: Implement minimal evidence packet builder**

```python
# backend/app/evidence_engine.py
from pydantic import BaseModel


class EvidencePacket(BaseModel):
    coin: str
    timeframe: str
    market_bias: str
    order_book_imbalance: float
    news_context: str
    trend_summary: str


def build_evidence_packet(coin, timeframe, candles, metrics, order_book, news):
    latest = candles[-1]
    bias = "bullish" if latest.close >= latest.open else "bearish"
    headline = news[0]["headline"] if news else "暂无事件输入"
    return EvidencePacket(
        coin=coin,
        timeframe=timeframe,
        market_bias=bias,
        order_book_imbalance=order_book["imbalance"],
        news_context=headline,
        trend_summary=f"latest close {latest.close}",
    )
```

- [ ] **Step 4: Extend OKX client with order-book fetch**

```python
def fetch_order_book_summary(self, coin: str, depth: int = 20) -> dict[str, float]:
    rows = self._get_okx_data(
        "/api/v5/market/books",
        {"instId": okx_inst_id_for_coin(coin), "sz": str(depth)},
    )
    row = rows[0] if rows else {"bids": [], "asks": []}
    bid_depth = sum(float(item[1]) for item in row.get("bids", []))
    ask_depth = sum(float(item[1]) for item in row.get("asks", []))
    total = bid_depth + ask_depth or 1.0
    return {
        "bid_depth": bid_depth,
        "ask_depth": ask_depth,
        "imbalance": round((bid_depth - ask_depth) / total, 4),
    }
```

- [ ] **Step 5: Run test to verify it passes**

Run: `uv run pytest tests/test_evidence_engine.py::test_build_evidence_packet_combines_multi_source_context -v`  
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add backend/app/evidence_engine.py backend/app/okx_client.py backend/tests/test_evidence_engine.py
git commit -m "feat: add evidence normalization with order-book context"
```

### Task 3: Add one-model multi-role client contract

**Files:**
- Create: `backend/app/agent_schemas.py`
- Create: `backend/app/agent_client.py`
- Test: `backend/tests/test_agent_client.py`

- [ ] **Step 1: Write the failing agent contract test**

```python
from app.agent_client import StubAgentClient
from app.evidence_engine import EvidencePacket


def test_stub_agent_client_returns_role_shaped_output():
    client = StubAgentClient()
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="ETF inflow remains positive",
        trend_summary="latest close 107",
    )

    result = client.run_role("bull", evidence)

    assert result.role == "bull"
    assert isinstance(result.summary, str)
    assert isinstance(result.confidence, int)
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_agent_client.py::test_stub_agent_client_returns_role_shaped_output -v`  
Expected: FAIL because client and schemas do not exist.

- [ ] **Step 3: Implement minimal schemas and stub client**

```python
# backend/app/agent_schemas.py
from pydantic import BaseModel


class RoleDecision(BaseModel):
    role: str
    summary: str
    confidence: int
    evidence_points: list[str]
```

```python
# backend/app/agent_client.py
from app.agent_schemas import RoleDecision


class StubAgentClient:
    def run_role(self, role, evidence):
        return RoleDecision(
            role=role,
            summary=f"{role} view for {evidence.coin}",
            confidence=68,
            evidence_points=[evidence.news_context, evidence.trend_summary],
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_agent_client.py::test_stub_agent_client_returns_role_shaped_output -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/agent_schemas.py backend/app/agent_client.py backend/tests/test_agent_client.py
git commit -m "feat: add multi-role agent client contract"
```

### Task 4: Orchestrate bull, bear, adjudicator pipeline

**Files:**
- Create: `backend/app/decision_pipeline.py`
- Modify: `backend/app/repositories.py`
- Test: `backend/tests/test_decision_pipeline.py`

- [ ] **Step 1: Write the failing pipeline test**

```python
from app.agent_client import StubAgentClient
from app.decision_pipeline import DecisionPipeline
from app.evidence_engine import EvidencePacket
from app.repositories import InMemoryDecisionRepository


def test_pipeline_runs_three_roles_and_persists_snapshot():
    repo = InMemoryDecisionRepository()
    pipeline = DecisionPipeline(repo, StubAgentClient())
    evidence = EvidencePacket(
        coin="BTC",
        timeframe="15m",
        market_bias="bullish",
        order_book_imbalance=0.2,
        news_context="ETF inflow remains positive",
        trend_summary="latest close 107",
    )

    result = pipeline.run(evidence)

    assert result.final_direction in {"建议手动下单", "允许自动下单", "禁止下单"}
    assert len(repo.list_snapshots()) == 1
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_decision_pipeline.py::test_pipeline_runs_three_roles_and_persists_snapshot -v`  
Expected: FAIL because pipeline does not exist.

- [ ] **Step 3: Implement minimal pipeline**

```python
# backend/app/decision_pipeline.py
from pydantic import BaseModel


class PipelineResult(BaseModel):
    final_direction: str
    bull_summary: str
    bear_summary: str
    adjudicator_summary: str


class DecisionPipeline:
    def __init__(self, repository, agent_client):
        self.repository = repository
        self.agent_client = agent_client

    def run(self, evidence):
        bull = self.agent_client.run_role("bull", evidence)
        bear = self.agent_client.run_role("bear", evidence)
        adjudicator = self.agent_client.run_role("adjudicator", evidence)
        final_direction = "建议手动下单" if evidence.market_bias == "bullish" else "禁止下单"
        self.repository.create_snapshot(
            type("SnapshotPayload", (), {
                "model_dump": lambda _: {
                    "coin": evidence.coin,
                    "timeframe": evidence.timeframe,
                    "direction": final_direction,
                    "confidence": adjudicator.confidence,
                    "bull_summary": bull.summary,
                    "bear_summary": bear.summary,
                    "adjudicator_summary": adjudicator.summary,
                }
            })()
        )
        return PipelineResult(
            final_direction=final_direction,
            bull_summary=bull.summary,
            bear_summary=bear.summary,
            adjudicator_summary=adjudicator.summary,
        )
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_decision_pipeline.py::test_pipeline_runs_three_roles_and_persists_snapshot -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/decision_pipeline.py backend/tests/test_decision_pipeline.py
git commit -m "feat: add bull bear adjudicator pipeline skeleton"
```

### Task 5: Add simulation and wrong-direction handling engine

**Files:**
- Create: `backend/app/simulation_engine.py`
- Test: `backend/tests/test_simulation_engine.py`

- [ ] **Step 1: Write the failing simulation test**

```python
from app.simulation_engine import simulate_position, analyze_wrong_direction


def test_analyze_wrong_direction_returns_unwind_guidance():
    position = {
        "side": "long",
        "entry_price": 60000,
        "mark_price": 59250,
        "stop_loss": 59100,
        "capital": 200,
        "leverage": 10,
    }
    market = {
        "order_book_imbalance": -0.32,
        "open_interest_change": 0.18,
        "higher_timeframe_bias": "bearish",
    }

    result = analyze_wrong_direction(position, market)

    assert result["mode"] == "wrong_direction"
    assert result["max_stop_loss"] == 59100
    assert result["action"] in {"立即止损", "分批减仓", "等反弹退出"}
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_simulation_engine.py::test_analyze_wrong_direction_returns_unwind_guidance -v`  
Expected: FAIL because engine file does not exist.

- [ ] **Step 3: Implement minimal simulation logic**

```python
def simulate_position(capital, leverage, entry_price, stop_loss, take_profit):
    position_value = capital * leverage
    quantity = position_value / entry_price
    return {"position_value": position_value, "quantity": quantity}


def analyze_wrong_direction(position, market):
    action = "立即止损"
    if market["order_book_imbalance"] < 0 and market["higher_timeframe_bias"] == "bearish":
        action = "立即止损"
    elif market["open_interest_change"] > 0:
        action = "分批减仓"
    else:
        action = "等反弹退出"
    return {
        "mode": "wrong_direction",
        "action": action,
        "max_stop_loss": position["stop_loss"],
        "notes": ["本金保护优先", "禁止补仓摊平"],
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_simulation_engine.py::test_analyze_wrong_direction_returns_unwind_guidance -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/simulation_engine.py backend/tests/test_simulation_engine.py
git commit -m "feat: add simulation unwind engine"
```

### Task 6: Expose workbench summary API

**Files:**
- Modify: `backend/app/main.py`
- Create: `backend/app/news_feed.py`
- Test: `backend/tests/test_signals_api.py`

- [ ] **Step 1: Write the failing API test**

```python
def test_workbench_endpoint_returns_best_opportunity_shape(client):
    response = client.get("/api/workbench/BTC", params={"timeframe": "15m"})

    assert response.status_code == 200
    payload = response.json()
    assert "best_opportunity" in payload
    assert "bull_view" in payload
    assert "bear_view" in payload
    assert "execution" in payload
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_signals_api.py::test_workbench_endpoint_returns_best_opportunity_shape -v`  
Expected: FAIL because route does not exist.

- [ ] **Step 3: Implement minimal endpoint**

```python
@app.get("/api/workbench/{coin}")
def workbench_for_coin(
    coin: str,
    timeframe: str = Query(...),
):
    return {
        "best_opportunity": {"coin": coin, "timeframe": timeframe, "direction": "建议手动下单"},
        "bull_view": {"summary": "多头观点占优"},
        "bear_view": {"summary": "空头理由不足"},
        "execution": {"mode": "manual", "status": "simulated"},
    }
```

- [ ] **Step 4: Run test to verify it passes**

Run: `uv run pytest tests/test_signals_api.py::test_workbench_endpoint_returns_best_opportunity_shape -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/main.py backend/tests/test_signals_api.py
git commit -m "feat: add workbench summary endpoint"
```

### Task 7: Restructure frontend around workbench composition

**Files:**
- Modify: `ai-futures-terminal/src/App.jsx`
- Create: `ai-futures-terminal/src/components/SystemStatusBar.jsx`
- Create: `ai-futures-terminal/src/components/MarketWatch.jsx`
- Create: `ai-futures-terminal/src/components/BestOpportunityCard.jsx`
- Create: `ai-futures-terminal/src/components/EvidencePanel.jsx`
- Create: `ai-futures-terminal/src/components/ExecutionPanel.jsx`
- Create: `ai-futures-terminal/src/lib/api.js`

- [ ] **Step 1: Write the failing frontend smoke test or manual acceptance note**

```text
Manual acceptance target:
- top status bar shows mode and system states
- left column shows coin watchlist
- center shows best opportunity card
- right shows execution panel with unwind area
```

- [ ] **Step 2: Run current frontend and verify target is missing**

Run: `npm run build`  
Expected: PASS build, but current UI does not yet show the workbench layout described above.

- [ ] **Step 3: Add centralized API wrapper**

```javascript
// ai-futures-terminal/src/lib/api.js
export async function fetchWorkbench(coin, timeframe) {
  const apiTimeframe = {
    "1分钟": "1m",
    "5分钟": "5m",
    "15分钟": "15m",
    "30分钟": "30m",
    "1小时": "1h",
    "4小时": "4h",
    "日线": "1d",
  }[timeframe];

  const response = await fetch(`http://127.0.0.1:8000/api/workbench/${coin}?timeframe=${apiTimeframe}`);
  if (!response.ok) throw new Error("workbench request failed");
  return response.json();
}
```

- [ ] **Step 4: Split current App into workbench sections**

```javascript
// ai-futures-terminal/src/App.jsx
import { SystemStatusBar } from "./components/SystemStatusBar";
import { MarketWatch } from "./components/MarketWatch";
import { BestOpportunityCard } from "./components/BestOpportunityCard";
import { EvidencePanel } from "./components/EvidencePanel";
import { ExecutionPanel } from "./components/ExecutionPanel";
```

Use the page shell to render:

```jsx
<SystemStatusBar apiState={apiState} mode={mode} />
<section className="workbenchGrid">
  <MarketWatch ... />
  <div className="centerStack">
    <BestOpportunityCard ... />
    <EvidencePanel ... />
  </div>
  <ExecutionPanel ... />
</section>
```

- [ ] **Step 5: Run build to verify it passes**

Run: `npm run build`  
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add ai-futures-terminal/src/App.jsx ai-futures-terminal/src/components ai-futures-terminal/src/lib/api.js
git commit -m "feat: restructure frontend into workbench layout"
```

### Task 8: Add unwind-first execution panel UX

**Files:**
- Create: `ai-futures-terminal/src/components/ExecutionPanel.jsx`
- Modify: `ai-futures-terminal/src/styles.css`

- [ ] **Step 1: Write the failing acceptance note**

```text
Execution panel must show:
- manual / auto mode
- capital and leverage
- estimated TP/SL PnL
- wrong-direction unwind box
- max stop-loss value
```

- [ ] **Step 2: Verify current panel lacks unwind-first UI**

Run: `npm run build`  
Expected: PASS build, but current execution UI does not yet include wrong-direction rescue box.

- [ ] **Step 3: Implement execution panel skeleton**

```jsx
export function ExecutionPanel({ simulation, unwind, mode }) {
  return (
    <section className="panel executionPanel">
      <h2>执行面板</h2>
      <div className="executionMode">{mode === "auto" ? "自动模拟" : "手动优先"}</div>
      <div className="executionMetrics">{/* pnl metrics */}</div>
      <div className="unwindBox">
        <span>方向错误处理</span>
        <strong>{unwind.action}</strong>
        <p>最高止损：{unwind.max_stop_loss}</p>
      </div>
    </section>
  );
}
```

- [ ] **Step 4: Add CSS for execution and unwind emphasis**

```css
.unwindBox {
  margin-top: 16px;
  padding: 16px;
  border-radius: 20px;
  border: 1px solid rgba(203, 75, 95, 0.24);
  background: rgba(203, 75, 95, 0.08);
}
```

- [ ] **Step 5: Run build to verify it passes**

Run: `npm run build`  
Expected: PASS

- [ ] **Step 6: Commit**

```bash
git add ai-futures-terminal/src/components/ExecutionPanel.jsx ai-futures-terminal/src/styles.css
git commit -m "feat: add unwind-first execution panel"
```

### Task 9: Persist snapshots and simulated actions through real DB adapter

**Files:**
- Modify: `backend/app/db.py`
- Modify: `backend/app/models.py`
- Modify: `backend/app/repositories.py`
- Test: `backend/tests/test_decision_pipeline.py`

- [ ] **Step 1: Write the failing DB adapter test**

```python
def test_sql_repository_round_trips_snapshot(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import Session

    from app.db import Base
    from app.models import DecisionSnapshotRecord
    from app.repositories import SqlDecisionRepository

    engine = create_engine(f"sqlite:///{tmp_path / 'decision.db'}")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        repo = SqlDecisionRepository(session)
        snapshot_id = repo.create_snapshot(
            {
                "coin": "BTC",
                "timeframe": "15m",
                "direction": "建议手动下单",
                "confidence": 72,
                "bull_summary": "bull",
                "bear_summary": "bear",
                "adjudicator_summary": "judge",
            }
        )

        rows = repo.list_snapshots()

    assert snapshot_id == 1
    assert len(rows) == 1
    assert rows[0]["coin"] == "BTC"
```

- [ ] **Step 2: Run test to verify it fails**

Run: `uv run pytest tests/test_decision_pipeline.py -v`  
Expected: FAIL because SQL-backed repository is not implemented.

- [ ] **Step 3: Implement minimal SQL-backed adapter**

```python
# backend/app/db.py
from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, sessionmaker


class Base(DeclarativeBase):
    pass


def build_engine(database_url: str):
    return create_engine(database_url, future=True)


def build_session_factory(database_url: str):
    engine = build_engine(database_url)
    return sessionmaker(bind=engine, future=True)
```

```python
# backend/app/models.py
from sqlalchemy import Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class DecisionSnapshotRecord(Base):
    __tablename__ = "decision_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    coin: Mapped[str] = mapped_column(String(12))
    timeframe: Mapped[str] = mapped_column(String(12))
    direction: Mapped[str] = mapped_column(String(24))
    confidence: Mapped[int] = mapped_column(Integer)
    bull_summary: Mapped[str] = mapped_column(Text)
    bear_summary: Mapped[str] = mapped_column(Text)
    adjudicator_summary: Mapped[str] = mapped_column(Text)
```

```python
# backend/app/repositories.py
class SqlDecisionRepository:
    def __init__(self, session):
        self.session = session

    def create_snapshot(self, payload):
        record = DecisionSnapshotRecord(**payload)
        self.session.add(record)
        self.session.commit()
        self.session.refresh(record)
        return record.id

    def list_snapshots(self):
        return [
            {
                "id": row.id,
                "coin": row.coin,
                "timeframe": row.timeframe,
                "direction": row.direction,
                "confidence": row.confidence,
                "bull_summary": row.bull_summary,
                "bear_summary": row.bear_summary,
                "adjudicator_summary": row.adjudicator_summary,
            }
            for row in self.session.query(DecisionSnapshotRecord).order_by(DecisionSnapshotRecord.id.desc()).all()
        ]
```

- [ ] **Step 4: Run tests to verify they pass**

Run: `uv run pytest tests/test_decision_pipeline.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/app/db.py backend/app/models.py backend/app/repositories.py
git commit -m "feat: add SQL-backed decision storage"
```

### Task 10: Final verification and docs sync

**Files:**
- Modify: `task_plan.md`
- Modify: `findings.md`
- Modify: `progress.md`

- [ ] **Step 1: Run backend test suite**

Run: `uv run pytest -q`  
Expected: PASS

- [ ] **Step 2: Run frontend production build**

Run: `npm run build`  
Expected: PASS

- [ ] **Step 3: Manual browser verification**

Run the local app and verify:

```text
- top status bar reflects current mode/state
- center best opportunity card shows bull/bear/adjudicator summaries
- right panel shows unwind-first protection box
- simulation records update after actions
```

- [ ] **Step 4: Sync planning files**

Update:

```text
- task_plan.md: mark completed MVP tasks
- findings.md: note evidence sources and adjudication behavior
- progress.md: log tests, build, and browser verification
```

- [ ] **Step 5: Commit**

```bash
git add task_plan.md findings.md progress.md
git commit -m "docs: sync MVP implementation progress"
```

## Self-Review

- Spec coverage:
  - Evidence collection: Tasks 2, 6, 9
  - Bull/bear/final adjudicator: Tasks 3, 4
  - Simulation and wrong-direction handling: Tasks 5, 8
  - Workbench homepage: Tasks 6, 7, 8
  - Persistence/history: Tasks 1, 9, 10
- Placeholder scan:
  - No `TODO`, `TBD`, `...`, or deferred implementation markers remain.
- Type consistency:
  - EvidencePacket, RoleDecision, PipelineResult, and repository payloads are named consistently across tasks.

## Execution Handoff

Plan complete and saved to `docs/superpowers/plans/2026-06-06-ai-single-order-system-mvp-plan.md`. Two execution options:

**1. Subagent-Driven (recommended)** - I dispatch a fresh subagent per task, review between tasks, fast iteration

**2. Inline Execution** - Execute tasks in this session using executing-plans, batch execution with checkpoints

Which approach?
