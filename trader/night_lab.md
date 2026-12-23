# Night lab - every version, no hindsight

LEARN 2017-21 (money + >=55% months up) -> CHECK 2022-24 (money, >=2 of 3 years up) -> TEST 2025-26.

## EU: 86784 versions tried, 1938 passed learn+check
Of ALL 1938 that passed: 1304 made money in 2025-26 (67%), median 2025-26 result EUR +218.

| Signal | Filter | Stop | Target | Hold | MA5 exit | Slots | Learn 17-21 | Check 22-24 | **Test 25-26** | Test months up |
|---|---|---|---|---|---|---|---|---|---|---|
| brk55+reclaim_ma5 | market_ok | 0% | 2 | 20d | - | 1 | +409 | +399 | **-76** | 7/19 |
| gapdown_fill+reclaim_ma5 | market_ok | 0% | 2 | 20d | - | 3 | +389 | +190 | **+90** | 10/15 |
| reclaim_ma5+gapdown_fill | market_ok | 0% | 2 | 20d | - | 3 | +389 | +190 | **+90** | 10/15 |
| high52+reclaim_ma5 | none | 12% | 2 | 20d | - | 1 | +192 | +1137 | **-356** | 9/23 |
| high52+reclaim_ma5 | above200 | 12% | 2 | 20d | - | 1 | +192 | +1137 | **-356** | 9/23 |
| strong_close+reclaim_ma5 | rising | 0% | 4 | 20d | - | 3 | +576 | +361 | **-138** | 10/23 |
| brk55 | rising | atr1.5 | 4 | 5d | - | 1 | +2654 | +284 | **+1570** | 13/23 |
| down4 | rising | 5% | - | 10d | - | 3 | +376 | +691 | **-150** | 12/23 |
| brk55 | above200 | atr1.5 | 4 | 5d | - | 1 | +2681 | +327 | **+830** | 12/23 |
| reclaim_ma5+gapdown_fill | none | 0% | 2 | 20d | - | 3 | +467 | +443 | **+64** | 12/21 |
| reclaim_ma5+brk10 | above200 | 0% | 2 | 20d | - | 1 | +1396 | +485 | **-22** | 11/22 |
| brk10 | rising | 0% | - | 10d | - | 1 | +3310 | +776 | **+305** | 8/23 |

## US: 86784 versions tried, 3829 passed learn+check
Of ALL 3829 that passed: 2320 made money in 2025-26 (61%), median 2025-26 result EUR +124.

| Signal | Filter | Stop | Target | Hold | MA5 exit | Slots | Learn 17-21 | Check 22-24 | **Test 25-26** | Test months up |
|---|---|---|---|---|---|---|---|---|---|---|
| sk_reclaim_ma20 | above200 | 0% | 2 | 20d | - | 3 | +1090 | +692 | **-117** | 13/23 |
| sk_oversold_bounce | market_ok | 0% | 3 | 20d | - | 3 | +438 | +497 | **-412** | 8/20 |
| sk_oversold_bounce | market_ok | atr2 | - | 20d | - | 3 | +1794 | +529 | **+50** | 11/22 |
| rsi2_low | above200 | 12% | 1.5 | 10d | - | 1 | +554 | +309 | **-385** | 10/23 |
| high52 | market_ok | 0% | 1.5 | 20d | - | 3 | +670 | +913 | **+531** | 12/21 |
| strong_close | above200 | 0% | 4 | 20d | - | 1 | +648 | +1802 | **-404** | 8/23 |
| reclaim_ma5 | above200 | 5% | 1.5 | 20d | - | 3 | +537 | +626 | **+183** | 13/23 |
| sk_reclaim_ma20 | rising | 0% | - | 20d | - | 3 | +2334 | +397 | **-160** | 10/23 |
| reclaim_ma5 | rising | 5% | 1.5 | 20d | - | 1 | +1032 | +1033 | **+300** | 14/23 |
| down4+down3 | market_ok | 8% | 2 | 20d | - | 3 | +1113 | +350 | **+524** | 11/21 |
| down3+down4 | market_ok | 8% | 2 | 20d | - | 3 | +1113 | +350 | **+524** | 11/21 |
| sk_oversold | above200 | 0% | 1 | 10d | - | 1 | +791 | +384 | **-35** | 10/21 |


## The big picture (all versions that passed learn+check, averaged = a "team of strategies", EUR 1,000 each)
EU (1,938 passed): 2017 +129, 2018 +113, 2019 +176, 2020 +463, 2021 +441, 2022 +80, 2023 +204, 2024 +151, 2025 +243, 2026 +39 -> up 10/10 years
US (3,829 passed): 2017 +77, 2018 -107, 2019 +238, 2020 +513, 2021 +293, 2022 -118, 2023 +302, 2024 +233, 2025 +98, 2026 +69 -> up 8/10 years

Most reliable families (share of their passed versions that also made money in 2025-26; family choice uses test info, so treat as a guide):
EU: gap-down-and-recover 91% (avg +617), 52-week high 87% (+762), 55-day breakout 82% (123 versions, +589)
US: 7% drop after 3 down days 94% (+783), 7% one-day drop 83% (+563), 4 down days in a row 82% (289 versions, +329)

Machine learning (night_ml_*.json): logistic model OK in EU (77% of passed won test), trees failed out of sample (best-checked lost up to EUR 1,248). Simple rules beat ML here.
