#!/usr/bin/env python3
"""Bot D pretend book on its NEW rule (user, Sun 27 Dec 2026: "Fix it" -> switch Bot D to round 5's
"leader on a red day"). PRETEND money only: this file never sends an order. Never NVDA.

Rule (fixed, chosen on Jan-Jun 2025, checked Jul-Dec 2025, tested once on 2026 = +340 EUR):
  when 70%+ of the wider-EU universe is below yesterday's close at an hourly close (11:00-13:00),
  buy the uptrend stock that is up 1%+ on the day (the strongest); stop -3%, target 3x the stop,
  else sell at the close after 10 days. EUR 1,000, one trade at a time, EU spread + buy taxes.

Each run replays the rule from START on fresh hourly prices (same code as the test), so nothing is
tuned on live results.   python3 autopilot/botD_red.py   -> trader/botD_red_state.json
"""
import datetime as dt
import json
import os
import sys

TODAY = dt.date.today()
os.environ.setdefault("YR_CACHE", f"/tmp/botD_cache/{TODAY.isoformat()}")
os.makedirs(os.environ["YR_CACHE"], exist_ok=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import year_replay as Y  # noqa: E402
import year_tune2 as T2  # noqa: E402
import team_paper as TP  # noqa: E402

START = dt.date(2026, 12, 28)
STATE = os.path.join(Y.ROOT, "trader", "botD_red_state.json")


def run():
    wide = TP.hourly_syms("autopilot/eu_universe.json", "Europe/Berlin")
    pn = T2.day_sim2(wide, TP.D5_FIX, START, TODAY)
    out = {"bot": "Bot D (leader on a red day)", "rules": TP.D5_FIX, "start": START.isoformat(),
           "updated": TODAY.isoformat(), **TP.summarise(pn),
           "note": "the last trade may still be open; it is marked at the latest hourly close"}
    out["equity_eur"] = round(1000 + out["total_eur"], 2)
    json.dump(out, open(STATE, "w"), indent=1)
    print(json.dumps({k: out[k] for k in ("trades", "won", "total_eur", "equity_eur")}))


if __name__ == "__main__":
    run()
