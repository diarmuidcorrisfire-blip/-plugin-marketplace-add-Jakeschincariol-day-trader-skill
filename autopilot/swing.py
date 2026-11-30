"""Multi-day dip-buy for the autopilot (the European swing rule from grid.py / swing_paper.py), real money.

Called from autopilot.one_pass when the config has a "swing" block, so day trades and swings share one
state file, one budget and one position at a time.
  BUY  near the European close (window in cfg) when the close is above its 200-day average and
       RSI(3) < 15, deepest dip first; sized so the loss at the stop is at most risk_per_trade_eur;
       a GOOD_TILL_CANCEL stop goes on right after the fill (or the shares are sold at once).
  SELL near the close when the close is above its 3-day average, after max_days trading days, or on
       the config's end_date (everything flat by the last day).
"""
import datetime as dt
import math
import os
import time
from zoneinfo import ZoneInfo

import autopilot as ap
import swing_paper as sp

CET = ZoneInfo("Europe/Berlin")


def in_window(cfg, now):
    a, b = cfg["swing"]["window"]
    return now.weekday() < 5 and ap.hm(a) <= now.time() <= ap.hm(b)


def manage(state, cfg, now, pos):
    """Returns a status string. Handles stop fills at any time, exits only inside the window."""
    op = state["open"]
    sw = cfg["swing"]
    mk = {"name": "SWING", "currency": "EUR", "fx_fee_pct": 0, "tz": "Europe/Berlin"}
    p = pos.get(op["ticker"])
    if not p or p["quantity"] < op["qty"] * 0.999:
        ap.close_trade(state, mk, ap.last_sell_fill(op["ticker"], op["date"]) or op["stop"], "stop-loss filled")
        return "swing closed (stop)"
    if not in_window(cfg, now):
        return "holding swing"
    rows = sp.daily(op["yahoo"])
    if not rows or rows[-1][0] != now.date():
        return "holding swing (no bar today)"
    c = [x[1] for x in rows]
    held = sum(1 for x in rows if x[0] > dt.date.fromisoformat(op["date"]))
    last_day = cfg.get("end_date") and now.date() >= dt.date.fromisoformat(cfg["end_date"])
    reason = None
    if held >= 1 and c[-1] > sum(c[-sw.get("exit_ma", 3):]) / sw.get("exit_ma", 3):
        reason = "back above 3-day average"
    elif held >= sw.get("max_days", 5):
        reason = "max holding days"
    elif last_day:
        reason = "end of challenge week"
    if not reason:
        ap.log("holding swing", quiet=True, ticker=op["ticker"], price=p["currentPrice"], entry=op["entry"], held_days=held)
        return "holding swing"
    if ap.DRY:
        ap.log("DRY RUN: would sell swing", reason=reason)
        return "dry"
    ap.sell_now(state, cfg, mk, reason, p["currentPrice"])
    return "swing closed"


def entry(state, cfg, now, pos):
    sw = cfg["swing"]
    if not in_window(cfg, now):
        return None
    if cfg.get("end_date") and now.date() >= dt.date.fromisoformat(cfg["end_date"]):
        return None                                   # no new swing on the last day
    today = now.date().isoformat()
    if state.get("swing_checked") == today:
        return None
    state["swing_checked"] = today
    uni = ap.load(os.path.join(ap.ROOT, sw["universe"]), {})
    never = set(cfg.get("never_trade", [])) | set(ap.load(ap.AVOID, {}).get("avoid", []))
    sigs = []
    for s, t in uni.items():
        if s in never or t in never or t in pos:
            continue
        rows = sp.daily(s)
        time.sleep(0.2)
        if not rows or len(rows) < 205 or rows[-1][0] != now.date():
            continue
        c = [x[1] for x in rows]
        r = sp.rsi_last(c[-60:])
        if r is not None and r < sw.get("rsi_below", 15) and c[-1] > sum(c[-200:]) / 200:
            sigs.append((r, s, t, c[-1]))
    sigs.sort()
    ap.log("swing scan", quiet=True, signals=[(s, round(r, 1)) for r, s, _, _ in sigs[:5]])
    if not sigs:
        return "no swing signal"
    r, ysym, ticker, px = sigs[0]
    stop_pct = sw.get("stop_pct", 4.0) / 100
    tax = ap.buy_tax(ticker)
    qty = math.floor(min(0.95 * cfg["budget_eur"] / (px * (1 + tax)), 0.9 * cfg["risk_per_trade_eur"] / (px * (stop_pct + tax))) * 100) / 100
    if qty * px < 10:
        ap.log("swing too small", ticker=ticker, qty=qty)
        return "swing too small"
    if ap.DRY:
        ap.log("DRY RUN: would buy swing", ticker=ticker, qty=qty, px=px, rsi=round(r, 1))
        return "dry"
    s, d = ap.t212("POST", "/orders/market", {"ticker": ticker, "quantity": qty})
    state["day_entries"][today] = state["day_entries"].get(today, 0) + 1   # one EUR 72 trade a day, swing included
    if s != 200:
        ap.log("SWING BUY REJECTED", status=s, resp=d, ticker=ticker, qty=qty)
        return "swing buy rejected"
    p = None
    for _ in range(12):
        time.sleep(5)
        p = ap.positions().get(ticker)
        if p and p["quantity"] >= qty * 0.999:
            break
        p = None
    if not p:
        ap.t212("DELETE", f"/orders/{d.get('id')}")
        ap.log("SWING BUY NOT FILLED - cancelled", ticker=ticker)
        return "swing not filled"
    e = p["averagePricePaid"]
    stop = math.floor(e * (1 - stop_pct) * 100) / 100
    op = {"kind": "swing", "market": "SWING", "currency": "EUR", "fx": 1.0, "ticker": ticker, "yahoo": ysym,
          "qty": qty, "entry": e, "stop": stop, "target": None, "date": today, "opened_at": now.isoformat(timespec="seconds"),
          "rsi3": round(r, 1), "buy_order_id": d.get("id"), "stop_id": None}
    state["open"] = op
    s2, d2 = ap.t212("POST", "/orders/stop", {"ticker": ticker, "quantity": -qty, "stopPrice": stop,
                                               "timeValidity": "GOOD_TILL_CANCEL"})
    if s2 != 200:
        ap.log("SWING STOP REJECTED - selling straight away", status=s2, resp=d2)
        ap.sell_now(state, cfg, {"name": "SWING", "currency": "EUR", "fx_fee_pct": 0}, "stop could not be placed", e)
        return "swing stop rejected"
    op["stop_id"] = d2["id"]
    ap.log("TRADE OPENED", market="SWING (multi-day dip-buy)", ticker=ticker, qty=qty, entry=e, stop=stop,
           value_eur=round(e * qty, 2), max_loss_eur=round((e - stop) * qty, 2), rsi3=round(r, 1))
    return "swing opened"
