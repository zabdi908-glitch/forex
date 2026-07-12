# EUR/USD Trend-Following Strategy — Spec v1

**Status:** Phase 1, Week 1 complete. Ready for manual chart study (Week 2).

## Overview
A trend-following system on EUR/USD, using EMA direction confirmed by MACD momentum for entries, with volatility-adjusted stops and a fixed risk:reward exit. Built for eventual prop firm challenge compliance — capital preservation prioritized over aggressive growth.

## Core Rules

**Pair:** EUR/USD
**Timeframe:** 1H (starting point — may move to 4H once consistent, 15m later once disciplined)

**Entry — Long:**
Price closes above the 21-period EMA AND the MACD line crosses above the signal line within the prior 3 candles.

**Entry — Short:**
Price closes below the 21-period EMA AND the MACD line crosses below the signal line within the prior 3 candles.

**Stop Loss:**
14-period ATR × 2, placed from entry price (wider stop in high volatility, tighter in low volatility).

**Take Profit:**
Fixed 2:1 risk:reward ratio from entry (target = 2 × stop distance).

**Position Sizing:**
0.5% of current account equity risked per trade, calculated from stop loss distance:
```
Position size = (Account equity × 0.5%) ÷ (Stop loss distance in pips × pip value)
```
Recalculated from *current* equity each trade (not fixed starting balance) — position size naturally shrinks during a drawdown.

## Design Rationale
- **21 EMA over 50/200:** faster response to trend shifts; MACD confirmation offsets the extra noise a faster EMA would otherwise introduce
- **MACD confirmation window (3 candles):** avoids missing valid setups where momentum shifted slightly before price confirmed, without being so wide it accepts stale signals
- **ATR-based stop over fixed pips:** adapts to current market volatility rather than using an arbitrary fixed distance
- **Fixed 2:1 R:R over trailing stop (for now):** establishes a clean baseline before adding complexity; trailing stops to be tested later, only if backtest data supports it
- **0.5% risk (not 1%):** conservative starting point given limited live trading experience and the eventual goal of passing a prop firm challenge — prioritizes surviving losing streaks over speed of growth

## Open Questions / To Be Tested in Backtesting
- Is the 3-candle MACD confirmation window optimal, or should it be tighter (2) or wider (5)?
- Does 2x ATR multiplier get stopped out too often, or too rarely, across different volatility regimes?
- How does the strategy perform in ranging vs trending 6-month periods? (Week 2-3 manual study will give an early read before formal backtesting in Phase 2.)

## Next Steps
1. **Week 2:** Manually mark entries on 6 months of historical EUR/USD 1H charts using these exact rules. Log outcomes (win/loss/unclear).
2. **Week 3:** Repeat on a second, ideally choppier/more volatile 6-month period. Compare consistency.
3. **Week 4:** Set up MT5 + Python environment for formal backtesting.

---
*Do not modify entry/exit/sizing rules mid-study — if something looks wrong, note it and revisit at the end of Week 2/3, not mid-week.*
