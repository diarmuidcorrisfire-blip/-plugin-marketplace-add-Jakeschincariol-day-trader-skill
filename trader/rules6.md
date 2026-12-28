# The user's 6 rules on every bot (Mon 28 Dec 2026)

User: "use these 6 for the bots ... if rules conflict remember my 6 rules are the most important ... retests since
2017 and then today have them all on pretend money with this". Code: autopilot/rules6_all.py, results trader/rules6_all.json.

1 Cost filter (round-trip costs > 10% of the stop distance -> skip) - needs a stop: day bots A-E.
2 Regime filter (averages up, close above the last 8 candles, move bigger than normal for the time of day) - entry rule
  on every bot (hourly candles for A-E, daily candles for the rest).
3 Coin flip x1,000 - 4 Sensitivity x100 (+-20%) - 5 Build years vs unseen 2026 - 6 Kill switch at 1.5x worst drop.

| Bot | Current rules | With the 6 rules | 2026 (unseen) | Coins as good (of 1,000) | Sensitivity worst | Verdict |
|---|---|---|---|---|---|---|
| **A** Breakout (2025-26) | +663 | **+566** (72 trades, was 268) | **+390** (was +284) | **2** | see json | **better - real edge** |
| **D** Red-Day Leader (2025-26) | +792 | +456 | +26 | 41 | | keeps an edge, weaker 2026 |
| **K** World fund (2017-26) | +2,082 | +1,981 | +444 | n/a (one buy) | | unchanged |
| **M** Market Rotation (2017-26) | +1,186 | +1,247 | +20 | 999* | | coins beat it |
| **V** Gold Vault (2017-26) | +1,238 | +1,237 | -219 | (coin test unfair) | | unchanged, weak 2026 |
| **B** Pullback (2025-26) | +380 | +42 (9 trades) | +37 | 425 | | no edge |
| **C** Bigger Win (2025-26) | +1,052 | **-261** | -70 | 827 | | **worse** |
| **S** Sectors (2017-26) | +1,468 | +655 | -135 | 1000* | | worse |
| **P** Pacific (2017-26) | +1,023 | +377 | +84 | 685* | | worse |
| **R** Reversal (2017-26) | +2,285 | **-118** | +116 | 932* | | **rule 2 conflicts** (buys fallers) |
| **Q** Japan Dip (2017-26) | +894 | -159 | +34 | (coin test unfair) | | **rule 2 conflicts** |
| **E** Uptrend Dip (2025-26) | +904 | **0 - no trades** | 0 | - | | **rule 2 blocks every dip** |

\* Portfolio coins always hold random funds while the filtered bot often sits in cash, so in a rising market the coins
win - the honest reading is "the filter mostly keeps these bots out of the market".
Single-fund coin tests (Q, V) scatter random days and pay costs on each, so they are biased against the coins.

Not yet retested with rules 1-2: F, G, H, I, J, L, N, O, T, U, W, X, Y (other engines) - rule 6 limits set for all.

## Live from Mon 28 Dec 2026 (pretend)
Rules 1+2 are switched on in team_paper.py (A, B, C, D, E), botD_red.py, new_bots_paper.py (R, S, M, K) and
gold_asia_paper.py (P, Q, V). Rule 6: trader/kill_switch.json limits for every letter, checked nightly by
autopilot/alphabet.py; a stopped bot is frozen until the user puts its letter in "resume".

## User's decision (Mon 28 Dec 2026): "if my new 6 makes it worse don't use, if it does do use"
Judged on the clean 2026 test (current rules vs + rules 1-2):
- **ON**: A (+284 -> +390), B (-200 -> +37), E (-266 -> 0, no trades).
- **OFF** (worse): C (+384 -> -70), D (+340 -> +26), M (+67 -> +20), S (+118 -> -135), P (+146 -> +84), R (+521 -> +116),
  Q (+278 -> +34), K (+459 -> +444). V tie (-222 vs -219) -> keeps its own rules.
- Rules 3-6 (coin flip, sensitivity, out-of-sample, kill switch) stay on for every bot.

## Overnight retest of the other bots (Mon 28 Dec 2026, user asleep: "keep the scanning going")
Same test: current rules vs + rules 1-2 since 2017 (daily candles), judged on the clean 2026 year.

| Bot | Current (since 2017 / 2026) | + rules 1-2 (since 2017 / 2026) | Decision |
|---|---|---|---|
| **O** Overnight DAX (live overnight book) | -1,584 / -143 | -94 / +12 | **ON** - only buys on strong days |
| **I** Momentum Europe | +1,918 / +9 | +1,664 / +63 | **ON** (new stocks must pass; held ones stay) |
| **J** Earnings Winners | +1,835 / -49 | +770 / -10 | **ON** - better 2026, but less over 10 years (flag) |
| **G** Gold Calendar | +433 / -60 | +102 / 0 | **ON** - avoided 2026, but less over 10 years (flag) |
| **L** Lab Team (per strategy) | gap-down -123/-30, 52wk-high +2,045/+10, 7% drop +494/-258 | +438/+155, +2,832/+354, 0/0 | **ON for those 3** |
| L | 55-day breakout +6,124/+971, 3-down+dip +1,458/+196, 4-down +877/+270 | +2,373/+342, 0/0, 0/0 | OFF for those 3 |
| **U** Momentum US | +7,832 / +412 | +2,775 / +150 | OFF |
| **F** S&P Trend | +416 / +7 | +133 / -25 | OFF |
| **N** Nasdaq Swing | +1,042 / +16 | +73 / 0 | OFF |
| **W** Swing | +233 / +190 | 0 / 0 | OFF (rule 2 blocks every dip) |
| **H** Nasdaq + Gold | fixed 50/50 monthly rebalance - no entry signal | n/a | stays as is |
L total with the per-strategy choice, 2026: about +324 (all off +193, all on +142).
Rule 1 (cost filter) changed nothing for daily bots with wide stops (N 4%, W 8%, L 12%): costs are far below 10% of those.
T, X, Y (hourly, ~900 EU stocks): retest running.

### T, X, Y (hourly, 804 EU stocks, Dec 2024 - Dec 2026)
| Bot | Current (total / 2026) | + rules 1-2 (total / 2026) | Decision |
|---|---|---|---|
| **Y** Strong Close | +417 / -257 | +717 / +348 | **ON** |
| **X** Early Breakout | +516 / +189 | +498 / +275 | **ON** |
| **T** Gap-and-Go | +1,165 / +491 | +589 / +81 | OFF |

## Final line-up of rules 1+2 (rules 3-6 on for everyone)
**ON (12):** A, B, E, G, I, J, O, X, Y and L's gap-down / 52-week-high / 7%-drop strategies.
**OFF (13):** C, D, F, K, M, N, P, Q, R, S, T, U, V, W (+ L's other 3 strategies); H has no entry signal.
Flags for the user: G and J are better in 2026 with the rules but made less over 10 years.
