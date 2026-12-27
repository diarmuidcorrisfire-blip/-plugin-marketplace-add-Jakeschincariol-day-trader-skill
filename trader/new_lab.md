# New bots lab (pretend research, Sun 27 Dec 2026)

User: "make me new bots that make me money / spend time now figuring out new strategies and make me new bots that will work".

Six kinds of bot not tried before. **No hindsight:** chosen on 2018-2024 (make money, 5 of 7 years up, 55%+ months
up), must make money in 2025, then run ONCE on 2026. EUR 1,000 per bot, costs in (EUR funds 0.10% a side, US stocks
0.18%), Irish tax left out. Code: autopilot/new_lab.py, results trader/new_lab.json.

| Bot type | Tried | Passed | Chosen version, 2026 test | All passing versions in 2026 | Verdict |
|---|---|---|---|---|---|
| **US weekly reversal** - each Friday buy the 3 biggest 10-day fallers among the 100 most-traded US stocks that are above their 200-day average, hold a week | 24 | 5 | **+521** (8/12 months up) | all 5 up, +66 to +521, middle +331 | **NEW BOT R** |
| **US sector rotation** - hold the 2 best US sectors over 12 months (EUR funds), if above 200-day average | 45 | 11 | **+118** (6/12) | 82% up, middle +132 | **NEW BOT S** |
| **Market rotation** - hold the 3 best markets of 10 over 12 months (EUR funds) | 45 | 39 | **+67** (7/12) | 87% up, middle +138 | **NEW BOT M** |
| Calm stocks in an uptrend | 12 | 2 | +41 | both +40 | too small - not started |
| Quality momentum | 8 | 2 | +22 | +22 / +60 | too small - not started |
| Near the 52-week high | 6 | 0 | - | - | failed |
| *Yardstick: just hold the S&P 500 (EUR) in 2026* | | | +180 | | |

Honest notes:
- Bot R had bad years in the learning period (2018 -249, 2022 -344) - about 60% of months up, big swings.
  Today's stock lists leave out firms that went bust, which flatters "buy the fallers"; real results will be lower.
- Bots S and M lagged simply holding the S&P in 2026; they are steadier and can step aside from a falling market.
- Ideas tried in this lab: 140 versions (honest count kept in year_tune.md).

## Status
Pretend books from Mon 28 Dec 2026 (autopilot/new_bots_paper.py -> trader/new_bots_paper.json), scored nightly with
the other pretend bots. No real money.
