#!/usr/bin/env python3
"""Fix-and-retest for every bot (user, Wed 23 Dec 2026: "tweak the bots to make them all profitable ... make
fixes and re-run past tests"; earlier: "results shouldn't be biased by hindsight").

Method (walk-forward, no hindsight): each bot gets a small menu of sensible fixes. The fix is CHOSEN on
earlier years only (daily-bar bots: 2017-2025; hourly day bots: 2025, the oldest hourly data there is),
then the chosen fix is run ONCE on 2026 (1 Jan - 22 Dec), which it never saw. EUR 1,000 per bot.
Costs as in year_replay.py. Pretend money only - never places orders. Never NVDA.

  python3 autopilot/year_tune.py daily     # momentum US/EU, swing, G, G2, F, J
  python3 autopilot/year_tune.py hourly    # day breakout bots (A/B/C/D/E families)
Results: trader/year_tune.json
"""
import datetime as dt
import gzip
import itertools
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402

ROOT = Y.ROOT
OUT = os.path.join(ROOT, "trader", "year_tune.json")
TRAIN0, TRAIN1 = dt.date(2017, 1, 1), dt.date(2025, 12, 31)
TEST0, TEST1 = dt.date(2026, 1, 1), dt.date(2026, 12, 22)
BIG = os.environ.get("BIG_CACHE", "/tmp/bigcache")


def save(key, val):
    d = Y.load("trader/year_tune.json", {}) or {}
    d[key] = val
    json.dump(d, open(OUT, "w"), indent=1, default=str)


def by_year(pnls):
    """pnls: [(date, eur)] -> {year: eur}"""
    out = {}
    for d, p in pnls:
        out[d.year] = round(out.get(d.year, 0) + p, 2)
    return out


def score(yrs, y0, y1):
    """Choose on: total over the training years, but a fix must make money in most of them."""
    v = [yrs.get(y, 0) for y in range(y0, y1 + 1)]
    return sum(v) * (sum(x > 0 for x in v) / len(v))


def pick(name, variants, run, y0=2017, y1=2025):
    rows = []
    for v in variants:
        pn = run(v, dt.date(y0, 1, 1), dt.date(y1, 12, 31))
        yrs = by_year(pn)
        rows.append((score(yrs, y0, y1), v, yrs, len(pn)))
    rows.sort(key=lambda r: -r[0])
    best = rows[0]
    test = run(best[1], TEST0, TEST1)
    tm = {}
    for d, p in test:
        tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
    res = {"chosen_fix": best[1], "train_years_eur": best[2], "train_trades": best[3],
           "train_total_eur": round(sum(best[2].values()), 2),
           "test_2026_eur": round(sum(p for _, p in test), 2), "test_2026_trades": len(test),
           "test_2026_won": sum(p > 0 for _, p in test), "test_2026_months": tm,
           "test_losing_months": sum(v < 0 for v in tm.values()),
           "runner_ups": [{"fix": r[1], "train_total_eur": round(sum(r[2].values()), 2)} for r in rows[1:4]]}
    print(name, json.dumps({k: v for k, v in res.items() if k not in ("test_2026_months", "runner_ups")}, default=str), flush=True)
    save(name, res)
    return res


# ------------------------------------------------------------------ daily data
def d10(sym):
    tz = Y.NY if ("." not in sym and not sym.startswith("^")) or sym in ("^NDX", "^GSPC") else Y.CET
    return [(dt.datetime.fromtimestamp(r[0], tz).date(),) + tuple(r[1:]) for r in Y.fetch(sym, "10y", "1d")]


def day_regime(b, i):
    """User rule 2 on daily rows (d, o, h, l, c, ...): averages point up (20-day > 50-day, close above the 20-day),
    close above the last 8 closes, and today's move from the open beats its normal size (14-day average)."""
    if i < 50:
        return False
    c = [r[4] for r in b[i - 50:i + 1]]
    m20, m50 = sum(c[-20:]) / 20, sum(c[-50:]) / 50
    if not (m20 > m50 and c[-1] > m20 and c[-1] > max(c[-9:-1])):
        return False
    norm = sum(abs(b[k][4] / b[k][1] - 1) for k in range(i - 14, i) if b[k][1]) / 14
    return bool(b[i][1]) and b[i][4] / b[i][1] - 1 > norm


def sma(x, n):
    out = [None] * len(x)
    s = 0.0
    for i, v in enumerate(x):
        s += v
        if i >= n:
            s -= x[i - n]
        if i >= n - 1:
            out[i] = s / n
    return out


def rsi(x, n):
    out = [None] * len(x)
    g = l = 0.0
    for i in range(1, len(x)):
        ch = x[i] - x[i - 1]
        up, dn = max(ch, 0), max(-ch, 0)
        if i <= n:
            g += up; l += dn
            if i == n:
                g /= n; l /= n
        else:
            g = (g * (n - 1) + up) / n; l = (l * (n - 1) + dn) / n
        if i >= n:
            out[i] = 100 - 100 / (1 + g / l) if l else 100.0
    return out


# ------------------------------------------------------------------ Bot G / G2 (CFD)
FIN_L, FIN_S = 0.065, 0.01


def cfd_trades(b, a, z, drop, tgt, stop, maxd, trend, both, spread, regime=False):
    c = [r[4] for r in b]
    ma = sma(c, 200)
    out, op = [], None
    for i in range(201, len(b)):
        d, o, h, l, cl = b[i][0], b[i][1], b[i][2], b[i][3], b[i][4]
        if d > z:
            break
        if op:
            e = op["e"]
            x = None
            if op["s"] == "long":
                if l <= e * (1 - stop): x = min(o, e * (1 - stop))
                elif h >= e * (1 + tgt): x = max(o, e * (1 + tgt))
            else:
                if h >= e * (1 + stop): x = max(o, e * (1 + stop))
                elif l <= e * (1 - tgt): x = min(o, e * (1 - tgt))
            days = (d - op["d"]).days
            if x is None and days >= maxd:
                x = cl
            if x is not None:
                ret = (x / e - 1) if op["s"] == "long" else (e / x - 1)
                fin = (FIN_L if op["s"] == "long" else FIN_S) * days / 365
                out.append((d, 1000 * (ret - spread - fin)))
                op = None
            continue
        if d < a:
            continue
        chg = cl / c[i - 1] - 1
        up = ma[i] and cl > ma[i]
        if regime and not day_regime(b, i):      # user rule 2 as an entry rule
            continue
        if chg <= -drop and (trend == "off" or up):
            op = {"s": "long", "e": cl, "d": d}
        elif both and chg >= drop and ma[i] and cl < ma[i]:
            op = {"s": "short", "e": cl, "d": d}
    if op and z >= TEST1:
        last = b[-1]
        ret = (last[4] / op["e"] - 1) if op["s"] == "long" else (op["e"] / last[4] - 1)
        out.append((last[0], 1000 * (ret - spread)))
    return out


def tune_cfd():
    gold, dax, ndx = d10("GC=F"), d10("^GDAXI"), d10("^NDX")
    grid = [dict(drop=dr, tgt=t, stop=s, maxd=m, trend=tr) for dr, t, s, m, tr in
            itertools.product([0.02, 0.03, 0.04], [0.02, 0.03, 0.05], [0.04, 0.08, 0.12], [20, 60], ["off", "above200"])]

    def run_g(v, a, z):
        return sorted(cfd_trades(gold, a, z, v["drop"], v["tgt"], v["stop"], v["maxd"], v["trend"], False, 0.0004) +
                      cfd_trades(dax, a, z, v["drop"], v["tgt"], v["stop"], v["maxd"], v["trend"], False, 0.0003))
    pick("Bot G (gold/DAX dips)", grid, run_g)
    grid2 = [dict(drop=dr, tgt=t, stop=s, maxd=m, both=bo) for dr, t, s, m, bo in
             itertools.product([0.02, 0.03, 0.04], [0.02, 0.03, 0.05], [0.04, 0.06, 0.10], [10, 30], [True, False])]

    def run_g2(v, a, z):
        return cfd_trades(ndx, a, z, v["drop"], v["tgt"], v["stop"], v["maxd"], "above200" if not v["both"] else "off", v["both"], 0.0003) \
            if not v["both"] else cfd_trades(ndx, a, z, v["drop"], v["tgt"], v["stop"], v["maxd"], "above200", True, 0.0003)
    pick("Bot G2 (Nasdaq CFD)", grid2, run_g2)


# ------------------------------------------------------------------ Bot F overnight
def tune_f():
    for name, sym, cost in (("Bot F German ETF overnight", "EXS1.DE", 0.0010), ("Bot F US SPY overnight", "SPY", 0.0030),
                            ("Bot F US QQQ overnight", "QQQ", 0.0030)):
        b = d10(sym)
        c = [r[4] for r in b]
        ma = sma(c, 200)
        grid = [dict(filt=f, skip_fri=sf) for f in ("always", "after_down_day", "above200", "down_and_above200", "after_drop_1pct")
                for sf in (False, True)]

        def run(v, a, z, b=b, c=c, ma=ma, cost=cost):
            out = []
            for i in range(201, len(b) - 1):
                d = b[i][0]
                if d < a or b[i + 1][0] > z:
                    continue
                if v["skip_fri"] and d.weekday() == 4:
                    continue
                chg = c[i] / c[i - 1] - 1
                ok = {"always": True, "after_down_day": chg < 0, "above200": c[i] > ma[i],
                      "down_and_above200": chg < 0 and c[i] > ma[i], "after_drop_1pct": chg <= -0.01}[v["filt"]]
                if ok:
                    out.append((b[i + 1][0], 1000 * (b[i + 1][1] / c[i] - 1 - cost)))
            return out
        pick(name, grid, run)


# ------------------------------------------------------------------ Swing (EU dip-buy)
def tune_swing():
    uni = Y.load("autopilot/eu_universe.json", {})
    data = {}
    for s, t in uni.items():
        r = d10(s)
        if len(r) > 400:
            c = [x[4] for x in r]
            data[s] = {"d": [x[0] for x in r], "c": c, "ma200": sma(c, 200), "ma3": sma(c, 3), "ma5": sma(c, 5),
                       "rsi": rsi(c, 3), "tax": Y.code_tax(t), "pos": {x[0]: i for i, x in enumerate(r)}}
    days = sorted({d for v in data.values() for d in v["d"]})
    grid = [dict(rsi=r, exit=e, hold=h, stop=s) for r, e, h, s in itertools.product([10, 15, 20, 25], ["ma3", "ma5"], [5, 10], [0, 0.05, 0.08])]

    def run(v, a, z):
        openp, out = [], []
        for d in days:
            if d < a or d > z:
                continue
            still = []
            for p in openp:
                x = data[p["s"]]
                i = x["pos"].get(d)
                if i is None:
                    still.append(p); continue
                p["n"] += 1
                c = x["c"][i]
                hit_stop = v["stop"] and c <= p["px"] * (1 - v["stop"])
                if hit_stop or c > x[v["exit"]][i] or p["n"] >= v["hold"]:
                    out.append((d, 1000 / 3 * (c / p["px"] - 1 - 2 * Y.EU_SPREAD - x["tax"])))
                else:
                    still.append(p)
            openp = still
            sig = []
            for s, x in data.items():
                i = x["pos"].get(d)
                if i is None or i < 200 or any(p["s"] == s for p in openp):
                    continue
                if x["rsi"][i] is not None and x["rsi"][i] < v["rsi"] and x["c"][i] > x["ma200"][i]:
                    sig.append((x["rsi"][i], s, x["c"][i]))
            for r, s, px in sorted(sig):
                if len(openp) >= 3:
                    break
                openp.append({"s": s, "px": px, "n": 0})
        return out
    pick("Swing", grid, run)


# ------------------------------------------------------------------ Momentum US / EU (monthly)
def mom_data(market):
    if market == "US":
        syms = Y.load("autopilot/universe_big_us.json", [])
        idx = "^GSPC"
        fee = 0.0015
    else:
        syms = list(Y.load("autopilot/universe_big_eu.json", {}))
        idx = "^STOXX50E"
        fee = 0.001
    data = {}
    for s in syms:
        if s in Y.NEVER:
            continue
        p = os.path.join(BIG, s + ".json.gz")
        rows = []
        if os.path.exists(p):
            rows = [(dt.datetime.utcfromtimestamp(r[0]).date(), r[4], r[6] * r[5]) for r in json.load(gzip.open(p, "rt"))]
        fresh = os.path.join(Y.CACHE, f"{s}_3y_1d.json.gz")          # 2026 test prices from the year replay
        if os.path.exists(fresh):
            tz = Y.CET if market == "EU" else Y.NY
            f = [(dt.datetime.fromtimestamp(r[0], tz).date(), r[6], r[4] * r[5]) for r in json.load(gzip.open(fresh, "rt"))]
            last = rows[-1][0] if rows else dt.date(1900, 1, 1)
            if rows and f:                               # splice: rescale fresh adjusted prices onto the cache
                common = [x for x in f if x[0] <= last]
                if common:
                    k = dict((x[0], x[1]) for x in rows).get(common[-1][0])
                    if k and common[-1][1]:
                        sc = k / common[-1][1]
                        rows += [(x[0], x[1] * sc, x[2]) for x in f if x[0] > last]
            elif f:
                rows = f
        if len(rows) > 300:
            data[s] = rows
    ix = d10(idx)
    return data, ix, fee


def tune_momentum(market):
    data, ix, fee = mom_data(market)
    dates = sorted({r[0] for r in ix})
    pos = {d: i for i, d in enumerate(dates)}
    N, T = len(data), len(dates)
    syms = list(data)
    C = np.full((N, T), np.nan); DV = np.zeros((N, T))
    for k, s in enumerate(syms):
        last = np.nan
        rows = {r[0]: r for r in data[s]}
        dv = []
        for d in dates:
            r = rows.get(d)
            if r:
                C[k, pos[d]] = r[1]
                dv.append(r[2])
            else:
                dv.append(0.0)
            DV[k, pos[d]] = sum(dv[-60:]) / 60
    ixc = np.array([r[4] for r in ix])
    ma200 = np.array(sma(list(ixc), 200), dtype=float)
    months = [i for i in range(1, T) if dates[i].month != dates[i - 1].month]
    grid = [dict(hold_n=h, top_n=t, look=lk, regime=rg) for h, t, lk, rg in
            itertools.product([5, 10, 20], [100, 200], [(253, 22), (127, 22)], [False, True])]

    def run(v, a, z):
        out, prev = [], set()
        for m0, m1 in zip(months, months[1:] + [T - 1]):
            if dates[m0] < a or dates[m1] > z + dt.timedelta(days=5) or m0 < 260:
                continue
            i = m0                                    # buy at the close of the first trading day of the month
            if v["regime"] and not (ixc[i] > ma200[i]):
                prev = set(); out.append((dates[m1], 0.0)); continue
            col = DV[:, i]
            nz = np.count_nonzero(col)
            liquid = np.nonzero(col >= np.partition(col, -v["top_n"])[-v["top_n"]])[0] if nz >= v["top_n"] else np.nonzero(col)[0]
            lb, sk = v["look"]
            mom = C[liquid, i - sk] / C[liquid, i - lb] - 1
            ok = ~np.isnan(mom) & ~np.isnan(C[liquid, i]) & ~np.isnan(C[liquid, m1])
            cand = liquid[ok][np.argsort(-mom[ok])][:v["hold_n"]]
            if not len(cand):
                continue
            ret = float(np.nanmean(C[cand, m1] / C[cand, i] - 1))
            turnover = len(set(cand.tolist()) - prev) / v["hold_n"]
            prev = set(cand.tolist())
            out.append((dates[m1], 1000 * (ret - 2 * fee * turnover)))
        return out
    pick("Momentum US" if market == "US" else "Bot I (Momentum Europe)", grid, run)


# ------------------------------------------------------------------ Bot J (earnings jumps)
def tune_j():
    import urllib.request
    univ = Y.load("autopilot/universe_earnings_us.json", {})
    spy = [r[0] for r in d10("SPY")]
    spos = {d: i for i, d in enumerate(spy)}
    px = {}
    sigs = []
    for s, info in univ.items():
        if s in Y.NEVER:
            continue
        p = os.path.join(Y.CACHE, f"sec_{info['cik']}.json")
        if not os.path.exists(p):
            continue
        rec = json.load(open(p))
        rows = d10(s)
        px[s] = {r[0]: r[6] for r in rows}
        for f, it, acc in zip(rec["form"], rec["items"], rec["acceptanceDateTime"]):
            if f != "8-K" or "2.02" not in it:
                continue
            t = dt.datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(Y.NY)
            rd = t.date() + (dt.timedelta(1) if t.hour >= 16 else dt.timedelta(0))
            rd = next((x for x in spy[spos.get(rd, 0):] if x >= rd), None) if rd >= spy[0] else None
            if not rd or rd not in px[s] or spos[rd] == 0 or spy[spos[rd] - 1] not in px[s]:
                continue
            sigs.append((rd, px[s][rd] / px[s][spy[spos[rd] - 1]] - 1, s))
    sigs = sorted(set(sigs))
    print("J signals", len(sigs), "from", sigs[0][0] if sigs else None, flush=True)
    grid = [dict(jump=j, hold=h, slots=10) for j, h in itertools.product([0.03, 0.05, 0.08, 0.12], [3, 5, 10, 20])] + \
           [dict(jump=j, hold=h, slots=10, dip=True) for j, h in itertools.product([0.05, 0.08], [5, 10])]

    def run(v, a, z):
        openp, out = [], []
        for d in spy:
            if d < a or d > z:
                continue
            i = spos[d]
            still = []
            for p in openp:
                if i - p["i"] >= v["hold"]:
                    pr = px[p["s"]]
                    e = pr.get(d) or pr[max(x for x in pr if x <= d)]
                    out.append((d, 100 * (e / p["px"] - 1) - 0.3))
                else:
                    still.append(p)
            openp = still
            today = [x for x in sigs if x[0] == d]
            want = [x for x in today if (x[1] <= -v["jump"] if v.get("dip") else x[1] >= v["jump"])]
            for _, j, s in sorted(want, key=lambda x: -abs(x[1])):
                if len(openp) >= v["slots"] or any(p["s"] == s for p in openp):
                    continue
                openp.append({"s": s, "i": i, "px": px[s][d]})
        return out
    pick("Bot J (earnings)", grid, run, y0=2017, y1=2025)


# ------------------------------------------------------------------ day bots on hourly bars
SLIP = 0.0005   # assumed slippage per side (user rule 1, 28 Dec 2026)


def regime_prep(syms, dclose):
    """User rule 2 (28 Dec 2026) data: every hourly candle in one line per stock, the normal move from the open at
    each time of day (average of the last 14 days), and the 50-day average of daily closes."""
    flat, pos, avg14, ma50 = {}, {}, {}, {}
    for ys, (_, s) in syms.items():
        fl, hist = [], {}
        for d0 in s.dates:
            pos[(ys, d0)] = len(fl)
            bars0 = s.days[d0]
            fl.extend(bars0)
            o0 = bars0[0][1]
            for b in bars0:
                tm = (b[0] + dt.timedelta(hours=1)).time()
                h = hist.setdefault(tm, [])
                if len(h) >= 14:
                    avg14[(ys, d0, tm)] = sum(h[-14:]) / 14
                h.append(abs(b[4] / o0 - 1) if o0 else 0)
        flat[ys] = fl
        m = dclose[ys]
        ds = sorted(m)
        for i in range(50, len(ds)):
            ma50[(ys, ds[i])] = sum(m[x] for x in ds[i - 50:i]) / 50
    return flat, pos, avg14, ma50


def regime_ok(ys, s, d, bars, done, flat, pos, avg14, ma20, ma50):
    """Averages point up (20-day > 50-day, yesterday above the 20-day), the candle closes above the last 8 candles,
    and the move from today's open is bigger than normal for that time of day. Otherwise do nothing."""
    c = done[-1][4]
    m20, m50 = ma20.get((ys, d)), ma50.get((ys, d))
    if not (m20 and m50 and m20 > m50 and s.prev[d] > m20):
        return False
    i_last = pos[(ys, d)] + len(done) - 1
    prev8 = flat[ys][max(0, i_last - 8):i_last]
    if len(prev8) < 8 or c <= max(b[4] for b in prev8):
        return False
    a14 = avg14.get((ys, d, (done[-1][0] + dt.timedelta(hours=1)).time()))
    return a14 is not None and (c / bars[0][1] - 1) > a14


def cost_ok(c, stop, tk, market="EU", cap=0.10):
    """User rule 1: round-trip spread + commission (EUR 0) + slippage + buy tax must be <= cap x the stop distance."""
    side = (0.0015 if market == "US" else Y.EU_SPREAD) + SLIP
    return (2 * side + Y.code_tax(tk)) * c <= cap * (c - stop)


def day_sim(syms, market, v, a, z, fxs):
    """Breakout above the first hour's high (1% chase limit, up on the day). EUR 1,000 per trade, one at a time."""
    fee = 0.0015 if market == "US" else Y.EU_SPREAD
    win = {"EU": (dt.time(11, 0), dt.time(16, 0)), "US": (dt.time(11, 30), dt.time(14, 30))}[market]
    if v["early"]:
        win = (win[0], {"EU": dt.time(12, 0), "US": dt.time(12, 30)}[market])
    dclose = {ys: {d: s.days[d][-1][4] for d in s.dates} for ys, (_, s) in syms.items()}
    ma20 = {}
    for ys, m in dclose.items():
        ds = sorted(m)
        for i in range(20, len(ds)):
            ma20[(ys, ds[i])] = sum(m[x] for x in ds[i - 20:i]) / 20
    days = sorted({d for _, s in syms.values() for d in s.dates if a <= d <= z})
    # optional round-6 filters (default off = original Bot A): first-hour volume vs its 20-day average
    fv = {}
    if v.get("vol"):
        for ys, (_, s) in syms.items():
            hist = []
            for d0 in s.dates:
                b0 = s.days[d0][0][5] or 0
                if len(hist) >= 20:
                    m = sum(hist[-20:]) / 20
                    fv[(ys, d0)] = b0 / m if m else 0
                hist.append(b0)
    # user rule 2 (Mon 28 Dec 2026) REGIME FILTER: averages pointing up (daily 20 > 50 and yesterday above 20),
    # the hourly candle closes above the last 8 candles, and the move from today's open is bigger than the normal
    # move at that time of day (average over the last 14 days)
    flat, pos, avg14, ma50 = regime_prep(syms, dclose) if v.get("regime") else ({}, {}, {}, {})
    cost_side = (0.0015 if market == "US" else Y.EU_SPREAD) + SLIP
    out, op = [], None
    for d in days:
        if d.weekday() >= 5:
            continue
        fx = fxs.get(d) or 1.10 if market == "US" else 1.0
        free = dt.time(0, 0)
        if op:
            s = syms[op["ys"]][1]
            res = walk(op, s.days.get(d, []), v, final=(op["held"] + 1 >= v["hold"]))
            op["held"] += 1
            if res:
                out.append((d, pnl(op, res, fee)))
                free = (res[1] + dt.timedelta(hours=1)).time()
                op = None
            else:
                continue
        n, stopped = 0, False
        times = sorted({(b[0] + dt.timedelta(hours=1)).time() for _, s in syms.values() for b in s.days.get(d, [])})
        for t in times:
            if op or n >= v["max_trades"] or stopped:
                break
            if not (win[0] <= t <= win[1]) or t <= free:
                continue
            if v.get("breadth"):          # market tailwind: share of stocks above yesterday's close at this hour
                upn = tot = 0
                for _, (_, s2) in syms.items():
                    if d in s2.days and d in s2.prev:
                        dn = [b for b in s2.days[d] if (b[0] + dt.timedelta(hours=1)).time() <= t]
                        if dn:
                            tot += 1; upn += dn[-1][4] > s2.prev[d]
                if tot and upn / tot < v["breadth"]:
                    continue
            cands = []
            for ys, (tk, s) in syms.items():
                if d not in s.days or d not in s.prev:
                    continue
                if v.get("vol") and fv.get((ys, d), 0) < v["vol"]:
                    continue
                bars = s.days[d]
                done = [b for b in bars if (b[0] + dt.timedelta(hours=1)).time() <= t]
                if len(done) < 2:
                    continue
                hi, lo, c = bars[0][2], bars[0][3], done[-1][4]
                if c < 5 or c <= s.prev[d] or not (hi < c <= hi * 1.01):
                    continue
                if v["trend"] and not (ma20.get((ys, d)) and s.prev[d] > ma20[(ys, d)]):
                    continue
                stop = (hi + lo) / 2 if v["stop"] == "mid" else c * (1 - v["stop"])
                if not (0.003 * c <= c - stop <= 0.03 * c):
                    continue
                # user rule 1 COST FILTER: spread + commission (EUR 0 at T212) + slippage + buy tax, round trip,
                # must be no more than 10% of the stop distance
                if v.get("costcap") and (2 * cost_side + Y.code_tax(tk)) * c > v["costcap"] * (c - stop):
                    continue
                if v.get("regime") and not regime_ok(ys, s, d, bars, done, flat, pos, avg14, ma20, ma50):
                    continue
                rank = (c / hi - 1) if v.get("rank") == "fresh" else -(c / s.prev[d] - 1)
                cands.append((rank, ys, tk, c, stop))
            if not cands:
                continue
            _, ys, tk, c, stop = sorted(cands)[0]
            e = c * 1.0002
            op = {"ys": ys, "tk": tk, "e": e, "stop": stop, "tgt": e + v["tr"] * (e - stop), "qty": 1000 * fx / e,
                  "fx": fx, "held": 0, "tax": Y.code_tax(tk)}
            if isinstance(v.get("_log"), list):          # for the coin-flip test: same times, same stop distance
                v["_log"].append({"d": d, "t": t, "stop_frac": (c - stop) / c})
            n += 1
            s = syms[ys][1]
            after = [b for b in s.days[d] if (b[0] + dt.timedelta(hours=1)).time() > t]
            res = walk(op, after, v, final=(v["hold"] <= 1))
            if res:
                p = pnl(op, res, fee)
                out.append((d, p))
                free = (res[1] + dt.timedelta(hours=1)).time()
                op = None
                if p < 0:
                    stopped = True
    if op:                                              # still open on the last day: count at its last price
        s = syms[op["ys"]][1]
        last = s.days[s.dates[-1]][-1]
        out.append((min(z, s.dates[-1]), pnl(op, (last[4], last[0]), fee)))
    return out


def walk(op, bars, v, final):
    for b in bars:
        lt, o, h, l, c = b[0], b[1], b[2], b[3], b[4]
        if l <= op["stop"]:
            return min(op["stop"], o), lt
        if h >= op["tgt"]:
            return max(op["tgt"], o) if o > op["tgt"] else op["tgt"], lt
    if final and bars:
        return bars[-1][4], bars[-1][0]
    return None


def pnl(op, res, fee):
    x = res[0]
    return ((x - op["e"]) * op["qty"] - fee * (op["e"] + x) * op["qty"] - op["tax"] * op["e"] * op["qty"]) / op["fx"]


def tune_hourly():
    fxs = Y.fx_series()
    groups = {"Day bots A/B/C/E (German-Dutch breakout)": ("autopilot/zerotax_universe.json", "EU", "Europe/Berlin"),
              "Bot D (wider-EU breakout)": ("autopilot/eu_universe.json", "EU", "Europe/Berlin"),
              "Bot A US part (US breakout)": ("autopilot/us_universe.json", "US", "America/New_York")}
    grid = [dict(tr=tr, hold=h, trend=t, max_trades=m, stop=s, early=e) for tr, h, t, m, s, e in
            itertools.product([1.0, 2.0, 3.0], [1, 3], [False, True], [1, 3], ["mid", 0.02], [False, True])]
    from zoneinfo import ZoneInfo
    for name, (u, market, tzn) in groups.items():
        tz = ZoneInfo(tzn)
        syms = {}
        for ys, tk in Y.load(u, {}).items():
            if ys in Y.NEVER or tk in Y.NEVER:
                continue
            s = Y.Sym(ys, tz)
            if s.dates:
                syms[ys] = (tk, s)
        pick(name, grid, lambda v, a, z: day_sim(syms, market, v, a, z, fxs), y0=2025, y1=2025)


if __name__ == "__main__":
    what = sys.argv[1]
    only = sys.argv[2:]
    jobs = {"daily": {"cfd": tune_cfd, "f": tune_f, "swing": tune_swing, "momus": lambda: tune_momentum("US"),
                      "momeu": lambda: tune_momentum("EU"), "j": tune_j},
            "hourly": {"day": tune_hourly}}[what]
    for k, f in jobs.items():
        if only and k not in only:
            continue
        t0 = time.time()
        try:
            f()
        except Exception:
            import traceback; traceback.print_exc()
        print(f"[{k} done in {time.time() - t0:.0f}s]", flush=True)
