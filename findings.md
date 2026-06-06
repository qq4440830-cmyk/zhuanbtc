# Findings & Decisions

## Product Direction
- The product is an **AI single-order decision system** for mainstream crypto futures, not copy-trading and not a clone of Polymarket tooling.
- SP transcript content is used mainly for its **layered decision logic**:
  - evidence collection
  - bull/bear debate
  - neutral adjudication
  - risk veto
  - history/backtesting mindset
- The user wants the system to feel **alive and evidence-bound**. If larger market context invalidates one side, that side should weaken instead of forcing template reasons.
- The user wants both **manual execution guidance** and future **automatic execution readiness**, with simulation first.

## Core Requirements
- Chinese-first interface.
- Simple, clear, decision-oriented UI rather than exchange-like density.
- Coin and timeframe selection for:
  - `1分钟`, `5分钟`, `15分钟`, `30分钟`, `1小时`, `4小时`, `日线`
- Main output should include:
  - direction
  - confidence
  - suggested entry range
  - stop loss
  - take profit
  - suggested action
  - final verdict
  - reasons
- `1分钟` judgments should **not** be stored into long-term historical learning.
- Historical performance should be expressed on a **100 USDT** standard basis.
- Wrong-direction handling is mandatory:
  - user inputs amount / leverage / quantity only when needed
  - system should output rescue or unwind analysis
  - maximum stop-loss and capital protection come first

## SP-Inspired Logic That Matters
- Most Polymarket-specific repositories are not direct product dependencies.
- The reusable value is the **logic pattern**, not one-to-one repo cloning.
- Valuable SP-style buckets for this project:
  - multi-role reasoning (`bull / bear / adjudicator`)
  - structured evidence transformation
  - market/news/macro as evidence inputs
  - performance review and judgment memory
  - execution gating rather than raw prediction
- The user specifically wants the UI/reference area to explain **which SP-style logic buckets were used**, not to waste space restating mandatory low-level inputs like “K线” or “资金费率”.

## SP Six-Layer Translation for OKX Futures
- The important SP passage is not about copying Polymarket. It is a six-layer trading-system model that also applies to OKX futures:
  - **Brain / AI reasoning:** model-backed strategy reasoning that estimates whether the current price has edge, not just whether the latest candle is green or red.
  - **Orchestration:** bull, bear, and risk/adjudicator roles must produce a decision cycle. The adjudicator needs structured control over the final action, while deterministic risk rules keep veto power.
  - **Data and market signals:** OKX candles, order book, funding, open interest, volume, news, macro, and later additional market context define the system's ceiling.
  - **Market intelligence:** Polymarket whale/ranking tools translate here into crypto-specific flows such as large trades, liquidation pressure, exchange flow, sector rotation, sentiment, and alerts.
  - **Backtesting and simulation:** historical snapshots, 100 USDT performance, judgment library, and simulated positions are the proof layer before any live trading.
  - **Execution infrastructure:** keep real execution disabled until the first five layers show stable simulated edge, with strict key storage and manual confirmation before any live order.
- This changes the planning emphasis: do not treat “接真实模型” as a cosmetic LLM wrapper. The model must enter the adjudication and risk-gating loop with structured outputs that can be measured later.

## Live Data and Backend Findings
- OKX public futures endpoints are enough to run the first live system without private API keys.
- Current integrated OKX evidence includes:
  - candles
  - funding rate
  - open interest
  - 24h volume
  - order-book imbalance/depth summary
- Candle endpoint supports frontend chart rendering.
- Live signal flow now normalizes evidence before judgment.
- PostgreSQL persistence is wired for:
  - decision snapshots
  - simulated positions
- History endpoints now exist:
  - `/api/history/snapshots`
  - `/api/history/summary`
  - `/api/history/performance`
  - `/api/history/judgment-library`
- Simulated position endpoints now exist:
  - `POST /api/positions/simulate`
  - `GET /api/positions`

## AI / Decision Engine Findings
- Role architecture currently is:
  - bull
  - bear
  - adjudicator
- There is already a configurable provider boundary:
  - default local stub
  - OpenAI-compatible client path available
  - failure falls back to local stub
- The model-backed path now supports a structured `action` field. `adjudicator.action` can set the initial final action to `建议手动下单`, `继续观察`, or `禁止下单` before deterministic guardrails apply.
- The role chain now includes an execution-preflight `auditor` agent after the adjudicator:
  - reviews whether bull/bear/adjudicator claims match the evidence
  - can downgrade `建议手动下单` to `继续观察` or `禁止下单`
  - can downgrade `继续观察` to `禁止下单`
  - cannot upgrade `继续观察` or `禁止下单` into `建议手动下单`
  - prepares the architecture for later API automation without trusting one裁决角色 blindly
- Current `/health` exposes `agent_mode` so we can see whether the system is using `stub` or a real model-backed path.
- Current local PM2 runtime is still `agent_mode=stub` because no `AGENT_LLM_*` variables are configured in the shell/PM2 environment.
- Binance USDT-M Futures public data is now available as an OKX external reference source:
  - mark price / last price reference
  - funding rate
  - open interest
  - 24H quote volume
- Binance context is included in `EvidencePacket.external_market_context`, appears in reference sources, and is sent into the model prompt as `外部市场参照`.
- Deterministic guardrails are already in place to prevent reckless output:
  - `观望` => `继续观察`
  - low confidence => `继续观察`
  - high risk => `禁止下单`
  - missing stop/target => `继续观察`
- Judgment-library lessons are now fed into the decision chain. If a coin/timeframe/direction group repeatedly underperforms, the system can downgrade confidence and push toward review instead of repeating the same mistake.
- The order decision engine now treats `优先复盘` as a hard sizing downgrade:
  - weak/unsafe signals still remain blocked
  - otherwise eligible `standard` or `strong` setups are forced down to `trial`
  - the frontend displays the reason so the user can see that history, not random hesitation, caused the smaller size
- This directly supports the user's rule: every losing order should preserve the opening reason and prevent repeated mistakes from being opened at normal size.
- Important service-level fix: `LiveSignalService` now builds its internal `HistoryService` with OKX latest-price loading.
  - Before this, history/performance APIs could evaluate target/stop with live prices, but the signal-generation path's judgment context could miss settled stop-loss lessons.
  - Now same coin/timeframe/direction stop-loss history can produce `优先复盘` during the next signal cycle.
  - This makes the history-based order-plan downgrade operational, not merely a UI/API statistic.

## Historical Learning Findings
- Historical performance is now computed on a standard `100 USDT` basis.
- Returned historical metrics include:
  - `current_pnl_usd_100`
  - `projected_profit_usd_100`
  - `projected_loss_usd_100`
  - `risk_reward_ratio`
- History now distinguishes states such as:
  - `进行中`
  - `已到止盈`
  - `已到止损`
  - `未开方向`
  - `缺少参考价`
- Judgment library groups by:
  - coin
  - timeframe
  - direction
- Judgment library outputs status categories:
  - `继续积累`
  - `谨慎使用`
  - `优先复盘`
- This supports the user’s desired “own judgment database” idea: early low accuracy is acceptable if mistakes are accumulated and reused to avoid repetition later.

## Frontend / UX Findings
- The user repeatedly wants the UI to prioritize **what should be done now** over explanation-heavy layout.
- K-line is required, but it can live in a drawer or secondary area if the primary decision stays obvious.
- Historical performance is more useful **inside the K-line context** than in a separate floating panel.
- Hit rate should be visible near timeframe selection because it directly affects whether a timeframe deserves attention.
- Reference-source content should be compact:
  - short labels
  - truncated lines
  - hover to reveal full text
  - no long overflowing “SP参考逻辑：...” lines
- Current price needs to be visually strong and tied to live direction color:
  - green for bullish bias
  - red for bearish bias
  - gray for wait/neutral
- Funding rate display should explain payer direction, not only show the raw rate:
  - positive funding means longs pay shorts
  - negative funding means shorts pay longs
- Whale/liquidation information is not currently available from the existing OKX public evidence chain. To show whale order direction and likely liquidation prices, the system needs one or more extra sources:
  - exchange large-trade / liquidation order streams where available
  - aggregated liquidation heatmap providers such as Coinglass-style data if API access is available
  - on-chain or exchange-flow sources for large BTC/ETH movement
  - order-book wall detection as a weaker proxy when true whale positions are unavailable
- Order-plan reasons are now visible in the main decision panel:
  - only the first three reasons are shown to keep the panel compact
  - long text is ellipsized
  - native hover title shows the full reason
  - this is important for explaining why the system says `试单`, `禁开`, or reduced size

## Bugs / Surprises Worth Remembering
- Frontend blanked out when `reference_sources` was missing in fallback signal data and the UI tried to call `.slice()` on `undefined`.
- History panel falsely showed “历史接口暂时不可用” because frontend requested `limit=120` while backend validates `limit<=100`.
- Event strings initially leaked raw prefixes like `neutral:`. These were display-cleanup issues, not required semantics.
- Source/reference cards were taking too much space before being compacted into smaller cards with hover details.
- This workspace is not a git repository, so git-based change recovery is unavailable; planning files are the durable memory source.

## Current Project Truth
- Backend has moved beyond mock-only status: it already supports live data, persistence, history analysis, judgment memory, and simulated positions.
- The biggest unfinished backend item is still **real model-backed bull/bear/adjudicator reasoning**.
- The biggest unfinished product item is refining the system so historical lessons feed future decisions even more clearly and consistently.

## Quant Framework Direction
- UI polish is no longer the near-term priority. The user rejected the V2 mockup and clarified that UI can remain simple for now; the next real goal is building the overall data foundation.
- The project should be organized like a lightweight crypto AI quant framework with five modules:
  - Price: K-lines, trade ticks, order book, order-flow features.
  - Money Flow: funding, OI, long/short ratio, liquidation, large trades, exchange/on-chain flows.
  - Sentiment: news, social feeds, official announcements, event scoring.
  - Risk: max loss, drawdown, consecutive losses, risk score, dynamic sizing.
  - Execution: simulation first, then future guarded order execution.
- The current order decision model is too coarse. It mixes direction and permission via `建议手动下单 / 继续观察 / 禁止下单`; futures trading needs separate fields for `long / short / hold`, `permission`, `position size`, `stop`, and `targets`.
- Bearish evidence should create a short candidate when risk and opportunity scores pass. It should not automatically become `禁止下单`.
- The opening logic should avoid two bad extremes: never opening because everything is "risky", and opening fixed-size positions regardless of risk. The user wants risk-score-based sizing and stop/take-profit proportions, similar to a quantitative bot.

## Hardware Constraint
- The current deployment target is one Mac mini 4 host that needs to run continuously and collect real-time data.
- Therefore the data architecture should stay lightweight:
  - Prefer HTTP polling plus a small number of WebSocket streams over broad full-market streaming.
  - Track only selected symbols and timeframes first, not the whole exchange universe.
  - Store aggregated features and decision snapshots; avoid long-term full tick/order-book archival at the beginning.
  - Use PostgreSQL for now; defer ClickHouse, Redpanda, and Grafana until data volume justifies them.
  - Use short in-memory rolling windows for tick/order-flow calculations and persist only derived metrics.
  - Keep all jobs bounded by interval, symbol count, retention, and timeout so the Mac mini remains usable.

## Small-Team Usage Constraint
- The expected user count is at most three people.
- Do not build a heavy SaaS-style multi-tenant system, complex admin backend, billing/auth flows, or organization management.
- The practical target is a small local/team tool where each person can enter their own API credentials and run their own profile.
- Recommended shape:
  - `profiles`: simple user labels such as `rui`, `user2`, `user3`.
  - Each profile has independent exchange API settings, risk parameters, and simulated/live execution switch.
- Default every profile to simulation-only.
- Store secrets outside ordinary UI output and never show API keys after saving.
- Keep all signal/history/order records tagged by profile so one person's run does not pollute another person's results.
- Avoid complex login unless remote network access becomes necessary; for local-only usage, a profile selector plus local secret storage is enough.
- Decision snapshots are now tagged by `profile_id`, and history/performance/judgment-library endpoints can filter by profile.
- Paper-position reports now include the original bull/bear/adjudicator opening reasons plus a review note, so losing or floating-loss positions can be reviewed before repeating the same setup.
- K-line history rows now keep unopened signals compact; full open price / stop / target / PnL columns are reserved for directional records.
- The GitHub remote should remain private. Local git is initialized and points to `https://github.com/qq4440830-cmyk/zhuanbtc.git`, but no push should happen until the machine is authenticated to an authorized GitHub account.
- A local profile credential skeleton now exists:
  - module: `backend/app/profile_secrets.py`
  - APIs:
    - `GET /api/profiles/{profile}/exchange-credentials?exchange=okx`
    - `PUT /api/profiles/{profile}/exchange-credentials`
  - supported exchanges: `okx`, `binance`
  - default local file: `.local/profile_secrets.json`
  - API responses never return `api_secret` or `passphrase`; they only show `configured`, masked key, and passphrase presence
  - `.local/` is ignored by git
  - saving credentials does not enable live trading; `SIMULATION_ONLY=true` remains the default
- Snapshot-based simulated position creation now enforces profile ownership.
  - Before the fix, a user who knew another user's `snapshot_id` could create a paper position from that snapshot.
  - `PositionService.create_from_snapshot` now normalizes the requested profile and rejects snapshots whose `payload.profile_id` does not match.
  - This keeps learning records, paper positions, and later API automation boundaries from crossing between `rui / user2 / user3`.

## Data Source Priority Update
- User provided a practical source table and explicitly warned not to blindly copy the video's tool stack.
- The correct evaluation order for each data source is:
  - Does it have an official/free API?
  - Can it be fetched in real time?
  - Does it directly improve order decisions?
  - Can one Mac mini handle it continuously?
- First batch should be:
  - Kline / OHLCV: Binance + OKX.
  - OrderBook: OKX summary already exists; add Binance depth/imbalance next.
  - Funding: Binance + OKX already exists.
  - OI: Binance + OKX already exists.
  - Liquidation: add Binance `forceOrder` stream or lightweight polling/stream wrapper.
- Second batch should be:
  - Long/Short Ratio from Binance Futures API.
  - Taker buy/sell volume and aggregate trades from Binance.
  - Large-trade features computed locally from aggregate trades.
- Third batch:
  - FRED macro data, likely needs a free FRED API key from the user.
  - Arkham / CryptoQuant / Glassnode for on-chain and whale flow, likely needs user account/API access and may be partially paid.
  - X/Twitter sentiment, likely requires developer account and may be paid.
- First batch Binance public market data should not require the user to manually provide API keys.
- Implemented first lightweight Binance expansion:
  - Order-book summary from `/fapi/v1/depth`.
  - Global long/short account ratio from `/futures/data/globalLongShortAccountRatio`.
  - Taker buy/sell volume ratio from `/futures/data/takerlongshortRatio`.
  - Liquidation force-order payload parser for future WebSocket ingestion.
  - Live signal external-market context now includes Binance order-book imbalance, long/short ratio, and taker buy/sell ratio.
- Added lightweight profile configuration for exactly three local users:
  - `rui`, `user2`, `user3`.
  - `/api/signals/{coin}` accepts `profile=...` and the frontend has a compact profile selector.
  - `order_plan` now reports `profile_id`, `simulation_only`, and `live_enabled`; default remains simulation-only.
- Added Binance liquidation-pressure foundation:
  - `RollingLiquidationStore` keeps a bounded in-memory window, avoiding heavy tick/database storage on the Mac mini.
  - `BinanceLiquidationMonitor` can subscribe only to configured `<symbol>@forceOrder` streams.
  - The WebSocket monitor is default-disabled via `BINANCE_LIQUIDATION_MONITOR_ENABLED=false`.
  - When events exist, the evidence context shows long/short liquidation totals, pressure, and largest forced-order size.
  - Risk/opportunity scoring now penalizes entries on the same side as strong liquidation pressure.
- The UI/UX role should cooperate with the backend/data structure roles:
  - If the structure engineers deem a data point important in early testing, the UI may display it directly even if it later turns out to be low value.
  - After real testing, weak or noisy fields can be hidden, folded into details, or removed from the main view.
  - UI should remain an adaptive data surface, not a blocker for core data/decision work.

## Context Checkpoint Rule
- User requested hourly context preservation to avoid losing information and restarting from scratch.
- A Codex heartbeat automation was created to remind this thread once per hour to sync important context into `task_plan.md`, `findings.md`, and `progress.md`.
- Manual checkpoints should also happen after key data-source additions, risk/order-engine changes, test milestones, or user constraint changes.

## Private Repository / GitHub Sync
- User provided the private repository `https://github.com/qq4440830-cmyk/zhuanbtc.git`.
- Local Git has been initialized and `origin` points to that private repository.
- User later chose to use the public/open repository path after GitHub auth was troublesome.
- Current repository visibility is public.
- `.gitignore` exists to keep local-only files out of the repository:
  - `.venv`
  - `node_modules`
  - frontend build output
  - `.npm-cache`
  - `.DS_Store`
  - `.env`
  - Superpowers runtime state
- GitHub CLI is now authenticated on this machine.
- Manual auth path used:
  - create a GitHub classic token
  - scopes: `repo` and `read:org`
  - run `gh auth login --hostname github.com --with-token`
  - paste token into terminal, then finish stdin with `Ctrl + D`
- `gh auth setup-git` was needed before `git push` could read credentials.
- Initial local commit was pushed to `origin/main`.
- The user pasted a GitHub token into chat during troubleshooting. Even though the push succeeded, that token should be revoked in GitHub and replaced with a fresh one if future pushes are needed.

## Resources
- Frontend prototype: `ai-futures-terminal/`
- Backend API: `backend/`
- Transcript source: `sp.txt`
- Tool inventory: `docs/repository-inventory.md`
- Formal spec: `docs/superpowers/specs/2026-06-06-ai-single-order-system-design.md`
- MVP plan: `docs/superpowers/plans/2026-06-06-ai-single-order-system-mvp-plan.md`
- Local frontend: `http://127.0.0.1:5173/`
- Local backend: `http://127.0.0.1:8000/`
- Health: `http://127.0.0.1:8000/health`
