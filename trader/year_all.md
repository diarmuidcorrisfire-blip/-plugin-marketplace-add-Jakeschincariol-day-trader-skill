# Every bot, every year (EUR 1,000 each, after fees)

| Bot | Version | 2017 | 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 | Total | Up years |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Momentum US | original |  | -56 | +79 | +1004 | +517 | -300 | +220 | +836 | +613 | +300 | +3213 | 7/9 |
| Momentum US | fixed |  | -125 | +22 | +1409 | +1093 | -371 | +129 | +875 | +677 | +360 | +4069 | 7/9 |
| Bot I (Momentum Europe) | original |  | -212 | +218 | +590 | +237 | -327 | +103 | +147 | +345 | +95 | +1195 | 7/9 |
| Bot I (Momentum Europe) | fixed |  | -99 | +96 | +176 | +371 | -233 | +264 | +265 | +515 | +39 | +1394 | 7/9 |
| Bot J (earnings) | original | +11 | +27 | +111 | +327 | +45 | -146 | +257 | +513 | +8 | -144 | +1009 | 8/10 |
| Bot J (earnings) | fixed | +59 | +82 | +185 | +297 | +211 | -127 | +269 | +624 | +283 | -54 | +1829 | 8/10 |
| Swing | original | +7 | -39 | +30 | -204 | -6 | -2 | +119 | -26 | +61 | +171 | +112 | 5/10 |
| Swing | fixed | +6 | -63 | +112 | -191 | +67 | +52 | +81 | +4 | -25 | +189 | +231 | 7/10 |
| Bot G (gold/DAX) | original |  |  | +26 | +157 | +51 | -139 | +58 | +19 | +14 | +6 | +193 | 7/8 |
| Bot G (gold/DAX) | fixed |  | +6 | +46 | +88 | +39 | +78 | +37 | +44 | +154 | -66 | +427 | 8/9 |
| Bot G2 (Nasdaq CFD) | original |  | +164 | +31 | +73 | +39 | +13 |  | +55 | +47 | -46 | +376 | 7/8 |
| Bot G2 (Nasdaq CFD) | fixed |  | +82 | -40 | +404 | +167 | +267 | +19 | +69 | +58 | +16 | +1042 | 8/9 |
| Bot F German ETF overnight | original | -8 | -157 | -214 | -139 | -192 | -343 | -193 | -119 | +15 | -180 | -1530 | 1/10 |
| Bot F German ETF overnight | fixed |  | -129 | +27 | +106 | +108 | -41 | +165 | +99 | +106 | -118 | +323 | 6/9 |
| Bot F US SPY overnight | original | -116 | -631 | -632 | -611 | -605 | -903 | -705 | -551 | -675 | -601 | -6030 | 0/10 |
| Bot F US SPY overnight | fixed |  | -54 | +129 | +47 | +36 | +27 | +41 | +99 | +85 | +7 | +418 | 8/9 |
| Bot F US QQQ overnight | original | -118 | -612 | -615 | -503 | -605 | -979 | -643 | -476 | -595 | -598 | -5744 | 0/10 |
| Bot F US QQQ overnight | fixed |  | -91 | +26 | +428 | +305 | -158 | +180 | +379 | +90 | -124 | +1036 | 6/9 |
| Bot H (Nasdaq + gold funds) | original | +42 | +82 | +193 | +236 | +190 | -72 | +174 | +301 | +225 | +58 | +1428 | 9/10 |
| Bot A | original |  |  |  |  |  |  |  |  |  |  | +0 | 0/0 |
| Bot A | fixed |  |  |  |  |  |  |  |  | +379 | +264 | +642 | 2/2 |
| Bot B | original |  |  |  |  |  |  |  |  |  |  | +0 | 0/0 |
| Bot B | fixed |  |  |  |  |  |  |  |  | +379 | +264 | +642 | 2/2 |
| Bot C | original |  |  |  |  |  |  |  |  | +427 | -340 | +88 | 1/2 |
| Bot C | fixed |  |  |  |  |  |  |  |  | +379 | +264 | +642 | 2/2 |
| Bot D | original |  |  |  |  |  |  |  |  | -279 | -58 | -337 | 0/2 |
| Bot D | fixed |  |  |  |  |  |  |  |  | +602 | -143 | +459 | 1/2 |
| Bot E | original |  |  |  |  |  |  |  |  | +28 | -75 | -46 | 1/2 |
| Bot E | fixed |  |  |  |  |  |  |  |  | +379 | +264 | +642 | 2/2 |
| **ALL BOTS** | original | -182 | -1435 | -773 | +930 | -327 | -3199 | -610 | +699 | +235 | -1411 | -6073 | 3/10 |
| **ALL BOTS** | fixed | +107 | -309 | +797 | +3000 | +2587 | -577 | +1359 | +2759 | +4284 | +1218 | +15224 | 8/10 |

Note: the FIXED versions were chosen on years up to 2025, so those years flatter them; 2026 is the honest test.
Fixed rows for A/B/C/E use the merged "Day breakout" fix (round 1).

## Bots A-E reworked in their own styles (round 3: chosen Jan-Jun 2025, checked Jul-Dec 2025, tested 2026)
| Bot | Style | Jan-Jun 2025 | Jul-Dec 2025 | 2026 test | Result |
|---|---|---|---|---|---|
| Bot A | quick wins, several a day | no version passed | | | use Day breakout fix |
| Bot B | later-day breakout, 2x target, -1.5% stop, trend | +320 | +282 | -44 | flag |
| Bot C | hold for a bigger win: 4x target, -3% stop, up to 10 days, trend | +556 | +241 | +563 | keep |
| Bot D | wider-EU, 3x target, -2% stop, up to 5 days | +349 | +33 | -296 | flag |
| Bot E | tiny quick wins, tight stop | no version passed | | | flag (hourly data too coarse) |

## Round 4 for Bots B, D, E (new entry styles; chosen Jan-Jun 2025, checked Jul-Dec 2025, tested 2026)
| Bot | New style | Jan-Jun 2025 | Jul-Dec 2025 | 2026 test |
|---|---|---|---|---|
| Bot B | pullback in an uptrend, 3x target, -3% stop, up to 10 days | +360 | +408 | -206 |
| Bot D | wider-EU breakout, 2x target, -3% stop, up to 10 days | +490 | +303 | -280 |
| Bot E | buy a -2% dip in an uptrend, 3x target, -5% stop, up to 5 days | +849 | +321 | -266 |
Ideas tried for B/D/E so far: 4 rounds, about 350 versions. Every version that won both halves of 2025 lost in 2026.
