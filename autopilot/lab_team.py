#!/usr/bin/env python3
"""Lab team - 6 end-of-day bots from the night lab (user, Wed 23 Dec 2026: "build the lab team n get them working
last 2 weeks on pretend money"). PRETEND money only: this file never sends an order.

Rules are fixed in trader/lab_team_rules.json (each the best version of its style on 2017-2024 only). Every run
fetches fresh daily prices, replays every bot from START with exactly those rules, and writes the book to
trader/lab_team.json: closed trades, open trades marked at the last close, and each bot's total. EUR 1,000 per bot.

  python3 autopilot/lab_team.py            # replay START..today, print the scoreboard
"""
import datetime as dt
import json
import os
import sys

TODAY = dt.date.today()
os.environ["YR_CACHE"] = f"/tmp/lab_cache/{TODAY.isoformat()}"      # fresh prices each day
os.makedirs(os.environ["YR_CACHE"], exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import night_lab as L  # noqa: E402
import night_tests as NT  # noqa: E402

ROOT = Y.ROOT
START = dt.date(2026, 12, 28)   # restarted Mon 28 Dec 2026 (user: all bots EUR 1,000 from today; was 9 Dec)          # "last 2 weeks" from Wed 23 Dec 2026
NAMES = {"gapdown_fill": "Lab 1 Gap-down recover (EU)", "high52": "Lab 2 52-week high (EU)",
         "brk55": "Lab 3 55-day breakout (EU)", "down3+dip7": "Lab 4 Big drop after 3 down days (US)",
         "dip7": "Lab 5 7% one-day drop (US)", "down4": "Lab 6 4 down days in a row (US)"}


def universe(mk):
    if mk == "eu":
        return {ys: (tk or ys) for ys, tk in NT.universe().items() if ys not in Y.NEVER and (tk or "") not in Y.NEVER}
    p = os.path.join(ROOT, "trader", "lab_us_universe.json")
    if not os.path.exists(p):                       # the 800 most-traded US stocks the lab used (from the 10y cache)
        L.BIG = os.environ.get("BIG_CACHE", L.BIG)
        json.dump(sorted(L.load("us")), open(p, "w"))
    return {s: s for s in json.load(open(p)) if s not in Y.NEVER}


def load(mk):
    data = {}
    for ys, tk in universe(mk).items():
        r = [x for x in Y.fetch(ys, "2y", "1d") if x[1] and x[2] and x[3] and x[4]]
        if len(r) < 260:
            continue
        data[ys] = (tk, [dt.datetime.utcfromtimestamp(x[0]).date() for x in r], [x[1] for x in r], [x[2] for x in r],
                    [x[3] for x in r], [x[4] for x in r], [x[5] or 0 for x in r])
    return data


def run():
    rules = json.load(open(os.path.join(ROOT, "trader", "lab_team_rules.json")))
    book = {"start": str(START), "updated": dt.datetime.utcnow().isoformat(timespec="minutes") + "Z", "bots": {}}
    for mk in ("eu", "us"):
        data = load(mk)
        F, tops, breadth = L.features(data)
        dates = sorted(tops)
        L.G.update(data=data, F=F, breadth=breadth, cands=L.cand_lists(F, tops),
                   dates=[d for d in dates if d >= START], mk=mk)
        print(mk, "stocks", len(data), "last day", dates[-1], flush=True)
        for r in [x for x in rules if x["market"] == mk]:
            v = r["rules"]
            trades = L.sim(v, record=True)
            closed = [t for t in trades if not t.get("open")]
            opn = [t for t in trades if t.get("open")]
            tot = sum(t["eur"] for t in trades)
            book["bots"][NAMES[v["sig"]]] = {"rules": v, "closed": closed, "open": opn,
                                             "closed_eur": round(sum(t["eur"] for t in closed), 2),
                                             "open_eur": round(sum(t["eur"] for t in opn), 2),
                                             "total_eur": round(tot, 2), "equity_eur": round(1000 + tot, 2)}
    book["team_total_eur"] = round(sum(b["total_eur"] for b in book["bots"].values()), 2)
    json.dump(book, open(os.path.join(ROOT, "trader", "lab_team.json"), "w"), indent=1, default=str)
    for n, b in book["bots"].items():
        print(f"{n}: {b['total_eur']:+.2f} ({len(b['closed'])} closed, {len(b['open'])} open)")
        for t in b["closed"] + b["open"]:
            print("   ", t)
    print("LAB TEAM TOTAL", book["team_total_eur"])


if __name__ == "__main__":
    run()
