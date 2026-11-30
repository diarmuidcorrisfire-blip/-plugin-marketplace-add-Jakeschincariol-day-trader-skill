#!/usr/bin/env python3
"""One-time take-profit on one of the user's OWN positions, only when the user asks for it.

  python3 autopilot/takeprofit.py TICKER EUR      e.g.  ASMLa_EQ 4   (Mon 30 Nov 2026: "sell it at 4 euro profit")
Sells the whole position with a market order the first time Trading 212's own unrealised P&L (EUR, after the
buy costs, FX included) reaches +EUR, during that market's regular hours. Stops for good once sold or if the
position is gone. Touches nothing else. State: trader/takeprofit_<TICKER>.json
"""
import datetime as dt, json, os, sys, time
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autopilot as ap  # noqa: E402

T, EUR = sys.argv[1], float(sys.argv[2])
STATE = os.path.join(ap.ROOT, "trader", f"takeprofit_{T}.json")
US = T.endswith("_US_EQ")
TZ = ZoneInfo("America/New_York" if US else "Europe/Berlin")
HOURS = (dt.time(9, 31), dt.time(15, 58)) if US else (dt.time(9, 1), dt.time(17, 28))

def main():
    st = ap.load(STATE, {"ticker": T, "target_eur": EUR, "active": True})
    if not st.get("active"):
        print("DONE already", st.get("result")); return
    ap.save(STATE, st)
    n = 0
    while True:
        now = dt.datetime.now(TZ)
        try:
            p = ap.positions().get(T)
            if not p:
                st.update(active=False, result="position gone (sold by the user?)"); ap.save(STATE, st)
                print(f"TAKE-PROFIT ENDED: no {T} position any more"); return
            w = p["walletImpact"]; pl = w["unrealizedProfitLoss"]
            if n % 6 == 0:
                print(f"{now:%H:%M:%S} {T} {p['currentPrice']} P&L EUR {pl:+.2f}", flush=True)
            n += 1
            if now.weekday() < 5 and HOURS[0] <= now.time() <= HOURS[1] and pl >= EUR:
                qty = p["quantityAvailableForTrading"]
                s, d = ap.t212("POST", "/orders/market", {"ticker": T, "quantity": -round(qty, 8)})
                if s != 200:
                    print("SELL FAILED", s, d, flush=True); time.sleep(30); continue
                time.sleep(6)
                fill = ap.last_sell_fill(T, dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"))
                st.update(active=False, result={"sold_qty": qty, "price_seen": p["currentPrice"], "fill_price": fill,
                                                "pnl_eur_at_trigger": pl, "order": d.get("id")})
                ap.save(STATE, st)
                print(f"SOLD {T} {qty:.4f} at ~{fill or p['currentPrice']} (P&L EUR {pl:+.2f} when it fired)", flush=True)
                return
        except Exception as e:
            print("error", str(e)[:200], flush=True)
        time.sleep(20)

if __name__ == "__main__":
    main()
