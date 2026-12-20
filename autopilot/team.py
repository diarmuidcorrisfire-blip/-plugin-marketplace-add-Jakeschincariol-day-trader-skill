#!/usr/bin/env python3
"""Team mode for the pretend Bots A-E (user, Sun 20 Dec 2026: "build the teamwork upgrades").

Replays every pretend trade of Bots A-E in time order under the five team rules and compares
the Team result with the bots working alone. Pretend money only; nothing is ever ordered.

 1. No doubling up   - if a bot already holds a stock, a second bot's trade in it is skipped.
 2. Team vote        - a trade that another bot also picked that day, or that sits in the
                       momentum bot's holdings, counts at 1.5x size; otherwise 1x.
 3. Momentum leads   - only trades in stocks above their 50-day average (trending up) count.
 4. Winners get more - each Monday a bot's size is set from last week's pretend result:
                       1 + result/EUR 50, kept between 0.5x and 1.5x.
 5. Team loss limit  - once the Team is down EUR 30 on a day, no more trades that day.

  python3 autopilot/team.py report [--since YYYY-MM-DD]
"""
import datetime as dt
import json
import os
import sys
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
BOOKS = {f"Bot {x}": f"trader/bot{x}_paper_state.json" for x in "ABCDE"}
MOMENTUM = "trader/momentum_paper_state.json"
OUT = "trader/team_state.json"
UA = {"User-Agent": "Mozilla/5.0"}
DAY_LIMIT = -30.0
_trend = {}


def load(p, d=None):
    try:
        return json.load(open(os.path.join(ROOT, p)))
    except Exception:
        return d


def trending_up(yahoo, day):
    """Close on the day before `day` above its 50-day average (data available at the time)."""
    if yahoo not in _trend:
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{yahoo}?range=1y&interval=1d"
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
                res = json.load(r)["chart"]["result"][0]
            _trend[yahoo] = [(dt.datetime.utcfromtimestamp(t).date().isoformat(), c)
                             for t, c in zip(res["timestamp"], res["indicators"]["quote"][0]["close"]) if c]
        except Exception:
            _trend[yahoo] = []
    rows = [c for d, c in _trend[yahoo] if d < day]
    if len(rows) < 50:
        return True                       # no data: don't punish the trade
    return rows[-1] > sum(rows[-50:]) / 50


def monday(day):
    d = dt.date.fromisoformat(day)
    return (d - dt.timedelta(days=d.weekday())).isoformat()


def report(since="2026-12-21"):
    trades = []
    for bot, p in BOOKS.items():
        for t in (load(p, {}) or {}).get("trades", []):
            if t.get("closed") and t.get("pnl_eur") is not None and t["date"] >= since:
                trades.append({**t, "bot": bot})
    trades.sort(key=lambda t: t["opened"])
    mom = {h["sym"] if isinstance(h, dict) else h for h in (load(MOMENTUM, {}) or {}).get("holdings", [])}
    picked = {}
    for t in trades:
        picked.setdefault((t["date"], t["ticker"]), set()).add(t["bot"])

    week_pnl = {}                         # (bot, monday) -> solo pnl that week
    for t in trades:
        k = (t["bot"], monday(t["date"]))
        week_pnl[k] = week_pnl.get(k, 0) + t["pnl_eur"]

    def weight(bot, day):
        prev = (dt.date.fromisoformat(monday(day)) - dt.timedelta(days=7)).isoformat()
        return max(0.5, min(1.5, 1 + week_pnl.get((bot, prev), 0) / 50))

    team, skipped, held, day_pnl = [], {"doubled": 0, "not trending": 0, "team loss limit": 0}, [], {}
    for t in trades:
        held = [h for h in held if h["closed"] > t["opened"]]
        if any(h["ticker"] == t["ticker"] for h in held):
            skipped["doubled"] += 1
            continue
        if day_pnl.get(t["date"], 0) <= DAY_LIMIT:
            skipped["team loss limit"] += 1
            continue
        if not trending_up(t["yahoo"], t["date"]):
            skipped["not trending"] += 1
            continue
        votes = len(picked[(t["date"], t["ticker"])]) + (1 if t["yahoo"].split(".")[0] in mom or t["ticker"].split("_")[0] in mom else 0)
        size = (1.5 if votes >= 2 else 1.0) * weight(t["bot"], t["date"])
        pnl = round(t["pnl_eur"] * size, 2)
        team.append({"bot": t["bot"], "ticker": t["ticker"], "date": t["date"], "size": round(size, 2), "pnl_eur": pnl})
        held.append(t)
        day_pnl[t["date"]] = day_pnl.get(t["date"], 0) + pnl

    solo = round(sum(t["pnl_eur"] for t in trades), 2)
    tm = round(sum(t["pnl_eur"] for t in team), 2)
    out = {"since": since, "updated": dt.date.today().isoformat(),
           "solo": {"trades": len(trades), "won": sum(t["pnl_eur"] > 0 for t in trades), "total_eur": solo},
           "team": {"trades": len(team), "won": sum(t["pnl_eur"] > 0 for t in team), "total_eur": tm},
           "team_minus_solo_eur": round(tm - solo, 2), "skipped": skipped,
           "next_week_sizes": {b: round(weight(b, (dt.date.today() + dt.timedelta(days=7)).isoformat()), 2) for b in BOOKS},
           "last_team_trades": team[-10:]}
    with open(os.path.join(ROOT, OUT), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "last_team_trades"}, indent=1))


if __name__ == "__main__":
    args = sys.argv[1:]
    since = args[args.index("--since") + 1] if "--since" in args else "2026-12-21"
    report(since)
