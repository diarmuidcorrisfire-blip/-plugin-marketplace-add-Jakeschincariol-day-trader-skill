#!/usr/bin/env python3
"""Round 2 of fixes for the bots that still lost in 2026 (user, Wed 23 Dec 2026: "instead of cutting bots,
fix all of them ... we need every bot to be profitable after 1 year").

Stricter no-hindsight rule (because this is a second try): a fix is CHOSEN on 2017-2024, must also make
money in 2025 (a check year it was not chosen on), and only then is run once on 2026. New rule families,
not just new numbers. EUR 1,000 per bot, costs as before. Pretend money only. Never NVDA.

  python3 autopilot/year_tune2.py [g i j f fus day]
Results are merged into trader/year_tune.json under "<bot> (round 2)".
"""
import datetime as dt
import itertools
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import year_tune as T  # noqa: E402

TEST0, TEST1 = T.TEST0, T.TEST1


def pick2(name, variants, run, tr=(2017, 2024), val=2025):
    rows = []
    for v in variants:
        pn = run(v, dt.date(tr[0], 1, 1), dt.date(val, 12, 31))
        yrs = T.by_year(pn)
        rows.append((T.score(yrs, *tr), v, yrs, len(pn)))
    rows.sort(key=lambda r: -r[0])
    chosen = next((r for r in rows[:25] if r[2].get(val, 0) > 0 and r[0] > 0), None)
    if not chosen:
        res = {"chosen_fix": None, "note": f"no fix made money on {tr[0]}-{tr[1]} AND {val}", "tried": len(variants),
               "best_train": {"fix": rows[0][1], "years": rows[0][2]}}
        print(name, json.dumps(res, default=str), flush=True)
        T.save(name + " (round 2)", res)
        return res
    test = run(chosen[1], TEST0, TEST1)
    tm = {}
    for d, p in test:
        tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
    res = {"chosen_fix": chosen[1], "tried": len(variants), "years_eur": chosen[2],
           "train_total_eur": round(sum(v for y, v in chosen[2].items() if tr[0] <= y <= tr[1]), 2),
           "check_2025_eur": chosen[2].get(val, 0),
           "test_2026_eur": round(sum(p for _, p in test), 2), "test_2026_trades": len(test),
           "test_2026_won": sum(p > 0 for _, p in test), "test_2026_months": tm,
           "test_losing_months": sum(v < 0 for v in tm.values())}
    print(name, json.dumps({k: v for k, v in res.items() if k != "test_2026_months"}, default=str), flush=True)
    T.save(name + " (round 2)", res)
    return res


# ------------------------------------------------------------------ trend / seasonal rules on one market
def trend_trades(b, a, z, v, cost_side, fin_long=0.0):
    """Long-only rules on daily bars. v["rule"]: ma_cross / donchian / above_ma / turn_of_month.
    cost_side = cost per buy or sell (fraction). fin_long = yearly financing (CFD)."""
    c = [r[4] for r in b]
    d = [r[0] for r in b]
    fast = T.sma(c, v.get("f", 50)); slow = T.sma(c, v.get("s", 200))
    out, op = [], None
    for i in range(260, len(b)):
        if d[i] > z:
            break
        sig_in = sig_out = False
        r = v["rule"]
        if r == "ma_cross":
            sig_in = fast[i] > slow[i]; sig_out = fast[i] < slow[i]
        elif r == "above_ma":
            sig_in = c[i] > slow[i]; sig_out = c[i] < slow[i] * (1 - v.get("band", 0))
        elif r == "donchian":
            n_in, n_out = v["n_in"], v["n_out"]
            sig_in = c[i] >= max(c[i - n_in:i]); sig_out = c[i] <= min(c[i - n_out:i])
        elif r == "turn_of_month":
            nxt = d[i + 1] if i + 1 < len(d) else d[i] + dt.timedelta(1)
            last_days = sum(1 for k in range(i, min(i + 6, len(d))) if d[k].month == d[i].month)
            sig_in = last_days <= v["before"] and nxt.month == d[i].month or last_days == 1
            first = sum(1 for k in range(max(0, i - 6), i + 1) if d[k].month == d[i].month)
            sig_out = first >= v["after"] and d[i].day < 15
        if op:
            stop_hit = v.get("stop") and c[i] <= op["peak"] * (1 - v["stop"])
            op["peak"] = max(op["peak"], c[i])
            if sig_out or stop_hit or (d[i] >= z and z >= TEST1):
                days = (d[i] - op["d"]).days
                out.append((d[i], 1000 * (c[i] / op["e"] - 1 - 2 * cost_side - fin_long * days / 365)))
                op = None
            continue
        if d[i] >= a and sig_in and d[i] < z and (not v.get("regime") or T.day_regime(b, i)):
            op = {"e": c[i], "d": d[i], "peak": c[i]}
    return out


def trend_grid():
    g = [dict(rule="ma_cross", f=f, s=s) for f, s in ((20, 100), (50, 200), (10, 50))]
    g += [dict(rule="above_ma", s=s, band=bd) for s in (100, 200) for bd in (0, 0.02)]
    g += [dict(rule="donchian", n_in=a, n_out=b) for a, b in ((20, 10), (55, 20), (100, 50))]
    g += [dict(rule="turn_of_month", before=bf, after=af) for bf in (2, 4) for af in (2, 3)]
    return g + [dict(x, stop=s) for x in list(g) for s in (0.05, 0.10) if x["rule"] != "turn_of_month"]


def tune_g():
    gold, dax, silver = T.d10("GC=F"), T.d10("^GDAXI"), T.d10("SI=F")
    grid = [dict(x, mk=m) for x in trend_grid() for m in ("gold+dax", "gold", "gold+silver")]

    def run(v, a, z):
        mk = {"gold+dax": ((gold, 0.0002), (dax, 0.00015)), "gold": ((gold, 0.0002),),
              "gold+silver": ((gold, 0.0002), (silver, 0.0004))}[v["mk"]]
        out = []
        for b, cs in mk:
            out += [(d, p / len(mk)) for d, p in trend_trades(b, a, z, v, cs, T.FIN_L)]
        return sorted(out)
    pick2("Bot G (gold/DAX dips)", grid, run)


def tune_f_trend():
    """Bot F family: overnight loses to costs, so test holding the same fund on trend / turn-of-month instead."""
    for name, sym, cost in (("Bot F German ETF overnight", "EXS1.DE", 0.0005), ("Bot F US SPY overnight", "SPY", 0.0015),
                            ("Bot F US QQQ overnight", "QQQ", 0.0015), ("Bot F German pick", "^GDAXI", 0.0005)):
        b = T.d10(sym)
        pick2(name, trend_grid(), lambda v, a, z, b=b, cost=cost: trend_trades(b, a, z, v, cost))


def tune_i():
    data, ix, fee = T.mom_data("EU")
    dates = sorted({r[0] for r in ix})
    pos = {d: i for i, d in enumerate(dates)}
    syms = list(data)
    N, Tn = len(syms), len(dates)
    C = np.full((N, Tn), np.nan); DV = np.zeros((N, Tn))
    for k, s in enumerate(syms):
        dv, rows = [], {r[0]: r for r in data[s]}
        acc = 0.0
        q = []
        for d in dates:
            r = rows.get(d)
            if r:
                C[k, pos[d]] = r[1]
            q.append(r[2] if r else 0.0)
            acc += q[-1]
            if len(q) > 60:
                acc -= q[-61]
            DV[k, pos[d]] = acc / 60
    ixc = np.array([r[4] for r in ix]); ma200 = np.array(T.sma(list(ixc), 200), dtype=float)
    months = [i for i in range(1, Tn) if dates[i].month != dates[i - 1].month]
    grid = [dict(hold_n=h, top_n=t, look=lk, regime=rg, absmom=am, rank=rk, every=ev)
            for h, t, lk, rg, am, rk, ev in itertools.product([5, 10, 20], [100, 200], [(253, 22), (127, 22)],
                                                             [False, True], [False, True], ["ret", "ret/vol"], [1, 3])]

    def run(v, a, z):
        out, prev, held, k = [], set(), None, 0
        for m0, m1 in zip(months, months[1:] + [Tn - 1]):
            if dates[m0] < a or dates[m1] > z + dt.timedelta(days=5) or m0 < 260:
                continue
            i = m0
            k += 1
            if v["regime"] and not (ixc[i] > ma200[i]):
                prev, held = set(), None; out.append((dates[m1], 0.0)); continue
            if held is None or (k - 1) % v["every"] == 0:
                col = DV[:, i]
                liquid = np.nonzero(col >= np.partition(col, -v["top_n"])[-v["top_n"]])[0] if np.count_nonzero(col) >= v["top_n"] else np.nonzero(col)[0]
                lb, sk = v["look"]
                mom = C[liquid, i - sk] / C[liquid, i - lb] - 1
                if v["rank"] == "ret/vol":
                    seg = C[liquid, i - 64:i]
                    vol = np.nanstd(np.diff(np.log(seg), axis=1), axis=1)
                    mom = mom / np.where(vol > 0, vol, np.nan)
                ok = ~np.isnan(mom) & ~np.isnan(C[liquid, i]) & ~np.isnan(C[liquid, m1])
                if v["absmom"]:
                    ok &= (C[liquid, i - sk] / C[liquid, i - lb] - 1) > 0
                held = liquid[ok][np.argsort(-mom[ok])][:v["hold_n"]]
            if held is None or not len(held):
                out.append((dates[m1], 0.0)); continue
            okh = ~np.isnan(C[held, i]) & ~np.isnan(C[held, m1])
            ret = float(np.nanmean((C[held, m1] / C[held, i] - 1)[okh])) if okh.any() else 0.0
            turnover = len(set(held.tolist()) - prev) / max(1, len(held))
            prev = set(held.tolist())
            out.append((dates[m1], 1000 * (ret - 2 * fee * turnover * (len(held) / v["hold_n"]))))
        return out
    pick2("Bot I (Momentum Europe)", grid, run)


def tune_j():
    """Same signals as round 1 plus filters: market trend, jump size cap, hold."""
    univ = Y.load("autopilot/universe_earnings_us.json", {})
    spyb = T.d10("SPY")
    spy = [r[0] for r in spyb]
    spos = {d: i for i, d in enumerate(spy)}
    sc = [r[4] for r in spyb]; sma200 = T.sma(sc, 200)
    px, sigs = {}, []
    for s, info in univ.items():
        p = os.path.join(Y.CACHE, f"sec_{info['cik']}.json")
        if s in Y.NEVER or not os.path.exists(p):
            continue
        rec = json.load(open(p))
        rows = T.d10(s)
        px[s] = {r[0]: r[6] for r in rows}
        hi = {r[0]: (r[3], r[4], r[2]) for r in rows}            # low, close, high
        for f, it, acc in zip(rec["form"], rec["items"], rec["acceptanceDateTime"]):
            if f != "8-K" or "2.02" not in it:
                continue
            t = dt.datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(Y.NY)
            rd = t.date() + (dt.timedelta(1) if t.hour >= 16 else dt.timedelta(0))
            if rd < spy[0]:
                continue
            rd = next((x for x in spy[spos.get(rd, 0):] if x >= rd), None)
            if not rd or rd not in px[s] or spos[rd] == 0 or spy[spos[rd] - 1] not in px[s]:
                continue
            l, c, h = hi[rd]
            near_high = (c - l) / (h - l) if h > l else 1
            sigs.append((rd, px[s][rd] / px[s][spy[spos[rd] - 1]] - 1, s, near_high))
    sigs = sorted(set(sigs))
    grid = [dict(jump=j, cap=cp, hold=h, mkt=m, nh=nh, stop=st) for j, cp, h, m, nh, st in
            itertools.product([0.03, 0.05, 0.08], [0.15, 1.0], [10, 20, 40], [False, True], [0, 0.7], [0, 0.10])]

    def run(v, a, z):
        openp, out = [], []
        for d in spy:
            if d < a or d > z:
                continue
            i = spos[d]
            still = []
            for p in openp:
                pr = px[p["s"]]
                e = pr.get(d) or pr[max(x for x in pr if x <= d)]
                if i - p["i"] >= v["hold"] or (v["stop"] and e <= p["px"] * (1 - v["stop"])):
                    out.append((d, 100 * (e / p["px"] - 1) - 0.3))
                else:
                    still.append(p)
            openp = still
            if v["mkt"] and not (sma200[i] and sc[i] > sma200[i]):
                continue
            want = [x for x in sigs if x[0] == d and v["jump"] <= x[1] <= v["cap"] and x[3] >= v["nh"]]
            for _, j, s, _ in sorted(want, key=lambda x: -x[1]):
                if len(openp) >= 10 or any(p["s"] == s for p in openp):
                    continue
                openp.append({"s": s, "i": i, "px": px[s][d]})
        return out
    pick2("Bot J (earnings)", grid, run)


def tune_day_us():
    """US breakout: costs 0.30% a round trip, so try bigger targets, longer holds, trend checks.
    Hourly data only covers 2025-2026: choose on Jan-Jun 2025, check on Jul-Dec 2025, test on 2026."""
    from zoneinfo import ZoneInfo
    fxs = Y.fx_series()
    tz = ZoneInfo("America/New_York")
    syms = {}
    for ys, tk in Y.load("autopilot/us_universe.json", {}).items():
        if ys in Y.NEVER or tk in Y.NEVER:
            continue
        s = Y.Sym(ys, tz)
        if s.dates:
            syms[ys] = (tk, s)
    grid = [dict(tr=tr, hold=h, trend=t, max_trades=1, stop=s, early=e) for tr, h, t, s, e in
            itertools.product([2.0, 3.0, 4.0, 6.0], [3, 5, 10], [False, True], ["mid", 0.02, 0.04], [False, True])]
    rows = []
    for v in grid:
        pn = T.day_sim(syms, "US", v, dt.date(2025, 1, 1), dt.date(2025, 12, 31), fxs)
        h1 = sum(p for d, p in pn if d.month <= 6); h2 = sum(p for d, p in pn if d.month > 6)
        rows.append((h1, h2, v))
    rows.sort(key=lambda r: -r[0])
    chosen = next((r for r in rows[:25] if r[0] > 0 and r[1] > 0), None)
    name = "Bot A US part (US breakout) (round 2)"
    if not chosen:
        res = {"chosen_fix": None, "note": "no fix made money in both halves of 2025", "tried": len(grid)}
    else:
        test = T.day_sim(syms, "US", chosen[2], T.TEST0, T.TEST1, fxs)
        tm = {}
        for d, p in test:
            tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
        res = {"chosen_fix": chosen[2], "tried": len(grid), "jan_jun_2025_eur": round(chosen[0], 2),
               "check_jul_dec_2025_eur": round(chosen[1], 2), "test_2026_eur": round(sum(p for _, p in test), 2),
               "test_2026_trades": len(test), "test_2026_won": sum(p > 0 for _, p in test), "test_2026_months": tm,
               "test_losing_months": sum(v < 0 for v in tm.values())}
    print(name, json.dumps({k: v for k, v in res.items() if k != "test_2026_months"}, default=str), flush=True)
    T.save(name, res)


def tune_ae():
    """User, Wed 23 Dec 2026: keep Bots A-E (don't merge them), rework each in its own style.
    Hourly data: choose on Jan-Jun 2025, must make money Jul-Dec 2025, then tested once on 2026."""
    from zoneinfo import ZoneInfo
    fxs = Y.fx_series()
    tz = ZoneInfo("Europe/Berlin")
    unis = {}
    for u in ("autopilot/zerotax_universe.json", "autopilot/eu_universe.json"):
        unis[u] = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load(u, {}).items() if ys not in Y.NEVER and tk not in Y.NEVER}
    P = itertools.product
    styles = {
        "Bot A (quick wins, several a day)": ("autopilot/zerotax_universe.json",
            [dict(tr=tr, hold=1, trend=t, max_trades=m, stop=s, early=True) for tr, t, m, s in P([0.5, 1.0, 1.5], [False, True], [3, 8], ["mid", 0.01])]),
        "Bot B (later-day breakout)": ("autopilot/zerotax_universe.json",
            [dict(tr=tr, hold=h, trend=t, max_trades=m, stop=s, early=False) for tr, h, t, m, s in P([1.0, 2.0, 3.0], [1, 2], [False, True], [1, 3], ["mid", 0.015])]),
        "Bot C (hold for a bigger win, with a stop)": ("autopilot/zerotax_universe.json",
            [dict(tr=tr, hold=h, trend=t, max_trades=1, stop=s, early=e) for tr, h, t, s, e in P([2.0, 3.0, 4.0], [5, 10], [False, True], [0.03, 0.05], [False, True])]),
        "Bot D (wider-EU breakout)": ("autopilot/eu_universe.json",
            [dict(tr=tr, hold=h, trend=t, max_trades=1, stop=s, early=e) for tr, h, t, s, e in P([2.0, 3.0], [1, 3, 5], [False, True], ["mid", 0.02], [False, True])]),
        "Bot E (tiny quick wins, tight stop)": ("autopilot/zerotax_universe.json",
            [dict(tr=tr, hold=1, trend=t, max_trades=m, stop=s, early=False) for tr, t, m, s in P([0.3, 0.5, 1.0], [False, True], [5, 10], [0.005, 0.01])]),
    }
    for name, (u, grid) in styles.items():
        syms = unis[u]
        rows = []
        for v in grid:
            pn = T.day_sim(syms, "EU", v, dt.date(2025, 1, 1), dt.date(2025, 12, 31), fxs)
            rows.append((sum(p for d, p in pn if d.month <= 6), sum(p for d, p in pn if d.month > 6), v))
        rows.sort(key=lambda r: -r[0])
        chosen = next((r for r in rows[:25] if r[0] > 0 and r[1] > 0), None)
        if not chosen:
            res = {"chosen_fix": None, "note": "no fix made money in both halves of 2025", "tried": len(grid),
                   "best_jan_jun": rows[0][0], "its_jul_dec": rows[0][1]}
        else:
            test = T.day_sim(syms, "EU", chosen[2], T.TEST0, T.TEST1, fxs)
            tm = {}
            for d, p in test:
                tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
            res = {"chosen_fix": chosen[2], "tried": len(grid), "jan_jun_2025_eur": round(chosen[0], 2),
                   "check_jul_dec_2025_eur": round(chosen[1], 2), "test_2026_eur": round(sum(p for _, p in test), 2),
                   "test_2026_trades": len(test), "test_2026_won": sum(p > 0 for _, p in test), "test_2026_months": tm,
                   "test_losing_months": sum(v < 0 for v in tm.values())}
        print(name, json.dumps({k: v for k, v in res.items() if k != "test_2026_months"}, default=str), flush=True)
        T.save(name + " (round 3)", res)


def day_sim2(syms, v, a, z):
    """EU hourly, EUR 1,000 per trade, one at a time. Entry styles (v["sig"]):
      breakout - close above the first hour's high (<=1% chase), up on the day
      pullback - stock in an uptrend (yesterday above its 20-day avg) dips below the first hour's low, then an
                 hourly close back above it
      dip      - stock in an uptrend is down >= v["dip"] from yesterday's close at an hourly close
    Exit: stop v["stop"] below entry, target v["tr"] x the stop distance, else after v["hold"] days at the close."""
    fee = Y.EU_SPREAD
    dclose = {ys: {d: s.days[d][-1][4] for d in s.dates} for ys, (_, s) in syms.items()}
    ma20 = {}
    for ys, m in dclose.items():
        ds = sorted(m)
        for i in range(20, len(ds)):
            ma20[(ys, ds[i])] = sum(m[x] for x in ds[i - 20:i]) / 20
    days = sorted({d for _, s in syms.values() for d in s.dates if a <= d <= z})
    flat, pos, avg14, ma50 = T.regime_prep(syms, dclose) if v.get("regime") else ({}, {}, {}, {})
    out, op = [], None
    w0, w1 = dt.time(11, 0), dt.time(16, 0) if not v.get("early") else dt.time(13, 0)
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
        times = sorted({(b[0] + dt.timedelta(hours=1)).time() for _, s in syms.values() for b in s.days.get(d, [])})
        for t in times:
            if op or not (w0 <= t <= w1) or t <= free:
                continue
            cands = []
            for ys, (tk, s) in syms.items():
                if d not in s.days or d not in s.prev:
                    continue
                up = ma20.get((ys, d)) and s.prev[d] > ma20[(ys, d)]
                if v.get("trend", True) and not up:
                    continue
                bars = s.days[d]
                done = [b for b in bars if (b[0] + dt.timedelta(hours=1)).time() <= t]
                if len(done) < 2:
                    continue
                hi, lo, c, pc = bars[0][2], bars[0][3], done[-1][4], s.prev[d]
                if c < 5:
                    continue
                if v["sig"] == "breakout":
                    ok, rank = (c > pc and hi < c <= hi * 1.01), -(c / pc - 1)
                elif v["sig"] == "pullback":
                    dipped = min(b[3] for b in done[1:]) < lo
                    ok, rank = (dipped and done[-1][4] > lo and done[-2][4] <= lo), (c / pc - 1)
                elif v["sig"] in ("leader_red", "market_dip"):
                    ok, rank = True, (-(c / pc - 1) if v["sig"] == "leader_red" else (c / pc - 1))
                    if v["sig"] == "leader_red":
                        ok = c > pc * (1 + v.get("lead", 0.01))
                else:
                    ok, rank = (c <= pc * (1 - v["dip"])), (c / pc - 1)
                if ok and v.get("costcap") and not T.cost_ok(c, c * 1.0002 * (1 - v["stop"]), tk, "EU", v["costcap"]):
                    ok = False
                if ok and v.get("regime") and not T.regime_ok(ys, s, d, bars, done, flat, pos, avg14, ma20, ma50):
                    ok = False
                if ok:
                    cands.append((rank, ys, tk, c))
            if v["sig"] in ("leader_red", "market_dip"):
                # market breadth at this hour: share of the universe above yesterday's close
                upn = tot = 0
                for ys2, (_, s2) in syms.items():
                    if d not in s2.days or d not in s2.prev:
                        continue
                    dn = [b for b in s2.days[d] if (b[0] + dt.timedelta(hours=1)).time() <= t]
                    if not dn:
                        continue
                    tot += 1; upn += dn[-1][4] > s2.prev[d]
                br = upn / tot if tot >= 20 else 0.5
                if br > v["breadth"]:
                    continue
                if v["sig"] == "market_dip":   # only a stock that is down with the market, not far more (no own bad news)
                    cands = [x for x in cands if -v.get("maxdrop", 0.04) <= x[0] <= 0]
            if not cands:
                continue
            _, ys, tk, c = sorted(cands)[0]
            e = c * 1.0002
            stop = e * (1 - v["stop"])
            op = {"ys": ys, "tk": tk, "e": e, "stop": stop, "tgt": e + v["tr"] * (e - stop), "qty": 1000 / e,
                  "fx": 1.0, "held": 0, "tax": Y.code_tax(tk)}
            if isinstance(v.get("_log"), list):
                v["_log"].append({"d": d, "t": t, "stop_frac": v["stop"]})
            s = syms[ys][1]
            res = T.walk(op, [b for b in s.days[d] if (b[0] + dt.timedelta(hours=1)).time() > t], v, final=(v["hold"] <= 1))
            if res:
                out.append((d, T.pnl(op, res, fee))); free = (res[1] + dt.timedelta(hours=1)).time(); op = None
    if op:
        s = syms[op["ys"]][1]
        last = s.days[s.dates[-1]][-1]
        out.append((min(z, s.dates[-1]), T.pnl(op, (last[4], last[0]), fee)))
    return out


def tune_bde():
    """Round 4 for Bots B, D, E (user, Wed 23 Dec 2026: "do whatever you gotta do to bots B D and E to make them
    profitable and then re test"). Choose on Jan-Jun 2025, must win Jul-Dec 2025, then tested once on 2026."""
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/Berlin")
    zt = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/zerotax_universe.json", {}).items() if ys not in Y.NEVER}
    eu = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/eu_universe.json", {}).items() if ys not in Y.NEVER}
    P = itertools.product
    styles = {
        "Bot B (pullback in an uptrend)": (zt, [dict(sig="pullback", tr=tr, stop=s, hold=h, early=e)
                                               for tr, s, h, e in P([1.5, 2.0, 3.0, 4.0], [0.015, 0.02, 0.03], [3, 5, 10], [False, True])]),
        "Bot D (wider-EU, hold for a bigger win)": (eu, [dict(sig=sg, tr=tr, stop=s, hold=h, early=e)
                                                        for sg, tr, s, h, e in P(["breakout", "pullback"], [2.0, 3.0, 4.0], [0.02, 0.03], [5, 10], [False, True])]),
        "Bot E (buy a dip in an uptrend)": (zt, [dict(sig="dip", dip=dp, tr=tr, stop=s, hold=h, early=e)
                                                for dp, tr, s, h, e in P([0.02, 0.03], [1.0, 2.0, 3.0], [0.02, 0.03, 0.05], [3, 5, 10], [False, True])]),
    }
    for name, (syms, grid) in styles.items():
        rows = []
        for v in grid:
            pn = day_sim2(syms, v, dt.date(2025, 1, 1), dt.date(2025, 12, 31))
            rows.append((sum(p for d, p in pn if d.month <= 6), sum(p for d, p in pn if d.month > 6), v))
        rows.sort(key=lambda r: -r[0])
        chosen = next((r for r in rows[:25] if r[0] > 0 and r[1] > 0), None)
        if not chosen:
            res = {"chosen_fix": None, "note": "no version made money in both halves of 2025", "tried": len(grid)}
        else:
            test = day_sim2(syms, chosen[2], T.TEST0, T.TEST1)
            tm = {}
            for d, p in test:
                tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
            res = {"chosen_fix": chosen[2], "tried": len(grid), "jan_jun_2025_eur": round(chosen[0], 2),
                   "check_jul_dec_2025_eur": round(chosen[1], 2), "test_2026_eur": round(sum(p for _, p in test), 2),
                   "test_2026_trades": len(test), "test_2026_won": sum(p > 0 for _, p in test), "test_2026_months": tm,
                   "test_losing_months": sum(v < 0 for v in tm.values())}
        print(name, json.dumps({k: v for k, v in res.items() if k != "test_2026_months"}, default=str), flush=True)
        T.save(name + " (round 4)", res)


def tune_de5():
    """Round 5 (weekly improvement, Sun 27 Dec 2026): ONE new kind of rule each for the two worst day bots.
      Bot D -> "leader on a red day": when most of the market is below yesterday's close, buy the uptrend stock
               that is UP the most (relative strength); exits as before.
      Bot E -> "market-wide dip": buy an uptrend stock only when the whole market is selling off (breadth low)
               and the stock is down WITH it (0..-maxdrop), so not a stock-specific bad-news drop.
    Same rule as round 4: choose on Jan-Jun 2025, must make money Jul-Dec 2025, then one run on 2026."""
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/Berlin")
    zt = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/zerotax_universe.json", {}).items() if ys not in Y.NEVER}
    eu = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/eu_universe.json", {}).items() if ys not in Y.NEVER}
    P = itertools.product
    styles = {
        "Bot D (leader on a red day)": (eu, [dict(sig="leader_red", breadth=b, lead=l, tr=tr, stop=s, hold=h, early=e)
                                            for b, l, tr, s, h, e in P([0.3, 0.4], [0.0, 0.01], [2.0, 3.0], [0.02, 0.03], [3, 10], [False, True])]),
        "Bot E (market-wide dip)": (zt, [dict(sig="market_dip", breadth=b, maxdrop=m, tr=tr, stop=s, hold=h, early=e)
                                        for b, m, tr, s, h, e in P([0.2, 0.3], [0.02, 0.04], [1.0, 2.0, 3.0], [0.03, 0.05], [3, 10], [False, True])]),
    }
    for name, (syms, grid) in styles.items():
        rows = []
        for v in grid:
            pn = day_sim2(syms, v, dt.date(2025, 1, 1), dt.date(2025, 12, 31))
            rows.append((sum(p for d, p in pn if d.month <= 6), sum(p for d, p in pn if d.month > 6), v, len(pn)))
        rows.sort(key=lambda r: -r[0])
        chosen = next((r for r in rows[:25] if r[0] > 0 and r[1] > 0), None)
        if not chosen:
            res = {"chosen_fix": None, "note": "no version made money in both halves of 2025", "tried": len(grid),
                   "best_jan_jun": {"fix": rows[0][2], "jan_jun": round(rows[0][0], 2), "jul_dec": round(rows[0][1], 2)}}
        else:
            test = day_sim2(syms, chosen[2], T.TEST0, T.TEST1)
            tm = {}
            for d, p in test:
                tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
            res = {"chosen_fix": chosen[2], "tried": len(grid), "jan_jun_2025_eur": round(chosen[0], 2),
                   "check_jul_dec_2025_eur": round(chosen[1], 2), "test_2026_eur": round(sum(p for _, p in test), 2),
                   "test_2026_trades": len(test), "test_2026_won": sum(p > 0 for _, p in test), "test_2026_months": tm,
                   "test_losing_months": sum(v < 0 for v in tm.values())}
        print(name, json.dumps({k: v for k, v in res.items() if k != "test_2026_months"}, default=str), flush=True)
        T.save(name + " (round 5)", res)


def tune_a6():
    """Round 6 for Bot A (user, Mon 28 Dec 2026: "make bot A a bit better ... more optimised"). Three NEW filters on
    top of Bot A's breakout: market tailwind (breadth), first-hour volume surge, and 'fresh' breakout ranking; plus
    target / hold. Chosen on Jan-Jun 2025, must make money Jul-Dec 2025, then run ONCE on 2026."""
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/Berlin")
    eu = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/zerotax_universe.json", {}).items() if ys not in Y.NEVER}
    fxs = Y.fx_series()
    base = {"trend": False, "max_trades": 1, "stop": "mid", "early": True}
    P = itertools.product
    grid = [dict(base, tr=tr, hold=h, breadth=b, vol=vl, rank=r)
            for tr, h, b, vl, r in P([2.0, 3.0, 4.0], [1, 3, 5], [None, 0.5, 0.6], [None, 1.5, 2.0], ["top", "fresh"])]
    rows = []
    for v in grid:
        pn = T.day_sim(eu, "EU", v, dt.date(2025, 1, 1), dt.date(2025, 12, 31), fxs)
        rows.append((sum(p for d, p in pn if d.month <= 6), sum(p for d, p in pn if d.month > 6), v,
                     sum(p > 0 for d, p in pn), len(pn)))
    rows.sort(key=lambda r: -r[0])
    cur = next(r for r in rows if r[2]["tr"] == 3.0 and r[2]["hold"] == 3 and not r[2]["breadth"] and not r[2]["vol"] and r[2]["rank"] == "top")
    passed = [r for r in rows if r[0] > 0 and r[1] > 0]
    chosen = next((r for r in rows[:25] if r[0] > 0 and r[1] > 0), None)
    res = {"tried": len(grid), "passed_both_halves": len(passed),
           "current_bot_a_2025": {"jan_jun": round(cur[0], 2), "jul_dec": round(cur[1], 2)}}
    tests = {}
    for r in passed:           # 2026 for every version that passed both halves of 2025 (honesty, not for picking)
        tests[json.dumps(r[2], sort_keys=True)] = round(sum(p for _, p in T.day_sim(eu, "EU", r[2], T.TEST0, T.TEST1, fxs)), 2)
    if chosen:
        test = T.day_sim(eu, "EU", chosen[2], T.TEST0, T.TEST1, fxs)
        tm = {}
        for d, p in test:
            tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
        t26 = list(tests.values())
        res.update({"chosen_fix": chosen[2], "jan_jun_2025_eur": round(chosen[0], 2), "check_jul_dec_2025_eur": round(chosen[1], 2),
                    "test_2026_eur": round(sum(p for _, p in test), 2), "test_2026_trades": len(test),
                    "test_2026_won": sum(p > 0 for _, p in test), "test_2026_months": tm,
                    "test_losing_months": sum(v < 0 for v in tm.values()),
                    "all_passed_2026": {"n": len(t26), "share_up": round(sum(x > 0 for x in t26) / len(t26), 2),
                                        "median": sorted(t26)[len(t26) // 2], "best": max(t26), "worst": min(t26)}})
    print("Bot A round 6", json.dumps({k: v for k, v in res.items() if k != "test_2026_months"}, default=str), flush=True)
    T.save("Bot A (round 6: tailwind / volume / fresh)", res)


def tune_a7():
    """Round 7 for Bot A (user, Mon 28 Dec 2026 answers: goal "most months up", German/Dutch stocks, hold up to 3 days,
    EUR 50/week loss limit). Same 162 versions as round 6 (hold capped at 3 days), but CHOSEN by the most winning
    months in Jan-Jun 2025 (ties: profit), must have 4+ of 6 months up AND make money in Jul-Dec 2025; one run on 2026.
    The sim also applies the EUR 50/week loss limit (no new trades that week once closed losses reach EUR 50)."""
    from zoneinfo import ZoneInfo
    tz = ZoneInfo("Europe/Berlin")
    eu = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/zerotax_universe.json", {}).items() if ys not in Y.NEVER}
    fxs = Y.fx_series()
    base = {"trend": False, "max_trades": 1, "stop": "mid", "early": True}
    P = itertools.product
    grid = [dict(base, tr=tr, hold=h, breadth=b, vol=vl, rank=r)
            for tr, h, b, vl, r in P([2.0, 3.0, 4.0], [1, 2, 3], [None, 0.5, 0.6], [None, 1.5, 2.0], ["top", "fresh"])]

    def capped(pn):            # EUR 50/week loss limit: after closed losses hit 50 in an ISO week, skip that week's later trades
        out, wk = [], {}
        for d, p in sorted(pn, key=lambda x: x[0]):
            k = d.isocalendar()[:2]
            if wk.get(k, 0) <= -50:
                continue
            out.append((d, p)); wk[k] = wk.get(k, 0) + p
        return out

    def months(pn, lo, hi):
        m = {}
        for d, p in pn:
            if lo <= d.month <= hi:
                m[d.month] = m.get(d.month, 0) + p
        return sum(v > 0 for v in m.values()), sum(m.values())
    rows = []
    for v in grid:
        pn = capped(T.day_sim(eu, "EU", v, dt.date(2025, 1, 1), dt.date(2025, 12, 31), fxs))
        u1, e1 = months(pn, 1, 6)
        u2, e2 = months(pn, 7, 12)
        rows.append((u1, e1, u2, e2, v))
    rows.sort(key=lambda r: (-r[0], -r[1]))
    ok = [r for r in rows if r[0] >= 4 and r[1] > 0 and r[3] > 0]
    cur = next(r for r in rows if r[4]["tr"] == 3.0 and r[4]["hold"] == 3 and not r[4]["breadth"] and not r[4]["vol"] and r[4]["rank"] == "top")

    def test(v):
        pn = capped(T.day_sim(eu, "EU", v, T.TEST0, T.TEST1, fxs))
        tm = {}
        for d, p in pn:
            tm[d.strftime("%Y-%m")] = round(tm.get(d.strftime("%Y-%m"), 0) + p, 2)
        return round(sum(tm.values()), 2), sum(x > 0 for x in tm.values()), tm, len(pn)
    res = {"tried": len(grid), "passed": len(ok),
           "current_bot_a": {"jan_jun_months_up": cur[0], "jan_jun": round(cur[1], 2), "jul_dec_months_up": cur[2],
                             "jul_dec": round(cur[3], 2)}}
    ct = test(cur[4]); res["current_bot_a"].update({"test_2026_eur": ct[0], "test_2026_months_up": ct[1]})
    if ok:
        c = ok[0]; t = test(c[4])
        allt = [test(r[4])[:2] for r in ok]
        res.update({"chosen_fix": c[4], "jan_jun_months_up": c[0], "jan_jun_2025_eur": round(c[1], 2),
                    "jul_dec_months_up": c[2], "check_jul_dec_2025_eur": round(c[3], 2),
                    "test_2026_eur": t[0], "test_2026_months_up": t[1], "test_2026_trades": t[3], "test_2026_months": t[2],
                    "all_passed_2026": {"n": len(allt), "share_up": round(sum(x[0] > 0 for x in allt) / len(allt), 2),
                                        "median_eur": sorted(x[0] for x in allt)[len(allt) // 2],
                                        "median_months_up": sorted(x[1] for x in allt)[len(allt) // 2]}})
    print("Bot A round 7", json.dumps({k: v for k, v in res.items() if k != "test_2026_months"}, default=str), flush=True)
    T.save("Bot A (round 7: most months up, EUR 50/week cap)", res)


if __name__ == "__main__":
    jobs = {"a7": tune_a7, "a6": tune_a6, "de5": tune_de5, "g": tune_g, "f": tune_f_trend, "i": tune_i, "j": tune_j, "day": tune_day_us, "ae": tune_ae, "bde": tune_bde}
    for k in (sys.argv[1:] or list(jobs)):
        t0 = time.time()
        try:
            jobs[k]()
        except Exception:
            import traceback; traceback.print_exc()
        print(f"[{k} done in {time.time() - t0:.0f}s]", flush=True)
