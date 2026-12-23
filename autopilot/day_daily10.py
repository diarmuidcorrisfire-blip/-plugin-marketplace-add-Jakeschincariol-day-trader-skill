#!/usr/bin/env python3
"""10-year check of the day-bot styles on daily prices (user, Wed 23 Dec 2026: "restructure the bots completely,
find me day trading bots that clearly work ... should I alter them throughout the year or keep them the same").

Daily bars can't see the first hour, so each style is the closest daily version, and the bot buys at the CLOSE of
the signal day (a bit later than the real bot would):
  strong_close  - up >= 2% on the day and closing within 0.5% of the day's high
  gap_go        - opened >= 2% above yesterday's close and closed above its open
  breakout20    - closed above the highest close of the last 20 days, up on the day
  dip           - down >= 3% on the day (the "buy weakness" style, for comparison)
Optional "rising" filter: yesterday's close above its 50-day average.
One trade at a time, EUR 1,000 per trade, the strongest (or weakest, for dip) signal of the day among the 300 most
traded stocks. Stop and target on later days use the daily low/high, stop counted first if both are hit.
Costs: 0.03% spread each way + French/Spanish/Italian/Belgian buy tax. Today's stock list (survivorship flatters).

Test 1 (fixed rules): chosen on 2017-2019 only, then run untouched on 2020-2026.
Test 2 (keep vs change): every quarter from 2020, re-choose the rules on the previous 12 months and trade the next
quarter; compare with the fixed rules.
"""
import datetime as dt
import gzip
import itertools
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import night_tests as NT  # noqa: E402

BIG = os.environ.get("BIG_CACHE", "/tmp/bigcache")
FEE = Y.EU_SPREAD


def load():
    data = {}
    for ys, tk in NT.universe().items():
        if ys in Y.NEVER or (tk or "") in Y.NEVER:
            continue
        p = os.path.join(BIG, ys + ".json.gz")
        if not os.path.exists(p):
            continue
        rows = [r for r in json.load(gzip.open(p)) if r[1] and r[2] and r[3] and r[4]]
        if len(rows) < 300:
            continue
        data[ys] = (tk or ys, [(dt.datetime.utcfromtimestamp(r[0]).date(), r[1], r[2], r[3], r[4], r[5] or 0) for r in rows])
    return data


def prep(data):
    """Per date: list of (sym, i) and each stock's signals, so a simulation is a fast walk."""
    by_date = {}
    feats = {}
    for ys, (tk, rows) in data.items():
        c = [r[4] for r in rows]
        tv = [r[4] * r[5] for r in rows]
        for i in range(51, len(rows)):
            d, o, h, lo, cl, _ = rows[i]
            pc = c[i - 1]
            if not (0.75 < cl / pc < 1.33) or cl < 2:          # skip splits / bad prints / penny stocks
                continue
            ma50 = sum(c[i - 51:i - 1]) / 50
            f = {"ret": cl / pc - 1, "gap": o / pc - 1, "co": cl > o, "nearhi": cl >= h * 0.995,
                 "hi20": cl > max(c[i - 20:i]), "rising": pc > ma50, "liq": sum(tv[i - 20:i]) / 20}
            feats[(ys, i)] = f
            by_date.setdefault(d, []).append((ys, i))
    top = {}
    for d, lst in by_date.items():
        lst.sort(key=lambda x: -feats[x]["liq"])
        top[d] = lst[:300]
    return sorted(by_date), top, feats


def signal(f, v):
    s = v["sig"]
    if v["rising"] and not f["rising"]:
        return None
    if s == "strong_close":
        return -f["ret"] if f["ret"] >= 0.02 and f["nearhi"] else None
    if s == "gap_go":
        return -f["gap"] if f["gap"] >= 0.02 and f["co"] else None
    if s == "breakout20":
        return -f["ret"] if f["hi20"] and f["ret"] > 0 else None
    return f["ret"] if f["ret"] <= -0.03 else None


def sim(data, dates, top, feats, v, a, z):
    out, op = [], None
    for d in dates:
        if d < a or d > z:
            continue
        if op:
            rows = data[op["ys"]][1]
            op["i"] += 1
            if op["i"] >= len(rows):
                continue
            _, o, h, lo, cl, _ = rows[op["i"]]
            ex = None
            if o <= op["stop"]:
                ex = o
            elif lo <= op["stop"]:
                ex = op["stop"]
            elif o >= op["tgt"]:
                ex = o
            elif h >= op["tgt"]:
                ex = op["tgt"]
            elif op["i"] - op["i0"] >= v["hold"]:
                ex = cl
            if ex is None:
                continue
            out.append((d, op["qty"] * ex * (1 - FEE) - 1000 - 1000 * op["tax"]))
            op = None
            continue                                    # one trade at a time; next entry from the next close
        cands = []
        for ys, i in top.get(d, []):
            r = signal(feats[(ys, i)], v)
            if r is not None:
                cands.append((r, ys, i))
        if not cands:
            continue
        _, ys, i = min(cands)
        tk, rows = data[ys]
        e = rows[i][4] * (1 + FEE)
        stop = e * (1 - v["stop"])
        op = {"ys": ys, "i": i, "i0": i, "stop": stop, "tgt": e + v["tr"] * (e - stop), "qty": 1000 / e,
              "tax": Y.code_tax(tk)}
    return out


def grid():
    P = itertools.product
    return [dict(sig=s, rising=r, stop=st, tr=tr, hold=h)
            for s, r, st, tr, h in P(["strong_close", "gap_go", "breakout20", "dip"], [True, False],
                                     [0.02, 0.03, 0.05, 0.08], [1.5, 2.0, 3.0, 4.0], [3, 5, 10, 20])]


def by_year(pn):
    y = {}
    for d, p in pn:
        y[d.year] = round(y.get(d.year, 0) + p, 2)
    return y


def score(pn):
    """'Most months up' first (the user's pick), then profit."""
    m = {}
    for d, p in pn:
        m[(d.year, d.month)] = m.get((d.year, d.month), 0) + p
    return (sum(x > 0 for x in m.values()) / max(1, len(m)), sum(m.values())) if len(pn) >= 15 else (-1, 0)


def main():
    data = load()
    dates, top, feats = prep(data)
    print("stocks", len(data), "days", len(dates), flush=True)
    res = {"stocks": len(data)}
    g = grid()
    # Test 1: choose on 2017-2019, run untouched 2020-2026, best per style
    t1 = {}
    for s in ["strong_close", "gap_go", "breakout20", "dip"]:
        rows = []
        for v in [x for x in g if x["sig"] == s]:
            pn = sim(data, dates, top, feats, v, dt.date(2017, 1, 1), dt.date(2019, 12, 31))
            rows.append((score(pn), v))
        rows.sort(key=lambda r: r[0], reverse=True)
        v = rows[0][1]
        pn = sim(data, dates, top, feats, v, dt.date(2017, 1, 1), dt.date(2026, 12, 31))
        yy = by_year(pn)
        t1[s] = {"rules": v, "years": yy, "train_2017_19": round(sum(yy.get(y, 0) for y in (2017, 2018, 2019)), 2),
                 "test_2020_26": round(sum(yy.get(y, 0) for y in range(2020, 2027)), 2),
                 "test_up_years": sum(yy.get(y, 0) > 0 for y in range(2020, 2027)), "trades": len(pn)}
        print("fixed", s, json.dumps(t1[s]), flush=True)
    res["fixed"] = t1
    # Test 2: re-choose every quarter on the last 12 months (all styles), trade the next quarter
    qs = [(dt.date(y, m, 1), (dt.date(y + (m == 10), (m % 12) + 3 if m != 10 else 1, 1) - dt.timedelta(days=1)))
          for y in range(2020, 2027) for m in (1, 4, 7, 10)]
    roll, picks = [], []
    for q0, q1 in qs:
        best = max(g, key=lambda v: score(sim(data, dates, top, feats, v, q0 - dt.timedelta(days=365), q0 - dt.timedelta(days=1))))
        pn = sim(data, dates, top, feats, best, q0, q1)
        roll += pn
        picks.append({"quarter": str(q0), "rules": best, "eur": round(sum(p for _, p in pn), 2)})
        print("rolling", q0, best["sig"], round(sum(p for _, p in pn), 2), flush=True)
    yy = by_year(roll)
    res["rolling"] = {"years": yy, "total_2020_26": round(sum(yy.values()), 2),
                      "up_years": sum(v > 0 for v in yy.values()), "picks": picks}
    json.dump(res, open(os.path.join(Y.ROOT, "trader", "day_daily10.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    main()
