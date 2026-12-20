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
