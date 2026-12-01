"""Tell the user once when one of their own positions turns positive (never trades).
Usage: python3 autopilot/positive_watch.py TICKER"""
import sys, time, os
sys.path.insert(0, os.path.dirname(__file__))
import autopilot as a

T = sys.argv[1]
while True:
    st, pos = a.t212("GET", "/positions")
    if st == 200:
        p = next((x for x in pos if x["instrument"]["ticker"] == T), None)
        if not p:
            print(f"GONE {T}: position no longer held")
            break
        pnl = p["walletImpact"]["unrealizedProfitLoss"]
        if pnl > 0:
            print(f"POSITIVE {p['instrument']['name']} at {p['currentPrice']}: +EUR {pnl:.2f}")
            break
    time.sleep(30)
