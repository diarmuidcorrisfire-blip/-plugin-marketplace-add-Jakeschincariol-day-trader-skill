#!/usr/bin/env python3
"""New-strategy lab (user, Sun 27 Dec 2026: "make me new bots that make me money / spend time now figuring out new
strategies and make me new bots that will work"). PRETEND research only - never sends an order. Never NVDA.

Five kinds of bot that were NOT in the earlier labs (those covered short-term stock patterns, plain US momentum,
day trading, gold and Asia):
  markets  - monthly rotation between whole markets (S&P 500, Nasdaq, Europe, EM, Japan, Far East, India, gold, bonds)
  sectors  - monthly rotation between US sectors (tech, health, banks, energy, ...)
  hi52     - US stocks closest to their 52-week high (the "near the high keeps going" effect), monthly
  lowvol   - the calmest US stocks that are in an uptrend, monthly
  reversal - each Friday buy the week's biggest losers among big US stocks that are in an uptrend, hold a week
  qmom     - momentum, but only among the calmer half of stocks ("quality momentum"), monthly

NO HINDSIGHT: chosen on 2018-2024 (make money, 5 of 7 years up, 55%+ months up), must make money in 2025, then run
ONCE on 2026. All passing versions are reported for 2026, not just the chosen one. EUR 1,000 per bot (not compounded),
decide at the close, trade at the next open. Costs per side: EUR ETFs 0.10%, US stocks 0.18% (0.15% FX + spread),
US ETFs 0.16%. Irish tax left out (user, 27 Dec: "we can worry about Irish tax afterwards").
Stock lists are today's (firms that went bust are missing), which flatters stock-picking bots a little.

  python3 autopilot/new_lab.py        -> trader/new_lab.json + printed summary
"""
import datetime as dt
import itertools
import json
import os
import statistics
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402

ROOT = Y.ROOT
TRAIN, CHECK, TEST = (2018, 2024), 2025, 2026
MARKETS = {"SXR8.DE": "S&P 500", "SXRV.DE": "Nasdaq 100", "EXSA.DE": "Europe 600", "IS3N.DE": "Emerging markets",
           "EUNN.DE": "Japan", "IQQF.DE": "Far East ex-Japan", "LYMD.DE": "India", "4GLD.DE": "Gold",
           "EXS1.DE": "Germany DAX", "DBXP.DE": "Euro bonds 1-3y"}
SECTORS = {"ZPDT.DE": "US Tech", "ZPDH.DE": "US Health", "ZPDF.DE": "US Financials", "ZPDE.DE": "US Energy",
           "ZPDI.DE": "US Industrials", "ZPDS.DE": "US Staples", "ZPDD.DE": "US Discretionary", "ZPDU.DE": "US Utilities",
           "ZPDM.DE": "US Materials", "ZPDK.DE": "US Communication"}   # SPDR US sector UCITS ETFs, EUR on Xetra
COST = {"eu_etf": 0.0010, "us": 0.0018, "us_etf": 0.0016}


class S:
    def __init__(self, sym):
        r = [x for x in Y.fetch(sym, "10y", "1d") if x[1] and x[4]]
        self.D = [dt.datetime.utcfromtimestamp(x[0]).date() for x in r]
        self.O = [x[1] for x in r]
        self.C = [x[4] for x in r]
        self.V = [(x[5] or 0) * x[4] for x in r]
        self.ix = {d: i for i, d in enumerate(self.D)}
        self.pc, self.pv, self.pr2, self.pr = [0.0], [0.0], [0.0], [0.0]
        for i, c in enumerate(self.C):
            self.pc.append(self.pc[-1] + c)
            self.pv.append(self.pv[-1] + self.V[i])
            r_ = (c / self.C[i - 1] - 1) if i else 0.0
            self.pr.append(self.pr[-1] + r_)
            self.pr2.append(self.pr2[-1] + r_ * r_)

    def ma(self, i, n):
        return (self.pc[i + 1] - self.pc[i + 1 - n]) / n if i >= n - 1 else None

    def dvol(self, i, n=60):
        return (self.pv[i + 1] - self.pv[i + 1 - n]) / n if i >= n - 1 else 0

    def vol(self, i, n):
        if i < n:
            return None
        m = (self.pr[i + 1] - self.pr[i + 1 - n]) / n
        return max((self.pr2[i + 1] - self.pr2[i + 1 - n]) / n - m * m, 0) ** 0.5

    def regime(self, i):
        """User rule 2 on daily candles (28 Dec 2026): averages point up (20-day > 50-day, close above the 20-day),
        today's close is above the last 8 closes, and today's move from the open beats its normal move (14-day avg)."""
        if i < 50:
            return False
        m20, m50 = self.ma(i, 20), self.ma(i, 50)
        if not (m20 > m50 and self.C[i] > m20 and self.C[i] > max(self.C[i - 8:i])):
            return False
        norm = sum(abs(self.C[k] / self.O[k] - 1) for k in range(i - 14, i)) / 14
        return self.C[i] / self.O[i] - 1 > norm

    def ret(self, i, n, skip=0):
        return self.C[i - skip] / self.C[i - n] - 1 if i >= n else None


def sim(U, cal, rebal, pick, cost, slots):
    """EUR 1,000 split into `slots`; at each rebalance close pick() names the holdings; trades at the next open."""
    hold, last, pnl, pend, trades = {}, {}, {}, None, 0
    for j, d in enumerate(cal):
        if pend:
            sells, buys = pend
            for k in list(sells):
                i = U[k].ix.get(d)
                if i is None:
                    continue
                pnl[d] = pnl.get(d, 0) + hold[k] * (U[k].O[i] * (1 - cost) - last[k])
                del hold[k], last[k]; sells.discard(k)
            for k in list(buys):
                i = U[k].ix.get(d)
                if i is None:
                    continue
                e = U[k].O[i] * (1 + cost)
                hold[k] = (1000 / slots) / e; last[k] = e; trades += 1; buys.discard(k)
            pend = (sells, buys) if (sells or buys) else None
        for k in hold:
            i = U[k].ix.get(d)
            if i is not None:
                pnl[d] = pnl.get(d, 0) + hold[k] * (U[k].C[i] - last[k]); last[k] = U[k].C[i]
        if j in rebal:
            pick.held = set(hold)          # rule 2 is an ENTRY filter: funds/stocks already held may stay
            tgt = set(pick(d)[:slots])
            pend = (set(hold) - tgt, tgt - set(hold))
    return pnl, trades


def stats(pnl, y0, y1):
    yrs, mon = {}, {}
    for d, p in pnl.items():
        if y0 <= d.year <= y1:
            yrs[d.year] = yrs.get(d.year, 0) + p
            mon[(d.year, d.month)] = mon.get((d.year, d.month), 0) + p
    act = [p for p in mon.values() if abs(p) > 0.005]
    return {"eur": round(sum(yrs.values()), 1), "years": {y: round(yrs.get(y, 0), 1) for y in range(y0, y1 + 1)},
            "years_up": sum(yrs.get(y, 0) > 0 for y in range(y0, y1 + 1)),
            "months_up": sum(p > 0 for p in act), "months_active": len(act)}


def month_ends(cal):
    return {j for j in range(len(cal) - 1) if cal[j + 1].month != cal[j].month}


def week_ends(cal):
    return {j for j in range(len(cal) - 1) if cal[j + 1].isocalendar()[1] != cal[j].isocalendar()[1]}


# ------------------------------------------------------------------ families
def rotation_picks(U, v, bench):
    def pick(d):
        sc = []
        for k, s in U.items():
            i = s.ix.get(d)
            if i is None or i < 252:
                continue
            r = (sum(s.ret(i, n) for n in (63, 126, 252)) / 3) if v["lb"] == "blend" else s.ret(i, v["lb"])
            if v["filt"] == "pos" and r <= 0:
                continue
            if v["filt"] == "ma200" and s.C[i] <= s.ma(i, 200):
                continue
            if v.get("regime") and k not in getattr(pick, "held", set()) and not s.regime(i):
                continue
            sc.append((r, k))
        return [k for _, k in sorted(sc, reverse=True)]
    return pick


def stock_picks(U, v, spy):
    def liquid(d, n=200):
        x = [(s.dvol(s.ix[d]), k) for k, s in U.items() if d in s.ix and s.ix[d] >= 260]
        return [k for _, k in sorted(x, reverse=True)[:n]]

    def mkt_ok(d):
        if v.get("mkt") != "spy200":
            return True
        i = spy.ix.get(d)
        return i is not None and i >= 199 and spy.C[i] > spy.ma(i, 200)

    def pick(d):
        if not mkt_ok(d):
            return []
        f, out = v["fam"], []
        for k in liquid(d, v.get("liq", 200)):
            s = U[k]; i = s.ix[d]
            if v.get("regime") and k not in getattr(pick, "held", set()) and not s.regime(i):
                continue
            up = s.C[i] > s.ma(i, 200)
            if f == "hi52":
                out.append((-(s.C[i] / max(s.C[i - 251:i + 1])), k))
            elif f == "lowvol" and up:
                out.append((s.vol(i, v["win"]), k))
            elif f == "reversal" and (up or v["trend"] == "none"):
                out.append((s.ret(i, v["lb"]), k))
            elif f == "qmom":
                out.append((s.vol(i, 120), s.ret(i, 252, 21), k))
            elif f == "mom":                       # plain 12-1 momentum (Bots U and I)
                out.append((-s.ret(i, 252, 21), k))
        if f == "qmom":
            out.sort()
            calm = out[:int(len(out) * v["calm"])]
            return [k for _, k in sorted(((-m, k) for _, m, k in calm))]
        return [k for _, k in sorted(out)]
    return pick


def evaluate(name, runs):
    rows = []
    for v, (pnl, n) in runs:
        tr, ck, te = stats(pnl, *TRAIN), stats(pnl, CHECK, CHECK), stats(pnl, TEST, TEST)
        ok = tr["eur"] > 0 and tr["years_up"] >= 5 and tr["months_active"] and tr["months_up"] / tr["months_active"] >= 0.55
        rows.append({"v": v, "trades": n, "train": tr, "check": ck["eur"], "test": te, "passed": bool(ok and ck["eur"] > 0)})
    passed = sorted((r for r in rows if r["passed"]), key=lambda r: -r["train"]["eur"])
    t26 = [r["test"]["eur"] for r in passed]
    out = {"tried": len(rows), "passed": len(passed), "chosen": passed[0] if passed else None,
           "passed_2026": {"median": round(statistics.median(t26), 1) if t26 else None,
                           "share_up": round(sum(x > 0 for x in t26) / len(t26), 2) if t26 else None,
                           "best": max(t26) if t26 else None, "worst": min(t26) if t26 else None},
           "top5": passed[:5]}
    c = out["chosen"]
    print(f"{name}: tried {len(rows)}, passed {len(passed)}, passed-2026 {out['passed_2026']}", flush=True)
    if c:
        print(f"   chosen {c['v']} train {c['train']['eur']} 2025 {c['check']} 2026 {c['test']['eur']} "
              f"({c['test']['months_up']}/{c['test']['months_active']} months up, {c['trades']} buys)", flush=True)
    return out


def main(only=None):
    res = {"made": dt.date.today().isoformat(), "rule": "choose 2018-2024 (money, 5/7 years up, 55%+ months up), "
           "must make money in 2025, one run on 2026", "costs_per_side": COST}
    P = itertools.product
    rgrid = [dict(lb=lb, k=k, filt=f) for lb, k, f in P((21, 63, 126, 252, "blend"), (1, 2, 3), ("none", "pos", "ma200"))]
    for fam, uni, ck in (("markets", MARKETS, "eu_etf"), ("sectors", SECTORS, "eu_etf")):
        if only and fam not in only:
            continue
        U = {k: S(k) for k in uni}
        cal = sorted(set().union(*[set(s.D) for s in U.values()]))
        me = month_ends(cal)
        runs = [(v, sim(U, cal, me, rotation_picks(U, v, None), COST[ck], v["k"])) for v in rgrid]
        res[fam] = evaluate(fam, runs)
    us = [k for k in json.load(open(os.path.join(ROOT, "trader", "lab_us_universe.json"))) if k not in Y.NEVER]
    if not only or set(only) & {"hi52", "lowvol", "reversal", "qmom"}:
        U = {}
        for k in us:
            try:
                s = S(k)
            except Exception:  # noqa: BLE001
                continue
            if len(s.D) >= 1500:
                U[k] = s
        spy = S("SPY")
        cal = spy.D
        me, we = month_ends(cal), week_ends(cal)
        grids = {
            "hi52": (me, [dict(fam="hi52", n=n, mkt=m) for n, m in P((5, 10, 20), ("none", "spy200"))]),
            "lowvol": (me, [dict(fam="lowvol", n=n, win=w, mkt=m) for n, w, m in P((5, 10, 20), (60, 120), ("none", "spy200"))]),
            "reversal": (we, [dict(fam="reversal", n=n, lb=lb, trend=t, mkt=m, liq=100)
                              for n, lb, t, m in P((3, 5, 10), (5, 10), ("none", "ma200"), ("none", "spy200"))]),
            "qmom": (me, [dict(fam="qmom", n=n, calm=c, mkt=m) for n, c, m in P((5, 10), (0.33, 0.5), ("none", "spy200"))]),
        }
        print(f"US universe {len(U)} stocks", flush=True)
        for fam, (reb, g) in grids.items():
            if only and fam not in only:
                continue
            runs = [(v, sim(U, cal, reb, stock_picks(U, v, spy), COST["us"], v["n"])) for v in g]
            res[fam] = evaluate(fam, runs)
    json.dump(res, open(os.path.join(ROOT, "trader", "new_lab.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    main(sys.argv[1:] or None)
