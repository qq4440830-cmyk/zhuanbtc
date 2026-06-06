# Progress Log

## Session: 2026-06-06

### Phase 1: Requirements & Discovery
- **Status:** complete
- Actions taken:
  - Read `sp.txt`.
  - Clarified that the target is mainstream crypto futures direction, not Polymarket arbitrage or copy-trading.
  - Extracted reusable layers: evidence sourcing, debate, adjudication, risk veto, history, simulation, future execution.
  - Wrote repository/tool inventory.

### Phase 2: Environment & Project Foundation
- **Status:** complete
- Actions taken:
  - Installed missing tools including Docker/Colima, PostgreSQL, Redis, PM2, uv, pnpm, GitHub CLI.
  - Started PostgreSQL and Redis.
  - Created local database `ai_futures_robot`.

### Phase 3: Prototype Frontend
- **Status:** complete
- Actions taken:
  - Created Vite React prototype in `ai-futures-terminal`.
  - Built Chinese interface.
  - Iteratively simplified away from exchange-style density.
  - Added selectors, direction card, and backend fallback behavior.

### Phase 4: Backend API Skeleton
- **Status:** complete
- Actions taken:
  - Created FastAPI backend.
  - Built signal/health endpoints with tests first.
  - Connected frontend to backend.
  - Put frontend/backend under PM2.

### Phase 5: Real Market Data Integration
- **Status:** complete
- Actions taken:
  - User selected OKX as first live source.
  - Added OKX candles, funding rate, open interest, 24h volume, and order-book summary.
  - Added `/api/candles/{coin}` for charting.
  - Added `lightweight-charts` rendering on frontend.
  - Added remaining-time countdown.
  - Added live service with OKX-first plus fallback behavior.
  - Added capital simulator early in the project, later hid/compressed it from the main path as UI priorities changed.
  - Persisted decision snapshots in PostgreSQL.

### Phase 6: AI Reasoning, History, and Risk Engine
- **Status:** in_progress
- Actions taken:
  - Added `EvidencePacket` normalization.
  - Added role contracts for `bull / bear / adjudicator`.
  - Added `DecisionPipeline` skeleton and snapshot persistence.
  - Added `SimulationEngine` skeleton for wrong-direction handling.
  - Added `news_feed.py`, first as stub, then wired first real public source via CoinDesk RSS with Chinese cleanup for event text.
  - Added deterministic guardrails so weak or incomplete setups become `继续观察` or `禁止下单`.
  - Added PostgreSQL repositories for `decision_snapshots` and `simulated_positions`.
  - Added history endpoints:
    - `/api/history/snapshots`
    - `/api/history/summary`
    - `/api/history/performance`
  - Added performance metrics on `100 USDT` basis and excluded `1m` from persisted history.
  - Added simulated-position endpoints:
    - `POST /api/positions/simulate`
    - `GET /api/positions`
  - Added `judgment-library` endpoint and grouped lessons by coin + timeframe + direction.
  - Wired judgment-library context back into the decision path so repeated historical failure can push future decisions toward caution.
  - Added `reference_sources` to signal output, first as raw logic/source descriptions, then compressed into compact SP-style source categories for the UI.
  - Added configurable OpenAI-compatible agent client path with fallback to stub mode and exposed `agent_mode` via `/health`.
  - Added structured model `action` parsing so the `adjudicator` can set `建议手动下单` / `继续观察` / `禁止下单` before deterministic guardrails apply.
  - Added a fourth role, `auditor`, as an execution-preflight复核智能体. It reviews evidence after adjudication and can only keep or downgrade risk, never upgrade a conservative decision into execution.
  - Translated the key SP passage into a six-layer OKX futures architecture and updated repository/tool priorities accordingly.
  - Added Binance USDT-M Futures public market data client as an external reference source:
    - K-line parser
    - mark price / last price
    - funding rate
    - open interest
    - 24H quote volume
  - Fed Binance external-market context into `EvidencePacket`, model prompts, and UI reference sources.
  - Exposed `auditor_case` through the signal API and added it to the right-side Agent panel.

### UI / UX Restructure Work
- **Status:** active refinement
- Actions taken:
  - Reworked page into a decision-console layout:
    - primary column: final judgment + reasons + reference/judgment context
    - secondary column: selectors + hit rate + same-timeframe comparison + AI help
  - Moved current price into the title row and made it a large, direction-colored real-time pill.
  - Moved K-line to a drawer/secondary flow and integrated history under the chart instead of keeping a separate main-page history panel.
  - Added history hit rate near timeframe selection.
  - Added chart-history summary cards, direction distribution, streak, and per-item 100 USDT performance.
  - Added compact source cards with truncation and hover details.
  - Fixed event tooltip and cleaned `bullish/bearish/neutral` display into Chinese labels.
  - Added a right-side `Agent 辩论` panel so `多头智能体 / 空头智能体 / 裁决智能体` outputs are visible in the secondary column, not only inside the left-side judgment breakdown.
  - Added hover/full-text behavior for right-side Agent cards so truncated intelligent-agent reasons can be read without expanding the layout.
  - Replaced the right-side Agent hover popover with in-card hover expansion to avoid garbled text, edge overflow, and awkward layout in the narrow secondary column.
  - Changed the left-side `判断拆解` panel into a non-duplicative `判断依据` panel showing event context, funding rate, open interest, 24H volume, and raw signal reasons, while keeping bull/bear/adjudicator debate only in the right-side Agent panel.
  - Removed the left-side evidence panel title, dropped duplicated 24H volume from that panel, added funding-rate payer direction text, and replaced plain open interest with a whale/liquidation monitoring placeholder plus notes on required future data sources.
  - Reworked K-line drawer history records from report-style cards into one-line order rows with time, direction, result, 100 USDT PnL, and a details toggle. Detail metrics now stay collapsed until the user opens a row.
  - Prevented first-load fake fallback prices from showing as live prices. The UI now shows a neutral `同步中` signal while waiting for OKX-backed API data, and only uses local fallback after backend failure.
  - Marked AI reference sources as `已接入` / `部分接入` / `架构参考` so SP repositories are not mistaken for live integrations when only their logic has been borrowed.

## Files Most Recently Touched
- `task_plan.md`
- `findings.md`
- `progress.md`
- `backend/app/main.py`
- `backend/app/models.py`
- `backend/app/history_service.py`
- `backend/app/live_signal_service.py`
- `backend/app/decision_pipeline.py`
- `backend/app/agent_client.py`
- `backend/app/signal_engine.py`
- `backend/app/news_feed.py`
- `backend/app/repositories.py`
- `backend/app/position_service.py`
- `backend/app/simulation_engine.py`
- `ai-futures-terminal/src/App.jsx`
- `ai-futures-terminal/src/styles.css`

## Verification Highlights
| Check | Result |
|------|--------|
| Backend regression suite | `67 passed` |
| Frontend build | success |
| `/health` | returns `agent_mode` and healthy status |
| `/api/signals/BTC?timeframe=5m` | returns live signal plus `reference_sources` |
| `/api/signals/BTC?timeframe=15m` | returns live signal with Binance cross-exchange reference source |
| Right-side agent panel | source confirms `AgentDebatePanel` is rendered in `secondaryColumn`; API returns non-empty `bull_case`, `bear_case`, and `final_verdict` |
| Preflight auditor agent | API returns non-empty `auditor_case`; pipeline tests confirm auditor can downgrade but cannot upgrade execution |
| Agent hover details | source confirms Agent cards expand in-card on hover/focus; frontend build passed |
| K-line history order-list UI | source confirms `chartHistoryOrderRow`/`historyDetailToggle` replaced old report rows; frontend build passed |
| First-load price source clarity | frontend build passed; connected notice states OKX is main price source and Binance is only cross-exchange reference |
| `/api/history/performance?limit=100` | returns 200 and historical performance data |
| `/api/history/judgment-library?limit=50` | returns grouped lesson summaries |
| `POST /api/positions/simulate` + `GET /api/positions` | simulated positions create and show live PnL |
| PM2 frontend/backend | both online |

## Current Runtime Notes
- PM2 backend is online.
- Local runtime still reports `agent_mode=stub` because no `AGENT_LLM_BASE_URL`, `AGENT_LLM_API_KEY`, and `AGENT_LLM_MODEL` are configured in the PM2 environment.
- Code support for remote model-backed roles is present; next operational step is to configure a real OpenAI-compatible provider and restart backend.

## Strategy Update: 2026-06-07
- User clarified that UI polish can stay secondary; the priority is completing the overall quant-data foundation.
- User provided a 15-rule professional crypto AI quant framework reference and agreed to group the system as Price, Money Flow, Sentiment, Risk, and Execution.
- Current completion was assessed at roughly 30-35% of a professional AI quant framework, 55-60% of the original OKX simulated judgment system, and 15-20% of a real auto-ordering bot.
- User emphasized that orders must eventually open; a system that observes all day cannot make profit. The next decision-layer goal is risk-score-based position sizing and R-multiple stop/take-profit planning.
- Key design correction discovered: direction and order permission must be split. Bearish futures evidence should produce short candidates when qualified, not map directly to `禁止下单`.
- User added hardware constraint: only one Mac mini 4 host is available for continuous collection and runtime, so data ingestion must be lightweight, bounded, and feature-oriented rather than a heavy full-market data platform.
- User clarified expected usage is at most three people. Architecture should be simple: each person fills their own API credentials and runs their own profile. Avoid heavy SaaS-style multi-tenancy; use lightweight profile tagging and default every profile to simulation-only.
- User asked for hourly context recording with `planning-with-files` so context is not lost and work does not restart from scratch. Created a Codex heartbeat automation named `AI预告机器人 每小时上下文记录`.
- User invoked `ui-ux-pro-max` and clarified UI should cooperate with the two structure/data roles: early important data can be shown directly, and later fields can be hidden if real testing proves they are not useful.

### Binance Data Expansion
- Added Binance first-batch feature parsing in `backend/app/binance_client.py`:
  - `fetch_order_book_summary`
  - `fetch_global_long_short_ratio`
  - `fetch_taker_buy_sell_volume`
  - `parse_liquidation_event`
- Wired Binance order-book imbalance, long/short ratio, and taker buy/sell ratio into `LiveSignalService._build_external_markets`.
- Extended `EvidencePacket.external_market_context` summary to include:
  - Binance 盘口失衡
  - Binance 多空比
  - Binance 主动买卖比
- Tests added/updated:
  - `backend/tests/test_okx_client.py`
  - `backend/tests/test_live_signal_service.py`
- Verification:
  - Focused tests: `19 passed`
  - Full backend regression: `69 passed`

### Lightweight Order Decision Engine
- Added `backend/app/order_decision_engine.py`.
- The engine separates futures direction from order permission:
  - `偏多` => `long`
  - `偏空` => `short`
  - `观望` => `flat`
- It outputs:
  - `side`
  - `permission` (`blocked`, `trial`, `standard`, `strong`)
  - `risk_score`
  - `opportunity_score`
  - entry / stop
  - R-multiple take-profit plan
  - position sizing based on account capital, max risk percent, stop distance, and leverage
- It is wired into `LiveSignalService.get_signal` as `signal.order_plan`, defaulting to a conservative simulated `1000 USDT` account and `10x` max leverage until profile settings are added.
- Minimal frontend display added inside the main decision panel:
  - side/permission
  - risk/opportunity score
  - suggested notional
  - margin
  - max loss
  - stop
  - first/second take-profit levels
- Verification:
  - `backend/tests/test_order_decision_engine.py`: `4 passed`
  - focused backend tests: `10 passed`
  - full backend regression after API wiring: `73 passed`
  - frontend build: success
  - PM2 frontend/backend restarted and online
  - live API confirmed `order_plan` and Binance order-book/long-short/taker-flow context are present

### Profile Config and Liquidation Pressure
- Added lightweight profile config:
  - `backend/app/profile_config.py`
  - `backend/tests/test_profile_config.py`
  - API query param `profile` on `/api/signals/{coin}`
  - frontend profile selector for `Rui / 用户2 / 用户3`
- `order_plan` now includes:
  - `profile_id`
  - `simulation_only`
  - `live_enabled`
- Added Binance liquidation-pressure foundation:
  - `backend/app/liquidation_monitor.py`
  - bounded `RollingLiquidationStore`
  - default-disabled `BinanceLiquidationMonitor`
  - env vars: `BINANCE_LIQUIDATION_MONITOR_ENABLED`, `BINANCE_LIQUIDATION_MONITOR_COINS`
- Wired liquidation summary into:
  - `EvidencePacket.external_market_context`
  - `LiveSignalService._build_external_markets`
  - `order_decision_engine` risk/opportunity scoring
- Updated `backend/README.md` with profile and liquidation-monitor config instructions.
- Verification:
  - profile/live-signal/API focused tests: `17 passed`
  - full backend regression: `83 passed`
  - frontend build: success
  - PM2 frontend/backend online
  - `/health` returns `liquidation_monitor=disabled` by default
  - live signal response includes Binance liquidation fields in reference context, currently `$0/$0` until the monitor is enabled and events arrive

### Necessary UI for New Realtime Data
- Added structured `Signal.market_brief` from backend so the frontend does not need to parse long reference text.
- `market_brief` includes:
  - funding rate and payer direction
  - OKX / Binance order-book imbalance
  - Binance long/short account ratio
  - Binance taker buy/sell ratio
  - active buy/sell order-flow notional
  - large trade count and large buy/sell notional
  - liquidation pressure and long/short liquidation totals
- Added frontend `MarketPulsePanel` under the main decision panel:
  - shows `实时数据脉冲`
  - compact cards for funding, order book, long/short accounts, active trades, large trades, and liquidation pressure
  - responsive grid: 3 columns desktop, 2 columns tablet, 1 column mobile
- Updated `ReasonPanel` so it no longer says whale/liquidation is "待接入"; it now summarizes current large-trade and liquidation data.
- Verification:
  - backend full regression: `85 passed`
  - frontend build: success
  - PM2 backend/frontend online
  - live API returns complete `market_brief` keys

### Profile-Isolated History, Loss Review, and Paper Positions
- Added `profile_id` to decision snapshots so `rui / user2 / user3` no longer share the same judgment memory.
- Added PostgreSQL migration compatibility for old `decision_snapshots` rows, defaulting existing rows to `rui`.
- History endpoints now accept `profile`:
  - `/api/history/snapshots`
  - `/api/history/summary`
  - `/api/history/performance`
  - `/api/history/judgment-library`
- Frontend now requests history and judgment lessons with the selected profile.
- `DecisionPipeline` persists snapshots with the active profile.
- `POST /api/positions/simulate-from-signal` now creates both the simulated position and its learning snapshot under the active profile.
- Historical performance items now expose:
  - entry price
  - stop loss
  - take profit
  - bull summary
  - bear summary
  - adjudicator summary
  - review note
- Loss records now generate explicit `亏损复盘` text that includes the original open-order reasons, so future decisions can avoid repeating the same mistake.
- K-line history UI now treats unopened signals as compact rows. Only real directional records show open price, stop, target, PnL, and expandable reasoning details.
- Added a right-side `模拟仓位` panel:
  - profile-scoped paper positions
  - side, entry, current price, stop, take-profit
  - floating PnL and status
  - auto-refresh after clicking `加入模拟`
- Verification:
  - backend full regression: `96 passed`
  - frontend build: success
  - PM2 backend/frontend online
  - live `/api/history/performance?profile=rui` returns `profile_id`, order prices, opening reasons, and review notes
  - live `/api/positions?profile=rui` returns paper positions with current PnL

## Recent Bugs and Fixes
| Error | Resolution |
|-------|------------|
| Workspace not a git repo | Continued with planning-file memory instead of git history. |
| Frontend blank screen after source-panel refactor | Added null-safe normalization for fallback signal fields such as `reference_sources`. |
| History UI always said interface unavailable | Fixed frontend request from `limit=120` to backend-valid `limit=100`. |
| Event tooltip failed to show full text | Replaced passive title-only reliance with explicit tooltip rendering. |
| Source panel text overflowed and consumed too much space | Reworked into compact source cards with truncation and hover full text. |
| Current price lacked emphasis | Moved into title row and made it a large direction-colored price pill. |

## 5-Question Reboot Check
| Question | Answer |
|----------|--------|
| Where am I? | Phase 6, with live data, persistence, history, judgment memory, and UI restructuring already in place. |
| Where am I going? | Toward real model-backed multi-role reasoning, richer wrong-direction rescue logic, and stronger knowledge growth from historical mistakes. |
| What's the goal? | Build an OKX AI single-order decision system that reasons before allowing manual or simulated execution. |
| What have I learned? | Historical lessons must actively shape future decisions; low early hit rate is acceptable if the system accumulates judgment memory and avoids repeating mistakes. |
| What have I done? | Built the live OKX pipeline, persistence, history endpoints, judgment library, simulated positions, SP-style source explanations, and a more focused decision-console UI. |

---
*Updated on request after a long unsynced development stretch so the planning files match the current codebase and product state.*

## 2026-06-07 03:12 CST Hourly Context Checkpoint
- Completed a planning-file checkpoint from the latest thread context.
- No business code was changed during the checkpoint.
- Key synced state:
  - Backend full regression latest known result remains `96 passed`.
  - Frontend build latest known result remains passing.
  - Current runtime remains local PM2 frontend/backend, with `agent_mode=stub` until real model env vars are configured.
  - GitHub remote is set to private repo `https://github.com/qq4440830-cmyk/zhuanbtc.git`.
  - GitHub CLI is not logged in on this machine; private repo push is blocked until the user completes manual token auth.
  - User said to leave repository auth until tomorrow and continue core work overnight.
- Next work direction after checkpoint:
  - Continue non-secret, non-live-trading work.
  - Prioritize lightweight Binance/order-flow data, risk/open-order engine quality, simulated-position review, and API-automation readiness.
  - Avoid anything requiring user API keys or GitHub credentials while user is sleeping.

## 2026-06-07 Overnight Core Work
- Left GitHub auth/push for tomorrow per user instruction.
- Added a history-based sizing downgrade in `backend/app/order_decision_engine.py`:
  - If judgment context contains `优先复盘`, eligible directional signals are forced to `trial`.
  - This prevents repeated losing coin/timeframe/direction setups from receiving `standard` or `strong` sizing.
  - `order_plan.reasons` now includes an explicit historical-lesson explanation.
- Added backend test coverage:
  - `test_priority_review_history_downgrades_size_to_trial`
  - focused order decision tests: `7 passed`
- Updated frontend order plan display:
  - `ai-futures-terminal/src/App.jsx`
  - `ai-futures-terminal/src/styles.css`
  - Shows up to three compact order-plan reasons below the position/stop/target grid.
  - Long reasons stay truncated and can be viewed on hover.
- Added local per-profile exchange credential skeleton:
  - `backend/app/profile_secrets.py`
  - `backend/tests/test_profile_secrets.py`
  - `backend/tests/test_profile_credentials_api.py`
  - `GET /api/profiles/{profile}/exchange-credentials?exchange=okx`
  - `PUT /api/profiles/{profile}/exchange-credentials`
  - Supports `okx` and `binance`.
  - Stores locally by default at `.local/profile_secrets.json`.
  - API responses return only masked status, never `api_secret` or `passphrase`.
- Updated safety/docs:
  - `.gitignore` now excludes `.local/`.
  - `backend/README.md` documents the credential skeleton and simulation-only boundary.
- Verification:
  - Backend full regression: `102 passed`
  - Frontend build: success
  - PM2 backend/frontend online
  - `/health`: `agent_mode=stub`, `order_flow_collector=enabled`, `liquidation_monitor=disabled`
  - Credential status smoke test returned unconfigured masked status for `rui/okx`.

### Follow-up Fix: Judgment Lessons in Live Signal Path
- Found an important gap after adding history-based trial downgrades:
  - History/performance APIs had a live price loader.
  - `LiveSignalService` used `HistoryService(self.repository)` without a price loader.
  - That meant the next live signal could fail to see settled stop-loss lessons and therefore not trigger `优先复盘`.
- Added a regression test:
  - `test_live_signal_service_uses_live_price_for_judgment_lessons`
  - It creates two BTC 15m long snapshots that are below stop using current OKX price and expects `优先复盘` in future judgment context.
- Fixed `backend/app/live_signal_service.py`:
  - internal history service now uses `price_loader=lambda coin: self.okx_client.fetch_last_price(coin)`.
- Verification:
  - focused service test: `1 passed`
  - live signal service tests: `9 passed`
  - backend full regression: `103 passed`
  - PM2 backend restarted and `/health` returned ok.

### Follow-up Fix: Profile Ownership for Paper Positions
- Found a profile-isolation hole in `PositionService.create_from_snapshot`:
  - The method accepted `snapshot_id` and `profile_id`.
  - It did not verify that the snapshot belonged to the requested profile.
  - In a three-user local tool, this could let `user2` create a paper position from `rui`'s historical judgment if the ID was known.
- Added regression test:
  - `test_create_simulated_position_rejects_cross_profile_snapshot`
- Fixed `backend/app/position_service.py`:
  - Normalize requested profile with `get_profile_config`.
  - Reject snapshots where `payload.profile_id` does not match the selected profile.
  - Store the normalized profile id on the created paper position.
- Verification:
  - focused profile isolation test: `1 passed`
  - position service/API tests: `11 passed`
  - backend full regression: `104 passed`
  - PM2 backend restarted and `/health` returned ok.

## 2026-06-07 GitHub Sync
- User switched from private-only preference to using the public/open GitHub repository after manual auth was troublesome.
- Verified remote:
  - `https://github.com/qq4440830-cmyk/zhuanbtc`
  - visibility: `PUBLIC`
- Created local initial commit:
  - `cf4b06a Initial AI futures decision system`
- First push attempt failed:
  - `fatal: could not read Username for 'https://github.com': Device not configured`
  - Cause: GitHub CLI was authenticated, but Git credential integration was not set up yet.
- Fixed with:
  - `gh auth setup-git`
- Pushed successfully:
  - `main -> origin/main`
  - local `main` now tracks `origin/main`
- Security note:
  - User pasted a GitHub token into chat during troubleshooting.
  - The token should be revoked in GitHub and replaced with a new one after this push.
