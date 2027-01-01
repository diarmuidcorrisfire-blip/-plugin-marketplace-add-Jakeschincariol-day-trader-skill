#!/usr/bin/env python3
"""Closed-trade ledger (user, Sun 6 Dec 2026): every trade that was BOUGHT AND SOLD since a start Monday,
the user's own and the bots', with profit or loss after fees. Open positions (e.g. Nvidia) are never listed.

  python3 autopilot/ledger.py [START=2026-11-23]   -> writes trader/closed_trades.md and prints it
"""
import datetime as dt, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
START = dt.date.fromisoformat(sys.argv[1] if len(sys.argv) > 1 else "2026-11-23")
BOTS = {"big1000": "Bot A", "botB": "Bot B", "de1000": "Bot B (old)", "nostop": "Bot C", "botD": "Bot D", "week72": "Bot D (old)", "botE": "Bot E"}


def load(p, d):
    try:
        return json.load(open(os.path.join(ROOT, p)))
    except (OSError, ValueError):
        return d


def names():
    return load("trader/names.json", {})


SHORT = {"SAN": "Santander", "VOW3": "Volkswagen", "RWE": "RWE", "EOAN": "E.ON", "NN": "NN Group", "ENR": "Siemens Energy",
         "IFX": "Infineon", "DB1": "Deutsche Börse", "ASRNL": "ASR Nederland", "BAYN": "Bayer", "SIE": "Siemens",
         "DPW": "DHL Group", "DTG": "Daimler Truck", "PHIA": "Philips", "BAS": "BASF", "BMW": "BMW", "RHM": "Rheinmetall",
         "SAP": "SAP", "DAI": "Mercedes-Benz", "ADS": "Adidas", "ASML": "ASML", "DBK": "Deutsche Bank"}


def nice(t):
    n = names().get(t)
    if isinstance(n, str):
        return n
    base = t.split("_")[0]
    base = base[:-1] if base[-1:] in "adp" and base[:-1] in SHORT else base
    return SHORT.get(base, base)


rows = []
for t in load("trader/journal.json", {"trades": []})["trades"]:
    if "ticker" not in t or t.get("profit_after_fees_eur") is None:
        continue  # e.g. CFD-account trades with no amount given (not visible to the Invest API)
    rows.append({"date": t["closed"][:10], "who": "You", "stock": t.get("name") or nice(t["ticker"]),
                 "cost": t.get("cost_eur"), "pnl": t["profit_after_fees_eur"]})
for f, who in BOTS.items():
    for t in load(f"trader/{f}_state.json", {"trades": []}).get("trades", []):
        if "pnl_eur" not in t:
            continue
        cost = round(t["entry"] * t["qty"] / (t.get("fx", 1) if t.get("currency") == "USD" else 1), 2) if t.get("qty") else None
        rows.append({"date": (t.get("closed_at") or t["date"])[:10], "who": who, "stock": nice(t["ticker"]),
                     "cost": cost, "pnl": t["pnl_eur"]})
rows = sorted([r for r in rows if dt.date.fromisoformat(r["date"]) >= START], key=lambda r: r["date"])

out = [f"# Closed trades since Mon {START:%d %b %Y}", "",
       f"Only trades that were bought **and** sold. Open positions are not included. Updated {dt.date.today():%a %d %b %Y}.", ""]
weeks = {}
for r in rows:
    d = dt.date.fromisoformat(r["date"])
    weeks.setdefault(d - dt.timedelta(days=d.weekday()), []).append(r)
for wk, rs in sorted(weeks.items()):
    out += [f"## Week of Mon {wk:%d %b}", "", "| Date | Who | Stock | Size € | Result € |", "|---|---|---|---|---|"]
    for r in rs:
        out.append(f"| {dt.date.fromisoformat(r['date']):%a %d %b} | {r['who']} | {r['stock']} | "
                   f"{'' if r['cost'] is None else format(r['cost'], ',.0f')} | {r['pnl']:+.2f} |")
    w = sum(r["pnl"] for r in rs)
    out += ["", f"**Week: {w:+.2f} €** (wins {sum(r['pnl'] > 0 for r in rs)}, losses {sum(r['pnl'] < 0 for r in rs)})", ""]
out += ["## Totals", "", "| Who | Trades | Wins | Losses | Won € | Lost € | Net € |", "|---|---|---|---|---|---|---|"]
for who in ["You"] + sorted({r["who"] for r in rows if r["who"] != "You"}) + ["All"]:
    rs = rows if who == "All" else [r for r in rows if r["who"] == who]
    if not rs:
        continue
    won = sum(r["pnl"] for r in rs if r["pnl"] > 0); lost = sum(r["pnl"] for r in rs if r["pnl"] < 0)
    b = "**" if who == "All" else ""
    out.append(f"| {b}{who}{b} | {len(rs)} | {sum(r['pnl'] > 0 for r in rs)} | {sum(r['pnl'] < 0 for r in rs)} | "
               f"{won:+.2f} | {lost:+.2f} | {b}{won + lost:+.2f}{b} |")
txt = "\n".join(out) + "\n"
open(os.path.join(ROOT, "trader", "closed_trades.md"), "w").write(txt)
print(txt)
