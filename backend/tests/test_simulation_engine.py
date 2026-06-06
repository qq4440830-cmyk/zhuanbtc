from app.simulation_engine import analyze_wrong_direction, simulate_position


def test_simulate_position_returns_position_metrics():
    result = simulate_position(
        capital=200,
        leverage=10,
        entry_price=60000,
        stop_loss=59100,
        take_profit=61800,
    )

    assert result["position_value"] == 2000
    assert round(result["quantity"], 8) == round(2000 / 60000, 8)
    assert round(result["stop_loss_pct"], 2) == 1.50
    assert round(result["take_profit_pct"], 2) == 3.00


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
    assert result["risk_level"] in {"高", "中", "低"}
    assert result["reasons"]
    assert "本金保护优先" in result["notes"]


def test_simulate_position_supports_short_side_distances():
    result = simulate_position(
        capital=200,
        leverage=10,
        entry_price=60000,
        stop_loss=60900,
        take_profit=58200,
        side="short",
    )

    assert result["position_value"] == 2000
    assert round(result["quantity"], 8) == round(2000 / 60000, 8)
    assert round(result["stop_loss_pct"], 2) == 1.50
    assert round(result["take_profit_pct"], 2) == 3.00


def test_analyze_wrong_direction_prefers_immediate_exit_when_multiple_risks_align():
    position = {
        "side": "short",
        "entry_price": 60000,
        "mark_price": 60780,
        "stop_loss": 60900,
        "capital": 200,
        "leverage": 10,
    }
    market = {
        "order_book_imbalance": 0.41,
        "open_interest_change": 0.22,
        "higher_timeframe_bias": "bullish",
        "funding_rate": 0.0012,
    }

    result = analyze_wrong_direction(position, market)

    assert result["action"] == "立即止损"
    assert result["risk_level"] == "高"
    assert any("大周期" in reason or "盘口" in reason for reason in result["reasons"])
