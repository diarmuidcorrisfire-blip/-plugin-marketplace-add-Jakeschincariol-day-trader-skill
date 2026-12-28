#!/usr/bin/env python3
"""Pretend books for the new bots from autopilot/new_lab.py (user, Sun 27 Dec 2026: "make me new bots that make me
money"). PRETEND money only - never sends an order. Never NVDA. Rules FIXED (chosen 2018-2024, checked 2025, tested
once on 2026); each run replays them from START on fresh prices, EUR 1,000 each, costs included, Irish tax left out.
  Bot R  (US weekly reversal): each Friday, of the 100 most-traded US stocks above their 200-day average, buy the 3
         that fell most over 10 trading days; hold a week.                              2026 test +521 (S&P held: +180)
  Bot S  (US sector rotation): each month hold the 2 US sector funds (EUR, Xetra) with the best 12-month return,
         only if above their 200-day average.                                           2026 test +118
  Bot M  (market rotation): each month hold the 3 markets (S&P, Nasdaq, Europe, EM, Japan, Far East, India, gold,
         DAX, short bonds; EUR funds) with the best 12-month return.                    2026 test +67
  python3 autopilot/new_bots_paper.py   -> trader/new_bots_paper.json"""
import datetime as dt
import json
import os
import sys

TODAY = dt.date.today()
os.environ.setdefault("YR_CACHE", f"/tmp/newbots_cache/{TODAY.isoformat()}")
os.makedirs(os.environ["YR_CACHE"], exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import new_lab as N  # noqa: E402

START = dt.date(2026, 12, 28)
R_FIX = {"fam": "reversal", "n": 3, "lb": 10, "trend": "ma200", "mkt": "none", "liq": 100, "regime": True}   # + user rule 2
S_FIX = {"lb": 252, "k": 2, "filt": "ma200", "regime": True}
M_FIX = {"lb": 252, "k": 3, "filt": "none", "regime": True}


def book(pnl, n):
    p = {d: x for d, x in pnl.items() if d >= START}
    tot = round(sum(p.values()), 2)
    return {"total_eur": tot, "equity_eur": round(1000 + tot, 2), "days": len(p), "buys_all_history": n}


def main():
    out = {"start": START.isoformat(), "updated": TODAY.isoformat(), "bots": {}}
    for name, uni, fix in (("Bot S (US sector rotation)", N.SECTORS, S_FIX), ("Bot M (market rotation)", N.MARKETS, M_FIX)):
        U = {k: N.S(k) for k in uni}
        cal = sorted(set().union(*[set(s.D) for s in U.values()]))
        out["bots"][name] = {"rules": fix, **book(*N.sim(U, cal, N.month_ends(cal), N.rotation_picks(U, fix, None),
                                                          N.COST["eu_etf"], fix["k"]))}
    from concurrent.futures import ThreadPoolExecutor
    us = [k for k in json.load(open(os.path.join(N.ROOT, "trader", "lab_us_universe.json"))) if k not in Y.NEVER]

    def get(k):
        try:
            s = N.S(k)
            return k, s if len(s.D) >= 1500 else None
        except Exception:  # noqa: BLE001
            return k, None
    with ThreadPoolExecutor(8) as ex:
        U = {k: s for k, s in ex.map(get, us) if s}
    spy = N.S("SPY")
    out["bots"]["Bot R (US weekly reversal)"] = {"rules": R_FIX, **book(*N.sim(U, spy.D, N.week_ends(spy.D),
                                                  N.stock_picks(U, R_FIX, spy), N.COST["us"], R_FIX["n"]))}
    # Bot K "Long-term Builder" (user 28 Dec: "a guaranteed money making strat long term"): nothing is guaranteed;
    # the closest is the whole world stock market held for years. EUR 1,000 bought at START's open, never sold.
    w = N.S("XDWD.DE")
    # user rule 2: buy only after a day that passes the regime filter (then hold)
    sig = next((i for i, d in enumerate(w.D) if d >= START and w.regime(i)), None)
    i0 = sig + 1 if sig is not None and sig + 1 < len(w.D) else None
    k = round(1000 * (w.C[-1] / (w.O[i0] * (1 + N.COST["eu_etf"])) - 1), 2) if i0 is not None else 0.0
    out["bots"]["Bot K (world fund, held)"] = {"rules": "hold Xtrackers MSCI World (XDWD) from START", "total_eur": k,
                                               "equity_eur": round(1000 + k, 2)}
    json.dump(out, open(os.path.join(N.ROOT, "trader", "new_bots_paper.json"), "w"), indent=1)
    print(json.dumps({k: v["total_eur"] for k, v in out["bots"].items()}))


if __name__ == "__main__":
    main()
