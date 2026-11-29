#!/usr/bin/env python3
"""Overnight research for the next trading day (both pots: EUR 72 week challenge, EUR 1,000 trade).

Uses the plugin's skills end to end and writes one report plus a focus list the autopilot prefers:
  1. Time Machine method / backtest: the live opening-range breakout rule replayed on each stock's
     own last 60 days of 5-minute bars (EU and US universes, fees included). Which stocks has the
     setup actually worked on lately?
  2. Chart Scanner (trader-scanner): daily-bar setups (20-day breakout, bull flag, reclaimed the
     20-day average, oversold bounce) for the US universe.
  3. News Monitor (trader-news, via news_gate.py): stocks with earnings / legal / risk news are avoided.
  4. Pelosi Tracker (trader-pelosi): new congressional trades in our stocks (a flag, not a reason).
  5. Swing check: European stocks close to the dip-buy signal (RSI(3) near 15, above the 200-day avg).
Focus list = stocks where the breakout made money over the 60 days (>= 4 trades), plus scanner
setups, minus anything in trader/avoid.json. The autopilot ranks focus stocks first; every entry
still needs its own live breakout and a positive replay check.
  python3 autopilot/overnight.py   -> trader/overnight_<date>.json, trader/focus.json
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import backtest as B  # noqa: E402
import swing_paper as sp  # noqa: E402

ROOT = B.ROOT
LIVE = {"EU": ("09:05", "09:30", "15:30"), "US": ("09:30", "09:45", "14:30")}


def per_stock():
    out = {}
    for name, mk in B.MARKETS.items():
        tz = ZoneInfo(mk["tz"])
        uni = json.load(open(os.path.join(ROOT, mk["universe"])))
        a, b, e = (B.t(x) for x in LIVE[name])
        for ysym in uni:
            rows = B.bars60(ysym)
            if not rows:
                continue
            days = B.by_day(rows, tz)
            best = None
            for tr in (1.0, 1.5, 2.0):
                trades = B.simulate(mk, {ysym: days}, a, b, e, tr, "mid", risk_eur=10, budget_eur=1000)
                s = B.summary(trades)
                if s.get("trades") and (best is None or s["total_eur"] > best["total_eur"]):
                    best = {**s, "target_r": tr, "last": trades[-3:]}
            if best:
                out[ysym] = {"market": name, **best}
            time.sleep(0.15)
    return out


def scanner(us_syms):
    try:
        r = subprocess.run([sys.executable, "-W", "ignore", os.path.join(ROOT, "skills", "trader-scanner", "scan.py"), "daily",
                            "--symbols", ",".join(us_syms), "--json", "--no-write", "--quiet"],
                           capture_output=True, text=True, timeout=600, cwd=ROOT)
        return json.loads(r.stdout) if r.stdout.strip().startswith(("{", "[")) else {"error": (r.stderr or r.stdout)[-400:]}
    except Exception as e:
        return {"error": str(e)[:300]}


def pelosi(syms):
    try:
        r = subprocess.run([sys.executable, "-W", "ignore", os.path.join(ROOT, "skills", "trader-pelosi", "ptr.py"), "new", "--json", "--dry-run", "--read",
                            "--since", (dt.date.today() - dt.timedelta(days=10)).isoformat(), "--tickers", *[x.split(".")[0] for x in syms]], capture_output=True, text=True, timeout=600, cwd=ROOT)
        txt = r.stdout
        return {"hits_in_our_stocks": sorted({s for s in syms if f'"{s.split(".")[0]}"' in txt}), "ok": r.returncode == 0,
                "note": (r.stderr or "")[-200:]}
    except Exception as e:
        return {"error": str(e)[:300]}


def swing_watch():
    uni = json.load(open(os.path.join(ROOT, "autopilot", "eu_universe.json")))
    near = []
    for s in uni:
        rows = sp.daily(s)
        if rows and len(rows) > 205:
            c = [x[1] for x in rows]
            r = sp.rsi_last(c[-60:])
            if r is not None and c[-1] > sum(c[-200:]) / 200:
                near.append((round(r, 1), s))
    near.sort()
    return near[:8]


def main():
    today = dt.date.today()
    subprocess.run([sys.executable, "-W", "ignore", os.path.join(ROOT, "autopilot", "news_gate.py")], cwd=ROOT, timeout=600)
    avoid = set(json.load(open(os.path.join(ROOT, "trader", "avoid.json"))).get("avoid", []))
    ps = per_stock()
    us = list(json.load(open(os.path.join(ROOT, "autopilot", "us_universe.json"))))
    sc = scanner(us)
    pe = pelosi(list(ps))
    sw = swing_watch()
    hits = sc.get("hits", []) if isinstance(sc, dict) else []
    scan_syms = {h.get("symbol") or h.get("ticker") for h in hits}
    good = sorted([(v["total_eur"], s) for s, v in ps.items() if v["trades"] >= 4 and v["total_eur"] > 0 and s not in avoid], reverse=True)
    focus = [s for _, s in good] + sorted(s for s in scan_syms if s and s in ps and s not in avoid and s not in {x for _, x in good})
    rep = {"generated": dt.datetime.now(ZoneInfo("Europe/Berlin")).isoformat(timespec="minutes"),
           "for_day": (today + dt.timedelta(days=1)).isoformat() if dt.datetime.now().hour >= 12 else today.isoformat(),
           "avoid_news": sorted(avoid),
           "breakout_60d_by_stock": dict(sorted(ps.items(), key=lambda kv: -kv[1]["total_eur"])),
           "summary_breakout": {m: {"stocks": sum(1 for v in ps.values() if v["market"] == m),
                                    "profitable": sum(1 for v in ps.values() if v["market"] == m and v["total_eur"] > 0)} for m in ("EU", "US")},
           "scanner": {"hits": hits[:30]} if hits else sc, "pelosi": pe, "swing_near_signal_rsi3": sw, "focus": focus}
    json.dump(rep, open(os.path.join(ROOT, "trader", f"overnight_{today.isoformat()}.json"), "w"), indent=1, default=str)
    json.dump({"date": rep["for_day"], "focus": focus}, open(os.path.join(ROOT, "trader", "focus.json"), "w"), indent=1)
    print(json.dumps({"focus": focus, "avoid": sorted(avoid), "summary": rep["summary_breakout"], "swing_near": sw,
                      "scanner_hits": [(h.get("symbol"), h.get("setup") or h.get("setups")) for h in hits[:15]], "pelosi": pe}, default=str))
    for s, v in list(rep["breakout_60d_by_stock"].items())[:12]:
        print(s, v["market"], v["trades"], v["win_rate"], v["total_eur"], v["target_r"])


if __name__ == "__main__":
    main()
