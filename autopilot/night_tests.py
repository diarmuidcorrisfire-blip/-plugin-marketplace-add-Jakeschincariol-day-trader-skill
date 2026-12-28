#!/usr/bin/env python3
"""Overnight day-bot search (user, Wed 23 Dec 2026: "keep working throughout the night with the day trading bots
and do thousands of tests"). Answers: all ~900 European stocks on Trading 212, hold up to 2 weeks, pick on
"most months up".

No hindsight: every version is CHOSEN on Jan-Jun 2025, must also win Jul-Dec 2025 (with at least 4 of 6 months
up), and only the finalists are run once on 2026. Many versions are tried, so a lucky fit is possible - which is
why the 2025 check is strict and why finalists still go to pretend money before real money.
EUR 1,000 per trade, one trade at a time, 0.03% spread each way + French/Spanish/Italian buy tax.
Resumable: results are appended to trader/night_tests.json; re-running skips versions already done.

  python3 autopilot/night_tests.py fetch        # hourly prices for the ~900 stocks (cached)
  python3 autopilot/night_tests.py search [N]   # run up to N new versions (default all)
  python3 autopilot/night_tests.py final        # finalists -> 2026 test
"""
import datetime as dt
import itertools
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import year_tune as T  # noqa: E402

ROOT = Y.ROOT
OUT = os.path.join(ROOT, "trader", "night_tests.json")
from zoneinfo import ZoneInfo  # noqa: E402
TZ = ZoneInfo("Europe/Berlin")


def universe():
    u = Y.load("autopilot/universe_big_eu.json", {})
    z = Y.load("autopilot/zerotax_universe.json", {})
    e = Y.load("autopilot/eu_universe.json", {})
    return {**u, **z, **e}


def load_syms():
    out = {}
    for ys, tk in universe().items():
        if ys in Y.NEVER or (tk or "") in Y.NEVER:
            continue
        s = Y.Sym(ys, TZ)
        if len(s.dates) > 200:
            out[ys] = (tk or ys, s)
    return out


def prep(syms):
    """Per stock per day: yesterday's close vs its 20-day average, and 20-day traded value (for a liquidity rank)."""
    up, liq = {}, {}
    for ys, (_, s) in syms.items():
        ds = s.dates
        dc = [s.days[d][-1][4] for d in ds]
        tv = [sum(b[4] * b[5] for b in s.days[d]) for d in ds]
        for i in range(21, len(ds)):
            up[(ys, ds[i])] = dc[i - 1] > sum(dc[i - 21:i - 1]) / 20
            liq[(ys, ds[i])] = sum(tv[i - 20:i]) / 20
    top = {}
    alld = sorted({d for _, s in syms.values() for d in s.dates})
    for d in alld:
        vals = sorted(((liq.get((ys, d), 0), ys) for ys in syms), reverse=True)
        top[d] = {ys: r for r, (_, ys) in enumerate(vals)}
    return up, top


def sim(syms, up, top, v, a, z):
    fee = Y.EU_SPREAD
    days = sorted({d for _, s in syms.values() for d in s.dates if a <= d <= z})
    w0, w1 = dt.time(11, 0), (dt.time(13, 0) if v["early"] else dt.time(16, 0))
    rg = None
    if v.get("regime"):                      # user rule 2 (28 Dec 2026)
        dclose = {ys: {d: s.days[d][-1][4] for d in s.dates} for ys, (_, s) in syms.items()}
        ma20 = {}
        for ys, m in dclose.items():
            ds = sorted(m)
            for i in range(20, len(ds)):
                ma20[(ys, ds[i])] = sum(m[x] for x in ds[i - 20:i]) / 20
        rg = T.regime_prep(syms, dclose) + (ma20,)
    out, op = [], None
    for d in days:
        if d.weekday() >= 5:
            continue
        free = dt.time(0, 0)
        if op:
            s = syms[op["ys"]][1]
            res = T.walk(op, s.days.get(d, []), v, final=(op["held"] + 1 >= v["hold"]))
            op["held"] += 1
            if res:
                out.append((d, T.pnl(op, res, fee))); free = (res[1] + dt.timedelta(hours=1)).time(); op = None
            else:
                continue
        rank = top.get(d, {})
        pool = [ys for ys, r in rank.items() if r < v["liq"]]
        times = sorted({(b[0] + dt.timedelta(hours=1)).time() for ys in pool for b in syms[ys][1].days.get(d, [])})
        for t in times:
            if op or not (w0 <= t <= w1) or t <= free:
                continue
            cands = []
            for ys in pool:
                tk, s = syms[ys]
                if d not in s.days or d not in s.prev:
                    continue
                if v["trend"] and not up.get((ys, d)):
                    continue
                bars = s.days[d]
                done = [b for b in bars if (b[0] + dt.timedelta(hours=1)).time() <= t]
                if len(done) < 2:
                    continue
                hi, lo, c, pc = bars[0][2], bars[0][3], done[-1][4], s.prev[d]
                if c < 5:
                    continue
                sg = v["sig"]
                if sg == "breakout":
                    ok, r = (c > pc and hi < c <= hi * 1.01), -(c / pc - 1)
                elif sg == "pullback":
                    ok, r = (min(b[3] for b in done[1:]) < lo and done[-1][4] > lo and done[-2][4] <= lo), (c / pc - 1)
                elif sg == "dip":
                    ok, r = (c <= pc * (1 - v["dip"])), (c / pc - 1)
                elif sg == "gap_go":                     # opened up >= 2% and holds above the first hour's high
                    ok, r = (bars[0][1] >= pc * 1.02 and c > hi), -(bars[0][1] / pc)
                else:                                    # "strong_close": up >= 2% on the day, at the day's high so far
                    ok, r = (c >= pc * 1.02 and c >= max(b[2] for b in done) * 0.998), -(c / pc - 1)
                if ok and v.get("costcap") and not T.cost_ok(c, c * 1.0002 * (1 - v["stop"]), tk, "EU", v["costcap"]):
                    ok = False
                if ok and rg and not T.regime_ok(ys, s, d, bars, done, rg[0], rg[1], rg[2], rg[4], rg[3]):
                    ok = False
                if ok:
                    cands.append((r, ys, tk, c))
            if not cands:
                continue
            _, ys, tk, c = sorted(cands)[0]
            e = c * 1.0002
            stop = e * (1 - v["stop"])
            op = {"ys": ys, "tk": tk, "e": e, "stop": stop, "tgt": e + v["tr"] * (e - stop), "qty": 1000 / e,
                  "fx": 1.0, "held": 0, "tax": Y.code_tax(tk)}
            s = syms[ys][1]
            res = T.walk(op, [b for b in s.days[d] if (b[0] + dt.timedelta(hours=1)).time() > t], v, final=(v["hold"] <= 1))
            if res:
                out.append((d, T.pnl(op, res, fee))); free = (res[1] + dt.timedelta(hours=1)).time(); op = None
    if op:
        s = syms[op["ys"]][1]
        last = s.days[s.dates[-1]][-1]
        out.append((min(z, s.dates[-1]), T.pnl(op, (last[4], last[0]), fee)))
    return out


def grid():
    P = itertools.product
    g = []
    for sg, tr, st, h, tdn, e, lq in P(["breakout", "pullback", "dip", "gap_go", "strong_close"], [1.5, 2.0, 3.0, 4.0, 6.0],
                                       [0.02, 0.03, 0.05], [1, 3, 5, 10], [True, False], [True, False], [100, 300, 1000]):
        v = dict(sig=sg, tr=tr, stop=st, hold=h, trend=tdn, early=e, liq=lq)
        if sg == "dip":
            for dp in (0.02, 0.04):
                g.append(dict(v, dip=dp))
        else:
            g.append(v)
    random.Random(1).shuffle(g)          # mixed order, so a part-run already covers every style
    return g


def key(v):
    return json.dumps(v, sort_keys=True)


def months(pn):
    m = {}
    for d, p in pn:
        m[d.strftime("%Y-%m")] = m.get(d.strftime("%Y-%m"), 0) + p
    return m


def load_out():
    return Y.load("trader/night_tests.json", {"done": {}, "final": {}}) or {"done": {}, "final": {}}


def search(limit=None):
    syms = load_syms()
    up, top = prep(syms)
    print("stocks", len(syms), flush=True)
    out = load_out()
    n = 0
    t0 = time.time()
    for v in grid():
        k = key(v)
        if k in out["done"]:
            continue
        pn = sim(syms, up, top, v, dt.date(2025, 1, 1), dt.date(2025, 12, 31))
        m = months(pn)
        h1 = {x: y for x, y in m.items() if x <= "2025-06"}
        h2 = {x: y for x, y in m.items() if x > "2025-06"}
        out["done"][k] = {"h1": round(sum(h1.values()), 2), "h1_up": sum(y > 0 for y in h1.values()),
                          "h2": round(sum(h2.values()), 2), "h2_up": sum(y > 0 for y in h2.values()), "trades": len(pn)}
        n += 1
        if n % 20 == 0:
            json.dump(out, open(OUT, "w"))
            print(f"{len(out['done'])} versions done ({time.time() - t0:.0f}s)", flush=True)
        if limit and n >= limit:
            break
    json.dump(out, open(OUT, "w"))
    print(f"search pass done: {len(out['done'])} of {len(grid())} versions", flush=True)


def final(top_n=8):
    """Choose on Jan-Jun 2025 (months up first, then profit); must win Jul-Dec 2025 with >=4/6 months up."""
    out = load_out()
    rows = sorted(out["done"].items(), key=lambda kv: (-kv[1]["h1_up"], -kv[1]["h1"]))
    passed = [(k, r) for k, r in rows[:300] if r["h1"] > 0 and r["h2"] > 0 and r["h2_up"] >= 4 and r["trades"] >= 20]
    syms = load_syms()
    up, top = prep(syms)
    fin = {}
    seen_sig = {}
    for k, r in passed:
        v = json.loads(k)
        if seen_sig.get(v["sig"], 0) >= 2:      # keep variety: at most 2 finalists per entry style
            continue
        seen_sig[v["sig"]] = seen_sig.get(v["sig"], 0) + 1
        pn = sim(syms, up, top, v, T.TEST0, T.TEST1)
        m = months(pn)
        fin[k] = {**r, "test_2026_eur": round(sum(p for _, p in pn), 2), "test_2026_trades": len(pn),
                  "test_2026_won": sum(p > 0 for _, p in pn), "test_months_up": sum(y > 0 for y in m.values()),
                  "test_months": {x: round(y, 2) for x, y in m.items()}}
        print(v, {x: fin[k][x] for x in ("h1", "h2", "test_2026_eur", "test_months_up")}, flush=True)
        if len(fin) >= top_n:
            break
    out["final"] = fin
    out["tried"] = len(out["done"])
    out["passed_2025_checks"] = len(passed)
    json.dump(out, open(OUT, "w"))


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "fetch":
        n = 0
        for ys in universe():
            Y.fetch(ys, "730d", "1h"); n += 1
            if n % 100 == 0:
                print("fetched", n, flush=True)
    elif cmd == "search":
        search(int(sys.argv[2]) if len(sys.argv) > 2 else None)
    elif cmd == "final":
        final()
