#!/usr/bin/env python3
"""2027 team - pretend scoreboard for the FIXED bots (user, Wed 23 Dec 2026: "we need a strategy for 2027").

Each evening it re-runs the exact tested rules (autopilot/year_tune.py, year_tune2.py) on fresh prices from
START to today, so the pretend results use the same code as the tests - nothing is tuned on 2027.
EUR 1,000 per bot. Pretend money only: never places an order. Never NVDA.

Bots here (fix chosen on older years, tested on 2026):
  Bot A          German/Dutch breakout, buy 11-12h, 3x-risk target, stop mid-range, hold up to 3 days
  Bot C          German/Dutch breakout, trend check, -3% stop, 4x target, hold up to 10 days
  Bot B, Bot E   round-4 day styles (pullback / dip in an uptrend), pretend watch only
  Bot D          round 5 'leader on a red day' (since 27 Dec 2026): when 70%+ of the market is red, buy the
                 uptrend stock up 1%+; -3% stop, 3x target, up to 10 days
  Swing          EU dip-buy RSI(3)<15 above 200d, -8% stop, exit above 5-day avg or 10 days, 3 slots
  Bot G          gold held around the turn of each month (CFD costs)
  Bot G2         Nasdaq CFD: -2%/+2% day trigger, +5% target, -4% stop, both ways, 30-day limit
  Bot F          S&P 500 fund: buy a 20-day high, sell a 10-day low (0.15% FX each way)
  Bot H          50/50 Nasdaq-100 fund + gold fund, monthly rebalance
Momentum US, Bot I and Bot J keep their own daily scripts (momentum_paper.py etc.) with the fixed settings.

  python3 autopilot/team_paper.py run [START]   -> trader/team_paper_state.json
"""
import datetime as dt
import json
import os
import sys

TODAY = dt.date.today()
os.environ.setdefault("YR_CACHE", f"/tmp/team_cache/{TODAY.isoformat()}")   # fresh prices each day
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import year_tune as T  # noqa: E402
import year_tune2 as T2  # noqa: E402
import night_tests as NT  # noqa: E402
from zoneinfo import ZoneInfo  # noqa: E402

ROOT = Y.ROOT
STATE = os.path.join(ROOT, "trader", "team_paper_state.json")
START = dt.date(2026, 12, 28)   # user Mon 28 Dec 2026: 'have all bots go with a 1000 pretend euro starting from today' (was 4 Jan 2027)

SIX = {"costcap": 0.10, "regime": True}   # user's rules 1+2 (28 Dec 2026). User: "if my new 6 makes it worse don't use, if it does do use" -> on only where the 2026 test improved: A, B, E (trader/rules6.md)
DAY_FIX = {"tr": 3.0, "hold": 3, "trend": False, "max_trades": 1, "stop": "mid", "early": True, **SIX}
D_FIX = {"tr": 3.0, "hold": 3, "trend": True, "max_trades": 1, "stop": 0.02, "early": True}
SWING_FIX = {"rsi": 15, "exit": "ma5", "hold": 10, "stop": 0.08}
G_FIX = {"rule": "turn_of_month", "before": 2, "after": 2, "regime": True}   # user rule 2 ON: 2026 0 vs -60 (28 Dec 2026)
G2_FIX = {"drop": 0.02, "tgt": 0.05, "stop": 0.04, "maxd": 30}
F_FIX = {"rule": "donchian", "n_in": 20, "n_out": 10}
C_FIX = {"tr": 4.0, "hold": 10, "trend": True, "max_trades": 1, "stop": 0.03, "early": False}   # round 3: 2026 test +563 (rules 1+2 made it worse: off)
B_FIX = {"sig": "pullback", "tr": 3.0, "stop": 0.03, "hold": 10, "early": False, **SIX}               # round 4 (2026 test -206): pretend watch
# Overnight search Wed 23 Dec (4,320 versions, all EU stocks): 36 passed 2025, 8 finalists, these 3 won the 2026 test
GAP_FIX = {"sig": "gap_go", "tr": 4.0, "stop": 0.05, "hold": 3, "trend": True, "early": True, "liq": 300}        # 2026 +340, 8/12 months up
STRONG_FIX = {"sig": "strong_close", "tr": 4.0, "stop": 0.02, "hold": 10, "trend": True, "early": False, "liq": 300, **SIX}  # rules 1+2 ON (28 Dec: 2026 +348 vs -257) |  # 2026 +311
EARLY_FIX = {"sig": "breakout", "tr": 1.5, "stop": 0.03, "hold": 10, "trend": False, "early": True, "liq": 300, **SIX}  # rules 1+2 ON (28 Dec: 2026 +275 vs +189) |  # 2026 +177
D5_FIX = {"sig": "leader_red", "breadth": 0.3, "lead": 0.01, "tr": 3.0, "stop": 0.03, "hold": 10, "early": True}  # rules 1+2 made it worse (2026 +26 vs +340): off. round 5 (27 Dec): 2026 test +340; user "Fix it" 27 Dec
E_FIX = {"sig": "dip", "dip": 0.02, "tr": 3.0, "stop": 0.05, "hold": 5, "early": False, **SIX}         # round 4 (2026 test -266): pretend watch


def hourly_syms(universe, tzname):
    tz = ZoneInfo(tzname)
    out = {}
    for ys, tk in Y.load(universe, {}).items():
        if ys in Y.NEVER or tk in Y.NEVER:
            continue
        s = Y.Sym(ys, tz)
        if s.dates:
            out[ys] = (tk, s)
    return out


def swing(a, z, v=None):
    uni = Y.load("autopilot/eu_universe.json", {})
    data = {}
    for s, t in uni.items():
        r = T.d10(s)
        if len(r) > 260:
            c = [x[4] for x in r]
            data[s] = {"rows": r, "d": [x[0] for x in r], "c": c, "ma200": T.sma(c, 200), "ma5": T.sma(c, 5),
                       "rsi": T.rsi(c, 3), "tax": Y.code_tax(t), "pos": {x[0]: i for i, x in enumerate(r)}}
    days = sorted({d for v in data.values() for d in v["d"] if a <= d <= z})
    v, openp, out = (v or SWING_FIX), [], []
    for d in days:
        still = []
        for p in openp:
            x = data[p["s"]]; i = x["pos"].get(d)
            if i is None:
                still.append(p); continue
            p["n"] += 1
            c = x["c"][i]
            if c <= p["px"] * (1 - v["stop"]) or c > x["ma5"][i] or p["n"] >= v["hold"]:
                out.append((d, 1000 / 3 * (c / p["px"] - 1 - 2 * Y.EU_SPREAD - x["tax"])))
            else:
                still.append(p)
        openp = still
        sig = sorted((x["rsi"][x["pos"][d]], s, x["c"][x["pos"][d]]) for s, x in data.items()
                     if d in x["pos"] and x["pos"][d] >= 200 and not any(p["s"] == s for p in openp)
                     and x["rsi"][x["pos"][d]] is not None and x["rsi"][x["pos"][d]] < v["rsi"]
                     and x["c"][x["pos"][d]] > x["ma200"][x["pos"][d]]
                     and (not v.get("regime") or T.day_regime(x["rows"], x["pos"][d])))
        for r, s, px in sig:
            if len(openp) >= 3:
                break
            openp.append({"s": s, "px": px, "n": 0})
    open_val = 0.0
    for p in openp:                                   # still open: count at today's price
        x = data[p["s"]]
        open_val += 1000 / 3 * (x["c"][-1] / p["px"] - 1 - 2 * Y.EU_SPREAD - x["tax"])
    return out, round(open_val, 2), len(openp)


def bot_h(a, z):
    pa = {r[0]: r[4] for r in T.d10("EQQQ.DE")}
    pg = {r[0]: r[4] for r in T.d10("4GLD.DE")}
    days = [d for d in sorted(set(pa) & set(pg)) if a <= d <= z]
    if not days:
        return [], 0.0
    fm = [x for i, x in enumerate(days) if i == 0 or x.month != days[i - 1].month] + [days[-1]]
    out = []
    for x, y in zip(fm, fm[1:]):
        if x != y:
            out.append((y, 1000 * (0.5 * (pa[y] / pa[x] - 1) + 0.5 * (pg[y] / pg[x] - 1) - 0.001)))
    return out, 0.0


def summarise(pn, open_val=0.0, open_n=0):
    tm = {}
    for d, p in pn:
        tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
    return {"trades": len(pn), "won": sum(p > 0 for _, p in pn), "closed_eur": round(sum(p for _, p in pn), 2),
            "open_eur": open_val, "open_positions": open_n, "total_eur": round(sum(p for _, p in pn) + open_val, 2),
            "months": tm}


def run(start=START):
    z = TODAY
    fxs = Y.fx_series()
    res = {}
    eu = hourly_syms("autopilot/zerotax_universe.json", "Europe/Berlin")
    res["Bot A (day breakout)"] = summarise(T.day_sim(eu, "EU", DAY_FIX, start, z, fxs))
    res["Bot C (hold for a bigger win)"] = summarise(T.day_sim(eu, "EU", C_FIX, start, z, fxs))
    res["Bot B (pullback, watch)"] = summarise(T2.day_sim2(eu, B_FIX, start, z))
    res["Bot E (dip, watch)"] = summarise(T2.day_sim2(eu, E_FIX, start, z))
    try:
        big = NT.load_syms(); up, top = NT.prep(big)
        res["Day bot: gap-and-go (new)"] = summarise(NT.sim(big, up, top, GAP_FIX, start, z))
        res["Day bot: strong close (new)"] = summarise(NT.sim(big, up, top, STRONG_FIX, start, z))
        res["Day bot: early breakout (new)"] = summarise(NT.sim(big, up, top, EARLY_FIX, start, z))
    except Exception as ex:  # noqa: BLE001
        res["new day bots error"] = str(ex)[:200]
    wide = hourly_syms("autopilot/eu_universe.json", "Europe/Berlin")
    res["Bot D (leader on a red day)"] = summarise(T2.day_sim2(wide, D5_FIX, start, z))   # switched 27 Dec 2026 (user: "Fix it")
    pn, ov, on = swing(start, z)
    res["Swing"] = summarise(pn, ov, on)
    gold = T.d10("GC=F")
    res["Bot G"] = summarise(T2.trend_trades(gold, start, z, G_FIX, 0.0002, T.FIN_L))
    ndx = T.d10("^NDX")
    res["Bot G2"] = summarise(T.cfd_trades(ndx, start, z, G2_FIX["drop"], G2_FIX["tgt"], G2_FIX["stop"], G2_FIX["maxd"],
                                           "above200", True, 0.0003))
    res["Bot F"] = summarise(T2.trend_trades(T.d10("SPY"), start, z, F_FIX, 0.0015))
    pn, ov = bot_h(start, z)
    res["Bot H"] = summarise(pn, ov)
    for name, f in (("Momentum US", "momentum_paper_state.json"), ("Bot I", "eu_momentum_paper_state.json"),
                    ("Bot J", "earnings_paper_state.json")):
        b = Y.load(f"trader/{f}", {})
        if name == "Bot J":
            closed = sum(c.get("pnl_eur", 0) for c in b.get("closed", []) if c.get("exit_date", "") >= start.isoformat())
            res[name] = {"total_eur": round(closed, 2), "from": "earnings_paper.py"}
        else:
            hist = [h for h in b.get("history", []) if h.get("date", "") >= start.isoformat()]
            base = hist[0]["equity_eur"] if hist else None
            eq = (b.get("last_mark") or {}).get("equity_eur") or b.get("equity_eur")
            res[name] = {"total_eur": round(eq - base, 2) if (base and eq) else 0.0, "from": f}
    team = round(sum(v.get("total_eur", 0) for v in res.values() if isinstance(v, dict)), 2)
    out = {"start": start.isoformat(), "updated": z.isoformat(), "team_total_eur": team, "bots": res}
    json.dump(out, open(STATE, "w"), indent=1)
    print(json.dumps({"team_total_eur": team, **{k: (v.get("total_eur") if isinstance(v, dict) else v) for k, v in res.items()}}))
    return out


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "run":
        run(dt.date.fromisoformat(sys.argv[2]) if len(sys.argv) > 2 else START)
