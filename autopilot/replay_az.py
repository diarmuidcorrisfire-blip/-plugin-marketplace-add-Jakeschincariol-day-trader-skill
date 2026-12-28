#!/usr/bin/env python3
"""Every A-Z bot as if it had run with EUR 1,000 since 1 Jan 2017 (user, Mon 28 Dec 2026: "let's pretend all bots have
been running with 1000 euro since 2017 and it's the current day; figure out how much money each bot has made").
Pretend maths only. Each bot's CURRENT rules, EUR 1,000 per trade (not compounded), costs in, Irish tax left out.
Sources: team_paper.run(2017-01-01) (A-H, N, W), year_all.md fixed rows (U, I, J), year_tune.json round 2 (O),
lab_team_rules.json (L, average of its 6 rules), new_lab.json (M, R, S), gold_asia_lab.json (P, Q, V),
night_tests.json (T, X, Y), fresh fund prices (K). Hourly bots (A-E, T, X, Y) only have Dec 2024 onwards: Yahoo keeps
2 years of hourly prices. Z = each year back the 3 bots that did best the year before.
HONESTY: most rules were CHOSEN using 2017-2025, which flatters those years. 2026 is the only clean test year.
  python3 autopilot/replay_az.py <team_years.json>  -> trader/replay_az.json + trader/replay_az.md
"""
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gold_asia_lab as GA  # noqa: E402
from alphabet import TITLES  # noqa: E402

ROOT = GA.ROOT
YRS = [str(y) for y in range(2017, 2027)]


def ld(p):
    return json.load(open(os.path.join(ROOT, p)))


def main(team_years_path):
    Y = {}
    t = json.load(open(team_years_path))
    for L, k in {"A": "Bot A (day breakout)", "B": "Bot B (pullback, watch)", "C": "Bot C (hold for a bigger win)",
                 "D": "Bot D (leader on a red day)", "E": "Bot E (dip, watch)", "F": "Bot F", "G": "Bot G",
                 "H": "Bot H", "N": "Bot G2", "W": "Swing"}.items():
        Y[L] = t[k]
    for L, row in {"U": [None, -125, 22, 1409, 1093, -371, 129, 875, 677, 360],
                   "I": [None, -99, 96, 176, 371, -233, 264, 265, 515, 39],
                   "J": [59, 82, 185, 297, 211, -127, 269, 624, 283, -54]}.items():
        Y[L] = {y: v for y, v in zip(YRS, row) if v is not None}
    tu = ld("trader/year_tune.json")["Bot F German ETF overnight (round 2)"]
    Y["O"] = {str(k): v for k, v in tu["years_eur"].items()}
    Y["O"]["2026"] = tu["test_2026_eur"]
    rules = ld("trader/lab_team_rules.json")
    Y["L"] = {y: round(sum(r["years"].get(y, 0) for r in rules) / len(rules), 1) for y in YRS}
    nl = ld("trader/new_lab.json")
    for L, f in (("M", "markets"), ("S", "sectors"), ("R", "reversal")):
        c = nl[f]["chosen"]
        Y[L] = {**{str(k): v for k, v in c["train"]["years"].items()}, "2025": c["check"], "2026": c["test"]["eur"]}
    ga = ld("trader/gold_asia_lab.json")
    for L, f in (("P", "asia_rotation"), ("Q", "asia_single"), ("V", "gold")):
        c = ga[f]["chosen"]
        Y[L] = {**{str(k): v for k, v in c["train"]["years"].items()}, "2025": c["check"], "2026": c["test"]["eur"]}
    nt = ld("trader/night_tests.json")["final"]
    for L, w in {"T": {"sig": "gap_go", "tr": 4.0, "stop": 0.05, "hold": 3, "trend": True, "early": True, "liq": 300},
                 "Y": {"sig": "strong_close", "tr": 4.0, "stop": 0.02, "hold": 10, "trend": True, "early": False, "liq": 300},
                 "X": {"sig": "breakout", "tr": 1.5, "stop": 0.03, "hold": 10, "trend": False, "early": True, "liq": 300}}.items():
        r = nt[json.dumps(w, sort_keys=True)]
        Y[L] = {"2025": round(r["h1"] + r["h2"], 1), "2026": r["test_2026_eur"]}
    # K: the safest long-term options - world index fund held, and a short euro government bond fund
    for L, sym in (("K", "XDWD.DE"), ("K2", "DBXP.DE")):
        pnl, _ = GA.run_single(GA.series(sym), {"fam": "always"}, 0.001)
        Y[L] = {y: round(sum(v for d, v in pnl.items() if str(d.year) == y), 1) for y in YRS}
    # Z: each year, back the 3 letters that made the most the year before (EUR 333 each)
    Y["Z"] = {}
    for i, y in enumerate(YRS[1:], 1):
        prev = sorted(((v.get(YRS[i - 1]), L) for L, v in Y.items() if L not in ("Z", "K", "K2") and v.get(YRS[i - 1]) is not None
                       and v.get(y) is not None), reverse=True)[:3]
        if len(prev) == 3:
            Y["Z"][y] = round(sum(Y[L][y] for _, L in prev) / 3, 1)
    out = {}
    for L, v in Y.items():
        v = {y: round(float(v[y]), 1) for y in YRS if y in v and v[y] is not None}
        out[L] = {"years": v, "total": round(sum(v.values()), 1), "y2026": v.get("2026"),
                  "years_up": sum(x > 0 for x in v.values()), "years_run": len(v)}
    json.dump(out, open(os.path.join(ROOT, "trader", "replay_az.json"), "w"), indent=1)
    rows = sorted(out.items(), key=lambda kv: -kv[1]["total"])
    md = ["# Every bot since 2017 with EUR 1,000 (pretend replay, Mon 28 Dec 2026)", "",
          "Current rules, EUR 1,000 per trade (not compounded), costs in, Irish tax left out. Blank = no data that year",
          "(hourly bots only have Dec 2024 on). **Most rules were chosen on 2017-2025, which flatters those years - 2026 is",
          "the only clean test.** Code: autopilot/replay_az.py.", "",
          "| Bot | " + " | ".join(YRS) + " | Total | 2026 (clean test) | Years up |", "|---|" + "---|" * (len(YRS) + 3)]
    for L, r in rows:
        name = TITLES.get(L, "K option 2 - Safe Saver: short euro government bond fund").split(" - ")[0] if L != "K2" else "Safe Saver (bonds)"
        cells = [f"{r['years'][y]:+.0f}" if y in r["years"] else "" for y in YRS]
        md.append(f"| **{L}** {name} | " + " | ".join(cells) + f" | **{r['total']:+.0f}** | {r['y2026']:+.0f} | {r['years_up']}/{r['years_run']} |")
    open(os.path.join(ROOT, "trader", "replay_az.md"), "w").write("\n".join(md) + "\n")
    for L, r in rows:
        print(L, r["total"], r["y2026"], f"{r['years_up']}/{r['years_run']}", r["years"])


if __name__ == "__main__":
    main(sys.argv[1])
