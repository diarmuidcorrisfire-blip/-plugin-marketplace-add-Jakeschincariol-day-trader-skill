#!/usr/bin/env python3
"""One-time take-profit on the user's own AMD position (asked by the user on Mon 30 Nov 2026:
"when my amd order hits +1% I want you to cash it out"; lowered the same day: "if amd hits even 0.3% or 0.4% cash out").

Sells the whole AMD_US_EQ position with a market order the first time Trading 212's own unrealised P&L
reaches +1% of the position's cost (walletImpact, EUR, FX included) - the +1% the app shows. Only during
US regular hours. Stops for good once sold, or if the position is gone (the user sold it). Never touches
anything else. State: trader/amd_takeprofit.json.   python3 autopilot/amd_takeprofit.py
"""
import datetime as dt, json, os, sys, time
from zoneinfo import ZoneInfo
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import autopilot as ap  # noqa: E402

T, PCT = "AMD_US_EQ", 0.3
STATE = os.path.join(ap.ROOT, "trader", "amd_takeprofit.json")
NY = ZoneInfo("America/New_York")

def main():
    st = ap.load(STATE, {"active": True})
    if not st.get("active"):
        print("DONE already", st.get("result")); return
    while True:
        now = dt.datetime.now(NY)
        try:
            p = ap.positions().get(T)
            if not p:
                st.update(active=False, result="position gone (sold by the user?)"); ap.save(STATE, st)
                print("AMD TAKE-PROFIT ENDED: no AMD position any more"); return
            w = p["walletImpact"]; pct = 100 * w["unrealizedProfitLoss"] / w["totalCost"]
            print(f"{now:%H:%M:%S} AMD ${p['currentPrice']} {pct:+.2f}% (EUR {w['unrealizedProfitLoss']:+.2f})", flush=True) if now.second < 20 else None
            open_hours = now.weekday() < 5 and dt.time(9, 31) <= now.time() <= dt.time(15, 58)
            if open_hours and pct >= PCT:
                qty = p["quantityAvailableForTrading"]
                s, d = ap.t212("POST", "/orders/market", {"ticker": T, "quantity": -round(qty, 8)})
                if s != 200:
                    print("AMD SELL FAILED", s, d, flush=True); time.sleep(30); continue
                time.sleep(6)
                fill = ap.last_sell_fill(T, dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d"))
                st.update(active=False, result={"sold_qty": qty, "trigger_pct": round(pct, 2), "price_seen": p["currentPrice"],
                                                "fill_price": fill, "pnl_before_sell_fee_eur": w["unrealizedProfitLoss"], "order": d.get("id")})
                ap.save(STATE, st)
                print(f"AMD SOLD {qty:.4f} at ~${fill or p['currentPrice']} (+{pct:.2f}% = +EUR {w['unrealizedProfitLoss']:.2f} before the 0.15% sell fee)", flush=True)
                return
        except Exception as e:
            print("error", str(e)[:200], flush=True)
        time.sleep(20)

if __name__ == "__main__":
    main()
