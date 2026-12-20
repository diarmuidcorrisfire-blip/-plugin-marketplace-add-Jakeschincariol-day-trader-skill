# CFD trading plan (Sun 20 Dec 2026)

**Setup:** €1,000 to start. The bots run fully automatically from the cloud (you have a phone and a Chromebook, with a MacBook due by May). Everything stops at −€250 (−25%) for a review. Markets: gold, silver, indices, forex and oil.

## 1. Brokers that suit cloud bots

| Rank | Broker | API | Why | Downsides |
|---|---|---|---|---|
| 1 | **eToro** | Public REST API with demo endpoints. Long-lived API key and user key, sent as headers. | Keys fit the secure credential form, so no password is stored. EU-regulated and available in Ireland. Has a free demo. | The API is still labelled beta. Overnight fees on commodities are charged triple on Wednesdays. API eligibility for Irish accounts is not yet confirmed. |
| 2 | **IG** | REST API, with a free demo. | Long-established. Gold spread from about 0.3. It already has two network hosts allowed here. | Logging in needs your username and password. Sessions last 6–72 hours and then need the password again. |
| 3 | **Capital.com** | REST API, with demo. | Trustpilot about 4.6 from about 14,000 reviews. | Also needs a password. Sessions expire after 10 minutes of inactivity. |
| Later (MacBook) | **Pepperstone EU / IC Markets EU** | MT5 Expert Advisors, plus the cTrader Open API (OAuth tokens, 30 days, refreshable). | Lowest gold spreads (from 0.08–0.15). | A bot needs MT5 open on a Mac or a server. The cTrader Open API on EU accounts is not confirmed. |

**Ruled out**
- XTB: API shut down on 14 March 2025.
- Trading 212 CFD: no API for CFD accounts.
- Interactive Brokers: individual accounts need a local gateway, and OAuth is not available to individuals.
- Saxo: an approval process and extra data fees; CFDs for Irish clients are not confirmed.

## 2. Sign-up offers

Under ESMA and Central Bank of Ireland rules, CFD providers **may not use incentives or bonuses** for retail clients. A CFD bonus offered to an Irish client is a red flag. The only legitimate schemes are refer-a-friend offers on share investing accounts, not on CFDs.

## 3. Strategy: your dip rule, tested on 10 years of prices

Costs were included: spread plus about 6.5% a year overnight financing. Every trade has an 8% stop and a 60-day time limit, so a 2012-style crash cannot wipe out the account.

| Market | Rule | Trades in 10y | Won | Result on €1,000 at 2x | Verdict |
|---|---|---|---|---|---|
| Gold | buy after −3% day, sell +2% | 21 | 86% | +€173 | **Yes** |
| DAX | buy after −3% day, sell +2% | 29 | 83% | +€219 | **Yes** |
| Oil (WTI) | buy after −5% day, sell +3% | 65 | 77% | +€451 | Maybe later (worst trade −20%, gaps through stops) |
| Nasdaq 100 | buy after −3% day, sell +2% | 56 | 82% | +€87 | Weak |
| S&P 500 | buy after −3% day, sell +2% | 24 | 71% | −€445 | No |
| Silver | buy after −4% day, sell +3% | 67 | 73% | −€67 | No |
| EUR/USD | buy after −1% day, sell +0.7% | 24 | 67% | −€194 | No |

Without a stop, the totals look bigger (gold +€713, Nasdaq +€759, silver +€896). Each of those markets has had a single trade lose 10–56%, so the stop stays.

**Honest expectation:** gold plus DAX gives about €40 a year on €1,000 (about 4%), with only 5 trades a year. This is a slow, careful bot, not a fast money-maker. Most retail CFD accounts lose: IG's own figure is 74%.

## 4. Bot G rules

- Markets: gold and DAX. Oil is added only after a review.
- Size: €1,000 exposure per trade (about €50 margin), with at most 2 trades open, so 2x leverage at most.
- Every trade has an 8% stop (about −€80), a fixed target and a 60-day limit.
- No new trades if the account is down €150. Everything stops at −€250 for a review.
- Push notification to your phone on every open and close. Results go into the Friday report.

## 5. Timeline

1. **Now:** open an eToro account and verify it (or an IG demo), then create the API keys.
2. **First 1–2 weeks:** Bot G runs on demo money to prove it trades correctly. Trades are rare, so this checks the mechanics, not the profit.
3. **Review on about 31 Dec**, together with the other bots.
4. **Then:** move to real €1,000 at 1x leverage first, and 2x after it has worked live.
5. **May (MacBook):** optionally add Pepperstone with MT5 for lower gold costs.

---

# Plan v2: aiming for €150–200 a year on €1,000 (Sun 20 Dec)

## What the tests showed (10 years of prices, with costs)

| Approach | Average a year | Worst drop | Fits the −€250 stop? |
|---|---|---|---|
| CFD bots only: gold dip, DAX dip, Nasdaq RSI(2), Nikkei RSI(2), up to 7x exposure | **+€167** | **−€1,069**; worst years −€345 (2018) and −€336 (2022) | **No.** It would wipe out the account. |
| CFD bots sized to keep the drop under €250 | about +€40 | about −€250 | Yes, but the target is missed |
| **50/50 Nasdaq-100 fund + gold fund**, no leverage, rebalanced monthly | **+€161** (16.1%) | **−24%** (about −€240); worst year −17% | **Yes** |
| The same, but each fund is held only while above its 200-day average | +€115 (11.5%) | −20%; worst year −10% | Yes (safer) |

The overnight fee on CFDs (about 6.5% a year) plus leverage is what turns a good average into an account-killing drop. Funds have no overnight fee and no leverage.

## The plan

1. **Bot H, about €850: a Nasdaq-100 and gold fund mix.** It runs in Trading 212 Invest through the API you already have. It holds half in a Nasdaq-100 fund (for example EQQQ or CNDX) and half in a physical gold fund (for example SGLN or IGLN), and rebalances back to 50/50 once a month. Historical average: about €140 a year on €850.
2. **Bot G, about €150 margin account: CFD dips on gold and the DAX.** It uses your rule with an 8% stop and €1,000 exposure per trade. Historical average: about €35–40 a year.
3. **Combined: about €175–180 a year on average.** The past 10 years were unusually strong for Nasdaq and gold, so some years will lose money; the worst years were −10% to −17%. The −€250 stop rule still applies to the whole €1,000.

Both bots run on pretend money first, until the review on about 31 Dec.

## Add-on: trades in both directions (tested Sun 20 Dec)

The rule: buy a 3% drop while the market is above its 200-day average; short a 3% rise while it is below. Each trade takes +2% profit, has a 6% stop and a 30-day limit. Results are on €1,000 exposure, after costs, over 10 years:

| Market | Longs a year | Shorts a year | Total a year |
|---|---|---|---|
| **Nasdaq 100** | +€10 | +€30 | **+€40** (78% of trades won) |
| Gold | +€11 | €0 | +€11 |
| DAX (2% move) | +€7 | +€8 | +€15 |
| S&P 500 | −€12 | €0 | −€12 |
| Silver | −€24 | +€9 | −€14 |
| Nikkei | +€2 | −€8 | −€7 |
| Oil | +€42 | −€67 | −€25 |

Only the Nasdaq version is worth adding, as **Bot G2: Nasdaq both ways**. It needs about €50 margin for €1,000 exposure.

**Updated total:** Bot H about €140, Bot G about €35–40 and Bot G2 about €40, for **about €215 a year on average**. Some years will lose, and the −€250 stop still applies to the whole €1,000.
