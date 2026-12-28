#!/usr/bin/env python3
"""Night lab (user, Wed 23 Dec 2026: "try these new bot ideas ... keep doing different things throughout the night ...
use different methods of 10000s of methods").

Tens of thousands of end-of-day bot versions on 10 years of daily prices. NO HINDSIGHT:
  LEARN  2017-2021  - a version must make money with most months up
  CHECK  2022-2024  - must also make money, up in at least 2 of the 3 years
  TEST   2025-2026  - only looked at for the versions that passed, and reported for ALL of them (not just the best),
                      so a lucky winner can't hide how the rest did.
Buys at the close of the signal day (check ~17:15, buy before the close). Exits on later days: stop / target from the
daily low/high (stop counted first), "close above the 5-day average" exit, or after N days at the close.
EUR 1,000 per bot, split over 1 or 3 slots. Costs: EU 0.03% spread each way + FR/ES/IT/BE buy tax; US 0.15% FX each way.
Today's stock lists (firms that went bust are missing - flatters buy-the-dip styles).

  python3 autopilot/night_lab.py run eu|us [phase]   # phase 1 = full grid, 2 = two-signal combos around winners
  python3 autopilot/night_lab.py report
"""
import datetime as dt
import gzip
import itertools
import json
import multiprocessing as mp
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import night_tests as NT  # noqa: E402

BIG = os.environ.get("BIG_CACHE", "/tmp/bigcache")
ROOT = Y.ROOT
LEARN, CHECK, TEST = (2017, 2021), (2022, 2024), (2025, 2026)

G = {}   # shared (fork) state: market data


def _rows(p):
    return [r for r in json.load(gzip.open(p)) if r[1] and r[2] and r[3] and r[4]]


def load(mk):
    if mk == "eu":
        syms = {ys: (tk or ys) for ys, tk in NT.universe().items() if ys not in Y.NEVER and (tk or "") not in Y.NEVER}
    else:
        cand = []
        for f in os.listdir(BIG):
            s = f[:-8]
            if "." in s or s.startswith("^") or s in Y.NEVER:
                continue
            try:
                r = _rows(os.path.join(BIG, f))
            except Exception:  # noqa: BLE001
                continue
            if len(r) < 1500:
                continue
            tv = sorted(x[4] * (x[5] or 0) for x in r[-750:])
            cand.append((tv[len(tv) // 2], s))
        cand.sort(reverse=True)
        syms = {s: s for _, s in cand[:800]}
    data = {}
    for ys, tk in syms.items():
        p = os.path.join(BIG, ys + ".json.gz")
        if not os.path.exists(p):
            continue
        r = _rows(p)
        if len(r) < 300:
            continue
        data[ys] = (tk, [dt.datetime.utcfromtimestamp(x[0]).date() for x in r], [x[1] for x in r], [x[2] for x in r],
                    [x[3] for x in r], [x[4] for x in r], [x[5] or 0 for x in r])
    return data


def sma(x, n, i):
    return sum(x[i - n + 1:i + 1]) / n


def features(data):
    """Per stock per day i (signals from day 60; 52-week high / 200-day filter only once there is enough history): everything the signals and filters use."""
    F, by_date = {}, {}
    for ys, (tk, D, O, H, L, C, V) in data.items():
        n = len(C)
        g = l = 0.0
        rsi2 = [None] * n
        for i in range(1, n):                                  # RSI(2), Wilder
            ch = C[i] - C[i - 1]
            up, dn = max(ch, 0), max(-ch, 0)
            if i <= 2:
                g += up / 2; l += dn / 2
            else:
                g = (g * 1 + up) / 2; l = (l * 1 + dn) / 2
            if i >= 2:
                rsi2[i] = 100 if l == 0 else 100 - 100 / (1 + g / l)
        rsi14 = [None] * n                                     # RSI(14), Wilder - as trader-scanner's "oversold"
        g = l = 0.0
        for i in range(1, n):
            ch = C[i] - C[i - 1]
            up, dn = max(ch, 0), max(-ch, 0)
            if i <= 14:
                g += up / 14; l += dn / 14
            else:
                g = (g * 13 + up) / 14; l = (l * 13 + dn) / 14
            if i >= 14:
                rsi14[i] = 100 if l == 0 else 100 - 100 / (1 + g / l)
        tr = [0.0] + [max(H[i], C[i - 1]) - min(L[i], C[i - 1]) for i in range(1, n)]
        downs = 0
        for i in range(60, n):
            pc = C[i - 1]
            if not (0.7 < C[i] / pc < 1.4) or C[i] < 2 or V[i] <= 0:
                downs = 0
                continue
            downs = downs + 1 if C[i] < pc else 0
            vol20 = sum(V[i - 20:i]) / 20
            f = (
                C[i] / pc - 1,                                 # 0 ret
                O[i] / pc - 1,                                 # 1 gap
                C[i] > O[i],                                   # 2 closed up from open
                C[i] >= H[i] * 0.995,                          # 3 near high
                C[i] <= L[i] * 1.005,                          # 4 near low
                C[i] > max(C[i - 10:i]),                       # 5 10-day high
                C[i] > max(C[i - 20:i]),                       # 6 20-day high
                C[i] > max(C[i - 55:i]),                       # 7 55-day high
                i >= 252 and C[i] >= max(C[i - 252:i]),        # 8 52-week high
                rsi2[i],                                       # 9 RSI2
                downs,                                         # 10 down closes in a row
                V[i] / vol20 if vol20 else 0,                  # 11 volume ratio
                sma(C, 5, i),                                  # 12 ma5 (for the exit)
                C[i] / sma(C, 20, i) - 1,                      # 13 distance to ma20
                pc > sma(C, 50, i - 1),                        # 14 rising (yesterday above 50d avg)
                i >= 200 and C[i] > sma(C, 200, i),            # 15 above 200d avg
                sum(C[j] * V[j] for j in range(i - 20, i)) / 20,  # 16 liquidity
                C[i - 1] < sma(C, 5, i - 1) and C[i - 2] < sma(C, 5, i - 2) and C[i] > sma(C, 5, i),  # 17 reclaims ma5
                rsi14[i],                                      # 18 RSI14
                rsi14[i - 1],                                  # 19 RSI14 yesterday
                C[i - 5] / C[i - 15] - 1 > 0.10 and max(C[i - 4:i + 1]) <= min(C[i - 4:i + 1]) * 1.05,  # 20 bull flag (scanner)
                C[i - 1] < sma(C, 20, i - 1) and C[i] > sma(C, 20, i),  # 21 reclaim ma20 (scanner)
                sum(tr[i - 13:i + 1]) / 14 / C[i],             # 22 ATR14 as a share of the price (trader-exit atr:K)
            )
            F[(ys, i)] = f
            by_date.setdefault(D[i], []).append((ys, i))
    tops, breadth = {}, {}
    for d, lst in by_date.items():
        lst.sort(key=lambda k: -F[k][16])
        top = lst[:300]
        tops[d] = top
        breadth[d] = sum(F[k][14] for k in top) / max(1, len(top))
    return F, tops, breadth


SIGNALS = {   # name: (condition on features, rank key - lower ranks first)
    "dip3": (lambda f: f[0] <= -0.03, lambda f: f[0]),
    "dip5": (lambda f: f[0] <= -0.05, lambda f: f[0]),
    "dip7": (lambda f: f[0] <= -0.07, lambda f: f[0]),
    "rsi2_low": (lambda f: f[9] is not None and f[9] < 5, lambda f: f[9]),
    "down3": (lambda f: f[10] >= 3, lambda f: f[0]),
    "down4": (lambda f: f[10] >= 4, lambda f: f[0]),
    "below_ma20": (lambda f: f[13] <= -0.05, lambda f: f[13]),
    "close_at_low": (lambda f: f[4] and f[0] <= -0.02, lambda f: f[0]),
    "gapdown_fill": (lambda f: f[1] <= -0.02 and f[2], lambda f: f[1]),
    "gapup_go": (lambda f: f[1] >= 0.02 and f[2], lambda f: -f[1]),
    "strong_close": (lambda f: f[0] >= 0.02 and f[3], lambda f: -f[0]),
    "brk10": (lambda f: f[5] and f[0] > 0, lambda f: -f[0]),
    "brk20": (lambda f: f[6] and f[0] > 0, lambda f: -f[0]),
    "brk55": (lambda f: f[7] and f[0] > 0, lambda f: -f[0]),
    "high52": (lambda f: f[8], lambda f: -f[0]),
    "vol_spike_up": (lambda f: f[11] >= 2 and f[0] >= 0.02, lambda f: -f[11]),
    "vol_spike_down": (lambda f: f[11] >= 2 and f[0] <= -0.03, lambda f: -f[11]),
    "reclaim_ma5": (lambda f: f[17], lambda f: f[0]),
}
SKILL_SIGNALS = {   # the built-in trader-scanner's daily setups, exactly as its SKILL.md defines them
    "sk_breakout_20d": (lambda f: f[6], lambda f: -f[0]),
    "sk_bull_flag": (lambda f: f[20], lambda f: -f[0]),
    "sk_reclaim_ma20": (lambda f: f[21], lambda f: -f[0]),
    "sk_oversold": (lambda f: f[18] is not None and f[18] < 30, lambda f: f[18]),
    "sk_oversold_bounce": (lambda f: f[19] is not None and f[19] < 30 and f[0] > 0, lambda f: f[19]),
}
FILTERS = {
    "none": lambda f, b: True,
    "rising": lambda f, b: f[14],
    "above200": lambda f, b: f[15],
    "market_ok": lambda f, b: b >= 0.5,
}


def cand_lists(F, tops):
    """Per signal, per date: up to 30 candidates (rank, sym, i), best first. Filters are applied in the sim."""
    out = {}
    for name, (cond, rk) in {**SIGNALS, **SKILL_SIGNALS}.items():
        per = {}
        for d, lst in tops.items():
            c = []
            for k in lst:
                f = F[k]
                try:
                    if cond(f):
                        c.append((rk(f), k[0], k[1]))
                except TypeError:
                    pass
            if c:
                c.sort()
                per[d] = c[:30]
        out[name] = per
    return out


def didx(ys):
    """date -> row index for one stock (cached per loaded data set)."""
    c = G.setdefault("_didx", {})
    if c.get("_data") is not G["data"]:
        c.clear(); c["_data"] = G["data"]
    if ys not in c:
        c[ys] = {x: k for k, x in enumerate(G["data"][ys][1])}
    return c[ys]


def regime_ok(O, C, i):
    """User rule 2 on daily candles: averages up (20 > 50, close above the 20), close above the last 8 closes, and
    today's move from the open bigger than its normal size (14-day average)."""
    if i < 50:
        return False
    m20, m50 = sum(C[i - 19:i + 1]) / 20, sum(C[i - 49:i + 1]) / 50
    if not (m20 > m50 and C[i] > m20 and C[i] > max(C[i - 8:i])):
        return False
    return C[i] / O[i] - 1 > sum(abs(C[k] / O[k] - 1) for k in range(i - 14, i)) / 14


def sim(v, record=False):
    """One version over all 10 years -> list of (exit_date, eur)."""
    data, F, breadth, cands, dates, mk = G["data"], G["F"], G["breadth"], G["cands"], G["dates"], G["mk"]
    sigs = v["sig"].split("+")
    filt = FILTERS[v["filt"]]
    slots, size = v["slots"], 1000 / v["slots"]
    fee = Y.EU_SPREAD if mk == "eu" else 0.0015
    pos, out = [], []
    for d in dates:
        keep = []
        for p in pos:                                          # exits
            tk, D, O, H, L, C, V = data[p["ys"]]
            i = didx(p["ys"]).get(d)                           # step by calendar date, not by row: a stock with no
            if i is None or i <= p["i"]:                       # bar that day (holiday, empty Yahoo bar) just waits
                keep.append(p)
                continue
            p["i"] = i
            ex = None
            if p["stop"] and O[i] <= p["stop"]:
                ex = O[i]
            elif p["stop"] and L[i] <= p["stop"]:
                ex = p["stop"]
            elif p["tgt"] and O[i] >= p["tgt"]:
                ex = O[i]
            elif p["tgt"] and H[i] >= p["tgt"]:
                ex = p["tgt"]
            elif v["ma5"] and C[i] > sum(C[i - 4:i + 1]) / 5:
                ex = C[i]
            elif i - p["i0"] >= v["hold"]:
                ex = C[i]
            if ex is None:
                keep.append(p)
            else:
                pnl = p["qty"] * ex * (1 - fee) - size - size * p["tax"]
                if record:
                    out.append({"stock": p["ys"], "bought": str(D[p["i0"]]), "buy_price": round(C[p["i0"]], 2),
                                "sold": str(d), "sell_price": round(ex, 2), "eur": round(pnl, 2)})
                else:
                    out.append((d, pnl))
        pos = keep
        if len(pos) >= slots:
            continue
        held = {p["ys"] for p in pos}
        if len(sigs) == 1:
            lst = cands[sigs[0]].get(d, [])
        else:                                                   # two signals on the same stock the same day
            a = cands[sigs[0]].get(d, [])
            b = {(x[1], x[2]) for x in cands[sigs[1]].get(d, [])}
            lst = [x for x in a if (x[1], x[2]) in b]
        b_ = breadth.get(d, 0)
        for r, ys, i in lst:
            if len(pos) >= slots:
                break
            if ys in held or not filt(F[(ys, i)], b_):
                continue
            tk, D, O, H, L, C, V = data[ys]
            if v.get("regime") and not regime_ok(O, C, i):       # user rule 2 (28 Dec 2026) on daily candles
                continue
            e = C[i] * (1 + fee)
            if isinstance(v["stop"], str):                      # trader-exit's atr:K stop
                st = e * (1 - float(v["stop"][3:]) * F[(ys, i)][22])
            else:
                st = e * (1 - v["stop"]) if v["stop"] else None
            tax = Y.code_tax(tk) if mk == "eu" else 0.0
            if v.get("costcap") and st and (2 * (fee + 0.0005) + tax) * e > v["costcap"] * (e - st):   # user rule 1
                continue
            tg = (e + v["tr"] * (e - st)) if (st and v["tr"]) else (e * (1 + 0.05 * v["tr"]) if v["tr"] else None)
            pos.append({"ys": ys, "i": i, "i0": i, "stop": st, "tgt": tg, "qty": size / e,
                        "tax": Y.code_tax(tk) if mk == "eu" else 0.0})
            held.add(ys)
    if record:                                                  # still open: marked at the last close, sell costs included
        for p in pos:
            tk, D, O, H, L_, C, V = data[p["ys"]]
            j = min(p["i"], len(C) - 1)
            out.append({"stock": p["ys"], "bought": str(D[p["i0"]]), "buy_price": round(C[p["i0"]], 2), "open": True,
                        "last_close": round(C[j], 2), "stop": round(p["stop"], 2) if p["stop"] else None,
                        "target": round(p["tgt"], 2) if p["tgt"] else None,
                        "eur": round(p["qty"] * C[j] * (1 - fee) - size - size * p["tax"], 2)})
    return out


def summary(pn):
    m = {}
    for d, p in pn:
        k = d.strftime("%Y-%m")
        m[k] = m.get(k, 0) + p
    y = {}
    for k, p in m.items():
        y[k[:4]] = y.get(k[:4], 0) + p
    return {"years": {k: round(p, 1) for k, p in sorted(y.items())}, "months": {k: round(p, 1) for k, p in sorted(m.items())},
            "trades": len(pn)}


def period(s, y0, y1):
    ms = {k: p for k, p in s["months"].items() if y0 <= int(k[:4]) <= y1}
    ys = [s["years"].get(str(y), 0) for y in range(y0, y1 + 1)]
    return {"eur": round(sum(ms.values()), 1), "months_up": sum(p > 0 for p in ms.values()), "months": len(ms),
            "years_up": sum(p > 0 for p in ys)}


def _work(v):
    try:
        return json.dumps(v, sort_keys=True), summary(sim(v))
    except Exception as ex:  # noqa: BLE001
        return json.dumps(v, sort_keys=True), {"error": str(ex)[:120]}


def grid(phase, prev=None):
    P = itertools.product
    if phase == 1:
        return [dict(sig=s, filt=f, stop=st, tr=tr, hold=h, ma5=m, slots=sl)
                for s, f, st, tr, h, m, sl in P(SIGNALS, FILTERS, [0.03, 0.05, 0.08, 0.12, 0], [0, 1.5, 2, 3, 4],
                                                [2, 5, 10, 20], [False, True], [1, 3])]
    if phase == 3:   # built-in skills: scanner setups x every stop incl. trader-exit's ATR stops and 1R/1.5R/2R targets
        sk = [dict(sig=sg, filt=f, stop=st, tr=tr, hold=h, ma5=m, slots=sl)
              for sg, f, st, tr, h, m, sl in P(SKILL_SIGNALS, FILTERS, [0.03, 0.05, 0.08, 0.12, 0, "atr1.5", "atr2", "atr3"],
                                               [0, 1, 1.5, 2, 3, 4], [2, 5, 10, 20], [False, True], [1, 3])]
        at = [dict(sig=sg, filt=f, stop=st, tr=tr, hold=h, ma5=m, slots=sl)
              for sg, f, st, tr, h, m, sl in P(SIGNALS, FILTERS, ["atr1.5", "atr2", "atr3"], [1, 2, 4], [2, 5, 10, 20],
                                               [False, True], [1, 3])]
        return sk + at
    # phase 2: two-signal combos of the 8 signal families that passed most often, with each family's best exits
    fam = {}
    for k, s in (prev or {}).items():
        if s.get("passed"):
            v = json.loads(k)
            if "+" not in v["sig"]:
                fam[v["sig"]] = fam.get(v["sig"], 0) + 1
    best = [s for s, _ in sorted(fam.items(), key=lambda x: -x[1])[:8]]
    return [dict(sig=a + "+" + b, filt=f, stop=st, tr=tr, hold=h, ma5=m, slots=sl)
            for a, b in itertools.permutations(best, 2)
            for f, st, tr, h, m, sl in P(FILTERS, [0.05, 0.08, 0.12, 0], [0, 2, 4], [5, 10, 20], [False, True], [1, 3])]


def passes(s):
    if "error" in s or s["trades"] < 40:
        return False
    a, b = period(s, *LEARN), period(s, *CHECK)
    return (a["eur"] > 0 and a["months_up"] / max(1, a["months"]) >= 0.55 and b["eur"] > 0 and b["years_up"] >= 2)


def run(mk, phase):
    out_p = os.path.join(ROOT, "trader", f"night_lab_{mk}.json")
    res = json.load(open(out_p)) if os.path.exists(out_p) else {}
    t0 = time.time()
    data = load(mk)
    F, tops, breadth = features(data)
    dates = sorted(tops)
    G.update(data=data, F=F, breadth=breadth, cands=cand_lists(F, tops), dates=dates, mk=mk)
    print(mk, "stocks", len(data), "days", len(dates), f"ready in {time.time() - t0:.0f}s", flush=True)
    todo = [v for v in grid(phase, res) if json.dumps(v, sort_keys=True) not in res]
    print("versions to run", len(todo), flush=True)
    n = 0
    with mp.Pool(4) as pool:
        for k, s in pool.imap_unordered(_work, todo, chunksize=20):
            s["passed"] = passes(s)
            if not s["passed"]:
                s.pop("months", None)                          # keep the file small; years are enough for failures
            res[k] = s
            n += 1
            if n % 1000 == 0:
                json.dump(res, open(out_p, "w"))
                print(f"{n}/{len(todo)} done, {sum(1 for x in res.values() if x.get('passed'))} passed so far "
                      f"({time.time() - t0:.0f}s)", flush=True)
    json.dump(res, open(out_p, "w"))
    print(f"{mk} phase {phase} done: {len(res)} versions, {sum(1 for x in res.values() if x.get('passed'))} passed", flush=True)


def report():
    lines = ["# Night lab - every version, no hindsight", "",
             "LEARN 2017-21 (money + >=55% months up) -> CHECK 2022-24 (money, >=2 of 3 years up) -> TEST 2025-26.", ""]
    allfin = {}
    for mk in ("eu", "us"):
        p = os.path.join(ROOT, "trader", f"night_lab_{mk}.json")
        if not os.path.exists(p):
            continue
        res = json.load(open(p))
        passed = [(k, s) for k, s in res.items() if s.get("passed")]
        tests = sorted(period(s, *TEST)["eur"] for _, s in passed)
        won = sum(t > 0 for t in tests)
        lines += [f"## {mk.upper()}: {len(res)} versions tried, {len(passed)} passed learn+check",
                  f"Of ALL {len(passed)} that passed: {won} made money in 2025-26 ({100 * won / max(1, len(tests)):.0f}%), "
                  f"median 2025-26 result EUR {tests[len(tests) // 2] if tests else 0:+.0f}.", ""]
        # finalists: chosen on learn+check only (months-up share, then money), max 2 per signal family
        def key(ks):
            s = ks[1]
            a, b = period(s, *LEARN), period(s, *CHECK)
            return ((a["months_up"] + b["months_up"]) / max(1, a["months"] + b["months"]), a["eur"] + b["eur"])
        fams, fin = {}, []
        for k, s in sorted(passed, key=key, reverse=True):
            fam = json.loads(k)["sig"]
            if fams.get(fam, 0) >= 2:
                continue
            fams[fam] = fams.get(fam, 0) + 1
            fin.append((k, s))
            if len(fin) >= 12:
                break
        lines += ["| Signal | Filter | Stop | Target | Hold | MA5 exit | Slots | Learn 17-21 | Check 22-24 | **Test 25-26** | Test months up |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for k, s in fin:
            v = json.loads(k)
            a, b, t = period(s, *LEARN), period(s, *CHECK), period(s, *TEST)
            lines.append(f"| {v['sig']} | {v['filt']} | {v['stop'] if isinstance(v['stop'], str) else format(v['stop'], '.0%')} | {v['tr'] or '-'} | {v['hold']}d | {'yes' if v['ma5'] else '-'} | {v['slots']} "
                         f"| {a['eur']:+.0f} | {b['eur']:+.0f} | **{t['eur']:+.0f}** | {t['months_up']}/{t['months']} |")
            allfin[mk + ": " + k] = s
        lines.append("")
    open(os.path.join(ROOT, "trader", "night_lab.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    if sys.argv[1] == "run":
        run(sys.argv[2], int(sys.argv[3]) if len(sys.argv) > 3 else 1)
    else:
        report()
