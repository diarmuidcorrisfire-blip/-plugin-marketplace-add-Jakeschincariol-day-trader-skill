# Bots before vs after fixes - 2026 (1 Jan - 22 Dec), EUR 1,000 each, after fees
Fix chosen on older years only (2017-2025; day bots 2025), then run once on 2026. Made Wed 23 Dec 2026 (autopilot/year_tune.py).

| Bot | 2026 before | 2026 after fix | Fix | Older years with fix | Flag |
|---|---|---|---|---|---|
| Momentum US | +320 | +362 | hold the top 5 instead of 10 | +3,706 (2018-25), 2 losing years | keep |
| Day breakout (Bots A/B/C/E merged) | -420 | +282 | buy before 12:00, 3x-risk target, stop mid-range, hold up to 3 days | +718 (2025) | keep (44/139 won) |
| Swing | +171 | +182 | -8% stop, exit above 5-day avg, hold up to 10 days | +42 (2017-25) | watch |
| Bot H | +62 | +62 | no change | - | keep |
| Bot D | -58 | +39 | trend check, -2% stop, 3x target, hold up to 3 days | +510 (2025) | watch |
| Bot G2 | -46 | +16 | -2% day trigger, +5% target, -4% stop, both ways | +1,026 (2018-25) | watch |
| Bot J | -175 | -13 | hold 20 days instead of 10 | +1,883 (2017-25) | flag |
| Bot F German ETF | -178 | -32 | only after a -1% day, skip Fridays | +177 (2017-25) | flag |
| Bot F German pick | -164 | cut | - | - | cut |
| Bot I (Momentum Europe) | -44 | -126 | top 10 of 100 | +1,518 (2018-25) | flag |
| Bot G | -13 | -179 | -2% trigger, +5% target, -4% stop | +785 (2018-25) | flag |
| Bot A US part | n/a | -119 | 3x target, -2% stop | +382 (2025) | cut |
| Bot F US SPY | -603 | -603 | none works (fees) | lost every year | cut |
| Bot F US QQQ | -604 | -604 | none works (fees) | lost every year | cut |
| All bots | -1,751 | | | | |
| The 6 keep/watch bots (EUR 6,000) | | +943 | | | |

## Round 2 (new rule types; chosen on 2017-2024, must win 2025, then tested once on 2026)
| Bot | New rule | 2026 test | vs round 1 |
|---|---|---|---|
| Bot F US SPY | 20-day high in / 10-day low out | +5 | -603 |
| Bot G | gold around turn of month | -79 | -179 |
| Bot F German ETF | DAX fund above 100-day avg | -132 | -32 |
| Bot F QQQ | above 200-day avg, -5% stop | -151 | -604 |
| Bot F German pick | DAX above 100-day avg | -151 | cut |
| Bot I | top 5 of 200 | -347 | -126 |
| Bot J | +8% jump, close near high, hold 40 days | -175 | -13 |
| Bot A US | same as round 1 chosen again | -119 | -119 |

All 14 bots, best version each: about +177 in 2026 (was -1,751).

## Round 5 - weekly improvement, Sun 27 Dec 2026 (one NEW kind of rule for the two worst day bots)

Same no-hindsight rule as round 4: chosen on Jan-Jun 2025, must make money Jul-Dec 2025, then run ONCE on 2026.
EUR 1,000 per trade, EU spread and buy taxes included. Pretend research only - the live team is NOT switched.

| Bot | New idea | Versions | Jan-Jun 2025 (choose) | Jul-Dec 2025 (check) | 2026 (test) | Verdict |
|---|---|---|---|---|---|---|
| Bot D | **Leader on a red day**: when 70%+ of the market is below yesterday's close, buy the uptrend stock that is up 1%+ (strongest); stop 3%, target 3x, up to 10 days, entries before 13:00 | 64 | +342 | +110 | **+340** (22 trades, 12 won, 5 of 12 months down) | **CANDIDATE - passed all three** (was -280 in round 4) |
| Bot E | **Market-wide dip**: buy an uptrend stock only when 70%+ of the market is red and the stock is down 0-4% with it (no own bad news) | 96 | +509 | +198 | -48 (32 trades, 11 won, 8 months down) | failed the 2026 test - stays on pretend watch |

Candidate rules for Bot D: `{"sig": "leader_red", "breadth": 0.3, "lead": 0.01, "tr": 3.0, "stop": 0.03, "hold": 10, "early": true}`.
Caution: 5 losing months out of 12 is not yet "most months up"; and this is one lucky-fit risk among many (count below). The user decides whether Bot D switches.

### Honest count of ideas tried (many tries raise the chance of a lucky fit)
- Rounds 1-4 (year_tune.json): 18 searches, 1,298 versions.
- Round 5: 2 new rule families, 160 versions.
- Gold/Asia lab (27 Dec): 3 searches, 1,284 versions (trader/gold_asia_lab.md).
- New bots lab (27 Dec): 6 searches, 140 versions (trader/new_lab.md).
- **Total so far: 29 searches, 2,882 versions** (plus the separate night lab's 173,568 and night_tests' 4,320).

**Switched Sun 27 Dec 2026 (user: "Fix it")**: Bot D's pretend book now runs the round-5 rule. Old breakout Bot D
removed from autopilot/bots_paper.sh (its book trader/botD_paper_state.json is kept as history: 14 trades, +5.62).
New book: autopilot/botD_red.py -> trader/botD_red_state.json, replayed nightly from Mon 28 Dec 2026; the 2027 team
(team_paper.py) uses the same rule from 4 Jan. Still pretend money only.

## Round 6 - Bot A (Mon 28 Dec 2026, user: "make bot A a bit better ... more optimised")
New filters on Bot A's breakout: market tailwind (breadth), first-hour volume surge, "fresh" breakout ranking; plus
target 2/3/4x and hold 1/3/5 days. 162 versions; chosen on Jan-Jun 2025, checked Jul-Dec 2025, tested once on 2026.
- 39 versions made money in both halves of 2025. Chosen (4x target, fresh ranking): +464 / +409 -> **2026 test -49** (7 losing months).
- All 39 in 2026: 56% up, middle +9, best +392, worst -175. Current Bot A in 2026: **+284**.
- Verdict: **no change** - the current Bot A beats every new filter. Number-tuning is exhausted; next step is a
  different design chosen with the user.
- Honest count: 162 more versions (total about 3,044).

## Round 7 - Bot A for "most months up" (Mon 28 Dec 2026, user's answers)
User's answers: goal most months up; German/Dutch stocks; hold up to 3 days; EUR 50/week loss limit; buy 11:00-12:00;
trades/day - let the tests decide; fixed EUR 1,000 per trade; stop for the day after a loss.
Chosen by MOST WINNING MONTHS in Jan-Jun 2025 (needs 4+/6 up), must make money Jul-Dec 2025, one run on 2026. EUR 50/week cap applied.

| Version | Jan-Jun 2025 | Jul-Dec 2025 | 2026 test | 2026 months up |
|---|---|---|---|---|
| Current Bot A (3x target), with the EUR 50/week cap | +415 (4/6 up) | +330 (3/6) | +329 | 8/12 |
| **Candidate: market tailwind + 2x target** (buy only when half the stocks are up that hour) | +304 (6/6 up) | +211 (3/6) | **+336** | **9/12** |

- 11 of 162 versions passed; in 2026 only 45% of them made money (middle -26) - the evidence for a change is weak.
- 1 vs 2 trades a day: no difference (the 11:00-12:00 window and up-to-3-day holds leave no room for a 2nd trade) -> keep 1.
- Candidate only; the user decides whether Bot A switches.
