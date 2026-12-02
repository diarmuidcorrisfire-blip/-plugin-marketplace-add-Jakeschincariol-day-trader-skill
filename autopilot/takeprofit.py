#!/usr/bin/env python3
"""One-time take-profit on one of the user's OWN positions, only when the user asks for it.

  python3 autopilot/takeprofit.py TICKER EUR      e.g.  ASMLa_EQ 4
Places ONE good-till-cancelled LIMIT sell order for the whole position at the price where the user keeps
+EUR after fees (EUR stocks: no fees; US stocks: the 0.15% FX fee on the sale and the EUR/USD rate counted),
so the sale can never fill below the target (Nov 30: a market sell at the trigger slipped from +EUR 5.40 to
+EUR 1.80). Then watches until it fills or the position is gone. Touches nothing else.
State: trader/takeprofit_<TICKER>.json
"""
import datetime as dt, json, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autopilot as ap  # noqa: E402

T, EUR = sys.argv[1], float(sys.argv[2])
STATE = os.path.join(ap.ROOT, "trader", f"takeprofit_{T}.json")
FEE = 0.0015 if T.endswith("_US_EQ") else 0.0


def target_price(p):
    qty, cost = p["quantity"], p["walletImpact"]["totalCost"]        # cost in EUR, WITHOUT the buy currency fee
    cost *= 1 + FEE                                                    # add the buy fee (Dec 2: AMD +12 target only kept +5.42)
    value_eur = (cost + EUR) / (1 - FEE)                               # what the shares must be worth to keep +EUR
    if FEE:
        fx = ap.eurusd() or 1.10
        return math.ceil(value_eur * fx / qty * 100) / 100
    return math.ceil(value_eur / qty * 100) / 100


def main():
    st = ap.load(STATE, {"ticker": T, "target_eur": EUR, "active": True})
    if not st.get("active"):
        print("DONE already", st.get("result")); return
    p = ap.positions().get(T)
    if not p:
        st.update(active=False, result="no position"); ap.save(STATE, st); print("no position"); return
    if not st.get("limit_id"):
        px = target_price(p)
        qty = p["quantityAvailableForTrading"]
        s, d = ap.t212("POST", "/orders/limit", {"ticker": T, "quantity": -round(qty, 8), "limitPrice": px,
                                                 "timeValidity": "GOOD_TILL_CANCEL"})
        if s != 200:
            print("LIMIT ORDER REJECTED", s, d); return
        st.update(limit_id=d.get("id"), limit_price=px, qty=qty, placed=dt.datetime.now(ap.CET).isoformat(timespec="seconds"))
        ap.save(STATE, st)
        print(f"LIMIT SELL PLACED {T} {qty:.4f} at {px} (keeps about +EUR {EUR:g} after fees)", flush=True)
    while True:
        try:
            p = ap.positions().get(T)
            if not p or p["quantity"] < st["qty"] * 0.001:
                fill = ap.last_sell_fill(T, st["placed"][:10])
                st.update(active=False, result={"sold_qty": st["qty"], "fill_price": fill, "limit_price": st["limit_price"]})
                ap.save(STATE, st)
                print(f"SOLD {T} {st['qty']:.4f} at {fill or st['limit_price']} (limit {st['limit_price']})", flush=True)
                return
        except Exception as e:
            print("error", str(e)[:200], flush=True)
        time.sleep(30)


if __name__ == "__main__":
    main()
