# EUR/USD Trend-Following Strategy

A systematic EUR/USD trading strategy, built and tested as a multi-phase project
with the long-term goal of consistent income through prop firm funded accounts.

**Philosophy:** simplicity and capital preservation over complexity or speed.
Treated as a real business — budgeted for iteration and failure, not a shortcut
to income.

## Current Status

**Phase 1 — Strategy Definition & Backtesting** (in progress)

- [x] Core strategy rules defined (`docs/eurusd-strategy-spec-v1.md`)
- [x] Manual trade log template built (`results/eurusd_trade_log.xlsx`)
- [x] Automated backtest script written (`backtest/eurusd_backtest.py`)
- [ ] Full 12-month backtest run via Claude Code
- [ ] Manual TradingView cross-check of first 50–100 flagged trades
- [ ] Strategy refinement based on backtest + manual review findings
- [ ] Demo trading phase (3 months minimum)
- [ ] First prop firm challenge attempt

## Strategy Summary

| Parameter | Value |
|---|---|
| Pair | EUR/USD |
| Timeframe | 1H (planned progression: 4H → 15m) |
| Entry | 21 EMA direction + MACD(12,26,9) cross within 3-candle window |
| Stop Loss | ATR(14) × 2 |
| Take Profit | Fixed 2:1 R:R |
| Position Sizing | 0.5% of current equity per trade |

Full rationale and open questions in [`docs/eurusd-strategy-spec-v1.md`](docs/eurusd-strategy-spec-v1.md).

## Repo Structure

```
eurusd-strategy/
├── README.md
├── docs/
│   └── eurusd-strategy-spec-v1.md    # strategy spec + design rationale
├── backtest/
│   └── eurusd_backtest.py            # automated backtest (fetches FMP data)
├── data/                             # raw API pulls — gitignored, not committed
├── results/
│   └── eurusd_trade_log.xlsx         # manual chart-study trade log
├── .env.example
└── .gitignore
```

## Running the Backtest

```bash
pip install requests pandas numpy
export FMP_API_KEY=your_key_here
python backtest/eurusd_backtest.py --start 2025-07-12 --end 2026-07-12 --equity 10000
```

Outputs `eurusd_trade_log.csv` with every simulated trade, plus a console
summary (win rate, expectancy, net pips). The first 100 trades are flagged
with `manual_review_flag=True` for cross-checking against TradingView charts
before trusting the full result set.

## Key Learnings So Far

- FMP's 1H intraday endpoint returns ~90 days per call — full-year pulls need
  pagination in ~85-day windows.
- Same-candle stop/target ambiguity is logged as `Unclear`, not guessed at.
- No pyramiding — one position at a time, matching the spec.

## Notes

Nothing in this repository constitutes financial advice. This is a personal
research and development project.
