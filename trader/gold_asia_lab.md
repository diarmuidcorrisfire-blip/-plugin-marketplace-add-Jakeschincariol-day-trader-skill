# Gold bot + Asia bot (pretend research, Sun 27 Dec 2026)

User: "a bot that buys and sells gold hypothetically / a bot that does Asian markets / optimise and do them from the
last year and make the ultimate bots" + "figure out how much I've to pay in Asian markets".

**How it was optimised (no hindsight):** every version chosen on 2017-2024 (must make money, 5 of 8 years up, 55%+
of months up), must also make money in 2025, then run ONCE on 2026 ("the last year"). Picking straight on 2026 would
just fit the past. EUR 1,000 per bot, trades at the next day's open, spread costs included. Code: autopilot/gold_asia_lab.py.

Instruments are EUR-listed UCITS funds that an Irish T212 Invest account can buy (US-listed EWJ/AAXJ are blocked for
EU retail): Xetra-Gold 4GLD; Japan EUNN, Nikkei XDJP, Far East IQQF, China XCS6 / 36BZ / XCHA, India LYMD,
Pacific SXR1, EM Asia XMAS / AASI, Asia-Pac AEJ.

| Bot | Versions tried | Passed 2017-24 + 2025 | Chosen rule | 2026 before tax | 2026 after Irish tax | Months up 2026 |
|---|---|---|---|---|---|---|
| Gold | 105 | 34 | hold gold next month if up over 12 months | **-222** | -222 | 4/12 - **FAILED** |
| Asia rotation | 24 | 5 (all 5 were up in 2026: +105 to +146) | each month hold the 1 Asia fund with the best 12-month return | **+146** | about +41 | 8/12 |
| Asia single fund | 1,155 | 24 (58% up in 2026) | Nikkei 225: buy after a 1%+ down day, sell 20 days later | **+278** | about +83 | 7/12 |
| *Yardstick: just hold Nikkei 225 all 2026* | - | - | - | +478 | +478 until sold | - |
| *Yardstick: just hold gold all 2026* | - | - | - | -349 | - | - |

Ideas tried in this lab: 1,284 versions (adds to the honest count in year_tune.md).

## What you pay in Asian markets (Trading 212, Ireland)
- **Commission:** EUR 0. **Currency fee:** EUR 0 on these EUR-listed funds (0.15% each way on anything in USD/GBP,
  e.g. Toyota/Sony/TSMC/Alibaba ADRs in the US).
- **Spread:** about 0.1-0.3% each way on Asia funds in Europe (Asia is shut while Xetra trades) - 0.15% used above.
- **Irish tax - the big one:** EU-domiciled ETFs pay **exit tax 38%** on every gain when sold, losses give NO relief,
  no EUR 1,270 allowance, and a "deemed sale" every 8 years. A trading bot pays 38% on each winner and gets nothing
  back for losers -> Asia rotation +146 becomes about +41, Nikkei dip +278 becomes about +83.
  Shares/ADRs and ETCs like Xetra-Gold: **CGT 33%** on net gains above EUR 1,270 a year (losses do offset).
- So: Asia via ETFs suits a slow monthly bot or simply holding; a fast Asia bot is better done through Asian ADRs (CGT)
  or, from January, index CFDs on IG (Nikkei / Hang Seng; CGT, but spreads and overnight financing).

## Status
Pretend books started (autopilot/gold_asia_paper.py -> trader/gold_asia_paper.json, from Mon 28 Dec 2026):
Bot Asia (rotation), Bot Asia (Nikkei dip), Bot Gold on watch only. No real money.
