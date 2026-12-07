#!/usr/bin/env python3
"""Profit-only EUR 1,000 German trades, as the user asked on Fri 4 Dec 2026 ~16:00 CET:
"use 1000 and look for profit every time; don't set a stop loss, just [sell] for whatever amount of
profit you think is worth it; don't sell unless profit; do a few of these with German markets between now and 5".

Loop until the last entry time: pick a fresh German (Xetra, no tax) breakout from the bot scanner, buy about
EUR 1,000 (never more than the free cash), then place ONE good-till-cancelled LIMIT sell at the price that
keeps +TARGET_EUR. No stop-loss order, and nothing is ever sold below that limit. When it fills, the next trade
is a different stock. A position still open at the close keeps its limit sell over the weekend.

  python3 autopilot/nostop.py [TARGET_EUR=3] [LAST_ENTRY_CET=17:00]
State: trader/nostop_state.json. Log lines carry "run": "nostop" (picked up by w72_events.sh).
"""
import datetime as dt, json, math, os, sys, time
os.environ.setdefault("AUTOPILOT_TAG", os.environ.get("NOSTOP_TAG", "nostop"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autopilot as ap  # noqa: E402

TARGET = float(sys.argv[1]) if len(sys.argv) > 1 else 3.0
LAST = sys.argv[2] if len(sys.argv) > 2 else "17:00"
BUDGET = float(os.environ.get("NOSTOP_BUDGET", 1000))            # Bot E (user, Dec 7): EUR 250
STATE = os.path.join(ap.ROOT, os.environ.get("NOSTOP_STATE", "trader/nostop_state.json"))
RUN = os.environ.get("NOSTOP_TAG", "nostop")
EXCH = tuple(os.environ.get("NOSTOP_EXCH", "d_EQ").split(","))     # d_EQ = Xetra; Bot E also a_EQ (Amsterdam), both fee-free
CFG = ap.load(os.path.join(ap.ROOT, "trader", "de1000.json"), {})
MK = {**CFG["markets"]["EU"], "name": "EU"}


def now():
    return dt.datetime.now(ap.CET)


def free_cash():
    s, a = ap.t212("GET", "/account/summary")
    free = (a.get("cash") or {}).get("availableToTrade", 0) if s == 200 and isinstance(a, dict) else 0
    rsv = ap.load(os.path.join(ap.ROOT, "trader", "reserve.json"), {})    # cash the user keeps free today
    if rsv.get("date") == now().date().isoformat() and not rsv.get("withdrawn"):
        free = max(0.0, free - rsv.get("eur", 0))
    return free


def limit_price(entry, qty):
    return math.ceil((entry * qty + TARGET) / qty * 100) / 100


FALLBACK = float(os.environ.get("NOSTOP_FALLBACK", 0.50))   # Bot C: "aim for 50 cent"; Bot E: 0 = break-even (user, Dec 7)
STALE_MIN = float(os.environ.get("NOSTOP_STALE_MIN", 15))    # minutes without the target fill (or from 17:10 CET) before dropping to FALLBACK


def lower_target(op):
    lim = math.ceil((op["entry"] * op["qty"] + FALLBACK) / op["qty"] * 100) / 100
    if op.get("limit_id"):
        ap.t212("DELETE", f"/orders/{op['limit_id']}")
        time.sleep(3)
    code, o = ap.t212("POST", "/orders/limit", {"ticker": op["ticker"], "quantity": -round(op["qty"], 8),
                                                 "limitPrice": lim, "timeValidity": "GOOD_TILL_CANCEL"})
    if code == 200:
        op.update(limit=lim, limit_id=o.get("id"), lowered=True)
        ap.log(f"TARGET LOWERED to +EUR {FALLBACK:.2f}", ticker=op["ticker"], limit=lim, entry=op["entry"])
    else:
        ap.log("LIMIT SELL REJECTED - holding, no stop", status=code, resp=o, ticker=op["ticker"])


BE_DAYS = 5              # user, Sun 6 Dec: still unsold after 5 trading days -> sell at break-even (never a loss)


def trading_days_since(d0):
    d, n = dt.date.fromisoformat(d0), 0
    while d < now().date():
        d += dt.timedelta(days=1)
        n += d.weekday() < 5
    return n


def to_break_even(op):
    lim = math.ceil(op["entry"] * 100) / 100                # first cent at or above the price paid: no loss
    if lim >= op.get("limit", 1e9):
        op["be_lowered"] = True
        return
    if op.get("limit_id"):
        ap.t212("DELETE", f"/orders/{op['limit_id']}")
        time.sleep(3)
    code, o = ap.t212("POST", "/orders/limit", {"ticker": op["ticker"], "quantity": -round(op["qty"], 8),
                                                 "limitPrice": lim, "timeValidity": "GOOD_TILL_CANCEL"})
    if code == 200:
        op.update(limit=lim, limit_id=o.get("id"), be_lowered=True)
        ap.log("TARGET LOWERED to break-even after 5 trading days", ticker=op["ticker"], limit=lim, entry=op["entry"])
    else:
        ap.log("LIMIT SELL REJECTED - holding, no stop", status=code, resp=o, ticker=op["ticker"])


def watch_until_sold(st):
    op = st["open"]
    while True:
        if not op.get("be_lowered") and trading_days_since(op["date"]) >= BE_DAYS and op["ticker"] in ap.positions():
            to_break_even(op)
            ap.save(STATE, st)
        age = (now() - dt.datetime.fromisoformat(op["opened_at"])).total_seconds() / 60
        if not op.get("lowered") and (age >= STALE_MIN or now().time() >= dt.time(17, 10)) and op["ticker"] in ap.positions():
            lower_target(op)
            ap.save(STATE, st)
        pos = ap.positions()
        if op["ticker"] not in pos:
            px = ap.last_sell_fill(op["ticker"], op["opened_at"]) or op["limit"]
            pnl = round((px - op["entry"]) * op["qty"], 2)
            ap.log("TRADE CLOSED", ticker=op["ticker"], reason="profit limit filled", entry=op["entry"], exit=px,
                   qty=op["qty"], pnl_eur=pnl)
            st["trades"].append({**op, "exit": px, "pnl_eur": pnl, "closed_at": now().isoformat(timespec="seconds")})
            if pnl > 0:
                wp = os.path.join(ap.ROOT, "trader", "wins.json")
                w = ap.load(wp, {"wins": []})
                w["wins"].append({"run": RUN, "ticker": op["ticker"], "date": op["date"], "entry": op["entry"],
                                  "exit": px, "pnl_eur": pnl, "reason": "profit limit filled"})
                w["total_won_eur"] = round(sum(x["pnl_eur"] for x in w["wins"]), 2)
                ap.save(wp, w)
            st["open"] = None
            ap.save(STATE, st)
            return True
        if now().time() >= dt.time(17, 35):                # market shut: the limit order stays, nothing is sold
            ap.log("HELD - profit limit stays open over the weekend", ticker=op["ticker"], entry=op["entry"],
                   limit=op["limit"], qty=op["qty"])
            return False
        time.sleep(20)


def main():
    st = ap.load(STATE, {"open": None, "trades": []})
    if st.get("open") and not watch_until_sold(st):
        return
    lh, lm = map(int, LAST.split(":"))
    while now().time() < dt.time(lh, lm):
        held = set(ap.positions())
        done_today = {t["ticker"] for t in st["trades"] if t["date"] == now().date().isoformat()}
        setups = [s for s in ap.find_setups(CFG, MK, now(), held)
                  if s["ticker"].endswith(EXCH) and s["ticker"] not in done_today]   # fee-free exchanges only
        if not setups:
            ap.log("no German breakout right now - checking again", quiet=True)
            time.sleep(60)
            continue
        s = setups[0]
        cash = min(BUDGET, 0.97 * free_cash())
        qty = math.floor(0.97 * cash / s["signal_close"] * 100) / 100
        if qty * s["signal_close"] < min(200, 0.8 * BUDGET):
            ap.log("not enough free cash for a trade - waiting", free_eur=round(cash, 2))
            time.sleep(60)
            continue
        ap.log("PICKED - buying now", ticker=s["ticker"], qty=qty, price=s["signal_close"], stop="none (user)",
               target=f"+EUR {TARGET:g}", value_eur=round(qty * s["signal_close"], 2))
        st["open"] = {"ticker": s["ticker"], "pending": True}       # so the position guard never mistakes it for the user's
        ap.save(STATE, st)
        code, d = ap.t212("POST", "/orders/market", {"ticker": s["ticker"], "quantity": qty})
        if code != 200:
            ap.log("BUY REJECTED", status=code, resp=d, ticker=s["ticker"])
            st["open"] = None
            ap.save(STATE, st)
            time.sleep(60)
            continue
        p = None
        for _ in range(12):
            time.sleep(5)
            p = ap.positions().get(s["ticker"])
            if p and p["quantity"] >= qty * 0.999:
                break
            p = None
        if not p:
            ap.log("BUY NOT FILLED after 60s - cancelling", order_id=d.get("id"))
            ap.t212("DELETE", f"/orders/{d.get('id')}")
            st["open"] = None
            ap.save(STATE, st)
            continue
        entry, qty = p["averagePricePaid"], p["quantity"]
        lim = limit_price(entry, qty)
        code, o = ap.t212("POST", "/orders/limit", {"ticker": s["ticker"], "quantity": -round(qty, 8),
                                                     "limitPrice": lim, "timeValidity": "GOOD_TILL_CANCEL"})
        st["open"] = {"ticker": s["ticker"], "qty": qty, "entry": entry, "limit": lim, "date": now().date().isoformat(),
                      "opened_at": now().isoformat(timespec="seconds"), "limit_id": (o or {}).get("id") if code == 200 else None}
        ap.save(STATE, st)
        if code != 200:
            ap.log("LIMIT SELL REJECTED - holding, no stop", status=code, resp=o, ticker=s["ticker"])
        ap.log("TRADE OPENED", ticker=s["ticker"], qty=qty, entry=entry, target=lim, stop="none (user)",
               value_eur=round(entry * qty, 2), profit_at_target_eur=TARGET)
        if not watch_until_sold(st):
            return
    ap.log("no new profit-only trades after the last entry time", last=LAST, quiet=True)


if __name__ == "__main__":
    main()
