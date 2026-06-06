from pydantic import BaseModel


class DecisionSnapshotCreate(BaseModel):
    profile_id: str = "rui"
    coin: str
    timeframe: str
    direction: str
    confidence: int
    bull_summary: str
    bear_summary: str
    adjudicator_summary: str
    signal_direction: str
    signal_price: float
    entry_low: float | None = None
    entry_high: float | None = None
    stop_loss: float | None = None
    target_price: float | None = None


class DecisionSnapshot(BaseModel):
    id: int
    payload: DecisionSnapshotCreate
    created_at: str | None = None


class DirectionBreakdown(BaseModel):
    long: int = 0
    short: int = 0
    wait: int = 0
    manual: int = 0
    blocked: int = 0
    observe: int = 0


class HistorySummary(BaseModel):
    profile_id: str | None = None
    total_snapshots: int
    average_confidence: float
    average_confidence_by_coin: dict[str, float]
    direction_breakdown: DirectionBreakdown
    latest_coin: str | None = None
    latest_timeframe: str | None = None
    latest_direction: str | None = None


class HistoryPerformanceItem(BaseModel):
    snapshot_id: int
    profile_id: str = "rui"
    coin: str
    timeframe: str
    created_at: str | None = None
    final_verdict: str
    bull_summary: str = ""
    bear_summary: str = ""
    adjudicator_summary: str = ""
    signal_direction: str
    signal_price: float
    entry_price: float | None = None
    entry_low: float | None = None
    entry_high: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None
    reference_price: float | None = None
    move_pct: float | None = None
    status: str
    outcome: str = "未评估"
    target_distance_pct: float | None = None
    stop_distance_pct: float | None = None
    current_pnl_usd_100: float | None = None
    projected_profit_usd_100: float | None = None
    projected_loss_usd_100: float | None = None
    risk_reward_ratio: float | None = None
    settlement_state: str = "未结算"
    settled_pnl_usd_100: float | None = None
    review_note: str | None = None


class HistoryPerformance(BaseModel):
    profile_id: str | None = None
    total_snapshots: int
    base_capital_usd: float
    evaluable_snapshots: int
    winning_snapshots: int
    losing_snapshots: int
    target_hits: int
    stop_hits: int
    open_signals: int
    settled_snapshots: int
    unresolved_snapshots: int
    settled_win_rate: float
    win_rate: float
    average_move_pct: float
    items: list[HistoryPerformanceItem]


class JudgmentLesson(BaseModel):
    coin: str
    timeframe: str
    signal_direction: str
    total_signals: int
    settled_signals: int
    target_hits: int
    stop_hits: int
    hit_rate: float
    review_status: str
    lesson: str
    action_hint: str


class JudgmentLibrary(BaseModel):
    profile_id: str | None = None
    total_groups: int
    low_hit_rate_groups: int
    needs_data_review: bool
    needs_model_review: bool
    lessons: list[JudgmentLesson]


class SimulatedPositionCreate(BaseModel):
    snapshot_id: int
    coin: str
    side: str
    capital: float
    leverage: int
    entry_price: float
    stop_loss: float
    take_profit: float
    profile_id: str = "rui"


class SimulatedPosition(BaseModel):
    id: int
    payload: SimulatedPositionCreate


class SimulatedPositionRequest(BaseModel):
    snapshot_id: int
    capital: float
    leverage: int
    profile: str | None = None


class SimulatedSignalPositionRequest(BaseModel):
    coin: str
    timeframe: str
    profile: str | None = None


class PositionReport(BaseModel):
    position_id: int
    snapshot_id: int
    coin: str
    profile_id: str = "rui"
    side: str
    capital: float
    leverage: int
    entry_price: float
    current_price: float | None = None
    stop_loss: float
    take_profit: float
    pnl_usd: float | None = None
    pnl_pct: float | None = None
    status: str
    bull_summary: str = ""
    bear_summary: str = ""
    adjudicator_summary: str = ""
    review_note: str | None = None


class AiHelpRequest(BaseModel):
    coin: str
    timeframe: str
    side: str
    capital: float
    leverage: int
    quantity: float
    entry_price: float | None = None
    stop_loss: float | None = None
    take_profit: float | None = None


class AiHelpResponse(BaseModel):
    coin: str
    timeframe: str
    side: str
    current_price: float
    entry_price: float
    quantity: float
    capital: float
    leverage: int
    coin_value_usd: float
    notional_usd: float
    unrealized_pnl_usd: float
    unrealized_pnl_pct: float
    max_stop_loss: float | None = None
    target_price: float | None = None
    risk_level: str
    action: str
    higher_timeframe: str
    higher_timeframe_bias: str
    judgment_warning: str | None = None
    reasons: list[str]
    notes: list[str]
