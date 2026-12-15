"""Bot F - overnight test (PRETEND money only, never places orders).

User Mon 14 Dec 2026: "Trades bought before market close and sold at market open are better than the
opposite - research it", then "test it". Research: over 2 years the DAX made +31% overnight vs -5% in the
day, but the edge is ~EUR 0.60 a night on EUR 1,000 before costs, so costs decide it.

This pretend bot buys EUR 1,000 of the iShares Core DAX ETF (EXS1.DE, Trading 212 EXS1d_EQ) just before
the Xetra close and sells it just after the next open, every trading day, and books the result three ways:
no costs, 0.05% round-trip cost and 0.10% round-trip cost (spread at the open/close).

  python3 autopilot/overnight_paper.py buy    # ~17:25 CET weekdays
  python3 autopilot/overnight_paper.py sell   # ~09:05 CET weekdays
  python3 autopilot/overnight_paper.py stats
"""
import datetime as dt, json, os, subprocess, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(ROOT, "trader", "overnight_paper_state.json")
CET = ZoneInfo("Europe/Berlin")
TICKER, SIZE = "EXS1.DE", 1000.0
COSTS = {"no_cost": 0.0, "cost_0.05pct": 0.0005, "cost_0.10pct": 0.0010}


def quote():
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{TICKER}?range=1d&interval=1m"
    r = subprocess.run(["curl", "-s", "-m", "20", "-A", "Mozilla/5.0", url], capture_output=True, text=True).stdout
    m = json.loads(r)["chart"]["result"][0]["meta"]
    t = dt.datetime.fromtimestamp(m["regularMarketTime"], CET)
    return float(m["regularMarketPrice"]), t


def load():
    try:
        return json.load(open(BOOK))
    except Exception:
        return {"started": dt.date.today().isoformat(), "ticker": TICKER, "size_eur": SIZE, "open": None, "nights": []}


def stats(b):
    n = b["nights"]
    out = {"nights": len(n), "open": b["open"]}
    for k in COSTS:
        tot = round(sum(x[k] for x in n), 2)
        out[k] = {"total_eur": tot, "wins": sum(x[k] > 0 for x in n)}
    if n:
        out["worst_night_eur"] = min(x["no_cost"] for x in n)
    return out


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    b = load()
    now = dt.datetime.now(CET)
    if cmd == "buy":
        if b["open"]:
            print("BOT F OVERNIGHT already holding"); return
        px, t = quote()
        if t.date() != now.date() or now.weekday() >= 5:
            print("BOT F OVERNIGHT market closed today - no buy"); return
        b["open"] = {"date": now.date().isoformat(), "time": now.strftime("%H:%M"), "price": px}
        print(f"BOT F OVERNIGHT BOUGHT {TICKER} at {px} (pretend EUR {SIZE:.0f})")
    elif cmd == "sell":
        op = b["open"]
        if not op:
            print("BOT F OVERNIGHT nothing held"); return
        px, t = quote()
        if t.date() != now.date() or now.weekday() >= 5:
            print("BOT F OVERNIGHT market closed today - keep holding"); return
        gross = px / op["price"] - 1
        night = {"bought": op["date"], "sold": now.date().isoformat(), "entry": op["price"], "exit": px,
                 "move_pct": round(100 * gross, 3)}
        for k, c in COSTS.items():
            night[k] = round(SIZE * (gross - c), 2)
        b["nights"].append(night)
        b["open"] = None
        s = stats(b)
        print(f"BOT F OVERNIGHT SOLD {TICKER} {night['move_pct']:+.2f}% = EUR {night['no_cost']:+.2f} before costs, "
              f"{night['cost_0.10pct']:+.2f} after 0.10%. Running total after 0.10% costs: "
              f"EUR {s['cost_0.10pct']['total_eur']:+.2f} over {s['nights']} nights")
    json.dump(b, open(BOOK, "w"), indent=1)
    print(json.dumps(stats(b)))


if __name__ == "__main__":
    main()
