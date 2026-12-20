#!/usr/bin/env python3
"""Pretend-money Bots G, G2 and H (user, Sun 20 Dec 2026: "start bots h, g, g2"). Never places orders.

Bot G  - CFD dip rule (the user's idea): gold and DAX. Buy at the close after a day down >= 3%,
         sell at +2%, 8% stop, 60-day limit. EUR 1,000 exposure per trade.
Bot G2 - CFD Nasdaq 100 both ways: above its 200-day average buy a -3% day, below it short a +3% day;
         +2% target, 6% stop, 30-day limit. EUR 1,000 exposure.
Bot H  - EUR 850 split 50/50 between a Nasdaq-100 fund (EQQQ) and physical gold (Xetra-Gold),
         rebalanced on the first trading day of each month. No leverage, no overnight fee.

Costs: CFD spread per trade, overnight financing about 6.5%/yr on longs and 1%/yr on shorts.
Daily bars from Yahoo (only closed sessions are used). State: trader/cfd_paper_state.json.

  python3 autopilot/cfd_paper.py run     # once a day after the US close; books anything new
  python3 autopilot/cfd_paper.py stats
"""
import datetime as dt
import json
import os
import sys
import urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
STATE = os.path.join(ROOT, "trader/cfd_paper_state.json")
START = "2026-12-21"          # first day that counts (Mon 21 Dec)
UA = {"User-Agent": "Mozilla/5.0"}
FIN_LONG, FIN_SHORT = 0.065, 0.01
EXPOSURE = 1000.0

G_MARKETS = {"Gold": ("GC=F", 0.0004), "DAX": ("^GDAXI", 0.0003)}
G2_MARKET = ("Nasdaq 100", "^NDX", 0.0003)
H_FUNDS = {"Nasdaq-100 fund": "EQQQ.DE", "Gold fund": "4GLD.DE"}
H_BUDGET = 850.0


def bars(sym, rng="2y"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval=1d"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=20) as r:
        res = json.load(r)["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    out = []
    for t, o, h, l, c in zip(res["timestamp"], q["open"], q["high"], q["low"], q["close"]):
        if None not in (o, h, l, c):
            out.append((dt.datetime.utcfromtimestamp(t).date().isoformat(), o, h, l, c))
    today = dt.datetime.utcnow().date().isoformat()
    if out and out[-1][0] == today and dt.datetime.utcnow().hour < 22:   # today's bar not final yet
        out = out[:-1]
    return out


def load():
    try:
        return json.load(open(STATE))
    except FileNotFoundError:
        return {"started": START, "G": {"open": {}, "trades": [], "last": None},
                "G2": {"open": None, "trades": [], "last": None},
                "H": {"cash": H_BUDGET, "units": {}, "rebalanced": None, "value": H_BUDGET, "history": []}}


def save(s):
    tmp = STATE + ".tmp"
    with open(tmp, "w") as f:
        json.dump(s, f, indent=1)
    os.replace(tmp, STATE)


def days_between(a, b):
    return (dt.date.fromisoformat(b) - dt.date.fromisoformat(a)).days


def close_pnl(side, entry, exitp, spread, opened, closed):
    ret = (exitp / entry - 1) if side == "long" else (entry / exitp - 1)
    fin = (FIN_LONG if side == "long" else FIN_SHORT) * days_between(opened, closed) / 365
    return round(EXPOSURE * (ret - spread - fin), 2)


def step_trade(tr, bar, target, stop, maxd):
    """Check one daily bar against an open trade. Returns (exit_price, why) or None."""
    d, o, h, l, c = bar
    if tr["side"] == "long":
        if l <= tr["entry"] * (1 - stop):
            return min(o, tr["entry"] * (1 - stop)), "stop"
        if h >= tr["entry"] * (1 + target):
            return max(o, tr["entry"] * (1 + target)), "target"
    else:
        if h >= tr["entry"] * (1 + stop):
            return max(o, tr["entry"] * (1 + stop)), "stop"
        if l <= tr["entry"] * (1 - target):
            return min(o, tr["entry"] * (1 - target)), "target"
    if days_between(tr["opened"], d) >= maxd:
        return c, "time limit"
    return None


def run_g(s, out):
    g = s["G"]
    seen = g["last"] or ""
    for name, (sym, spread) in G_MARKETS.items():
        b = bars(sym)
        for i, bar in enumerate(b):
            if bar[0] < START or (g["last"] and bar[0] <= g["last"]) or i == 0:
                continue
            seen = max(seen, bar[0])
            tr = g["open"].get(name)
            if tr:
                res = step_trade(tr, bar, 0.02, 0.08, 60)
                if res:
                    pnl = close_pnl("long", tr["entry"], res[0], spread, tr["opened"], bar[0])
                    g["trades"].append({**tr, "market": name, "closed": bar[0], "exit": round(res[0], 2), "why": res[1], "pnl_eur": pnl})
                    del g["open"][name]
                    out.append(f"BOT G SOLD {name} {res[1]} EUR {pnl:+.2f}")
                continue
            prev = b[i - 1][4]
            if bar[4] <= prev * 0.97:
                g["open"][name] = {"side": "long", "opened": bar[0], "entry": round(bar[4], 2)}
                out.append(f"BOT G BOUGHT {name} at {bar[4]:.2f} after a {100 * (bar[4] / prev - 1):.1f}% day")
    g["last"] = seen or None


def run_g2(s, out):
    g = s["G2"]
    name, sym, spread = G2_MARKET
    b = bars(sym)
    closes = [x[4] for x in b]
    for i, bar in enumerate(b):
        if bar[0] < START or (g["last"] and bar[0] <= g["last"]) or i < 200:
            continue
        tr = g["open"]
        if tr:
            res = step_trade(tr, bar, 0.02, 0.06, 30)
            if res:
                pnl = close_pnl(tr["side"], tr["entry"], res[0], spread, tr["opened"], bar[0])
                g["trades"].append({**tr, "market": name, "closed": bar[0], "exit": round(res[0], 2), "why": res[1], "pnl_eur": pnl})
                g["open"] = None
                out.append(f"BOT G2 CLOSED {tr['side']} {name} {res[1]} EUR {pnl:+.2f}")
            continue
        ma200 = sum(closes[i - 199:i + 1]) / 200
        chg = bar[4] / closes[i - 1] - 1
        side = "long" if (bar[4] > ma200 and chg <= -0.03) else "short" if (bar[4] < ma200 and chg >= 0.03) else None
        if side:
            g["open"] = {"side": side, "opened": bar[0], "entry": round(bar[4], 2)}
            out.append(f"BOT G2 OPENED {side} {name} at {bar[4]:.2f} ({100 * chg:+.1f}% day)")
    g["last"] = b[-1][0]


def run_h(s, out):
    h = s["H"]
    px = {}
    for name, sym in H_FUNDS.items():
        b = bars(sym, "3mo")
        px[name] = b
    last_day = min(px[n][-1][0] for n in px)
    if last_day < START:
        return
    price = {n: [x for x in px[n] if x[0] <= last_day][-1][4] for n in px}
    value = h["cash"] + sum(h["units"].get(n, 0) * price[n] for n in px)
    month = last_day[:7]
    if h["rebalanced"] != month:              # first run of the month: back to 50/50 (0.1% cost per trade)
        cost = sum(abs(value / 2 - h["units"].get(n, 0) * price[n]) for n in px) * 0.001
        value -= cost
        h["units"] = {n: round(value / 2 / price[n], 6) for n in px}
        h["cash"] = 0.0
        h["rebalanced"] = month
        out.append(f"BOT H REBALANCED to 50/50: EUR {value:.2f} " + ", ".join(f"{n} {price[n]:.2f}" for n in px))
    h["value"] = round(h["cash"] + sum(h["units"][n] * price[n] for n in px), 2)
    if not h["history"] or h["history"][-1][0] != last_day:
        h["history"].append([last_day, h["value"]])


def stats(s=None):
    s = s or load()
    g, g2, h = s["G"], s["G2"], s["H"]
    sm = lambda t: round(sum(x["pnl_eur"] for x in t), 2)
    print(json.dumps({
        "Bot G": {"trades": len(g["trades"]), "won": sum(x["pnl_eur"] > 0 for x in g["trades"]), "total_eur": sm(g["trades"]), "open": g["open"]},
        "Bot G2": {"trades": len(g2["trades"]), "won": sum(x["pnl_eur"] > 0 for x in g2["trades"]), "total_eur": sm(g2["trades"]), "open": g2["open"]},
        "Bot H": {"value_eur": h["value"], "result_eur": round(h["value"] - H_BUDGET, 2), "pct": round(100 * (h["value"] / H_BUDGET - 1), 2)},
    }, indent=1))


def run():
    s = load()
    out = []
    for f in (run_g, run_g2, run_h):
        try:
            f(s, out)
        except Exception as e:                  # one bot's data problem must not stop the others
            out.append(f"{f.__name__} error: {str(e)[:150]}")
    save(s)
    for line in out:
        print(line)
    stats(s)


if __name__ == "__main__":
    {"run": run, "stats": stats}[sys.argv[1] if len(sys.argv) > 1 else "stats"]()
