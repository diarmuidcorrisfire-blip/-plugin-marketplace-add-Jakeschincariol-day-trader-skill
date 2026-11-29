#!/usr/bin/env python3
"""Bot arena, Mon 30 Nov - Fri 4 Dec 2026: every strategy bot competes on return since the start.

Real money (Trading 212):
  real_72      EUR 72 week challenge: EU+US breakouts + EU multi-day dip-buy   (trader/week72_state.json)
  real_1000    EUR 1,000 daily day trade, EUR 10 max loss                     (trader/big1000_state.json)
Pretend money (same prices, no orders):
  paper_breakout   the breakout rules on the EUR 130 / EUR 2 paper book       (trader/paper_state.json)
  paper_dipbuy     European dip-buy swing, 3 slots of EUR 130                 (trader/swing_paper_state.json)
  paper_momentum   US monthly momentum, EUR 1,000                             (trader/momentum_paper_state.json)
  crypto_breakout  EUR 72 in the best live crypto breakout (crypto_jump.py rules), out at +20%, the stop or 24h
  crypto_steady    EUR 72 in the top "likely up" big coin (crypto_steady.py), out at -7% or after 7 days
  benchmark_spy    EUR 1,000 simply holding the S&P 500 (SPY) from Friday 27 Nov close
Crypto stays pretend: the user's Trading 212 API has no coins. Crypto cost: 1% per round trip.

  python3 autopilot/arena.py         # once a day in the evening: crypto bots act, then the leaderboard
Book: trader/arena.json
"""
import datetime as dt
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.environ.get("ARENA_BOOK") or os.path.join(ROOT, "trader", "arena.json")
START = dt.date(2026, 11, 30)
UA = {"User-Agent": "Mozilla/5.0"}
COST = 0.01


def load(p, d):
    try:
        return json.load(open(p))
    except (OSError, ValueError):
        return d


def chart(sym, rng, iv):
    u = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval={iv}"
    try:
        r = json.load(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25))["chart"]["result"][0]
        q = r["indicators"]["quote"][0]
        return [(t, h, l, c) for t, h, l, c in zip(r["timestamp"], q["high"], q["low"], q["close"]) if c and h and l]
    except Exception:
        return None


def run_script(name):
    subprocess.run([sys.executable, "-W", "ignore", os.path.join(ROOT, "autopilot", name)], cwd=ROOT, timeout=900,
                   capture_output=True)
    return load(sorted(p for p in (os.path.join(ROOT, "trader", f) for f in os.listdir(os.path.join(ROOT, "trader")))
                       if os.path.basename(p).startswith(name.replace(".py", "_")))[-1], {})


def crypto_bot(book, key, pick_fn, horizon_h, stop_fn, target_fn):
    b = book.setdefault(key, {"capital": 72.0, "cash": 72.0, "open": None, "closed": []})
    now = time.time()
    op = b["open"]
    if op:
        bars = chart(op["sym"], "1mo", "1h") or []
        bars = [x for x in bars if x[0] > op["t"]]
        exit_p, why = None, None
        for t, h, l, c in bars:
            if l <= op["stop"]:
                exit_p, why = op["stop"], "stop"; break
            if op["target"] and h >= op["target"]:
                exit_p, why = op["target"], "target"; break
            if t - op["t"] >= horizon_h * 3600:
                exit_p, why = c, "time"; break
        if exit_p:
            ret = exit_p / op["entry"] - 1 - COST
            pnl = round(op["eur"] * ret, 2)
            b["cash"] = round(b["cash"] + op["eur"] + pnl, 2)
            b["closed"].append({**op, "exit": exit_p, "why": why, "pnl_eur": pnl})
            b["open"] = op = None
        else:
            op["last"] = bars[-1][3] if bars else op["entry"]
    if not b["open"] and (START <= dt.date.today() <= dt.date(2026, 12, 4) or os.environ.get("ARENA_TEST")):
        p = pick_fn()
        if p:
            px = p["price"]
            b["open"] = {"sym": p["sym"], "name": p.get("name"), "t": now, "date": dt.date.today().isoformat(), "entry": px,
                         "stop": stop_fn(p), "target": target_fn(p), "eur": b["cash"], "why_bought": p.get("why")}
            b["cash"] = 0.0
    op = b["open"]
    eq = b["cash"] + (op["eur"] * ((op.get("last") or op["entry"]) / op["entry"]) if op else 0)
    return round(eq, 2)


def pick_breakout():
    d = run_script("crypto_jump.py")
    ok = [x for x in d.get("live_breakouts_last_3h", []) if (x.get("vol_24h_usd") or 0) >= 1e7 and x.get("this_coin_past_signals")
          and x["this_coin_past_signals"]["avg_24h_result_pct"] > 0 and x["this_coin_past_signals"]["share_profitable_24h"] >= 0.45]
    if not ok:
        return None
    x = ok[0]
    return {"sym": x["sym"], "name": x["name"], "price": x["price_usd"], "stop": x["stop_usd"], "why": "live breakout, own past signals positive"}


def pick_steady():
    d = run_script("crypto_steady.py")
    ok = [x for x in d.get("ranking", []) if x["p_up_7d_now_like"] >= 0.55 and x["bad_week_p10_pct"] >= -10 and x["chg_24h_pct"] > -5]
    if not ok:
        return None
    x = ok[0]
    return {"sym": x["sym"], "name": x["name"], "price": x["price_usd"], "why": f"{int(100 * x['p_up_7d_now_like'])}% up a week later in markets like now"}


def real(path, capital):
    s = load(os.path.join(ROOT, "trader", path), {"trades": []})
    tr = [t for t in s.get("trades", []) if t.get("date", "") >= START.isoformat()]
    pnl = sum(t.get("pnl_eur", 0) for t in tr)
    return {"capital": capital, "equity": round(capital + pnl, 2), "trades": len(tr), "wins": sum(t.get("pnl_eur", 0) > 0 for t in tr),
            "open": (s.get("open") or {}).get("ticker")}


def main():
    book = load(BOOK, {"started": START.isoformat()})
    rows = {}
    rows["real_72"] = {"label": "REAL €72 challenge", **real("week72_state.json", 72.0)}
    rows["real_1000"] = {"label": "REAL €1,000 daily trade", **real("big1000_state.json", 1000.0)}
    pp = load(os.path.join(ROOT, "trader", "paper_state.json"), {"trades": []})
    tr = [t for t in pp["trades"] if t.get("date", "") >= START.isoformat()]
    rows["paper_breakout"] = {"label": "Paper breakout bot (€130)", "capital": 130.0, "equity": round(130 + sum(t["pnl_eur"] for t in tr), 2),
                              "trades": len(tr), "wins": sum(t["pnl_eur"] > 0 for t in tr)}
    sw = load(os.path.join(ROOT, "trader", "swing_paper_state.json"), {"closed": [], "open": []})
    cl = [t for t in sw["closed"] if t.get("exit_date", "") >= START.isoformat()]
    rows["paper_dipbuy"] = {"label": "Paper dip-buy swing bot (€130)", "capital": 130.0, "equity": round(130 + sum(t["pnl_eur"] for t in cl), 2),
                            "trades": len(cl), "wins": sum(t["pnl_eur"] > 0 for t in cl), "open": [p["yahoo"] for p in sw["open"]]}
    mo = load(os.path.join(ROOT, "trader", "momentum_paper_state.json"), {})
    eq = (mo.get("last_mark") or {}).get("equity_eur") or 1000.0
    base = book.setdefault("momentum_base", eq if dt.date.today() <= START else 997.0)
    rows["paper_momentum"] = {"label": "Paper momentum bot (€1,000)", "capital": 1000.0, "equity": round(1000 * eq / base, 2)}
    rows["crypto_breakout"] = {"label": "Paper crypto breakout bot (€72)", "capital": 72.0,
                               "equity": crypto_bot(book, "crypto_breakout_book", pick_breakout, 24, lambda p: p["stop"], lambda p: p["price"] * 1.2)}
    rows["crypto_steady"] = {"label": "Paper crypto steady bot (€72)", "capital": 72.0,
                             "equity": crypto_bot(book, "crypto_steady_book", pick_steady, 24 * 7, lambda p: p["price"] * 0.93, lambda p: None)}
    spy = chart("SPY", "1mo", "1d") or []
    if spy:
        fri = [c for t, h, l, c in spy if dt.date.fromtimestamp(t) <= dt.date(2026, 11, 27)]
        base_spy = book.setdefault("spy_base", fri[-1] if fri else spy[-1][3])
        rows["benchmark_spy"] = {"label": "Benchmark: hold S&P 500 (€1,000)", "capital": 1000.0, "equity": round(1000 * spy[-1][3] / base_spy, 2)}
    for r in rows.values():
        r["return_pct"] = round(100 * (r["equity"] / r["capital"] - 1), 2)
        r["profit_eur"] = round(r["equity"] - r["capital"], 2)
    board = sorted(rows.items(), key=lambda kv: -kv[1]["return_pct"])
    book["leaderboard"] = [{"bot": k, **v} for k, v in board]
    book["updated"] = dt.datetime.now().isoformat(timespec="minutes")
    json.dump(book, open(BOOK, "w"), indent=1, default=str)
    for i, (k, v) in enumerate(board, 1):
        print(f"{i}. {v['label']}: {v['return_pct']:+.2f}% ({v['profit_eur']:+.2f} EUR)")


if __name__ == "__main__":
    main()
