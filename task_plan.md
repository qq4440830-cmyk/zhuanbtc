# Task Plan: AI Mainstream Crypto Futures Direction Website

## Goal
Build an OKX-based AI single-order decision system that continuously collects evidence, runs bull/bear debate plus final adjudication, applies risk veto rules, stores historical judgments, and tells users whether a trade should be handled manually, auto-simulated, or blocked.

## Current Phase
Phase 6

## Phases

### Phase 1: Requirements & Discovery
- [x] Understand user intent: mainstream crypto futures direction, not Polymarket arbitrage.
- [x] Read `sp.txt` video transcript and extract reusable logic.
- [x] Identify required modules: data, AI reasoning, risk veto, history, alerts, paper execution.
- [x] Document repository/tool findings.
- **Status:** complete

### Phase 2: Environment & Project Foundation
- [x] Check local machine environment.
- [x] Install missing developer tools.
- [x] Start PostgreSQL, Redis, and Docker/Colima.
- [x] Create local database `ai_futures_robot`.
- **Status:** complete

### Phase 3: Prototype Frontend
- [x] Create Vite React prototype in `ai-futures-terminal`.
- [x] Build Chinese UI, not exchange-style UI.
- [x] Add coin and timeframe selector.
- [x] Show direction, confidence, action, entry, stop, target, risk, and reasons.
- [x] Add backend connection state and local fallback.
- [x] Rework layout toward an AI decision console instead of a generic website.
- **Status:** complete

### Phase 4: Backend API Skeleton
- [x] Create FastAPI backend in `backend`.
- [x] Add tests first for health and signal endpoints.
- [x] Implement mock AI signal API.
- [x] Connect frontend to backend API.
- [x] Run verification.
- **Status:** complete

### Phase 5: Real Market Data Integration
- [x] Choose first exchange data source: OKX.
- [x] Implement OKX K-line fetcher.
- [x] Implement OKX funding rate, open interest, and 24h volume fetchers.
- [x] Implement OKX order-book summary support.
- [x] Expose chart-ready candle API for frontend visualization.
- [x] Integrate `lightweight-charts` rendering in frontend.
- [x] Replace mock signal engine with data-driven calculations for live API path.
- [x] Keep fallback mock signal path when OKX is unavailable.
- [x] Store signal snapshots in PostgreSQL.
- [x] Add same-project chart/history integration and live historical summary hooks.
- **Status:** complete

### Phase 6: AI Reasoning, History, and Risk Engine
- [x] Define high-level role architecture for bull, bear, and final adjudicator.
- [x] Write MVP implementation plan for decision pipeline and workbench UI.
- [x] Define minimal role output schema for AI direction judgment.
- [x] Add decision pipeline skeleton for `bull / bear / adjudicator`.
- [x] Add simulation skeleton for wrong-direction handling and max-stop-loss response.
- [x] Add deterministic guardrails for low confidence, high risk, weak setup, and incomplete trade parameters.
- [x] Add history records, historical summary, and basic win-rate calculation.
- [x] Exclude `1m` signals from history persistence.
- [x] Standardize history PnL/performance display on `100 USDT` basis.
- [x] Add judgment library that groups mistakes by coin + timeframe + direction.
- [x] Feed judgment-library lessons back into the decision flow as pre-trade caution context.
- [x] Add simulated-position creation and live simulated-position PnL endpoints.
- [x] Add SP-inspired reference-source output to explain which logic buckets informed the current judgment.
- [x] Add configurable model-backed bull/bear/adjudicator client boundary with stub fallback.
- [x] Let adjudicator model output a structured action that enters the final decision before deterministic risk guardrails.
- [x] Add execution-preflight auditor agent that reviews bull/bear/adjudicator evidence and can only keep or downgrade risk before automation.
- [x] Add Binance public futures market data as an external reference source for OKX decisions.
- [ ] Configure local runtime with a real model provider and verify `/health.agent_mode=remote`.
- [ ] Add macro/news enrichment using OpenBB/fredapi-style sources where they improve BTC/ETH risk context.
- [ ] Add liquidation / large-trade / whale-direction intelligence source for liquidation-price and big-order context.
- [ ] Expand news ingestion beyond CoinDesk and prepare optional knowledge-memory layer for event context.
- [ ] Expand wrong-direction handling from skeleton to richer order-book/position-aware unwind logic.
- [ ] Add alert delivery, likely Telegram first.
- **Status:** in_progress

### Phase 7: Knowledge Growth & Future Auto-Order Preparation
- [ ] Keep auto-order disabled in MVP.
- [ ] Design paper trading module before any real API key usage.
- [x] Add strict API key storage skeleton and permission boundary before live trading.
- [ ] Add explicit risk disclaimers and manual confirmation.
- [ ] Add more SP-style evidence sources such as macro/news enrichers and multi-source research feeds where useful.
- **Status:** pending

### Phase 8: Quant Data Foundation and Order Decision Engine
- [ ] Reframe the product around five data modules: Price, Money Flow, Sentiment, Risk, and Execution.
- [ ] Prioritize the first data batch as Binance/OKX Kline, OrderBook, Funding, OI, and Binance liquidation stream.
- [x] Extend Binance client with lightweight first-batch data features: order-book imbalance, long/short ratio, taker buy/sell ratio, and liquidation event parsing.
- [x] Separate market direction from order permission so bearish futures signals can become short candidates rather than `禁止下单`.
- [x] Add a risk/opportunity scoring layer that combines confidence, volatility, funding/OI, order-book pressure, multi-timeframe conflict, and historical lessons.
- [x] Add position-sizing logic that derives margin/notional from account capital, max loss percent, stop distance, and leverage.
- [x] Add R-multiple take-profit/stop-loss planning for trial, standard, and strong-signal entries.
- [ ] Expand data ingestion in priority order: tick/trades and order flow, liquidation/large trade signals, long/short ratio, macro/news/sentiment.
- [x] Add lightweight profile-based risk configuration for up to three users, with `rui / user2 / user3` profile selection and simulation/live flags defaulting to simulation.
- [x] Tag decision snapshots by profile and filter history/performance/judgment-library by selected profile.
- [x] Record opening reasons on history and paper-position reports so losing orders can be reviewed against bull/bear/adjudicator evidence.
- [x] Add a profile-scoped simulated-position panel with entry, current price, stop, target, floating PnL, and review note.
- [x] Prevent one profile from creating simulated positions from another profile's decision snapshot.
- [x] Add lightweight Binance liquidation pressure window, default-disabled WebSocket monitor, and feed strong-liquidation pressure into risk/opportunity scoring.
- [x] Downgrade high-quality signals to `trial` when same coin/timeframe/direction is marked `优先复盘`, so repeated losing setups cannot receive normal or strong size.
- [x] Wire live-price evaluated judgment lessons into `LiveSignalService`, so same-pattern stop-loss history can actually affect the next signal's order plan.
- [x] Show compact order-plan reasons in the frontend, including historical lesson downgrades, with hover text for long explanations.
- [ ] Keep UI simple and only expose the new engine outputs: direction, open level, risk score, size, stop, targets, and reason.
- [x] Add future independent API credential storage for each profile after paper/simulation flow is stable.
- **Status:** pending

### Phase 9: Private Backup and Remote Sync
- [x] Initialize local Git repository.
- [x] Add `.gitignore` for local caches, virtualenvs, build output, `.env`, and node modules.
- [x] Set `origin` to the user's private GitHub repository `https://github.com/qq4440830-cmyk/zhuanbtc.git`.
- [x] Authenticate GitHub CLI on this machine with a token that includes `repo` and `read:org`.
- [x] Verify repository access with `gh repo view qq4440830-cmyk/zhuanbtc`.
- [x] Stage safe project files only, excluding secrets/caches/build outputs.
- [x] Create the initial local commit and push to the GitHub repository.
- **Status:** complete

## Decisions Made
| Decision | Rationale |
|----------|-----------|
| Build a simple Chinese AI decision console, not an exchange terminal | User wants direct judgments with evidence, not a dense trading UI. |
| Product is defined as an OKX AI single-order decision system | Core is decision-before-execution, not a generic signal site. |
| First automation step is simulation | User selected simulation before any real auto-ordering. |
| Capital protection outranks aggressive single-trade profit | User explicitly wants unwind strategy, max stop-loss, and avoidance of catastrophic losses. |
| Use OKX as first live data source | User selected OKX; public futures data works without private keys. |
| Exclude `1m` signals from historical learning | User only wants higher-value history, not noisy one-minute records. |
| Use `100 USDT` as the standard history performance basis | Lets users compare historical AI quality on a stable baseline. |
| Maintain a judgment library | System should learn from repeated mistakes instead of replaying them. |
| Reference panel should emphasize SP-inspired logic buckets, not raw mandatory inputs | User cares about which higher-level sources/logic informed a decision. |
| Translate SP into a six-layer OKX futures architecture | The goal differs from Polymarket, but the reusable system logic is brain, orchestration, data, intelligence, simulation, and execution gating. |
| Keep live execution locked while simulation edge is not proven | SP's execution layer is useful, but this project is still in simulated judgment-quality phase. |
| Add a pre-execution auditor before API automation | The auditor checks whether bull/bear/adjudicator evidence is coherent and can only downgrade, preventing a single裁决角色 from over-authorizing trades. |
| Use PM2 to keep local frontend/backend running | Easy local process management while iterating. |
| Use planning files for long-term memory | User explicitly requested persistent project context. |
| Deprioritize UI polish until data foundations improve | User rejected the V2 mockup and explicitly asked to make UI "good enough" while prioritizing overall data construction. |
| Split direction from order permission | Futures can profit from long and short trades; bearish evidence should produce short candidates, not automatically map to blocked execution. |
| Use risk-based position sizing | Opening trades is necessary for profit, but position size should be derived from max acceptable loss, stop distance, and risk score rather than fixed leverage or fixed margin. |
| Use lightweight profiles instead of SaaS multi-tenancy | At most three people will use this. Each person should be able to fill their own API credentials and run their own profile without a heavy user-management system. |
| Keep Binance liquidation WebSocket monitor disabled by default | Mac mini runtime should stay stable; the monitor can be enabled by env var when real-time liquidation collection is needed. |
| GitHub repository is currently public | User changed direction after auth trouble and chose to use the public/open repository path for now. |
| Historical losing groups force trial sizing | If a setup has entered `优先复盘`, even a strong current signal must be reduced to trial size until the data/model issue is reviewed. |
| Store API keys locally but keep live trading locked | Three profiles can save exchange credentials for later automation, but responses are masked and simulation remains the default boundary. |
| Enforce profile ownership on snapshot-based paper positions | `snapshot_id` alone is not enough in a three-user local tool; simulated positions must only be created from the selected user's own history. |

## Current Must-Haves
1. Build the order decision engine: direction, permission, risk score, opportunity score, position size, stop, and targets.
2. Configure and verify real model runtime for `bull / bear / adjudicator`, not just code support.
3. Keep adjudicator structured action plus deterministic risk veto as the core orchestration path.
4. Judgment library continuing to influence future decisions and position sizing.
5. Historical record and hit-rate quality improving over time rather than staying static.
6. Wrong-direction rescue analysis with capital protection.
7. Add higher-value SP-style evidence sources before any live execution.
8. UI should remain serviceable and compact until the data/decision foundation is stronger.
9. Every losing order must retain original opening reasons and review notes so the system can avoid repeating the same mistake.

## Errors Encountered
| Error | Attempt | Resolution |
|-------|---------|------------|
| Workspace is not a git repository | 1 | Used file-based context tracking instead of git history. |
| Frontend history panel falsely showed interface unavailable | 1 | Frontend requested `limit=120`; backend only allows `limit<=100`; fixed to `limit=100`. |
| Frontend blank page after source-panel refactor | 1 | Added null-safe normalization for fallback signal fields such as `reference_sources`. |
| Event tooltip did not appear reliably | 1 | Replaced passive title-only behavior with explicit tooltip rendering. |
| Source tags overflowed and consumed too much layout space | 1 | Reworked into compact source cards with truncation and hover full text. |
| Unopened K-line history rows consumed too much space after order parameters were added | 1 | Added compact unopened rows; only directional records show full open/TP/SL/PnL columns. |
| GitHub CLI initially had no authenticated host | 1 | User completed Token auth with `repo` and `read:org`; `gh auth setup-git` was required before `git push` worked. |

## Notes
- Current frontend URL: `http://127.0.0.1:5173/`
- Current backend URL: `http://127.0.0.1:8000/`
- PM2 process names: `ai-futures-frontend`, `ai-futures-backend`
- Current backend health response exposes `agent_mode`; current default is `stub`.
- Active history endpoints:
  - `/api/history/snapshots`
  - `/api/history/summary`
  - `/api/history/performance`
  - `/api/history/judgment-library`
- Active simulated-position endpoints:
  - `POST /api/positions/simulate`
  - `GET /api/positions`
- Latest known backend regression suite: `83 passed`
- Current latest backend regression suite: `104 passed`
- Frontend build is currently passing after profile selector and liquidation-source changes.
- Local Git repository is initialized and `origin` points to `https://github.com/qq4440830-cmyk/zhuanbtc.git`; initial project commit has been pushed to `origin/main`.
- The GitHub repository is currently public.
- User pasted a GitHub token into chat during auth troubleshooting; it should be revoked and replaced after push.
- Last checkpoint: 2026-06-07 03:12 CST. No new business code was changed during this checkpoint; only planning/context files were updated.
- Latest core-work checkpoint: 2026-06-07 after user went to rest. Backend `104 passed`; frontend build passed; PM2 backend/frontend online; `/health` reports `agent_mode=stub`, `order_flow_collector=enabled`, `liquidation_monitor=disabled`.
