"""Bot F - overnight test (PRETEND money only, never places orders).

User Mon 14 Dec 2026: "Trades bought before market close and sold at market open are better than the
opposite - research it", then "test it", then "Bot F for this". Tue 15 Dec: "It can use any stock from US
to German".

Research (2 years of daily prices): the DAX made +31% overnight vs -5% in the day, ~EUR 0.60 a night on
EUR 1,000 before costs, so costs decide it. Picking the stock with the best 60-day overnight record each
night: German/Dutch +EUR 329 over 2 years after 0.10% costs, BUT +545 in year 1 and -217 in year 2, worst
night -EUR 225 (one stock gapping down). US stocks: -EUR 1,007 after Trading 212's 0.15% currency fee each
way, so the US is left out (no point testing a trade the fee is known to kill).

Two pretend tracks, EUR 1,000 each, bought ~17:25 CET and sold ~09:05 CET next trading day:
  etf   - iShares Core DAX ETF (EXS1.DE), booked at no cost / 0.05% / 0.10% round-trip cost
  pick  - the German/Dutch stock (autopilot/zerotax_universe.json, minus the bad-news avoid list) with the
          best average overnight move over the last 60 sessions, only if that beats the 0.10% cost

  python3 autopilot/overnight_paper.py buy | sell | stats
"""
import datetime as dt, json, os, statistics as S, subprocess, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BOOK = os.path.join(ROOT, "trader", "overnight_paper_state.json")
CET = ZoneInfo("Europe/Berlin")
ETF, SIZE, PICK_COST = "EXS1.DE", 1000.0, 0.0010
COSTS = {"no_cost": 0.0, "cost_0.05pct": 0.0005, "cost_0.10pct": 0.0010}
NEVER = {"NVDA", "NVD.DE"}


def chart(t, rng="1d", interval="1m"):
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{t}?range={rng}&interval={interval}"
    r = subprocess.run(["curl", "-s", "-m", "20", "-A", "Mozilla/5.0", url], capture_output=True, text=True).stdout
    return json.loads(r)["chart"]["result"][0]


def quote(t):
    m = chart(t)["meta"]
    return float(m["regularMarketPrice"]), dt.datetime.fromtimestamp(m["regularMarketTime"], CET)


def today_open(t, today):
    """Today's official opening price (daily bar), or None if today's bar isn't out yet.
    Fix Wed 23 Dec 2026: the 09:05 sell saw a 15-min-delayed quote still dated yesterday and skipped the sale."""
    r = chart(t, "5d", "1d")
    q = r["indicators"]["quote"][0]
    for ts, o in zip(r.get("timestamp") or [], q.get("open") or []):
        if o and dt.datetime.fromtimestamp(ts, CET).date() == today:
            return float(o)
    return None


def best_pick():
    """The stock with the best average overnight move over the last 60 sessions (must beat the cost)."""
    try:
        avoid = set(json.load(open(os.path.join(ROOT, "trader", "avoid.json"))).get("avoid", []))
    except Exception:
        avoid = set()
    best = None
    for y in json.load(open(os.path.join(ROOT, "autopilot", "zerotax_universe.json"))):
        if y in NEVER or y in avoid or y.split(".")[0] in avoid:
            continue
        try:
            q = chart(y, "6mo", "1d")
            o = q["indicators"]["quote"][0]
            rows = [(a, b) for a, b in zip(o["open"], o["close"]) if a and b]
        except Exception:
            continue
        ov = [rows[i][0] / rows[i - 1][1] - 1 for i in range(1, len(rows))][-61:-1]   # skip today's (not closed yet)
        if len(ov) < 50:
            continue
        m = S.mean(ov)
        if best is None or m > best[1]:
            best = (y, m)
    return best if best and best[1] > PICK_COST else None


def load():
    try:
        b = json.load(open(BOOK))
    except Exception:
        b = {}
    if "tracks" not in b:                                  # new layout (Tue 15 Dec): two tracks
        b = {"started": b.get("started", dt.date.today().isoformat()), "size_eur": SIZE,
             "tracks": {"etf": {"open": b.get("open"), "nights": b.get("nights", [])},
                        "pick": {"open": None, "nights": []}},
             **({"pushed_working": b["pushed_working"]} if "pushed_working" in b else {})}
    return b


def stats(b):
    out = {}
    for name, tr in b["tracks"].items():
        n = tr["nights"]
        keys = COSTS if name == "etf" else {"no_cost": 0, "net": 0}
        s = {"nights": len(n), "open": tr["open"]}
        for k in keys:
            s[k] = {"total_eur": round(sum(x[k] for x in n), 2), "wins": sum(x[k] > 0 for x in n)}
        if n:
            s["worst_night_eur"] = min(x["no_cost"] for x in n)
        out[name] = s
    return out


def regime_today(px):
    """User rule 2 (Mon 28 Dec 2026), switched on for Bot O because it improved the test (2017-26: -94 vs -1,584;
    2026: +12 vs -143): buy tonight only if the DAX fund's daily candle passes the regime filter, using the 17:25 price
    as today's close."""
    import year_tune as YT
    r = chart(ETF, "6mo", "1d")
    q = r["indicators"]["quote"][0]
    rows = [(dt.datetime.fromtimestamp(t, CET).date(), o, h, l, c) for t, o, h, l, c in
            zip(r["timestamp"], q["open"], q["high"], q["low"], q["close"]) if o and c]
    today = dt.datetime.now(CET).date()
    if rows and rows[-1][0] == today:
        rows[-1] = rows[-1][:4] + (px,)
    return bool(rows) and rows[-1][0] == today and YT.day_regime(rows, len(rows) - 1)


def main():
    cmd = sys.argv[1] if len(sys.argv) > 1 else "stats"
    b = load()
    now = dt.datetime.now(CET)
    T = b["tracks"]
    if cmd == "buy":
        px, t = quote(ETF)
        if t.date() != now.date() or now.weekday() >= 5:
            print("BOT F market closed today - no buy")
        else:
            if not T["etf"]["open"]:
                try:
                    ok = regime_today(px)
                except Exception as ex:  # noqa: BLE001
                    ok = False; print("regime check failed:", str(ex)[:80])
                if ok:
                    T["etf"]["open"] = {"ticker": ETF, "date": now.date().isoformat(), "price": px}
                    print(f"BOT O BOUGHT (etf) {ETF} at {px} (regime filter passed)")
                else:
                    print("BOT O etf: regime filter says no tonight (user rule 2) - stays in cash")
            if not T["pick"]["open"]:
                p = best_pick()
                if p:
                    ppx, _ = quote(p[0])
                    T["pick"]["open"] = {"ticker": p[0], "date": now.date().isoformat(), "price": ppx,
                                         "avg60_overnight_pct": round(100 * p[1], 3)}
                    print(f"BOT F BOUGHT (pick) {p[0]} at {ppx} (60-day avg overnight {100 * p[1]:+.2f}%)")
                else:
                    print("BOT F pick: no stock beats the 0.10% cost tonight - stays in cash")
    elif cmd == "sell":
        for name, tr in T.items():
            op = tr["open"]
            if not op:
                continue
            px = today_open(op["ticker"], now.date()) if now.weekday() < 5 else None
            if px is None or op["date"] == now.date().isoformat():
                print(f"BOT F {name}: no opening price yet today - keep holding"); continue
            g = px / op["price"] - 1
            night = {"ticker": op["ticker"], "bought": op["date"], "sold": now.date().isoformat(),
                     "entry": op["price"], "exit": px, "move_pct": round(100 * g, 3), "no_cost": round(SIZE * g, 2)}
            if name == "etf":
                for k, c in COSTS.items():
                    night[k] = round(SIZE * (g - c), 2)
                after = night["cost_0.10pct"]
            else:
                night["net"] = after = round(SIZE * (g - PICK_COST), 2)
            tr["nights"].append(night)
            tr["open"] = None
            print(f"BOT F SOLD ({name}) {op['ticker']} {night['move_pct']:+.2f}% = EUR {night['no_cost']:+.2f} "
                  f"before costs, {after:+.2f} after 0.10%")
        s = stats(b)
        print(f"BOT F running totals after 0.10% costs: etf EUR {s['etf']['cost_0.10pct']['total_eur']:+.2f} "
              f"({s['etf']['nights']} nights), pick EUR {s['pick']['net']['total_eur']:+.2f} ({s['pick']['nights']} nights)")
    json.dump(b, open(BOOK, "w"), indent=1)
    print(json.dumps(stats(b)))


if __name__ == "__main__":
    main()
