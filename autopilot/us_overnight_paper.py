"""Bot F (US) - overnight US test (PRETEND money only, never places orders).

User Thu 17 Dec 2026: "Add overnight US trading to the pretend test" (after asking about Trading 212's
24/5 trading, which lets US stocks trade outside normal hours).

Each US trading day it books, from real prices, EUR 1,000 bought at the regular close (22:00 CET) and sold
the next trading day in two ways, so we can see whether selling outside normal hours pays:
  pre   - sold in the early pre-market at 11:00 CET (05:00 New York), the kind of exit 24/5 trading allows
  open  - sold at the regular open (15:30 CET)
Tracks: SPY (S&P 500 ETF) and QQQ (Nasdaq-100 ETF).

Costs booked: Trading 212's 0.15% currency fee each way (0.30% round trip); the pre-market exit also pays
an extra 0.10% for the wider spread outside normal hours. Results are shown before and after costs.

Limit: free price data covers pre-market (from 04:00 New York) and after-hours (to 20:00 New York) only.
The true overnight session (20:00-04:00 New York) has no free data, so it cannot be tested here.

It works backwards from the last 5 days of 5-minute bars, so one run a day (after 15:40 CET) books every
night not booked yet; nothing has to be "open" between runs.

  python3 autopilot/us_overnight_paper.py run | stats
"""
import datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(ROOT, "trader", "us_overnight_paper_state.json")
NY = ZoneInfo("America/New_York")
TICKERS = ["SPY", "QQQ"]
SIZE = 1000.0
FX = 0.0030            # 0.15% each way
PRE_SPREAD = 0.0010    # extra cost of trading outside normal hours
PRE_TIME = dt.time(5, 0)   # New York = 11:00 CET


def bars(t):
    url = (f"https://query1.finance.yahoo.com/v8/finance/chart/{t}"
           f"?range=5d&interval=5m&includePrePost=true")
    r = subprocess.run(["curl", "-s", "-m", "20", "-A", "Mozilla/5.0", url], capture_output=True, text=True).stdout
    res = json.loads(r)["chart"]["result"][0]
    q = res["indicators"]["quote"][0]
    out = []
    for ts, o, c in zip(res["timestamp"], q["open"], q["close"]):
        if o is None or c is None:
            continue
        out.append((dt.datetime.fromtimestamp(ts, NY), o, c))
    return out


def regular(t):
    return dt.time(9, 30) <= t < dt.time(16, 0)


def nights(t):
    """[(prev_day, day, close, pre_price, open_price)] for each pair of trading days in the data."""
    days = {}
    for ts, o, c in bars(t):
        days.setdefault(ts.date(), []).append((ts, o, c))
    order = sorted(d for d, rows in days.items() if any(regular(x[0].time()) for x in rows))
    out = []
    for a, b in zip(order, order[1:]):
        reg_a = [x for x in days[a] if regular(x[0].time())]
        reg_b = [x for x in days[b] if regular(x[0].time())]
        pre_b = [x for x in days[b] if PRE_TIME <= x[0].time() < dt.time(9, 30)]
        if not reg_a or not reg_b or not pre_b or reg_a[-1][0].time() < dt.time(15, 55):
            continue                                  # day a not closed yet or no pre-market data
        out.append((a.isoformat(), b.isoformat(), reg_a[-1][2], pre_b[0][1], reg_b[0][1]))
    return out


def load():
    try:
        return json.load(open(BOOK))
    except Exception:
        return {"started": dt.date.today().isoformat(), "size_eur": SIZE, "tracks": {t: [] for t in TICKERS}}


def stats(b):
    out = {}
    for t, rows in b["tracks"].items():
        s = {"nights": len(rows)}
        for k in ("pre_gross", "pre_net", "open_gross", "open_net"):
            s[k] = {"total_eur": round(sum(r[k] for r in rows), 2), "wins": sum(r[k] > 0 for r in rows)}
        out[t] = s
    return out


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    b = load()
    if cmd == "run":
        for t in TICKERS:
            have = {r["sold"] for r in b["tracks"].setdefault(t, [])}
            try:
                ns = nights(t)
            except Exception as e:
                print(f"BOT F US {t}: no data ({e})"); continue
            for bought, sold, close, pre, opn in ns:
                if sold in have:
                    continue
                gp, go = pre / close - 1, opn / close - 1
                row = {"bought": bought, "sold": sold, "close": round(close, 2), "pre": round(pre, 2),
                       "open": round(opn, 2),
                       "pre_gross": round(SIZE * gp, 2), "pre_net": round(SIZE * (gp - FX - PRE_SPREAD), 2),
                       "open_gross": round(SIZE * go, 2), "open_net": round(SIZE * (go - FX), 2)}
                b["tracks"][t].append(row)
                print(f"BOT F US {t} {bought}->{sold}: sell 11:00 CET {row['pre_net']:+.2f}, "
                      f"sell at open {row['open_net']:+.2f} (after costs)")
        json.dump(b, open(BOOK, "w"), indent=1)
    print(json.dumps(stats(b)))


if __name__ == "__main__":
    main()
