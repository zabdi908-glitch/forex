import numpy as np

def get_regime(df, i, rolling_atr_mean):
    """
    Computes a multi-dimensional market regime state without lookahead bias.
    Returns: volatility, trend, and market_type.
    """
    row = df.iloc[i]
    
    # 1. Volatility Domain
    atr = row["atr"]
    atr_mean = rolling_atr_mean.iloc[i]
    volatility = "high" if atr > atr_mean else "low"
    
    # 2. Trend Domain (Using EMA alignment and normalized slope)
    ema_fast = row["ema_fast"]
    ema_slow = row["ema_slow"]
    trend_strength = abs(ema_fast - ema_slow) / row["Close"]
    trend = "strong" if trend_strength > 0.0012 else "weak"
    
    # 3. Market Type Domain (ADX or simple structural boundary classification)
    # Using your trend strength threshold to isolate structural chop
    market_type = "trending" if trend_strength > 0.0006 else "ranging"
    
    return {
        "volatility": volatility,
        "trend": trend,
        "market_type": market_type,
        "raw_strength": trend_strength
    }

def signals_fn(df, i, regime):
    """
    Advanced Signal Engine utilizing regime weights and adaptive thresholds.
    """
    if i < 1:
        return {"buy": 0.0, "sell": 0.0, "net": 0.0, "confidence": 0.0}

    row = df.iloc[i]
    prev = df.iloc[i - 1]
    
    ema_fast = row["ema_fast"]
    ema_slow = row["ema_slow"]
    rsi = row["rsi"]
    atr = row["atr"]

    buy = 0.0
    sell = 0.0

    # ---- REGIME WEIGHT INFLUENCE ----
    if regime["trend"] == "strong":
        if ema_fast > ema_slow: buy += 0.5
        else: sell += 0.5

    # ---- ADAPTIVE RSI BOUNDARIES ----
    if regime["market_type"] == "ranging":
        # Sweeter/wider entries during ranges
        rsi_buy_limit, rsi_sell_limit = 45, 55
    else:
        # Tighter entry requirements during trending moves to prevent catching tops
        rsi_buy_limit, rsi_sell_limit = 40, 60

    if ema_fast > ema_slow and rsi < rsi_buy_limit: buy += 1.0
    if ema_fast < ema_slow and rsi > rsi_sell_limit: sell += 1.0

    # ---- ADAPTIVE BREAKOUT MOMENTUM ----
    # Breakout threshold scales directly with volatility factors
    k = 0.4 if regime["volatility"] == "high" else 0.2
    breakout_offset = k * atr

    if ema_fast > ema_slow and row["Close"] > (prev["High"] + breakout_offset):
        buy += 1.0
    elif ema_fast < ema_slow and row["Close"] < (prev["Low"] - breakout_offset):
        sell += 1.0

    # ---- CONFIDENCE SCALING ----
    net_score = buy - sell
    confidence = abs(net_score)

    return {
        "buy": buy,
        "sell": sell,
        "net": net_score,
        "confidence": confidence
    }

def trade_quality(signal, regime):
    """
    Graded Quality Gate transforming binary execution tags into matrix tiers.
    """
    score = max(signal["buy"], signal["sell"])
    
    # Dynamic tier boundaries depending on trend support
    min_score = 2.3 if regime["trend"] == "strong" else 2.0
    
    if score >= min_score + 0.5:
        return "A"
    elif score >= min_score:
        return "B"
    return "C"