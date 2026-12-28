#!/usr/bin/env python3
"""Retest every bot with the user's 6 rules on top of its current rules (user, Mon 28 Dec 2026: "run new back testing
on all bots now with the new 6 rules plus their current rules. If rules conflict remember my 6 rules are the most
important. Do retests since 2017 and then today have them all on pretend money with this"). PRETEND research only.

For each bot: CURRENT rules vs CURRENT + 6 RULES (1 cost filter, 2 regime filter as an entry rule; on daily bots the
regime test uses daily candles), then on the 6-rules version: 3 coin flips x1,000, 4 sensitivity x100 (+-20%),
5 build years vs unseen 2026, 6 worst drop -> kill-switch limit (1.5x) in trader/kill_switch.json.
Hourly bots (A-E) only have Dec 2024 on (Yahoo keeps 2 years of hourly candles); daily bots run from 2017.
Rule 1 needs a stop: bots without one (rotations, fund holders) show "n/a" for it.
  python3 autopilot/rules6_all.py   -> trader/rules6_all.json, trader/kill_switch.json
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
import year_tune2 as T2  # noqa: E402
import robust as RB  # noqa: E402
import new_lab as N  # noqa: E402
import team_paper as TP  # noqa: E402

ROOT = Y.ROOT
random.seed(6)
OUT = os.path.join(ROOT, "trader", "rules6_all.json")


def save(res):
    json.dump(res, open(OUT, "w"), indent=1, default=str)


def yrs(pn):
    y = {}
    for d, p in pn:
        y[d.year] = round(y.get(d.year, 0) + p, 1)
    return dict(sorted(y.items()))


def hourly(res, letter, syms, v, sim):
    cur = sim(syms, v, RB.B0, RB.U1)
    w = dict(v, costcap=0.10, regime=True, _log=[])
    six = sim(syms, w, RB.B0, RB.U1)
    log = w.pop("_log")
    tot = round(sum(p for _, p in six), 2)
    coins = RB.coin_day(syms, w, log) if log else []
    sens = []
    for _ in range(100):
        x = dict(w)
        x["tr"] = w["tr"] * random.uniform(0.8, 1.2)
        x["hold"] = max(1, round(w["hold"] * random.uniform(0.8, 1.2)))
        if isinstance(w["stop"], float):
            x["stop"] = w["stop"] * random.uniform(0.8, 1.2)
        pn = sim(syms, x, RB.B0, RB.U1)
        sens.append((round(sum(p for _, p in pn), 2), round(sum(p for d, p in pn if d.year == 2026), 2)))
    res[letter] = {"period": "Dec 2024 - Dec 2026 (hourly)", "current": {"years": yrs(cur), "total": round(sum(p for _, p in cur), 2), "trades": len(cur)},
                   "six_rules": {"years": yrs(six), "total": tot, "trades": len(six),
                                 "build_2025": round(sum(p for d, p in six if d.year <= 2025), 2),
                                 "unseen_2026": round(sum(p for d, p in six if d.year == 2026), 2),
                                 "max_drop": RB.max_dd(six),
                                 "coin_flip": {"coins_as_good": sum(c >= tot for c in coins), "runs": len(coins),
                                               "coin_median": round(statistics.median(coins), 2) if coins else None},
                                 "sensitivity_worst_total": min(s[0] for s in sens), "sensitivity_worst_2026": min(s[1] for s in sens),
                                 "sensitivity_share_profitable": round(sum(s[0] > 0 for s in sens) / 100, 2)},
                   "rule1": "applied", "rule2": "applied (hourly candles)"}
    print(letter, json.dumps({k: res[letter][k] for k in ("current",)}), json.dumps({k: res[letter]["six_rules"][k] for k in ("total", "trades", "unseen_2026", "max_drop", "coin_flip")}), flush=True)
    save(res)


def portfolio(res, letter, U, cal, rebal, fix, cost, slots, maker, pool, ints):
    cur, _ = N.sim(U, cal, rebal, maker(fix), cost, slots)
    w = dict(fix, regime=True)
    six, _ = N.sim(U, cal, rebal, maker(w), cost, slots)
    sixl = sorted(six.items())
    rb = RB.port_bot(letter, U, cal, rebal, maker(w), pool, slots, cost, maker, w, ints)
    res[letter] = {"period": "2017 - Dec 2026 (daily)",
                   "current": {"years": yrs(cur.items()), "total": round(sum(cur.values()), 2)},
                   "six_rules": {"years": yrs(sixl), "total": round(sum(six.values()), 2),
                                 "build_2018_2025": round(sum(p for d, p in sixl if 2018 <= d.year <= 2025), 2),
                                 "unseen_2026": round(sum(p for d, p in sixl if d.year == 2026), 2),
                                 "max_drop": RB.max_dd(sixl), "coin_flip": rb["coin_flip"],
                                 "sensitivity_worst_total": rb["sensitivity"]["worst_total"],
                                 "sensitivity_worst_2026": rb["sensitivity"]["worst_2026"],
                                 "sensitivity_share_profitable": rb["sensitivity"]["share_profitable"]},
                   "rule1": "n/a (no stop)", "rule2": "applied as an entry rule (daily candles)"}
    print(letter, res[letter]["current"]["total"], json.dumps(res[letter]["six_rules"], default=str)[:400], flush=True)
    save(res)


def main():
    from zoneinfo import ZoneInfo
    import gold_asia_lab as GA
    res = json.load(open(OUT)) if os.path.exists(OUT) and "--resume" in sys.argv else {}
    tz = ZoneInfo("Europe/Berlin")
    zt = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/zerotax_universe.json", {}).items() if ys not in Y.NEVER}
    wide = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load("autopilot/eu_universe.json", {}).items() if ys not in Y.NEVER}
    fxs = Y.fx_series()
    d1 = lambda syms, v, a, z: T.day_sim(syms, "EU", v, a, z, fxs)  # noqa: E731
    d2 = lambda syms, v, a, z: T2.day_sim2(syms, v, a, z)            # noqa: E731
    for L, syms, v, sim in (("A", zt, TP.DAY_FIX, d1), ("C", zt, TP.C_FIX, d1), ("B", zt, TP.B_FIX, d2),
                            ("E", zt, TP.E_FIX, d2), ("D", wide, TP.D5_FIX, d2)):
        if L not in res:
            hourly(res, L, syms, dict(v), sim)
    # daily portfolio bots
    for L, uni, fix, ck in (("S", N.SECTORS, {"lb": 252, "k": 2, "filt": "ma200"}, "eu_etf"),
                            ("M", N.MARKETS, {"lb": 252, "k": 3, "filt": "none"}, "eu_etf"),
                            ("P", GA.ASIA, {"lb": 252, "k": 1, "filt": "none"}, "eu_etf")):
        if L in res:
            continue
        U = {k: N.S(k) for k in uni}
        cal = sorted(set().union(*[set(s.D) for s in U.values()]))
        pool = lambda d, U=U: [k for k, s in U.items() if s.ix.get(d) is not None and s.ix[d] >= 252]  # noqa: E731
        portfolio(res, L, U, cal, N.month_ends(cal), fix, N.COST[ck] if L != "P" else 0.0015, fix["k"],
                  lambda w, U=U: N.rotation_picks(U, w, None), pool, ["lb"])
    if "R" not in res:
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
        portfolio(res, "R", US, spy.D, N.week_ends(spy.D), R, N.COST["us"], 3, lambda w: N.stock_picks(US, w, spy),
                  liq_pool, ["lb", "liq"])
    # single-fund timing bots (Q Japan dip, V gold vault) and K (world fund held)
    for L, sym, v, cost in (("Q", "XDJP.DE", {"fam": "dip", "d": 0.01, "hold": 20, "filt": "none"}, 0.0015),
                            ("V", "4GLD.DE", {"fam": "absmom", "lb": 252, "filt": "none"}, 0.0005),
                            ("K", "XDWD.DE", {"fam": "always"}, 0.001)):
        if L in res:
            continue
        s = GA.series(sym)
        cur, _ = GA.run_single(s, v, cost)
        six, n6 = GA.run_single(s, dict(v, regime=True), cost)
        sixl = sorted(six.items())
        tot = round(sum(six.values()), 2)
        w = GA.want_long(s, dict(v, regime=True), GA.rsi2(s["C"]))
        days_in = sum(w)
        coins = []
        for _ in range(1000):                 # same number of days in the market, random days, same costs per entry
            pick = set(random.sample(range(1, len(w)), days_in)) if days_in else set()
            p, held = 0.0, False
            for i in range(1, len(s["C"])):
                if (i - 1) in pick:
                    p += 1000 * (s["C"][i] / (s["C"][i - 1] if held else s["O"][i] * (1 + cost)) - 1)
                    held = True
                else:
                    if held:
                        p -= 1000 * cost
                    held = False
            coins.append(p)
        sens = []
        for _ in range(100):
            x = dict(v, regime=True)
            for k in ("d", "hold", "lb"):
                if k in x:
                    x[k] = x[k] * random.uniform(0.8, 1.2) if k == "d" else max(2, round(x[k] * random.uniform(0.8, 1.2)))
            pn, _ = GA.run_single(s, x, cost)
            sens.append((round(sum(pn.values()), 2), round(sum(p for d, p in pn.items() if d.year == 2026), 2)))
        res[L] = {"period": "2017 - Dec 2026 (daily)", "current": {"years": yrs(cur.items()), "total": round(sum(cur.values()), 2)},
                  "six_rules": {"years": yrs(sixl), "total": tot, "trades": n6,
                                "build_2017_2025": round(sum(p for d, p in sixl if d.year <= 2025), 2),
                                "unseen_2026": round(sum(p for d, p in sixl if d.year == 2026), 2),
                                "max_drop": RB.max_dd(sixl),
                                "coin_flip": {"coins_as_good": sum(c >= tot for c in coins), "runs": 1000,
                                              "coin_median": round(statistics.median(coins), 2)},
                                "sensitivity_worst_total": min(x[0] for x in sens), "sensitivity_worst_2026": min(x[1] for x in sens),
                                "sensitivity_share_profitable": round(sum(x[0] > 0 for x in sens) / 100, 2)},
                  "rule1": "n/a (no stop)", "rule2": "applied as an entry rule (daily candles)"}
        print(L, res[L]["current"]["total"], json.dumps(res[L]["six_rules"], default=str)[:300], flush=True)
        save(res)
    # rule 6: kill-switch limits from the 6-rules version's worst tested drop
    ks = json.load(open(os.path.join(ROOT, "trader", "kill_switch.json"))) if os.path.exists(os.path.join(ROOT, "trader", "kill_switch.json")) else {}
    ks.setdefault("limits", {}); ks.setdefault("resume", [])
    ks["note"] = ("User rule 6 (Mon 28 Dec 2026): if a bot falls 1.5x its worst tested drop from its best value, close "
                  "everything and stop until the user says. To restart a stopped bot, put its letter in 'resume'.")
    for L, r in res.items():
        md = r["six_rules"].get("max_drop") or 0
        if md > 0:
            ks["limits"][L] = {"worst_tested_drop_eur": md, "limit_eur": round(1.5 * md, 2), "source": "rules6_all.py (6-rules version)"}
    json.dump(ks, open(os.path.join(ROOT, "trader", "kill_switch.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
