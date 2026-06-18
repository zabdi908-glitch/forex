import os
import sys
import pandas as pd
import numpy as np
import MetaTrader5 as mt5

from strategies import signals_fn
from v91_engine_fixed import run_backtest

def get_fx_data(symbol="EURUSD", timeframe=mt5.TIMEFRAME_H4, bars=5000):
    if not mt5.initialize():
        print("MT5 Initialization failed.")
        sys.exit(1)
        
    print(f"Connected. Retrieving {bars} bars for {symbol}...")
    rates = mt5.copy_rates_from_pos(symbol, timeframe, 0, bars)
    mt5.shutdown()
    
    if rates is None or len(rates) == 0:
        print("Error: No data retrieved.")
        sys.exit(1)
        
    df = pd.DataFrame(rates)
    df['time'] = pd.to_datetime(df['time'], unit='s')
    df = df.rename(columns={'open': 'Open', 'high': 'High', 'low': 'Low', 'close': 'Close', 'tick_volume': 'Volume'})
    return df

def compute_indicators(df):
    df = df.copy()
    df["ema_fast"] = df["Close"].ewm(span=12, adjust=False).mean()
    df["ema_slow"] = df["Close"].ewm(span=26, adjust=False).mean()
    
    delta = df["Close"].diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
    rs = gain / (loss + 1e-9)
    df["rsi"] = 100 - (100 / (1 + rs))
    
    high_low = df["High"] - df["Low"]
    high_close = abs(df["High"] - df["Close"].shift(1))
    low_close = abs(df["Low"] - df["Close"].shift(1))
    ranges = pd.concat([high_low, high_close, low_close], axis=1)
    df["atr"] = ranges.max(axis=1).rolling(14).mean()
    return df

if __name__ == "__main__":
    raw_df = get_fx_data(symbol="EURUSD", timeframe=mt5.TIMEFRAME_H4, bars=5000)
    processed_df = compute_indicators(raw_df)
    
    print("\nFiring advanced multi-dimensional framework pipeline...")
    result = run_backtest(processed_df, signals_fn)

    print("\n" + "="*45)
    print("     V10 INSTITUTIONAL QUANT REPORT     ")
    print("="*45)
    print(f"Final Balance:         ${result['final_balance']:,.2f}")
    print(f"Total Closed Trades:   {result['trades']}")
    print(f"Engine Win Rate:       {result['win_rate']:.2f}%")
    print(f"Average Winning Trade: ${result['avg_win']:,.2f}")
    print(f"Average Losing Trade:  ${result['avg_loss']:,.2f}")
    print(f"Mathematical Expectancy: ${result['expectancy']:,.2f}")
    print("-"*45)
    print(f"System Profit Factor:  {result['profit_factor']:.2f}")
    print(f"Portfolio Sharpe Ratio: {result['sharpe_ratio']:.2f}")
    print(f"Max Peak-to-Trough DD:  {result['max_drawdown']:.2f}%")
    print(f"Max Consecutive Losses: {result['max_consec_losses']} trades")
    print(f"Equity Vector Velocity: {result['equity_slope']:.4f}")
    print("="*45)