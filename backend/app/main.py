from contextlib import asynccontextmanager
import os

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from app.db import get_database_url
from app.history_service import HistoryService
from app.liquidation_monitor import BinanceLiquidationMonitor, RollingLiquidationStore
from app.live_signal_service import LiveSignalService
from app.market_signal_engine import ChartCandle
from app.models import (
    AiHelpRequest,
    AiHelpResponse,
    DecisionSnapshot,
    HistoryPerformance,
    HistorySummary,
    JudgmentLibrary,
    PositionReport,
    SimulatedPosition,
    SimulatedPositionRequest,
    SimulatedSignalPositionRequest,
)
from app.position_service import PositionService
from app.order_flow_collector import BinanceOrderFlowCollector, OrderFlowStore
from app.profile_secrets import (
    ExchangeCredentialInput,
    ExchangeCredentialStatus,
    LocalProfileSecretStore,
)
from app.repositories import InMemoryDecisionRepository, PostgresDecisionRepository
from app.signal_engine import Signal
from app.profile_config import get_profile_config


liquidation_store = RollingLiquidationStore()
liquidation_monitor: BinanceLiquidationMonitor | None = None
order_flow_store = OrderFlowStore()
order_flow_collector: BinanceOrderFlowCollector | None = None
profile_secret_store = LocalProfileSecretStore.from_env()


@asynccontextmanager
async def lifespan(app: FastAPI):
    global liquidation_monitor, order_flow_collector
    if _env_bool("BINANCE_ORDER_FLOW_COLLECTOR_ENABLED", True):
        coins = _env_list("BINANCE_ORDER_FLOW_COLLECTOR_COINS", ["BTC", "ETH", "SOL", "BNB", "XRP"])
        order_flow_collector = BinanceOrderFlowCollector(
            order_flow_store,
            live_signal_service.binance_client,
            coins,
            interval_seconds=_env_float("BINANCE_ORDER_FLOW_COLLECTOR_INTERVAL", 15.0),
            trade_limit=_env_int("BINANCE_ORDER_FLOW_COLLECTOR_LIMIT", 120),
            large_trade_threshold_usd=_env_float("BINANCE_LARGE_TRADE_THRESHOLD_USD", 50_000),
        )
        order_flow_collector.start()
    if _env_bool("BINANCE_LIQUIDATION_MONITOR_ENABLED", False):
        coins = _env_list("BINANCE_LIQUIDATION_MONITOR_COINS", ["BTC", "ETH", "SOL", "BNB", "XRP"])
        liquidation_monitor = BinanceLiquidationMonitor(liquidation_store, coins)
        liquidation_monitor.start()
    yield
    if order_flow_collector:
        await order_flow_collector.stop()
        order_flow_collector = None
    if liquidation_monitor:
        await liquidation_monitor.stop()
        liquidation_monitor = None


app = FastAPI(title="AI Futures Backend", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

try:
    default_repository = PostgresDecisionRepository(get_database_url())
except Exception:
    default_repository = InMemoryDecisionRepository()

live_signal_service = LiveSignalService(
    repository=default_repository,
    liquidation_store=liquidation_store,
    order_flow_store=order_flow_store,
)
history_service = HistoryService(
    default_repository,
    price_loader=lambda coin: live_signal_service.okx_client.fetch_last_price(coin),
)
position_service = PositionService(
    default_repository,
    price_loader=lambda coin: live_signal_service.okx_client.fetch_last_price(coin),
)


@app.get("/health")
def health() -> dict[str, str]:
    return {
        "status": "ok",
        "service": "ai-futures-backend",
        "agent_mode": live_signal_service.agent_mode,
        "order_flow_collector": "enabled" if order_flow_collector else "disabled",
        "liquidation_monitor": "enabled" if liquidation_monitor else "disabled",
    }


@app.get("/api/signals/{coin}", response_model=Signal)
def signal_for_coin(
    coin: str,
    timeframe: str = Query(..., description="周期，例如 1m, 5m, 15m, 30m, 1h, 4h, 1d"),
    profile: str | None = Query(None, description="本地使用者配置，例如 rui, user2, user3"),
) -> Signal:
    try:
        return live_signal_service.get_signal(coin, timeframe, profile_id=profile)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/candles/{coin}", response_model=list[ChartCandle])
def candles_for_coin(
    coin: str,
    timeframe: str = Query(..., description="周期，例如 1m, 5m, 15m, 30m, 1h, 4h, 1d"),
    limit: int = Query(48, ge=2, le=240, description="K线数量"),
) -> list[ChartCandle]:
    try:
        return live_signal_service.get_candles(coin, timeframe, limit=limit)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/history/snapshots", response_model=list[DecisionSnapshot])
def list_history_snapshots(
    limit: int = Query(20, ge=1, le=100, description="返回最近快照数量"),
    profile: str | None = Query(None, description="本地使用者配置，例如 rui, user2, user3"),
) -> list[DecisionSnapshot]:
    return history_service.list_snapshots(limit=limit, profile_id=profile)


@app.get("/api/history/summary", response_model=HistorySummary)
def history_summary(profile: str | None = Query(None, description="本地使用者配置，例如 rui, user2, user3")) -> HistorySummary:
    return history_service.build_summary(profile_id=profile)


@app.get("/api/history/performance", response_model=HistoryPerformance)
def history_performance(
    limit: int = Query(20, ge=1, le=100, description="返回最近用于纸面表现的快照数量"),
    profile: str | None = Query(None, description="本地使用者配置，例如 rui, user2, user3"),
) -> HistoryPerformance:
    return history_service.build_performance(limit=limit, profile_id=profile)


@app.get("/api/history/judgment-library", response_model=JudgmentLibrary)
def judgment_library(
    limit: int = Query(200, ge=1, le=500, description="返回最近用于教训库的快照数量"),
    profile: str | None = Query(None, description="本地使用者配置，例如 rui, user2, user3"),
) -> JudgmentLibrary:
    return history_service.build_judgment_library(limit=limit, profile_id=profile)


@app.get("/api/profiles/{profile}/exchange-credentials", response_model=ExchangeCredentialStatus)
def profile_exchange_credential_status(
    profile: str,
    exchange: str = Query("okx", description="交易所，例如 okx 或 binance"),
) -> ExchangeCredentialStatus:
    try:
        return profile_secret_store.status(profile, exchange)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.put("/api/profiles/{profile}/exchange-credentials", response_model=ExchangeCredentialStatus)
def save_profile_exchange_credentials(
    profile: str,
    request: ExchangeCredentialInput,
) -> ExchangeCredentialStatus:
    try:
        return profile_secret_store.save(profile, request)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/positions/simulate", response_model=SimulatedPosition)
def create_simulated_position(request: SimulatedPositionRequest) -> SimulatedPosition:
    try:
        return position_service.create_from_snapshot(
            snapshot_id=request.snapshot_id,
            capital=request.capital,
            leverage=request.leverage,
            profile_id=request.profile or "rui",
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/positions/simulate-from-signal", response_model=SimulatedPosition)
def create_simulated_position_from_signal(request: SimulatedSignalPositionRequest) -> SimulatedPosition:
    try:
        signal = live_signal_service.get_signal(request.coin, request.timeframe, profile_id=request.profile)
        return position_service.create_from_signal_plan(signal, profile_id=request.profile or "rui")
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.get("/api/positions", response_model=list[PositionReport])
def list_simulated_positions(
    limit: int = Query(20, ge=1, le=100, description="返回最近模拟仓位数量"),
    profile: str | None = Query(None, description="本地使用者配置，例如 rui, user2, user3"),
) -> list[PositionReport]:
    profile_id = get_profile_config(profile).profile_id if profile else None
    return position_service.list_reports(limit=limit, profile_id=profile_id)


@app.post("/api/ai-help/wrong-way", response_model=AiHelpResponse)
def ai_help_wrong_way(request: AiHelpRequest) -> AiHelpResponse:
    try:
        return live_signal_service.build_ai_help(
            coin=request.coin,
            timeframe=request.timeframe,
            side=request.side,
            capital=request.capital,
            leverage=request.leverage,
            quantity=request.quantity,
            entry_price=request.entry_price,
            stop_loss=request.stop_loss,
            take_profit=request.take_profit,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


def _env_bool(name: str, default: bool) -> bool:
    raw = os.getenv(name)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_list(name: str, default: list[str]) -> list[str]:
    raw = os.getenv(name)
    if not raw:
        return default
    values = [item.strip().upper() for item in raw.split(",") if item.strip()]
    return values or default


def _env_float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default
