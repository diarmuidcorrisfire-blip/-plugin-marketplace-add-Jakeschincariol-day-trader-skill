# Year replay: every bot, 1 Jan - 22 Dec 2026 (pretend EUR 1,000 each, today's rules, past prices)
Made Tue 22 Dec 2026 with autopilot/year_replay.py. After fees; open trades counted at their 22 Dec value.

| Bot | Trades (won) | Result EUR |
|---|---|---|
| Momentum US | 12 monthly picks (5 up months) | +320.11 |
| Swing | 127 (82) | +171.19 |
| Bot H (Nasdaq fund + gold) | 12 months (7 up) | +62.10 |
| Bot A | 0 (rules too strict to trade) | 0.00 |
| Bot B | 0 (rules too strict to trade) | 0.00 |
| Bot G (gold/DAX dips, CFD) | 10 (8) | -12.63 |
| Bot I (Momentum Europe) | 12 months (5 up) | -43.72 |
| Bot G2 (Nasdaq both ways, CFD) | 7 (4) | -45.81 |
| Bot D | 238 (112) | -57.81 |
| Bot E | 238 (196), then stuck in SAP since 5 Nov | -74.29 (+67.57 sold, -141.86 stuck) |
| Bot F pick overnight | 248 nights (127) | -163.76 |
| Bot J (earnings) | 124 (52) | -175.16 |
| Bot F German ETF overnight | 246 nights (105) | -178.31 |
| Bot C | 3 (3), then stuck in Mercedes since 6 Jan | -346.10 (+9.11 sold, -355.21 stuck) |
| Bot F US SPY overnight | 244 nights (75) | -603.14 |
| Bot F US QQQ overnight | 244 nights (92) | -603.89 |
| **All bots (EUR 16,000 needed)** | | **-1,751.22** |
| Benchmark: EUR 1,000 in an S&P 500 fund, left alone | | +180.46 |
| Benchmark: EUR 1,000 in a DAX fund, left alone | | +20.16 |

Tax: the bots together lost money, so no tax. The three winners together (+553) stay under the EUR 1,270 tax-free amount.
Limits: day bots on hourly prices (stop counted first when both hit in one hour - cautious); today's stock lists (delisted firms missing - flatters); learning tweaks / news filter not replayed.
