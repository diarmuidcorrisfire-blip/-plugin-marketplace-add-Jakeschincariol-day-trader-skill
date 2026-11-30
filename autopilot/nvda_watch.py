#!/usr/bin/env python3
"""Nvidia watcher for the user's own NVDA shares (40.66 @ $167.67 average). Never trades.
Exits with one ALERT line the first time each event happens (each fires once):
  NVDA up 2% / 4% / 6% on the day; NVDA above $155 / $160 / $167.67 (the user's break-even) / $175 / $180 / $185.
State: trader/nvda_alerts.json.  python3 autopilot/nvda_watch.py
"""
import datetime as dt, json, os, sys, time, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
STATE = os.path.join(ROOT, "trader", "nvda_alerts.json")
AVG, SHARES = 167.67, 40.66

def quote():
    u = "https://query1.finance.yahoo.com/v8/finance/chart/NVDA?range=1d&interval=1m&includePrePost=true"
    m = json.load(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=20))["chart"]["result"][0]
    q = [c for c in m["indicators"]["quote"][0]["close"] if c]
    return (q[-1] if q else m["meta"]["regularMarketPrice"]), m["meta"]["chartPreviousClose"]

while True:
    try:
        st = json.load(open(STATE)) if os.path.exists(STATE) else {"fired": []}
        px, prev = quote()
        chg = 100 * (px / prev - 1)
        day = dt.date.today().isoformat()
        ev = [(f"{day} up{p}", f"Nvidia up {chg:.1f}% today at ${px:.2f}") for p in (2, 4, 6) if chg >= p]
        ev += [(f"above{lv}", f"Nvidia above ${lv:g} (now ${px:.2f})" + (" - at or above your $167.67 average!" if lv == AVG else ""))
               for lv in (155, 160, AVG, 175, 180, 185) if px >= lv]
        new = [(k, msg) for k, msg in ev if k not in st["fired"]]
        if new:
            st["fired"] += [k for k, _ in new]
            json.dump(st, open(STATE, "w"), indent=1)
            pl = (px - AVG) * SHARES
            for _, msg in new:
                print(f"ALERT {msg}; your 40.66 shares: {'+' if pl >= 0 else '-'}${abs(pl):.0f} vs your average", flush=True)
            sys.exit(0)
    except Exception as e:
        print("error", str(e)[:150], flush=True)
    time.sleep(120)
