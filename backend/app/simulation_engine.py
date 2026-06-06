def simulate_position(
    capital: float,
    leverage: int,
    entry_price: float,
    stop_loss: float,
    take_profit: float,
    side: str = "long",
) -> dict[str, float]:
    position_value = capital * leverage
    quantity = position_value / entry_price if entry_price else 0.0
    if side == "short":
        stop_loss_pct = ((stop_loss - entry_price) / entry_price) * 100 if entry_price else 0.0
        take_profit_pct = ((entry_price - take_profit) / entry_price) * 100 if entry_price else 0.0
    else:
        stop_loss_pct = ((entry_price - stop_loss) / entry_price) * 100 if entry_price else 0.0
        take_profit_pct = ((take_profit - entry_price) / entry_price) * 100 if entry_price else 0.0
    return {
        "position_value": position_value,
        "quantity": quantity,
        "stop_loss_pct": stop_loss_pct,
        "take_profit_pct": take_profit_pct,
    }


def evaluate_position(
    side: str,
    capital: float,
    leverage: int,
    entry_price: float,
    mark_price: float,
) -> dict[str, float | str]:
    position_value = capital * leverage
    quantity = position_value / entry_price if entry_price else 0.0
    move = mark_price - entry_price
    if side == "short":
        move *= -1
    pnl_usd = quantity * move
    pnl_pct = (pnl_usd / capital) * 100 if capital else 0.0
    status = "盈利中" if pnl_usd > 0 else "亏损中" if pnl_usd < 0 else "持平"
    return {
        "position_value": position_value,
        "quantity": quantity,
        "pnl_usd": pnl_usd,
        "pnl_pct": pnl_pct,
        "status": status,
    }


def analyze_wrong_direction(position: dict, market: dict) -> dict:
    side = position["side"]
    mark_price = float(position["mark_price"])
    entry_price = float(position["entry_price"])
    stop_loss = float(position["stop_loss"])
    order_book_imbalance = float(market.get("order_book_imbalance", 0.0))
    open_interest_change = float(market.get("open_interest_change", 0.0))
    funding_rate = float(market.get("funding_rate", 0.0))
    higher_timeframe_bias = str(market.get("higher_timeframe_bias", "neutral"))

    adverse_move_pct = ((entry_price - mark_price) / entry_price) * 100 if side == "long" else ((mark_price - entry_price) / entry_price) * 100
    stop_distance_pct = ((entry_price - stop_loss) / entry_price) * 100 if side == "long" else ((stop_loss - entry_price) / entry_price) * 100
    stop_usage_pct = (adverse_move_pct / stop_distance_pct) * 100 if stop_distance_pct > 0 else 100.0

    bias_against_position = (side == "long" and higher_timeframe_bias == "bearish") or (
        side == "short" and higher_timeframe_bias == "bullish"
    )
    order_book_against_position = (side == "long" and order_book_imbalance < -0.12) or (
        side == "short" and order_book_imbalance > 0.12
    )

    reasons: list[str] = []
    if bias_against_position:
        reasons.append("大周期方向已经和当前持仓相反，继续硬扛容易把短线错误放大。")
    if order_book_against_position:
        reasons.append("盘口深度正在朝不利方向倾斜，说明主动承接并不站在这边。")
    if stop_usage_pct >= 70:
        reasons.append("当前价格已经逼近预设止损区，留给这单的修复空间不多。")
    if open_interest_change > 0.15:
        reasons.append("持仓继续堆积，但价格没有朝有利方向走，容易演变成挤仓。")
    if abs(funding_rate) > 0.001:
        reasons.append("资金费率已经偏热，短线继续硬扛的性价比下降。")

    severe_alignment = bias_against_position and order_book_against_position and stop_usage_pct >= 70

    if severe_alignment:
        action = "立即止损"
        risk_level = "高"
    elif bias_against_position or order_book_against_position or open_interest_change > 0.15:
        action = "分批减仓"
        risk_level = "中"
    else:
        action = "等反弹退出"
        risk_level = "低"

    if not reasons:
        reasons.append("当前错误方向的证据还不算极端，但也不适合继续扩大仓位。")

    return {
        "mode": "wrong_direction",
        "action": action,
        "risk_level": risk_level,
        "max_stop_loss": position["stop_loss"],
        "reasons": reasons,
        "notes": [
            "本金保护优先",
            "禁止补仓摊平",
            f"当前已消耗约 {max(stop_usage_pct, 0):.0f}% 的止损缓冲。",
        ],
    }
