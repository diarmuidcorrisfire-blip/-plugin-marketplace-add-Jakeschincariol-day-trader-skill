#!/usr/bin/env python3
"""Every bot, every year 2017-2026 (user, Wed 23 Dec 2026: "research every single year since 2017 and use the
bots every year ... don't be biased with results, use genuine tactics").

For each bot two versions: ORIGINAL (the rules it ran with in Dec 2026) and FIXED (chosen in year_tune /
year_tune2). Same simulation code as those tests, EUR 1,000 per bot, after fees. Years where a bot's data does
not exist are left blank (day bots A-E: intraday prices only exist from Dec 2024, so 2025-2026 only).
Note: FIXED versions were chosen on 2017-2025, so their earlier years flatter them; ORIGINAL versions were
designed before these tests (Nov-Dec 2026), mostly on 2016-2026 data, so they are not clean either.

  python3 autopilot/year_all.py   -> trader/year_all.json, trader/year_all.md
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import year_tune as T  # noqa: E402
import year_tune2 as T2  # noqa: E402

A, Z = dt.date(2017, 1, 1), dt.date(2026, 12, 22)
RUNS = {}


def capture(name, variants, run, **kw):
    RUNS[name] = run
    return None


def years(pn):
    return {y: round(v, 2) for y, v in sorted(T.by_year(pn).items()) if 2017 <= y <= 2026}


def main():
    T.pick = capture
    T2.pick2 = capture
    for f in (T.tune_cfd, T.tune_f, T.tune_swing, lambda: T.tune_momentum("US"), lambda: T.tune_momentum("EU"), T.tune_j):
        f()
    r1 = {k: RUNS[k] for k in list(RUNS)}
    RUNS.clear()
    for f in (T2.tune_g, T2.tune_f_trend):
        f()
    r2 = dict(RUNS)
    tuned = Y.load("trader/year_tune.json", {})
    out = {}

    def add(bot, version, run, v):
        out.setdefault(bot, {})[version] = {"rule": v, "years": years(run(v, A, Z))}
        print(bot, version, out[bot][version]["years"], flush=True)

    add("Momentum US", "original", r1["Momentum US"], dict(hold_n=10, top_n=200, look=(253, 22), regime=False))
    add("Momentum US", "fixed", r1["Momentum US"], tuned["Momentum US"]["chosen_fix"])
    add("Bot I (Momentum Europe)", "original", r1["Bot I (Momentum Europe)"], dict(hold_n=10, top_n=200, look=(253, 22), regime=False))
    add("Bot I (Momentum Europe)", "fixed", r1["Bot I (Momentum Europe)"], tuned["Bot I (Momentum Europe)"]["chosen_fix"])
    add("Bot J (earnings)", "original", r1["Bot J (earnings)"], dict(jump=0.05, hold=10, slots=10))
    add("Bot J (earnings)", "fixed", r1["Bot J (earnings)"], tuned["Bot J (earnings)"]["chosen_fix"])
    add("Swing", "original", r1["Swing"], dict(rsi=15, exit="ma3", hold=5, stop=0))
    add("Swing", "fixed", r1["Swing"], tuned["Swing"]["chosen_fix"])
    add("Bot G (gold/DAX)", "original", r1["Bot G (gold/DAX dips)"], dict(drop=0.03, tgt=0.02, stop=0.08, maxd=60, trend="off"))
    add("Bot G (gold/DAX)", "fixed", r2["Bot G (gold/DAX dips)"], tuned["Bot G (gold/DAX dips) (round 2)"]["chosen_fix"])
    add("Bot G2 (Nasdaq CFD)", "original", r1["Bot G2 (Nasdaq CFD)"], dict(drop=0.03, tgt=0.02, stop=0.06, maxd=30, both=True))
    add("Bot G2 (Nasdaq CFD)", "fixed", r1["Bot G2 (Nasdaq CFD)"], tuned["Bot G2 (Nasdaq CFD)"]["chosen_fix"])
    for bot in ("Bot F German ETF overnight", "Bot F US SPY overnight", "Bot F US QQQ overnight"):
        add(bot, "original", r1[bot], dict(filt="always", skip_fri=False))
        add(bot, "fixed", r2[bot], tuned[bot + " (round 2)"]["chosen_fix"])
    # Bot H: monthly 50/50 Nasdaq-100 fund + gold fund
    pa = {r[0]: r[4] for r in T.d10("EQQQ.DE")}
    pg = {r[0]: r[4] for r in T.d10("4GLD.DE")}
    days = [d for d in sorted(set(pa) & set(pg)) if A <= d <= Z]
    fm = [x for i, x in enumerate(days) if i == 0 or x.month != days[i - 1].month] + [days[-1]]
    hp = [(y, 1000 * (0.5 * (pa[y] / pa[x] - 1) + 0.5 * (pg[y] / pg[x] - 1) - 0.001)) for x, y in zip(fm, fm[1:]) if x != y]
    out["Bot H (Nasdaq + gold funds)"] = {"original": {"rule": "50/50 monthly", "years": years(hp)}}
    out["Bot H (Nasdaq + gold funds)"]["fixed"] = out["Bot H (Nasdaq + gold funds)"]["original"]
    # day bots: original (year_replay hourly) and fixed (year_tune day_sim), 2025-2026
    fxs = Y.fx_series()
    from zoneinfo import ZoneInfo
    Y.START = dt.date(2025, 1, 2)
    cfgs = {"Bot A": ("trader/big1000.json", {}), "Bot B": ("trader/botB_paper.json", {}),
            "Bot C": ("trader/botC_paper.json", {"nostop": True, "target_eur": 3.0}),
            "Bot D": ("trader/botD_paper.json", {}),
            "Bot E": ("trader/botE_paper.json", {"nostop": True, "target_eur": 0.15, "be_bars": 1})}
    for bot, (cfg, kw) in cfgs.items():
        b = Y.DayBot(bot, json.loads(json.dumps(Y.load(cfg))), **kw)
        b.run(fxs)
        pn = [(dt.date.fromisoformat(t["closed"][:10]), t["pnl_eur"]) for t in b.trades]
        pn += [(Z, o.get("open_pnl_eur", 0)) for o in b.open.values()]
        out.setdefault(bot, {})["original"] = {"rule": cfg, "years": years(pn)}
        print(bot, "original", out[bot]["original"]["years"], flush=True)
    groups = {"Bot A": ("autopilot/zerotax_universe.json", "Day bots A/B/C/E (German-Dutch breakout)"),
              "Bot D": ("autopilot/eu_universe.json", "Bot D (wider-EU breakout)")}
    cache = {}
    for bot in "ABCDE":
        u, key = groups["Bot D" if bot == "D" else "Bot A"]
        if u not in cache:
            tz = ZoneInfo("Europe/Berlin")
            syms = {ys: (tk, Y.Sym(ys, tz)) for ys, tk in Y.load(u, {}).items() if ys not in Y.NEVER and tk not in Y.NEVER}
            cache[u] = years(T.day_sim(syms, "EU", tuned[key]["chosen_fix"], dt.date(2025, 1, 2), Z, fxs))
        out[f"Bot {bot}"]["fixed"] = {"rule": tuned[key]["chosen_fix"], "years": cache[u]}
    json.dump(out, open(os.path.join(Y.ROOT, "trader/year_all.json"), "w"), indent=1, default=str)
    # markdown table
    yrs = list(range(2017, 2027))
    lines = ["# Every bot, every year (EUR 1,000 each, after fees)", "",
             "| Bot | Version | " + " | ".join(map(str, yrs)) + " | Total | Up years |",
             "|---|---|" + "---|" * (len(yrs) + 2)]
    for bot, vs in out.items():
        for ver in ("original", "fixed"):
            if ver not in vs or (ver == "fixed" and bot.startswith("Bot H")):
                continue
            y = vs[ver]["years"]
            cells = [f"{y[k]:+.0f}" if k in y else "" for k in yrs]
            lines.append(f"| {bot} | {ver} | " + " | ".join(cells) + f" | {sum(y.values()):+.0f} | {sum(v > 0 for v in y.values())}/{len(y)} |")
    for ver in ("original", "fixed"):
        tot = {k: sum(vs[ver]["years"].get(k, 0) for vs in out.values() if ver in vs) for k in yrs}
        lines.append(f"| **ALL BOTS** | {ver} | " + " | ".join(f"{tot[k]:+.0f}" for k in yrs) + f" | {sum(tot.values()):+.0f} | {sum(v > 0 for v in tot.values())}/10 |")
    open(os.path.join(Y.ROOT, "trader/year_all.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    main()
