#!/usr/bin/env python3
"""Pretend books for the gold and Asia bots (user, Sun 27 Dec 2026). PRETEND money only - never sends an order.
Rules are FIXED from autopilot/gold_asia_lab.py (chosen 2017-2024, checked 2025, tested once on 2026):
  Bot Asia (rotation) : each month end hold the ONE Asia fund with the best 12-month return (if it is up)   2026 test +146 before tax
  Bot Asia (Nikkei dip): buy XDJP Nikkei 225 after a 1%+ down day, sell after 20 trading days               2026 test +278 before tax
  Bot Gold (watch)    : hold Xetra-Gold next month if it is up over 12 months - FAILED the 2026 test (-222)
EUR 1,000 each from START, marked daily. Irish tax shown: ETFs 38% exit tax on each gain (no loss relief);
Xetra-Gold is an ETC -> CGT 33%.   python3 autopilot/gold_asia_paper.py -> trader/gold_asia_paper.json"""
import datetime as dt
import json
import os
import sys

TODAY = dt.date.today()
os.environ.setdefault("YR_CACHE", f"/tmp/goldasia_cache/{TODAY.isoformat()}")
os.makedirs(os.environ["YR_CACHE"], exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import gold_asia_lab as L  # noqa: E402

START = dt.date(2026, 12, 28)
BOTS = {"Bot Asia (rotation)": ({"fam": "rot", "lb": 252, "k": 1, "filt": "none", "regime": True}, "asia", 0.38),
        "Bot Asia (Nikkei dip)": ({"fam": "dip", "d": 0.01, "hold": 20, "filt": "none", "ins": "XDJP.DE", "regime": True}, "asia", 0.38),
        "Bot Gold (watch - failed 2026 test)": ({"fam": "absmom", "lb": 252, "filt": "none", "ins": "4GLD.DE", "regime": True}, "gold", 0.33)}


def main():
    A = {k: L.series(k) for k in L.ASIA}
    G = {k: L.series(k) for k in L.GOLD}
    out = {"start": START.isoformat(), "updated": TODAY.isoformat(), "bots": {}}
    for name, (v, kind, tax) in BOTS.items():
        if v["fam"] == "rot":
            pnl, _ = L.run_rotation(A, v, L.COST[kind])
        else:
            pnl, _ = L.run_single((A if kind == "asia" else G)[v["ins"]], v, L.COST[kind])
        closed = [(d, p) for d, p in L.CLOSED if d >= START]
        tot = round(sum(p for d, p in pnl.items() if d >= START), 2)
        out["bots"][name] = {"rules": v, "total_eur": tot, "closed_trades": len(closed),
                             "won": sum(p > 0 for _, p in closed),
                             "tax_if_sold_eur": round(tax * sum(p for _, p in closed if p > 0), 2),
                             "equity_eur": round(1000 + tot, 2)}
    json.dump(out, open(os.path.join(L.ROOT, "trader", "gold_asia_paper.json"), "w"), indent=1)
    print(json.dumps({k: v["total_eur"] for k, v in out["bots"].items()}))


if __name__ == "__main__":
    main()
