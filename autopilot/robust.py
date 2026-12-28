#!/usr/bin/env python3
"""The user's 6 bot rules (Mon 28 Dec 2026). PRETEND research only - never sends an order. Never NVDA.

 1 COST FILTER   spread + commission + slippage (+ buy tax), round trip, > 10% of the stop distance -> skip the trade
 2 REGIME FILTER enter only when averages point up, the candle closes above the last 8 candles, and the move from the
                 open is bigger than normal for that time of day (14-day average) - otherwise do nothing
 3 COIN FLIP     swap the bot's entries for random picks 1,000 times (same times, stops, targets, costs) and count how
                 many coins did as well as the bot
 4 SENSITIVITY   move every setting up/down by up to 20% at random, 100 times; show the worst result
 5 OUT-OF-SAMPLE build on one set of years, run once on years it never saw; show both
 6 KILL SWITCH   worst tested drop x 1.5 -> trader/kill_switch.json; autopilot/alphabet.py freezes a bot that falls
                 that far from its peak until the user says

Rules 1-2 need a stop and intraday candles, so they apply to the day-trading bots (A, C here). The portfolio bots
(R, S, M, P) have no stop or intraday entry: rules 3-6 apply to them.
  python3 autopilot/robust.py            -> trader/robust.json + trader/robust.md + trader/kill_switch.json
"""
import datetime as dt
import json
import os
import random
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import year_tune as T  # noqa: E402

ROOT = Y.ROOT
random.seed(20261228)
B0, B1 = dt.date(2025, 1, 1), dt.date(2025, 12, 31)        # hourly bots: build year
U0, U1 = T.TEST0, T.TEST1                                  # unseen year 2026


def max_dd(pn):
    eq = pk = dd = 0.0
    for _, p in sorted(pn, key=lambda x: x[0]):
        eq += p; pk = max(pk, eq); dd = min(dd, eq - pk)
    return round(-dd, 2)


# ------------------------------------------------------------------ day bots (A, C)
def coin_day(syms, v, log, n=1000):
    """Same entry day/hour, same stop distance, same target multiple and hold, same costs - random stock."""
    idx = {ys: {d: i for i, d in enumerate(s.dates)} for ys, (_, s) in syms.items()}
    pools = []
    for e in log:
        d, t = e["d"], e["t"]
        pool = []
        for ys, (tk, s) in syms.items():
            if d not in s.days:
                continue
            done = [b for b in s.days[d] if (b[0] + dt.timedelta(hours=1)).time() <= t]
            if len(done) >= 2 and done[-1][4] >= 5:
                pool.append((ys, tk, done[-1][4]))
        pools.append(pool)

    def one(e, pick):
        ys, tk, c = pick
        s = syms[ys][1]
        en = c * 1.0002
        stop = en * (1 - e["stop_frac"])
        op = {"e": en, "stop": stop, "tgt": en + v["tr"] * (en - stop), "qty": 1000 / en, "fx": 1.0, "tax": Y.code_tax(tk)}
        after = [b for b in s.days[e["d"]] if (b[0] + dt.timedelta(hours=1)).time() > e["t"]]
        res = T.walk(op, after, v, final=(v["hold"] <= 1))
        i = idx[ys][e["d"]]
        held = 0
        while not res and i + 1 < len(s.dates):
            i += 1; held += 1
            res = T.walk(op, s.days[s.dates[i]], v, final=(held + 1 >= v["hold"]))
        if not res:
            last = s.days[s.dates[-1]][-1]; res = (last[4], last[0])
        return T.pnl(op, res, Y.EU_SPREAD)
    totals = []
    for _ in range(n):
        totals.append(sum(one(e, random.choice(p)) for e, p in zip(log, pools) if p))
    return totals


def day_bot(name, syms, v, fxs):
    vv = dict(v, _log=[])
    full = T.day_sim(syms, "EU", vv, B0, U1, fxs)
    build = [x for x in full if x[0] <= B1]
    unseen = [x for x in full if x[0] > B1]
    tot = round(sum(p for _, p in full), 2)
    coins = coin_day(syms, v, vv["_log"])
    beat = sum(c >= tot for c in coins)
    sens = []
    for _ in range(100):                                    # rule 4: every number +-20% at random
        w = dict(v)
        w["tr"] = v["tr"] * random.uniform(0.8, 1.2)
        w["hold"] = max(1, round(v["hold"] * random.uniform(0.8, 1.2)))
        if isinstance(v["stop"], float):
            w["stop"] = v["stop"] * random.uniform(0.8, 1.2)
        for k in ("breadth", "costcap"):
            if v.get(k):
                w[k] = v[k] * random.uniform(0.8, 1.2)
        pn = T.day_sim(syms, "EU", w, B0, U1, fxs)
        sens.append((round(sum(p for _, p in pn), 2), round(sum(p for d, p in pn if d > B1), 2), w))
    worst = min(sens, key=lambda r: r[0])
    return {"bot": name, "rules": {k: x for k, x in v.items() if not k.startswith("_")},
            "build_2025_eur": round(sum(p for _, p in build), 2), "build_trades": len(build),
            "unseen_2026_eur": round(sum(p for _, p in unseen), 2), "unseen_trades": len(unseen),
            "total_eur": tot, "max_drop_eur": max_dd(full),
            "coin_flip": {"runs": len(coins), "coins_as_good": beat, "share": round(beat / len(coins), 3),
                          "coin_median": round(statistics.median(coins), 2)},
            "sensitivity": {"runs": 100, "worst_total": worst[0], "worst_2026": worst[1],
                            "worst_settings": {k: (round(x, 3) if isinstance(x, float) else x) for k, x in worst[2].items()},
                            "share_profitable": round(sum(r[0] > 0 for r in sens) / 100, 2),
                            "median_total": statistics.median(r[0] for r in sens)}}


# ------------------------------------------------------------------ portfolio bots (R, S, M, P)
def periods(U, cal, rebal, cost):
    """Per rebalance period: entry at the next open, exit at the open after the next rebalance; return per stock."""
    rb = sorted(rebal)
    out = []
    for a, b in zip(rb, rb[1:]):
        if a + 1 >= len(cal) or b + 1 >= len(cal):
            continue
        d0, d1 = cal[a + 1], cal[b + 1]
        rets = {}
        for k, s in U.items():
            i0, i1 = s.ix.get(d0), s.ix.get(d1)
            if i0 is not None and i1 is not None:
                rets[k] = s.O[i1] / s.O[i0] - 1 - 2 * cost
        out.append((cal[a], d1, rets))
    return out


def port_bot(name, U, cal, rebal, pick_fn, pool_fn, slots, cost, make_pick, params, ints):
    def run(pf):
        pn = []
        for d, d1, rets in P:
            ch = [k for k in pf(d) if k in rets][:slots]
            if ch:
                pn.append((d1, 1000 / slots * sum(rets[k] for k in ch)))
        return pn
    P = periods(U, cal, rebal, cost)
    pn = run(pick_fn)
    tot = round(sum(p for _, p in pn), 2)
    pools = {d: [k for k in pool_fn(d) if k in rets] for d, _, rets in P}
    coins = []
    for _ in range(1000):
        s_ = 0.0
        for d, d1, rets in P:
            if pools[d]:
                ch = random.sample(pools[d], min(slots, len(pools[d])))
                s_ += 1000 / slots * sum(rets[k] for k in ch)
        coins.append(s_)
    beat = sum(c >= tot for c in coins)
    sens = []
    for _ in range(100):
        w = dict(params)
        for k in ints:
            if isinstance(params[k], (int, float)) and not isinstance(params[k], bool):
                w[k] = max(2, round(params[k] * random.uniform(0.8, 1.2)))
        pw = run(make_pick(w))
        sens.append((round(sum(p for _, p in pw), 2), round(sum(p for d, p in pw if d.year == 2026), 2), w))
    worst = min(sens, key=lambda r: r[0])
    return {"bot": name, "rules": params,
            "build_2018_2025_eur": round(sum(p for d, p in pn if 2018 <= d.year <= 2025), 2),
            "unseen_2026_eur": round(sum(p for d, p in pn if d.year == 2026), 2), "total_eur": tot,
            "max_drop_eur": max_dd(pn),
            "coin_flip": {"runs": 1000, "coins_as_good": beat, "share": round(beat / 1000, 3),
                          "coin_median": round(statistics.median(coins), 2)},
            "sensitivity": {"runs": 100, "worst_total": worst[0], "worst_2026": worst[1], "worst_settings": worst[2],
                            "share_profitable": round(sum(r[0] > 0 for r in sens) / 100, 2),
                            "median_total": statistics.median(r[0] for r in sens)},
            "note": "returns per rebalance period with costs charged every period (a bit harsher than the live book)"}


def main():
    from zoneinfo import ZoneInfo
    import new_lab as N
    res = {"made": dt.date.today().isoformat(), "bots": {}}
    tz = ZoneInfo("Europe/Berlin")
    eu = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/zerotax_universe.json", {}).items() if ys not in Y.NEVER}
    fxs = Y.fx_series()
    A = {"tr": 3.0, "hold": 3, "trend": False, "max_trades": 1, "stop": "mid", "early": True}
    C = {"tr": 4.0, "hold": 10, "trend": True, "max_trades": 1, "stop": 0.03, "early": False}
    for name, v in (("A now", A), ("A + cost filter", dict(A, costcap=0.10)), ("A + regime filter", dict(A, regime=True)),
                    ("A + cost + regime", dict(A, costcap=0.10, regime=True)),
                    ("C now", C), ("C + cost + regime", dict(C, costcap=0.10, regime=True))):
        r = day_bot(name, eu, v, fxs)
        res["bots"][name] = r
        print(name, json.dumps({k: r[k] for k in ("build_2025_eur", "unseen_2026_eur", "max_drop_eur", "coin_flip")}),
              "sens worst", r["sensitivity"]["worst_total"], flush=True)
    # portfolio bots
    for key, uni, fix, ck in (("S", N.SECTORS, {"lb": 252, "k": 2, "filt": "ma200"}, "eu_etf"),
                              ("M", N.MARKETS, {"lb": 252, "k": 3, "filt": "none"}, "eu_etf")):
        U = {k: N.S(k) for k in uni}
        cal = sorted(set().union(*[set(s.D) for s in U.values()]))
        pool = lambda d, U=U: [k for k, s in U.items() if s.ix.get(d) is not None and s.ix[d] >= 252]  # noqa: E731
        r = port_bot(key, U, cal, N.month_ends(cal), N.rotation_picks(U, fix, None), pool, fix["k"], N.COST[ck],
                     lambda w, U=U: N.rotation_picks(U, w, None), fix, ["lb"])
        res["bots"][key] = r
        print(key, json.dumps({k: r[k] for k in ("build_2018_2025_eur", "unseen_2026_eur", "max_drop_eur", "coin_flip")}), flush=True)
    from concurrent.futures import ThreadPoolExecutor
    us = [k for k in json.load(open(os.path.join(ROOT, "trader", "lab_us_universe.json"))) if k not in Y.NEVER]

    def get(k):
        try:
            s = N.S(k)
            return k, s if len(s.D) >= 1500 else None
        except Exception:  # noqa: BLE001
            return k, None
    with ThreadPoolExecutor(8) as ex:
        US = {k: s for k, s in ex.map(get, us) if s}
    spy = N.S("SPY")
    R = {"fam": "reversal", "n": 3, "lb": 10, "trend": "ma200", "mkt": "none", "liq": 100}

    def liq_pool(d):
        x = [(s.dvol(s.ix[d]), k) for k, s in US.items() if d in s.ix and s.ix[d] >= 260]
        return [k for _, k in sorted(x, reverse=True)[:100]]
    r = port_bot("R", US, spy.D, N.week_ends(spy.D), N.stock_picks(US, R, spy), liq_pool, 3, N.COST["us"],
                 lambda w: N.stock_picks(US, w, spy), R, ["lb", "liq"])
    res["bots"]["R"] = r
    print("R", json.dumps({k: r[k] for k in ("build_2018_2025_eur", "unseen_2026_eur", "max_drop_eur", "coin_flip")}), flush=True)
    json.dump(res, open(os.path.join(ROOT, "trader", "robust.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
