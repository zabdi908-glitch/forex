"""
EUR/USD Trend-Following Strategy — Automated Backtest
Spec: 21 EMA + MACD(12,26,9) confirmation, ATR(14)x2 stop, fixed 2:1 R:R,
      0.5% risk per trade, recalculated from current equity.

Requirements:
    pip install requests pandas numpy

Usage:
    export FMP_API_KEY=your_key_here
    python eurusd_backtest.py --start 2025-07-12 --end 2026-07-12 --equity 10000

Notes:
- FMP's 1H forex endpoint typically returns data in ~90-day windows per call,
  so this script paginates automatically to cover the full requested range.
- Output: eurusd_trade_log.csv (all trades) and a console summary.
  The first N trades (see --review-n) are flagged for manual TradingView
  cross-checking — open those exact timestamps on your chart and confirm
  the script's EMA/MACD read matches what you see.
"""

import argparse
import os
import time
from datetime import datetime, timedelta

import numpy as np
import pandas as pd
import requests

FMP_BASE = "https://financialmodelingprep.com/stable/historical-chart/1hour"


def fetch_chunk(symbol: str, from_date: str, to_date: str, api_key: str) -> pd.DataFrame:
    params = {"symbol": symbol, "from": from_date, "to": to_date, "apikey": api_key}
    r = requests.get(FMP_BASE, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    if not data:
        return pd.DataFrame()
    df = pd.DataFrame(data)
    df["date"] = pd.to_datetime(df["date"])
    return df


def fetch_full_range(symbol: str, start: str, end: str, api_key: str) -> pd.DataFrame:
    """Paginate backwards in ~85-day windows to reliably cover the full range."""
    start_dt = datetime.strptime(start, "%Y-%m-%d")
    end_dt = datetime.strptime(end, "%Y-%m-%d")
    chunks = []
    window = timedelta(days=85)
    cursor_end = end_dt
    while cursor_end > start_dt:
        cursor_start = max(start_dt, cursor_end - window)
        print(f"Fetching {cursor_start.date()} -> {cursor_end.date()} ...")
        df = fetch_chunk(symbol, cursor_start.strftime("%Y-%m-%d"),
                          cursor_end.strftime("%Y-%m-%d"), api_key)
        if not df.empty:
            chunks.append(df)
        cursor_end = cursor_start - timedelta(days=1)
        time.sleep(0.3)  # be polite to the API
    if not chunks:
        raise RuntimeError("No data returned for the requested range.")
    full = pd.concat(chunks, ignore_index=True)
    full = full.drop_duplicates(subset="date").sort_values("date").reset_index(drop=True)
    return full


def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df["ema21"] = df["close"].ewm(span=21, adjust=False).mean()

    ema12 = df["close"].ewm(span=12, adjust=False).mean()
    ema26 = df["close"].ewm(span=26, adjust=False).mean()
    df["macd"] = ema12 - ema26
    df["macd_signal"] = df["macd"].ewm(span=9, adjust=False).mean()

    high_low = df["high"] - df["low"]
    high_close = (df["high"] - df["close"].shift()).abs()
    low_close = (df["low"] - df["close"].shift()).abs()
    tr = pd.concat([high_low, high_close, low_close], axis=1).max(axis=1)
    df["atr14"] = tr.rolling(14).mean()

    return df


def detect_entries(df: pd.DataFrame):
    """
    Long: close > ema21 AND macd crossed above signal within prior 3 candles.
    Short: close < ema21 AND macd crossed below signal within prior 3 candles.
    Only one open position at a time (no pyramiding).
    """
    signals = []
    macd_cross_up = (df["macd"].shift(1) <= df["macd_signal"].shift(1)) & \
                     (df["macd"] > df["macd_signal"])
    macd_cross_down = (df["macd"].shift(1) >= df["macd_signal"].shift(1)) & \
                       (df["macd"] < df["macd_signal"])

    recent_cross_up = macd_cross_up.rolling(3, min_periods=1).max().astype(bool)
    recent_cross_down = macd_cross_down.rolling(3, min_periods=1).max().astype(bool)

    for i in range(30, len(df)):  # skip warm-up period for indicators
        row = df.iloc[i]
        if pd.isna(row["atr14"]) or pd.isna(row["ema21"]):
            continue
        if row["close"] > row["ema21"] and recent_cross_up.iloc[i]:
            signals.append((i, "Long"))
        elif row["close"] < row["ema21"] and recent_cross_down.iloc[i]:
            signals.append((i, "Short"))
    return signals


def simulate_trades(df: pd.DataFrame, signals, starting_equity: float, risk_pct: float = 0.005):
    trades = []
    equity = starting_equity
    in_position = False
    position_end_idx = -1

    for idx, direction in signals:
        if idx <= position_end_idx:
            continue  # still in a trade, skip overlapping signals

        entry = df.iloc[idx]
        atr = entry["atr14"]
        stop_dist = atr * 2
        entry_price = entry["close"]

        if direction == "Long":
            stop = entry_price - stop_dist
            target = entry_price + stop_dist * 2
        else:
            stop = entry_price + stop_dist
            target = entry_price - stop_dist * 2

        # position sizing (informational — not needed to determine win/loss)
        risk_amount = equity * risk_pct
        pip_value = 10  # approx per standard lot; adjust for your broker/lot size
        stop_pips = stop_dist * 10000
        position_size_lots = (risk_amount / (stop_pips * pip_value)) if stop_pips > 0 else 0

        outcome = "Unclear"
        exit_price = None
        exit_idx = None

        for j in range(idx + 1, len(df)):
            bar = df.iloc[j]
            if direction == "Long":
                hit_stop = bar["low"] <= stop
                hit_target = bar["high"] >= target
            else:
                hit_stop = bar["high"] >= stop
                hit_target = bar["low"] <= target

            if hit_stop and hit_target:
                outcome = "Unclear"  # same-candle ambiguity, per spec's tie-breaker rule
                exit_price = stop
                exit_idx = j
                break
            elif hit_stop:
                outcome = "Loss"
                exit_price = stop
                exit_idx = j
                break
            elif hit_target:
                outcome = "Win"
                exit_price = target
                exit_idx = j
                break

        if exit_price is None:
            continue  # trade never resolved within available data — drop it

        r_multiple = (2.0 if outcome == "Win" else (-1.0 if outcome == "Loss" else 0.0))
        pips = (exit_price - entry_price) * 10000 if direction == "Long" \
            else (entry_price - exit_price) * 10000

        # update equity with a simple R-based model
        pnl_dollars = r_multiple * risk_amount
        equity += pnl_dollars

        trades.append({
            "entry_time": entry["date"],
            "direction": direction,
            "entry_price": round(entry_price, 5),
            "atr14": round(atr, 5),
            "stop_loss": round(stop, 5),
            "take_profit": round(target, 5),
            "outcome": outcome,
            "exit_time": df.iloc[exit_idx]["date"],
            "exit_price": round(exit_price, 5),
            "r_multiple": r_multiple,
            "pips": round(pips, 1),
            "position_size_lots": round(position_size_lots, 4),
            "equity_after": round(equity, 2),
        })

        position_end_idx = exit_idx

    return pd.DataFrame(trades)


def summarize(trades: pd.DataFrame):
    total = len(trades)
    if total == 0:
        print("No trades generated.")
        return
    wins = (trades["outcome"] == "Win").sum()
    losses = (trades["outcome"] == "Loss").sum()
    unclear = (trades["outcome"] == "Unclear").sum()
    resolved = wins + losses
    win_rate = wins / resolved if resolved else float("nan")
    expectancy = trades.loc[trades["outcome"] != "Unclear", "r_multiple"].mean()

    print("\n=== Backtest Summary ===")
    print(f"Total signals taken:  {total}")
    print(f"Wins / Losses / Unclear: {wins} / {losses} / {unclear}")
    print(f"Win rate (of resolved): {win_rate:.1%}")
    print(f"Expectancy (R per trade): {expectancy:.3f}")
    print(f"Net pips: {trades['pips'].sum():.1f}")
    print(f"Final equity: {trades['equity_after'].iloc[-1]:.2f}")
    print(f"Long trades: {(trades['direction']=='Long').sum()}  "
          f"Short trades: {(trades['direction']=='Short').sum()}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--symbol", default="EURUSD")
    parser.add_argument("--start", required=True, help="YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="YYYY-MM-DD")
    parser.add_argument("--equity", type=float, default=10000.0)
    parser.add_argument("--review-n", type=int, default=100,
                         help="How many earliest trades to flag for manual review")
    parser.add_argument("--out", default="eurusd_trade_log.csv")
    args = parser.parse_args()

    api_key = os.environ.get("FMP_API_KEY")
    if not api_key:
        raise SystemExit("Set FMP_API_KEY environment variable first.")

    print(f"Fetching {args.symbol} 1H data: {args.start} -> {args.end}")
    raw = fetch_full_range(args.symbol, args.start, args.end, api_key)
    print(f"Fetched {len(raw)} bars.")

    df = compute_indicators(raw)
    signals = detect_entries(df)
    print(f"Detected {len(signals)} raw entry signals (pre-overlap-filtering).")

    trades = simulate_trades(df, signals, args.equity)
    trades = trades.sort_values("entry_time").reset_index(drop=True)
    trades["manual_review_flag"] = trades.index < args.review_n

    trades.to_csv(args.out, index=False)
    print(f"\nSaved {len(trades)} trades to {args.out}")
    print(f"First {min(args.review_n, len(trades))} trades flagged for manual TradingView review "
          f"(manual_review_flag column).")

    summarize(trades)


if __name__ == "__main__":
    main()
