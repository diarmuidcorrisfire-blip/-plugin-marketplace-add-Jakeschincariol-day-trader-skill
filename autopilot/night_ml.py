#!/usr/bin/env python3
"""Machine-learning day bots (a different method from fixed rules). User, Wed 23 Dec 2026: "learn different methods".

A model reads each stock-day's numbers (day's move, gap, RSI, volume, distance to averages, breakouts, ATR ...) and
learns from 2017-2021 ONLY which ones tended to rise over the next 5 days (after costs). It then scores every day of
2022-2026 that it never saw. The bot buys the top-scored stocks at the close, with the same exits as the night lab.
  LEARN 2017-21: the model is trained here, so results in these years are flattering - not used to choose.
  CHECK 2022-24: exits/threshold are chosen here (the model has never seen these years).
  TEST  2025-26: run once for the chosen versions.
Models: logistic regression (simple) and gradient boosting (trees).

  python3 autopilot/night_ml.py eu|us
"""
import datetime as dt
import itertools
import json
import multiprocessing as mp
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import night_lab as L  # noqa: E402

import numpy as np  # noqa: E402
from sklearn.ensemble import HistGradientBoostingClassifier  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.preprocessing import StandardScaler  # noqa: E402

NUM = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 14, 15, 17, 18, 19, 20, 21, 22]


def vec(f):
    return [(-1 if f[k] is None else float(f[k])) for k in NUM]


def main(mk):
    data = L.load(mk)
    F, tops, breadth = L.features(data)
    dates = sorted(tops)
    fee = 0.0003 if mk == "eu" else 0.0015
    X, y, keys, dts = [], [], [], []
    for d in dates:
        for ys, i in tops[d]:
            C = data[ys][5]
            if i + 5 >= len(C):
                continue
            X.append(vec(F[(ys, i)]) + [breadth[d]])
            y.append(1 if C[i + 5] / C[i] - 1 > 2 * fee + 0.005 else 0)
            keys.append((ys, i)); dts.append(d)
    X, y = np.array(X), np.array(y)
    tr = np.array([d.year <= 2021 for d in dts])
    print(mk, "stock-days", len(y), "training", int(tr.sum()), flush=True)
    models = {
        "ml_logistic": (StandardScaler().fit(X[tr]), LogisticRegression(max_iter=500, C=0.5)),
        "ml_trees": (None, HistGradientBoostingClassifier(max_iter=200, learning_rate=0.05, max_leaf_nodes=31,
                                                          min_samples_leaf=200, random_state=1)),
    }
    cands = {}
    for name, (sc, m) in models.items():
        Xt = sc.transform(X) if sc else X
        m.fit(Xt[tr], y[tr])
        pr = m.predict_proba(Xt)[:, 1]
        per = {}
        for (ys, i), d, p in zip(keys, dts, pr):
            per.setdefault(d, []).append((-p, ys, i))
        for d in per:
            per[d].sort()
        for q in (0.55, 0.6, 0.65):                     # only buy when the model's score is at least q
            cands[f"{name}_{q}"] = {d: [x for x in lst if -x[0] >= q][:30] for d, lst in per.items()}
        print(name, "trained", flush=True)
    L.G.update(data=data, F=F, breadth=breadth, cands=cands, dates=dates, mk=mk)
    g = [dict(sig=s, filt=f, stop=st, tr=t, hold=h, ma5=m5, slots=sl)
         for s, f, st, t, h, m5, sl in itertools.product(cands, L.FILTERS, [0.03, 0.05, 0.08, 0, "atr2"], [0, 1.5, 2, 4],
                                                         [2, 5, 10], [False, True], [1, 3])]
    with mp.Pool(4) as pool:
        res = dict(pool.imap_unordered(L._work, g, chunksize=10))
    rows = []
    for k, s in res.items():
        if "error" in s or s["trades"] < 40:
            continue
        b = L.period(s, *L.CHECK)
        if b["eur"] > 0 and b["years_up"] >= 2:
            rows.append((b["months_up"] / max(1, b["months"]), b["eur"], k, s))
    rows.sort(reverse=True)
    tests = sorted(L.period(s, *L.TEST)["eur"] for *_, s in rows)
    out = {"tried": len(g), "passed_check": len(rows),
           "passed_won_test": sum(t > 0 for t in tests), "median_test": tests[len(tests) // 2] if tests else None,
           "finalists": []}
    seen = {}
    for share, eur, k, s in rows:
        sig = json.loads(k)["sig"].rsplit("_", 1)[0]
        if seen.get(sig, 0) >= 3:
            continue
        seen[sig] = seen.get(sig, 0) + 1
        out["finalists"].append({"version": json.loads(k), "years": s["years"], "check": L.period(s, *L.CHECK),
                                 "test": L.period(s, *L.TEST)})
    json.dump(out, open(os.path.join(L.ROOT, "trader", f"night_ml_{mk}.json"), "w"), indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "finalists"}), flush=True)
    for f in out["finalists"]:
        print(f["version"], "check", f["check"]["eur"], "TEST", f["test"]["eur"], f["test"]["months_up"], "/", f["test"]["months"], flush=True)


if __name__ == "__main__":
    main(sys.argv[1])
