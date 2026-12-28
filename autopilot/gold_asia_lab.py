#!/usr/bin/env python3
"""Gold bot + Asia bot lab (user, Sun 27 Dec 2026: "a bot that buys and sells gold hypothetically / and a bot
that does Asian markets / optimise and do them from the last year and make the ultimate bots").
PRETEND research only - this file never sends an order. Never NVDA.

Instruments (what an Irish Trading 212 Invest account can actually hold - US-listed ETFs such as EWJ/AAXJ are
blocked for EU retail, so only EUR-traded UCITS funds / ETCs are used, no currency fee):
  Gold : 4GLD.DE  Xetra-Gold (EUR, physically backed)
  Asia : EUNN Japan, XDJP Nikkei 225, IQQF Far East ex-Japan, XCS6 China, 36BZ China A, XCHA CSI300,
         LYMD India, SXR1 Pacific ex-Japan, XMAS EM Asia, AASI EM Asia, AEJ Asia-Pacific ex-Japan (all EUR)

NO HINDSIGHT (same rule as every other bot): a version is CHOSEN on 2017-2024, must also make money in 2025,
then is run ONCE on 2026 ("the last year"). The report also shows how EVERY version that passed did in 2026.
Signals at the close, trades at the next day's open. EUR 1,000 per bot, marked to market daily.
Costs per side: gold 0.05% spread, Asia ETFs 0.15% spread (they trade while Asia is shut, spreads are wider).

  python3 autopilot/gold_asia_lab.py        -> trader/gold_asia_lab.json + trader/gold_asia_lab.md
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
GOLD = {"4GLD.DE": "Xetra-Gold"}
ASIA = {"EUNN.DE": "Japan (iShares Core MSCI Japan IMI)", "XDJP.DE": "Nikkei 225 (Xtrackers)",
        "IQQF.DE": "Far East ex-Japan (iShares)", "XCS6.DE": "China (Xtrackers MSCI China)",
        "36BZ.DE": "China A (iShares)", "XCHA.DE": "CSI300 (Xtrackers)", "LYMD.DE": "India (Amundi)",
        "SXR1.DE": "Pacific ex-Japan (iShares Core)", "XMAS.DE": "EM Asia (Xtrackers)",
        "AASI.PA": "EM Asia (Amundi)", "AEJ.PA": "Asia-Pacific ex-Japan (Amundi)"}
COST = {"gold": 0.0005, "asia": 0.0015}
TRAIN, CHECK, TEST = (2017, 2024), 2025, 2026
CLOSED = []   # (sell date, realised EUR) of the last run, for the Irish tax maths


def series(sym):
    r = [x for x in Y.fetch(sym, "10y", "1d") if x[1] and x[4]]
    D = [dt.datetime.utcfromtimestamp(x[0]).date() for x in r]
    return {"D": D, "O": [x[1] for x in r], "C": [x[4] for x in r]}


def sma(C, n, i):
    return sum(C[i - n + 1:i + 1]) / n if i >= n - 1 else None


def rsi2(C):
    out, g, l = [None] * len(C), 0.0, 0.0
    for i in range(1, len(C)):
        ch = C[i] - C[i - 1]
        up, dn = max(ch, 0), max(-ch, 0)
        if i <= 2:
            g += up / 2; l += dn / 2
        else:
            g = (g + up) / 2; l = (l + dn) / 2
        if i >= 2:
            out[i] = 100 if l == 0 else 100 - 100 / (1 + g / l)
    return out


def regime_ok(s, i):
    """User rule 2 on daily candles (28 Dec 2026) - see new_lab.S.regime."""
    C, O = s["C"], s["O"]
    if i < 50:
        return False
    m20, m50 = sma(C, 20, i), sma(C, 50, i)
    if not (m20 > m50 and C[i] > m20 and C[i] > max(C[i - 8:i])):
        return False
    return C[i] / O[i] - 1 > sum(abs(C[k] / O[k] - 1) for k in range(i - 14, i)) / 14


def want_long(s, v, R):
    """Per day i: True = hold long into tomorrow, False = be flat (signal at the close of day i).
    With v["regime"], a NEW position may only start on a day that passes the user's regime filter."""
    w = _want_long(s, v, R)
    if not v.get("regime"):
        return w
    out, held = [False] * len(w), False
    for i, x in enumerate(w):
        if x and not held:
            held = regime_ok(s, i)
        elif not x:
            held = False
        out[i] = held
    return out


def _want_long(s, v, R):
    D, C, n = s["D"], s["C"], len(s["C"])
    w, pos, held, ent_i = [False] * n, False, 0, None
    f = v["fam"]
    for i in range(1, n):
        filt = True
        if v.get("filt") == "ma200":
            m = sma(C, 200, i); filt = m is not None and C[i] > m
        if f == "always":
            pos = True
        elif f == "trend":
            m = sma(C, v["n"], i); pos = m is not None and C[i] > m
        elif f == "cross":
            a, b = sma(C, v["f"], i), sma(C, v["s"], i); pos = a is not None and b is not None and a > b
        elif f == "donchian":
            if i > v["n_in"]:
                if not pos and C[i] > max(C[i - v["n_in"]:i]):
                    pos = True
                elif pos and C[i] < min(C[i - v["n_out"]:i]):
                    pos = False
        elif f == "rsi2":
            if not pos and R[i] is not None and R[i] < v["th"] and filt:
                pos, held = True, 0
            elif pos:
                held += 1
                m5 = sma(C, 5, i)
                if (m5 and C[i] > m5) or held >= v["maxh"]:
                    pos = False
        elif f == "dip":
            if not pos and C[i] <= C[i - 1] * (1 - v["d"]) and filt:
                pos, held = True, 0
            elif pos:
                held += 1
                if held >= v["hold"]:
                    pos = False
        elif f == "tom":        # turn of the month: last `before` trading days of a month + first `after` of the next
            nxt = [k for k in range(i + 1, min(n, i + 8)) if D[k].month != D[i].month]
            to_end = (nxt[0] - i) if nxt else 99
            first = i
            while first > 0 and D[first - 1].month == D[i].month:
                first -= 1
            pos = (to_end <= v["before"]) or (i - first + 1 <= v["after"] - 1 and i - first + 1 >= 1 and first > 0)
            pos = pos and filt
        elif f == "absmom":    # month-end decision: hold next month if the past `lb` days were up
            if i + 1 < n and D[i + 1].month != D[i].month and i > v["lb"]:
                pos = C[i] > C[i - v["lb"]] and filt
        w[i] = pos
    return w


def run_single(s, v, cost):
    """Daily marked-to-market P&L {date: eur} for EUR 1,000 per trade, entries/exits at the next open."""
    w = want_long(s, v, s.setdefault("_rsi", rsi2(s["C"])))
    D, O, C = s["D"], s["O"], s["C"]
    pnl, qty, trades = {}, 0.0, 0
    CLOSED.clear()
    for i in range(1, len(C)):
        if qty == 0 and w[i - 1]:                     # enter at today's open
            e = O[i] * (1 + cost); qty = 1000 / e; trades += 1; ent = e
            pnl[D[i]] = pnl.get(D[i], 0) + qty * (C[i] - e)
        elif qty and not w[i - 1]:                    # exit at today's open
            pnl[D[i]] = pnl.get(D[i], 0) + qty * (O[i] * (1 - cost) - C[i - 1])
            CLOSED.append((D[i], qty * (O[i] * (1 - cost) - ent))); qty = 0
        elif qty:
            pnl[D[i]] = pnl.get(D[i], 0) + qty * (C[i] - C[i - 1])
    return pnl, trades


def run_rotation(S, v, cost):
    """Asia rotation: at each month end hold the top K funds by `lb`-day return (EUR 1,000 split K ways); a fund
    must also be up over `lb` days (and above its 200-day average if filt) or that slot sits in cash."""
    dates = sorted(set().union(*[set(s["D"]) for s in S.values()]))
    idx = {k: {d: i for i, d in enumerate(s["D"])} for k, s in S.items()}
    pnl, hold, trades = {}, {}, 0
    CLOSED.clear()
    for j in range(1, len(dates)):
        d, pd_ = dates[j], dates[j - 1]
        for k, q in list(hold.items()):              # mark existing holdings
            s, i = S[k], idx[k].get(d)
            if i is None or i == 0:
                continue
            pnl[d] = pnl.get(d, 0) + q["qty"] * (s["C"][i] - s["C"][i - 1]) if not q.get("new") else pnl.get(d, 0)
            q.pop("new", None)
        if j + 1 < len(dates) and dates[j + 1].month != d.month:   # month end: decide, trade at next open
            sc = []
            for k, s in S.items():
                i = idx[k].get(d)
                if i is None or i < max(v["lb"], 200):
                    continue
                r = s["C"][i] / s["C"][i - v["lb"]] - 1
                if r <= 0 or (v["filt"] == "ma200" and s["C"][i] <= sma(s["C"], 200, i)):
                    continue
                if v.get("regime") and k not in hold and not regime_ok(s, i):
                    continue
                sc.append((r, k))
            pick = [k for _, k in sorted(sc, reverse=True)[:v["k"]]]
            nd = dates[j + 1]
            for k in list(hold):
                if k not in pick:                    # sell at next open
                    s, i = S[k], idx[k].get(nd)
                    if i is None:
                        continue
                    pnl[nd] = pnl.get(nd, 0) + hold[k]["qty"] * (s["O"][i] * (1 - cost) - s["C"][i - 1])
                    CLOSED.append((nd, hold[k]["qty"] * (s["O"][i] * (1 - cost) - hold[k]["e"])))
                    del hold[k]
            for k in pick:
                if k in hold:
                    continue
                s, i = S[k], idx[k].get(nd)
                if i is None:
                    continue
                e = s["O"][i] * (1 + cost); q = (1000 / v["k"]) / e; trades += 1
                pnl[nd] = pnl.get(nd, 0) + q * (s["C"][i] - e)
                hold[k] = {"qty": q, "new": True, "e": e}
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


def grid_single(insts):
    P = itertools.product
    g = []
    for ins in insts:
        g += [dict(fam="trend", n=n, ins=ins) for n in (20, 50, 100, 150, 200)]
        g += [dict(fam="cross", f=f, s=s_, ins=ins) for f, s_ in ((10, 50), (20, 50), (20, 100), (50, 200), (10, 100))]
        g += [dict(fam="donchian", n_in=a, n_out=b, ins=ins) for a, b in P((20, 55, 100), (10, 20, 50)) if b < a]
        g += [dict(fam="rsi2", th=t, maxh=h, filt=f, ins=ins) for t, h, f in P((5, 10, 15, 25), (5, 10), ("none", "ma200"))]
        g += [dict(fam="dip", d=d, hold=h, filt=f, ins=ins) for d, h, f in P((0.01, 0.015, 0.02, 0.03), (2, 5, 10, 20), ("none", "ma200"))]
        g += [dict(fam="tom", before=b, after=a, filt=f, ins=ins) for b, a, f in P((1, 2, 3, 4), (1, 2, 3, 4), ("none", "ma200"))]
        g += [dict(fam="absmom", lb=lb, filt=f, ins=ins) for lb, f in P((21, 63, 126, 252), ("none", "ma200"))]
    return g


def evaluate(name, S, variants, cost, rotation=False):
    rows = []
    for v in variants:
        pnl, n = run_rotation(S, v, cost) if rotation or v.get("fam") == "rot" else run_single(S[v["ins"]], v, cost)
        tr, ck, te = stats(pnl, *TRAIN), stats(pnl, CHECK, CHECK), stats(pnl, TEST, TEST)
        ok_train = tr["eur"] > 0 and tr["years_up"] >= 5 and tr["months_active"] and \
            tr["months_up"] / tr["months_active"] >= 0.55
        rows.append({"v": v, "trades": n, "train": tr, "check": ck["eur"], "test": te,
                     "passed": bool(ok_train and ck["eur"] > 0)})
    passed = [r for r in rows if r["passed"]]
    passed.sort(key=lambda r: -r["train"]["eur"])
    chosen = passed[0] if passed else None
    t26 = [r["test"]["eur"] for r in passed]
    out = {"tried": len(rows), "passed": len(passed), "chosen": chosen,
           "passed_2026": {"median": round(statistics.median(t26), 1) if t26 else None,
                           "share_up": round(sum(x > 0 for x in t26) / len(t26), 2) if t26 else None,
                           "best": max(t26) if t26 else None, "worst": min(t26) if t26 else None},
           "top5_by_train": passed[:5]}
    print(name, json.dumps({k: out[k] for k in ("tried", "passed", "passed_2026")}), flush=True)
    if chosen:
        print("  chosen", chosen["v"], "train", chosen["train"]["eur"], "2025", round(chosen["check"], 1),
              "2026", chosen["test"]["eur"], f'{chosen["test"]["months_up"]}/{chosen["test"]["months_active"]} months up',
              flush=True)
    return out


def buy_hold(s, cost):
    pnl, _ = run_single(s, {"fam": "always"}, cost)   # n=1: always above its own 1-day average -> in
    return pnl


def main():
    G = {k: series(k) for k in GOLD}
    A = {k: series(k) for k in ASIA}
    res = {"made": dt.date.today().isoformat(), "rule": "choose 2017-2024 (money, 5/8 years up, 55%+ months up), "
           "must make money in 2025, then one run on 2026", "costs_per_side": COST}
    res["gold"] = evaluate("GOLD", G, grid_single(GOLD), COST["gold"])
    asia_single = evaluate("ASIA single-fund", A, grid_single(ASIA), COST["asia"])
    rot = [dict(fam="rot", lb=lb, k=k, filt=f) for lb, k, f in itertools.product((21, 63, 126, 252), (1, 2, 3), ("none", "ma200"))]
    asia_rot = evaluate("ASIA rotation", A, rot, COST["asia"], rotation=True)
    res["asia_single"], res["asia_rotation"] = asia_single, asia_rot
    # buy-and-hold yardsticks (gold; equal-weight not modelled - each Asia fund shown)
    bh = {}
    for k, s in {**G, **A}.items():
        p = {}
        for d, x in run_single(s, {"fam": "always"}, COST["gold" if k in G else "asia"])[0].items():
            p[d] = x
        bh[k] = {y: round(sum(x for d, x in p.items() if d.year == y), 1) for y in range(2017, 2027)}
    res["buy_and_hold_eur_per_1000"] = bh
    json.dump(res, open(os.path.join(ROOT, "trader", "gold_asia_lab.json"), "w"), indent=1, default=str)
    return res


if __name__ == "__main__":
    main()
