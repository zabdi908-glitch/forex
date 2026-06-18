import numpy as np
from strategies import get_regime, trade_quality

def compile_advanced_metrics(trades, equity_curve, initial_balance):
    """Transforms raw backtest trade arrays into a portfolio metrics sheet."""
    trades_clean = [float(t) for t in trades if not np.isnan(t)]
    
    if not trades_clean:
        return {
            "final_balance": round(initial_balance, 2), "trades": 0, "win_rate": 0.0,
            "avg_win": 0.0, "avg_loss": 0.0, "profit_factor": 0.0, "max_drawdown": 0.0,
            "sharpe_ratio": 0.0, "max_consec_losses": 0, "expectancy": 0.0, "equity_slope": 0.0
        }

    wins = [t for t in trades_clean if t > 0]
    losses = [t for t in trades_clean if t < 0]

    avg_win = np.mean(wins) if wins else 0.0
    avg_loss = abs(np.mean(losses)) if losses else 0.0
    
    sum_wins = sum(wins)
    sum_losses = abs(sum(losses))
    profit_factor = (sum_wins / sum_losses) if sum_losses > 0 else 0.0

    # 1. Max Drawdown Math
    eq_arr = np.array(equity_curve)
    peaks = np.maximum.accumulate(eq_arr)
    peaks = np.where(peaks == 0, 1.0, peaks)
    drawdowns = (peaks - eq_arr) / peaks * 100
    max_dd = np.max(drawdowns)

    # 2. Sharpe Ratio (Using Trade Returns Standard Profile)
    trade_std = np.std(trades_clean)
    sharpe = (np.mean(trades_clean) / trade_std * np.sqrt(252)) if trade_std > 0 else 0.0

    # 3. Maximum Consecutive Losses
    max_consec_losses = 0
    current_consec = 0
    for t in trades_clean:
        if t < 0:
            current_consec += 1
            if current_consec > max_consec_losses:
                max_consec_losses = current_consec
        else:
            current_consec = 0

    # 4. Mathematical Expectancy
    win_prob = len(wins) / len(trades_clean)
    loss_prob = 1.0 - win_prob
    expectancy = (win_prob * avg_win) - (loss_prob * avg_loss)

    # 5. Equity Curve Slope
    x = np.arange(len(eq_arr))
    slope = float(np.polyfit(x, eq_arr, 1)[0]) if len(x) > 1 else 0.0

    return {
        "final_balance": round(eq_arr[-1], 2),
        "trades": len(trades_clean),
        "win_rate": round(win_prob * 100, 2),
        "avg_win": round(avg_win, 2),
        "avg_loss": round(avg_loss, 2),
        "profit_factor": round(profit_factor, 2),
        "max_drawdown": round(max_dd, 2),
        "sharpe_ratio": round(sharpe, 2),
        "max_consec_losses": max_consec_losses,
        "expectancy": round(expectancy, 2),
        "equity_slope": round(slope, 4)
    }


def run_backtest(df, signals_fn, initial_balance=10000):
    df = df.reset_index(drop=True)
    balance = float(initial_balance)
    
    trades = []
    equity_curve = [balance]
    
    position = None
    entry = sl = tp = 0.0
    allocated_size = 0.0
    cooldown = 0
    
    base_spread = 0.00012
    max_slippage = 0.00008

    rolling_atr_mean = df["atr"].rolling(200).mean()
    past_regimes = []

    for i in range(1, len(df) - 1):
        row = df.iloc[i]
        next_row = df.iloc[i + 1]

        atr = row["atr"]
        atr_mean = rolling_atr_mean.iloc[i]

        if atr <= 0 or np.isnan(atr) or np.isnan(atr_mean):
            equity_curve.append(balance)
            continue

        regime = get_regime(df, i, rolling_atr_mean)
        past_regimes.append(regime["market_type"])
        if len(past_regimes) > 5: past_regimes.pop(0)

        peak = max(equity_curve) if equity_curve else initial_balance
        current_dd = ((peak - balance) / peak) * 100

        # =========================================================
        # 1. EXIT ENGINE TIMESTEP MONITOR
        # =========================================================
        if position is not None:
            high = row["High"]
            low = row["Low"]
            exit_price = None

            if regime["volatility"] == "high":
                sl_mult, tp_mult = 2.0, 2.0
            else:
                sl_mult, tp_mult = 1.4, 2.5

            if position == "buy":
                if regime["volatility"] == "high":
                    if low <= sl: exit_price = sl
                    elif high >= tp: exit_price = tp
                else:
                    if high >= tp: exit_price = tp
                    elif low <= sl: exit_price = sl
                    
            elif position == "sell":
                if regime["volatility"] == "high":
                    if high >= sl: exit_price = sl
                    elif low <= tp: exit_price = tp
                else:
                    if low <= tp: exit_price = tp
                    elif high >= sl: exit_price = sl

            if exit_price is not None:
                pnl = (exit_price - entry) * allocated_size * 100000 if position == "buy" else (entry - exit_price) * allocated_size * 100000
                balance += pnl
                trades.append(pnl)
                position = None
                
                base_cooldown = 3
                cooldown = int((atr / atr_mean) * base_cooldown)
                cooldown = max(1, min(cooldown, 8))

        # =========================================================
        # 2. ENTRY ENGINE PIPELINE
        # =========================================================
        if position is None:
            if cooldown > 0:
                cooldown -= 1
                equity_curve.append(balance)
                continue

            if np.isnan(balance) or np.isinf(balance) or balance <= 0:
                break

            if len(past_regimes) >= 3 and past_regimes[-1] != past_regimes[-2]:
                equity_curve.append(balance)
                continue

            signal = signals_fn(df, i, regime)
            grade = trade_quality(signal, regime)

            if grade in ["A", "B"]:
                if current_dd < 5.0:
                    risk_pct = 0.02
                elif current_dd < 10.0:
                    risk_pct = 0.01
                else:
                    risk_pct = 0.005

                size_multiplier = 1.0 if grade == "A" else 0.5
                risk_amount = balance * risk_pct * size_multiplier

                sl_distance = (2.0 * atr) if regime["volatility"] == "high" else (1.4 * atr)
                if sl_distance <= 0:
                    equity_curve.append(balance)
                    continue

                raw_size = risk_amount / (sl_distance * 100000)
                allocated_size = max(0.01, min(raw_size, 4.0))

                np.random.seed(i) 
                execution_slip = np.random.uniform(base_spread, base_spread + max_slippage)
                open_price = next_row["Open"]

                if signal["net"] > 0:
                    entry = open_price + execution_slip
                    sl = entry - sl_distance
                    tp = entry + (2.0 * sl_distance if regime["volatility"] == "high" else 2.5 * sl_distance)
                    position = "buy"
                    
                elif signal["net"] < 0:
                    entry = open_price - execution_slip
                    sl = entry + sl_distance
                    tp = entry - (2.0 * sl_distance if regime["volatility"] == "high" else 2.5 * sl_distance)
                    position = "sell"

        equity_curve.append(balance)

    return compile_advanced_metrics(trades, equity_curve, initial_balance)