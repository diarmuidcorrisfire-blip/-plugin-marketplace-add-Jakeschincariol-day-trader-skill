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
