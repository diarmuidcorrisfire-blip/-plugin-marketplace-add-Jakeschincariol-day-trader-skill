#!/usr/bin/env python3
"""Bot I - Momentum Europe, pretend money only.

Rule: on the first EU trading day of each month, at the close, rank the 200 most-traded
German/French/Spanish/Dutch stocks (60-day euro volume, from autopilot/universe_big_eu.json)
by their return from 12 months ago to 1 month ago, and hold the top 10 equally until the next
month. Stocks are in euro, so no FX fee; 0.1% spread each way charged on turnover. Never NVDA.

Backtest 2017-2026 from the 10-year cache: about +9.4%/year against +2.9%/year for the same
200 stocks held equally; worst drop -33%; losing years 2018 (-28%), 2022 (-27%), 2026 (-4%).
Survivorship (delisted stocks missing) flatters it.

  python3 autopilot/eu_momentum_paper.py run     # each weekday evening; rebalances on month change
  python3 autopilot/eu_momentum_paper.py stats
Book: trader/eu_momentum_paper_state.json (pretend EUR 1,000)
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(ROOT, "trader", "eu_momentum_paper_state.json")
CET = ZoneInfo("Europe/Berlin")
FEE, TOP_LIQ, HOLD_N, CAPITAL = 0.001, 100, 10, 1000.0   # 2027 fix (year_tune.py, user Dec 23): top 10 of the 100 most traded
NEVER = {"NVDA", "NVD.DE"}


def daily(sym, rng="1y"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as r:
            res = json.load(r)["chart"]["result"][0]
    except Exception:
        return None
    q = res["indicators"]["quote"][0]
    adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose") or q["close"]
    rows = []
    for t, c, a, v, o in zip(res.get("timestamp") or [], q["close"], adj, q["volume"], q["open"]):
        if c and a:
            rows.append((dt.datetime.fromtimestamp(t, CET).date(), a, c * (v or 0), o or c, c))
    return rows


def load():
    try:
        return json.load(open(BOOK))
    except (OSError, ValueError):
        return {"started": dt.date.today().isoformat(), "equity_eur": CAPITAL, "holdings": [], "month": None, "history": []}


def save(b):
    json.dump(b, open(BOOK + ".tmp", "w"), indent=1)
    os.replace(BOOK + ".tmp", BOOK)


def rebalance(book, today):
    universe = json.load(open(os.path.join(ROOT, "autopilot", "universe_big_eu.json")))
    data = {}
    for s in universe:
        if s in NEVER:
            continue
        rows = daily(s, "2y")
        time.sleep(0.15)
        if rows and len(rows) >= 253 and rows[-1][0] == today:
            data[s] = rows
    liq = sorted(data, key=lambda s: -sum(r[2] for r in data[s][-60:]) / 60)[:TOP_LIQ]
    score = sorted(((data[s][-22][1] / data[s][-253][1] - 1, s) for s in liq), reverse=True)
    old = {h["sym"] for h in book["holdings"]}
    # user rule 2 (Mon 28 Dec 2026) ON for Bot I - it improved the 2026 test (+63 vs +9): a NEW stock may only be
    # bought if its daily candle passes the regime filter; stocks already held may stay; empty slots stay in cash
    import night_lab as NL
    picks = [s for _, s in score if s in old or NL.regime_ok([r[3] for r in data[s]], [r[4] for r in data[s]], len(data[s]) - 1)][:HOLD_N]
    turnover = len(set(picks) - old) / HOLD_N
    book["equity_eur"] *= (1 - 2 * FEE * turnover)
    book["holdings"] = [{"sym": s, "t212": universe.get(s), "entry": data[s][-1][1], "weight": 1 / HOLD_N} for s in picks]
    book["month"] = today.strftime("%Y-%m")
    book["history"].append({"date": today.isoformat(), "event": "rebalance", "picks": picks, "checked": len(data),
                            "momentum_pct": {s: round(100 * m, 0) for m, s in score[:HOLD_N]},
                            "equity_eur": round(book["equity_eur"], 2)})
    print("BOT I REBALANCE", today, picks)


def mark(book):
    if not book["holdings"]:
        return None
    val = 0.0
    for h in book["holdings"]:
        rows = daily(h["sym"], "1mo")
        px = rows[-1][1] if rows else h.get("last", h["entry"])
        h["last"] = px
        val += h["weight"] * px / h["entry"]
    val += max(0.0, 1 - sum(h["weight"] for h in book["holdings"]))   # empty slots are cash (regime filter)
    return book["equity_eur"] * val


def run():
    book = load()
    now = dt.datetime.now(CET)
    dax = daily("^GDAXI", "5d")
    if not dax or dax[-1][0] != now.date() or now.hour < 18:
        print("EU market not closed/open today"); return
    if book["month"] != now.strftime("%Y-%m"):
        if book["holdings"]:
            book["equity_eur"] = mark(book)
            book["history"].append({"date": now.date().isoformat(), "event": "month end", "equity_eur": round(book["equity_eur"], 2)})
        rebalance(book, now.date())
    eq = mark(book)
    book["last_mark"] = {"date": now.date().isoformat(), "equity_eur": round(eq, 2) if eq else None}
    save(book)
    stats()


def stats():
    b = load()
    eq = (b.get("last_mark") or {}).get("equity_eur") or b["equity_eur"]
    out = {"bot": "I", "started": b["started"], "holdings": [h["sym"] for h in b["holdings"]], "equity_eur_of_1000": round(eq, 2),
           "return_pct": round(100 * (eq / CAPITAL - 1), 2)}
    print(json.dumps(out))
    return out


if __name__ == "__main__":
    run() if (len(sys.argv) > 1 and sys.argv[1] == "run") else stats()
