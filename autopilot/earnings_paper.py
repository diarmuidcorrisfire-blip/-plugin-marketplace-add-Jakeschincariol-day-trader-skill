#!/usr/bin/env python3
"""Bot J - Earnings winners, pretend money only.

Rule: each US trading day after the close, look at the 300 most-traded US stocks
(autopilot/universe_earnings_us.json). If a company filed its quarterly results (SEC 8-K item 2.02)
and today is the first trading day that reacts to it (filed after 4pm New York counts for the next
day), and the stock closed up 5% or more on the day, buy EUR 100 at today's close. Sell at the close
10 trading days (2 weeks) later. At most 10 positions (EUR 1,000); when full, bigger jumps first and
the rest are skipped. T212 FX fee 0.15% each way. Never NVDA.

Backtest 2017-2026 (300 liquid US stocks, 1,799 signals): won 56%, +0.91% per trade after fees;
with 10 x EUR 100 slots about +EUR 75/year on average but swinging from -EUR 172 (2026) to
+EUR 360 (2024). Survivorship flatters it.

  python3 autopilot/earnings_paper.py run
  python3 autopilot/earnings_paper.py stats
Book: trader/earnings_paper_state.json
"""
import datetime as dt
import json
import os
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(ROOT, "trader", "earnings_paper_state.json")
UNIV = os.path.join(ROOT, "autopilot", "universe_earnings_us.json")
NY = ZoneInfo("America/New_York")
SEC_UA = {"User-Agent": "PaperBot research-bot@example.org"}
FEE, JUMP, HOLD_DAYS, SLOT, SLOTS = 0.0015, 0.05, 20, 100.0, 10   # 2027 fix (year_tune.py, user Dec 23): hold 20 days
NEVER = {"NVDA"}


def daily(sym, rng="1mo"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as r:
            res = json.load(r)["chart"]["result"][0]
    except Exception:
        return None
    q = res["indicators"]["quote"][0]
    adj = (res["indicators"].get("adjclose") or [{}])[0].get("adjclose") or q["close"]
    return [(dt.datetime.fromtimestamp(t, NY).date(), a) for t, c, a in zip(res.get("timestamp") or [], q["close"], adj) if c and a]


def regime_ok(sym, today):
    """User rule 2 (Mon 28 Dec 2026) ON for Bot J - it improved the 2026 test (-10 vs -49): buy a results-day jump only
    if the stock's daily candle passes the regime filter (averages up, close above the last 8 closes, a bigger move
    than normal from the open)."""
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range=6mo&interval=1d"
    try:
        with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=25) as r:
            res = json.load(r)["chart"]["result"][0]
    except Exception:
        return False
    q = res["indicators"]["quote"][0]
    rows = [(dt.datetime.fromtimestamp(t, NY).date(), o, h, l, c) for t, o, h, l, c in
            zip(res.get("timestamp") or [], q["open"], q["high"], q["low"], q["close"]) if o and c]
    if not rows or rows[-1][0] != today:
        return False
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import year_tune as YT
    return YT.day_regime(rows, len(rows) - 1)


def reaction_day(acc):
    t = dt.datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(NY)
    return t.date() + (dt.timedelta(1) if t.hour >= 16 else dt.timedelta(0))


def results_today(cik, today, prev_day):
    """True if an 8-K 2.02 (results) was filed whose first reacting trading day is today."""
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", headers=SEC_UA), timeout=20) as r:
            rec = json.load(r)["filings"]["recent"]
    except Exception:
        return False
    for f, it, acc, fd in zip(rec["form"], rec["items"], rec["acceptanceDateTime"], rec["filingDate"]):
        if fd < (today - dt.timedelta(6)).isoformat():
            break
        if f == "8-K" and "2.02" in it:
            d = reaction_day(acc)
            if prev_day < d <= today:
                return True
    return False


def load():
    try:
        return json.load(open(BOOK))
    except (OSError, ValueError):
        return {"started": dt.date.today().isoformat(), "open": [], "closed": [], "skipped": [], "days": []}


def save(b):
    json.dump(b, open(BOOK + ".tmp", "w"), indent=1)
    os.replace(BOOK + ".tmp", BOOK)


def run():
    book = load()
    now = dt.datetime.now(NY)
    spy = daily("SPY", "1mo")
    if not spy or spy[-1][0] != now.date() or now.hour < 16:
        print("US market not closed/open today"); return
    today, prev_day = spy[-1][0], spy[-2][0]
    if today.isoformat() in book["days"]:
        print("already ran today"); stats(); return
    # 1. sell positions held 10 trading days
    still = []
    for p in book["open"]:
        p["days_held"] = p.get("days_held", 0) + 1
        rows = daily(p["sym"])
        if rows and rows[-1][0] == today:
            p["last"] = rows[-1][1]
        if p["days_held"] >= HOLD_DAYS:
            pnl = SLOT * (p["last"] / p["entry"] - 1) - 2 * FEE * SLOT
            book["closed"].append({**p, "exit_date": today.isoformat(), "pnl_eur": round(pnl, 2)})
            print(f"BOT J SELL {p['sym']} {pnl:+.2f} EUR")
        else:
            still.append(p)
    book["open"] = still
    # 2. find today's results-day jumps
    univ = json.load(open(UNIV))
    signals = []
    for s, info in univ.items():
        if s in NEVER or any(p["sym"] == s for p in book["open"]):
            continue
        time.sleep(0.12)
        if not results_today(info["cik"], today, prev_day):
            continue
        rows = daily(s)
        if rows and len(rows) >= 2 and rows[-1][0] == today:
            jump = rows[-1][1] / rows[-2][1] - 1
            if jump >= JUMP and regime_ok(s, today):
                signals.append((jump, s, rows[-1][1]))
    signals.sort(reverse=True)
    for jump, s, px in signals:
        if len(book["open"]) >= SLOTS:
            book["skipped"].append({"date": today.isoformat(), "sym": s, "jump_pct": round(100 * jump, 1)})
            continue
        book["open"].append({"sym": s, "t212": univ[s].get("t212"), "entry_date": today.isoformat(), "entry": px,
                             "last": px, "jump_pct": round(100 * jump, 1), "days_held": 0})
        print(f"BOT J BUY {s} (results day +{100 * jump:.1f}%) at {px:.2f}")
    book["days"] = (book["days"] + [today.isoformat()])[-60:]
    save(book)
    stats()


def stats():
    b = load()
    realised = sum(c["pnl_eur"] for c in b["closed"])
    unreal = sum(SLOT * (p["last"] / p["entry"] - 1) for p in b["open"])
    won = sum(1 for c in b["closed"] if c["pnl_eur"] > 0)
    out = {"bot": "J", "started": b["started"], "open": [p["sym"] for p in b["open"]], "closed": len(b["closed"]),
           "won": won, "realised_eur": round(realised, 2), "open_pnl_eur": round(unreal, 2),
           "total_eur": round(realised + unreal, 2), "skipped_full": len(b["skipped"])}
    print(json.dumps(out))
    return out


if __name__ == "__main__":
    run() if (len(sys.argv) > 1 and sys.argv[1] == "run") else stats()
