import numpy as np

def compile_advanced_metrics(trades, equity_curve, initial_balance):
    """
    Transforms raw backtest trade arrays into a portfolio metrics sheet.
    """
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
    # Prevent divide-by-zero if peaks fall to zero
    peaks = np.where(peaks == 0, 1.0, peaks)
    drawdowns = (peaks - eq_arr) / peaks * 100
    max_dd = np.max(drawdowns)

    # 2. Sharpe Ratio (Using Trade Returns Standard Profile)
    # Assuming standard conservative risk-free hurdle rate of 0% for trade series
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
    # Formula: (Win% * AvgWin) - (Loss% * AvgLoss)
    win_prob = len(wins) / len(trades_clean)
    loss_prob = 1.0 - win_prob
    expectancy = (win_prob * avg_win) - (loss_prob * avg_loss)

    # 5. Equity Curve Slope (Simple Linear Regression Delta Vector Velocity)
    x = np.arange(len(eq_arr))
    if len(x) > 1:
        slope = float(np.polyfit(x, eq_arr, 1)[0])
    else:
        slope = 0.0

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