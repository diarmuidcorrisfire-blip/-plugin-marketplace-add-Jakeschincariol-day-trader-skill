#!/usr/bin/env python3
"""Year replay (user, Tue 22 Dec 2026): pretend every bot ran every day from 1 Jan to 22 Dec 2026
with EUR 1,000 each (fixed size, profits taken out), using today's rules on past prices.

No hindsight: each day a bot only sees prices up to that moment (its replay check uses the 60
sessions before that day; momentum ranks use data up to the rebalance day). Settings, universes and
targets are today's, exactly as the live pretend bots use them. Never NVDA. Places no orders.

Honest limits:
  * Day bots (A-E) on HOURLY bars (5-minute bars only exist for the last 60 days): opening range =
    first hour, decisions once an hour, both stop and target inside one bar count as the STOP.
  * Today's stock lists (firms that collapsed and were delisted are missing: flatters results).
  * The learning tweaks, bad-news avoid list and team rules are not replayed (no history of them).
Costs: US 0.15% currency fee each way; EU stocks 0.03% spread each way + French/Spanish/Italian
buy tax; CFD spread + overnight financing; tax shown after (33% above EUR 1,270).

  python3 autopilot/year_replay.py day     # Bots A-E   -> trader/year_replay_day.json
  python3 autopilot/year_replay.py slow    # the rest   -> trader/year_replay_slow.json
  python3 autopilot/year_replay.py report  # both       -> trader/year_replay.json
"""
import datetime as dt
import gzip
import json
import math
import os
import random
import sys
import time
import urllib.request
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.environ.get("YR_CACHE", "/tmp/yr_cache")
os.makedirs(CACHE, exist_ok=True)
START, END = dt.date(2026, 1, 1), dt.date(2026, 12, 22)
UA = {"User-Agent": "Mozilla/5.0"}
NEVER = {"NVDA", "NVD.DE", "NVDA_US_EQ", "NVDd_EQ"}
EU_SPREAD = 0.0003
BUY_TAX = {"p": 0.004, "e": 0.002, "m": 0.001, "l": 0.005}
CET, NY = ZoneInfo("Europe/Berlin"), ZoneInfo("America/New_York")


def load(p, d=None):
    try:
        return json.load(open(os.path.join(ROOT, p)))
    except Exception:
        return d


def fetch(sym, rng, interval):
    path = os.path.join(CACHE, f"{sym.replace('/', '_')}_{rng}_{interval}.json.gz")
    if os.path.exists(path):
        return json.load(gzip.open(path, "rt"))
    url = f"https://query1.finance.yahoo.com/v8/finance/chart/{sym}?range={rng}&interval={interval}"
    res = None
    for _ in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30) as r:
                res = json.load(r)["chart"]["result"][0]
            break
        except Exception:
            time.sleep(1.5)
    out = []
    if res and res.get("timestamp"):
        q = res["indicators"]["quote"][0]
        adj = ((res["indicators"].get("adjclose") or [{}])[0].get("adjclose")) or q["close"]
        for i, t in enumerate(res["timestamp"]):
            o, h, l, c, v = q["open"][i], q["high"][i], q["low"][i], q["close"][i], q["volume"][i]
            if None in (o, h, l, c):
                continue
            out.append([t, o, h, l, c, v or 0, adj[i] if adj[i] is not None else c])
    json.dump(out, gzip.open(path, "wt"))
    time.sleep(0.2)
    return out


def daily(sym, rng="3y"):
    """[(date, o, h, l, c, vol, adjclose)] by exchange-local date."""
    tz = NY if "." not in sym and not sym.startswith("^") or sym in ("^NDX", "^GSPC") else CET
    return [(dt.datetime.fromtimestamp(r[0], tz).date(),) + tuple(r[1:]) for r in fetch(sym, rng, "1d")]


def code_tax(ticker):
    code = ticker.split("_")[0]
    return BUY_TAX.get(code[-1], 0.0) if code[-1].islower() else 0.0


# ====================================================================== day bots A-E (hourly)
def hm(s):
    return dt.time.fromisoformat(s)


def ceil_hour_end(t, bar_minute):
    """Latest hourly bar END time allowed for an entry window ending at t."""
    m = t.hour * 60 + t.minute
    k = math.ceil((m - bar_minute) / 60)
    v = bar_minute + 60 * k
    return dt.time(v // 60, v % 60) if v < 24 * 60 else dt.time(23, 59)


class Sym:
    def __init__(self, ysym, tz):
        rows = fetch(ysym, "730d", "1h")
        self.days = {}
        for r in rows:
            lt = dt.datetime.fromtimestamp(r[0], tz)
            self.days.setdefault(lt.date(), []).append((lt, r[1], r[2], r[3], r[4], r[5]))
        self.dates = sorted(self.days)
        self.prev = {}
        for a, b in zip(self.dates, self.dates[1:]):
            self.prev[b] = self.days[a][-1][4]


def replay_odds(sym, d, start_t, flat, entry, stop, targets, n=600):
    """The Time Machine check on hourly bars: 60 sessions before day d, bootstrap the rest of the day."""
    past = [x for x in sym.dates if x < d][-60:]
    if len(past) < 20:
        return None
    pool = {}
    for x in past:
        v = sym.days[x]
        for a, c in zip(v, v[1:]):
            s = c[0].time()
            if start_t <= s and s < flat:
                pool.setdefault(s.strftime("%H:%M"), []).append((c[2] / a[4], c[3] / a[4], c[4] / a[4]))
    slots = sorted(pool)
    if not slots:
        return None
    rnd = random.Random(7)
    paths = []
    for _ in range(n):
        p, path = entry, []
        for s in slots:
            h, l, c = rnd.choice(pool[s])
            path.append((p * h, p * l))
            p *= c
        paths.append((path, p))
    out = []
    for tgt in targets:
        hit = stp = 0
        tot = 0.0
        for path, pend in paths:
            x = None
            for hi, lo in path:
                if lo <= stop:
                    x = stop; stp += 1; break
                if hi >= tgt:
                    x = tgt; hit += 1; break
            tot += (x if x is not None else pend) - entry
        out.append({"target": tgt, "p_target": hit / n, "p_stop": stp / n, "avg_per_share": tot / n})
    return out


def eur_target_price(eur, qty, px, fee, tax, fxr):
    return math.ceil((eur * fxr / qty + px * (1 + fee + tax)) / (1 - fee) * 100) / 100


class DayBot:
    def __init__(self, name, cfg, nostop=False, target_eur=None, be_bars=None, budget=1000.0):
        self.name, self.cfg, self.nostop, self.fixed_target, self.be_bars = name, cfg, nostop, target_eur, be_bars
        self.cfg["budget_eur"] = budget
        self.trades = []
        self.open = {}          # market -> trade carried over days (no-stop bots)

    def plan(self, mk, sym, d, t_dec, setup, fx):
        cfg = self.cfg
        px, stop = setup["close"], setup["stop"]
        r = px - stop
        fee = mk.get("fx_fee_pct", 0) / 100
        fxr = fx if mk["currency"] == "USD" else 1.0
        tax = code_tax(setup["ticker"])
        loss_ps = r + fee * (px + stop) + tax * px
        qty = math.floor(min(0.75 * cfg["risk_per_trade_eur"] * fxr / loss_ps, 0.95 * cfg["budget_eur"] * fxr / px) * 100) / 100
        if qty * px < 10 * fxr:
            return None
        if mk.get("target_eur"):
            targets = [eur_target_price(e, qty, px, fee, tax, fxr) for e in mk["target_eur"]]
        else:
            targets = [px + k * r for k in (1.0, 1.5, 2.0)]
            targets = [t for t in targets if 100 * (t / px - 1) >= mk.get("min_target_pct", 0)] or [px + 2 * r]
        rp = replay_odds(sym, d, t_dec, hm(mk["flat_by"]), px, stop, targets)
        if not rp:
            return None
        best = max(rp, key=lambda x: x["avg_per_share"])
        if mk.get("min_p_target") is not None:
            ok = [x for x in rp if x["p_target"] >= mk["min_p_target"] and x["p_target"] > x["p_stop"]]
            rr = mk.get("min_reward_risk", cfg.get("min_reward_risk"))
            if rr and ok:
                ok = [x for x in ok if x["target"] - px >= rr * r]
            if not ok:
                return None
            best = max(ok, key=lambda x: x["avg_per_share"])
        if (best["avg_per_share"] - fee * 2 * px - tax * px) * qty <= 0:
            return None
        return {"qty": qty, "target": best["target"], "p": round(best["p_target"], 2)}

    def setups(self, mk, syms, d, t_dec, held):
        out = []
        or_end = None
        for ysym, (ticker, sym) in syms.items():
            if ticker in held or ticker in NEVER or ysym in NEVER or d not in sym.days or d not in sym.prev:
                continue
            bars = sym.days[d]
            first = bars[0]
            or_end = (first[0] + dt.timedelta(hours=1)).time()
            done = [b for b in bars if (b[0] + dt.timedelta(hours=1)).time() <= t_dec]
            if len(done) < 2:
                continue
            hi, lo = first[2], first[3]
            close = done[-1][4]
            if close < mk["min_price"] or close <= sym.prev[d]:
                continue
            if not (hi < close <= hi * 1.01):
                continue
            stop = math.floor((hi + lo) / 2 * 100) / 100
            if not (0.003 * close <= close - stop <= 0.025 * close):
                continue
            out.append({"yahoo": ysym, "ticker": ticker, "close": close, "stop": stop,
                        "chg": close / sym.prev[d] - 1, "tv": sum(b[4] * b[5] for b in done)})
        out.sort(key=lambda p: (-p["chg"], -p["tv"]))
        return out

    def walk(self, mk, tr, bars):
        """bars after entry (possibly over several days for no-stop). Returns (price, why, time) or None."""
        fee = mk.get("fx_fee_pct", 0) / 100
        flat = hm(mk["flat_by"])
        stop, moved = tr["stop"], False
        be_r = self.cfg.get("breakeven_at_r")
        for i, b in enumerate(bars):
            lt, o, h, l, c = b[0], b[1], b[2], b[3], b[4]
            tgt = tr["target"]
            if self.be_bars is not None and i >= self.be_bars:
                tgt = min(tgt, math.ceil(tr["entry"] * 100) / 100)
            if not self.nostop and l <= stop:
                return min(stop, o), ("break-even" if moved else "stop"), lt
            if h >= tgt:
                return max(tgt, o) if o > tgt else tgt, ("target" if tgt == tr["target"] else "break-even"), lt
            if be_r and not self.nostop and not moved and h >= tr["entry"] + be_r * (tr["entry"] - tr["stop"]):
                stop, moved = math.ceil(tr["entry"] * (1 + fee) / (1 - fee) * 100) / 100 + 0.01, True
            if not self.nostop and (lt + dt.timedelta(hours=1)).time() >= flat:
                return c, "close", lt
        if not self.nostop and bars:
            return bars[-1][4], "close", bars[-1][0]
        return None

    def finish(self, mk, tr, exit_p, why, when):
        fee = mk.get("fx_fee_pct", 0) / 100
        fx = tr["fx"] if mk["currency"] == "USD" else 1.0
        spread = EU_SPREAD if mk["currency"] == "EUR" else 0.0
        tax = code_tax(tr["ticker"])
        pnl = (exit_p - tr["entry"]) * tr["qty"] - (fee + spread) * (tr["entry"] + exit_p) * tr["qty"] - tax * tr["entry"] * tr["qty"]
        tr.update(exit=round(exit_p, 4), why=why, closed=when.strftime("%Y-%m-%d %H:%M"), pnl_eur=round(pnl / fx, 2))
        self.trades.append(tr)
        return tr

    def run_market(self, name, mk, fxs):
        tz = ZoneInfo(mk["tz"])
        uni = load(mk["universe"], {})
        syms = {}
        for ysym, ticker in uni.items():
            if ysym in NEVER or ticker in NEVER:
                continue
            s = SYMS.get((ysym, mk["tz"])) or Sym(ysym, tz)
            SYMS[(ysym, mk["tz"])] = s
            if s.dates:
                syms[ysym] = (ticker, s)
        all_days = sorted({d for _, s in syms.values() for d in s.dates if START <= d <= END})
        bar_min = 30 if name == "US" else 0
        e0, e1 = hm(mk["entry"][0]), ceil_hour_end(hm(mk["entry"][1]), bar_min)
        maxn = self.cfg.get("max_trades_per_day", 1)
        for d in all_days:
            if d.weekday() >= 5 or (name == "US" and d.isoformat() in ("2026-11-27", "2026-12-24")):
                continue
            fx = fxs.get(d) or 1.10
            op = self.open.get(name)
            if op:                                    # no-stop bot still holding from an earlier day
                s = syms[op["yahoo"]][1]
                res = self.walk(mk, op, [b for b in s.days.get(d, [])])
                if not res:
                    continue
                self.finish(mk, op, *res)
                del self.open[name]
                t_free = (res[2] + dt.timedelta(hours=1)).time()
            else:
                t_free = dt.time(0, 0)
            n, traded, stopped = 0, set(), False
            dec_times = sorted({(b[0] + dt.timedelta(hours=1)).time() for _, s in syms.values() for b in s.days.get(d, [])})
            for t_dec in dec_times:
                if n >= maxn or stopped or name in self.open:
                    break
                if t_dec < e0 or t_dec > e1 or t_dec <= t_free:
                    continue
                for st in self.setups(mk, syms, d, t_dec, traded)[:3]:
                    s = syms[st["yahoo"]][1]
                    pl = self.plan(mk, s, d, t_dec, st, fx)
                    if not pl:
                        continue
                    entry = st["close"] * 1.0002
                    tr = {"bot": self.name, "market": name, "date": d.isoformat(), "ticker": st["ticker"], "yahoo": st["yahoo"],
                          "opened": f"{d} {t_dec.strftime('%H:%M')}", "entry": entry, "stop": st["stop"],
                          "target": pl["target"], "qty": pl["qty"], "fx": fx, "odds": pl["p"]}
                    if self.nostop:
                        qty = math.floor(0.97 * self.cfg["budget_eur"] * (fx if mk["currency"] == "USD" else 1) / entry * 100) / 100
                        tax = code_tax(st["ticker"])
                        need = self.fixed_target + (2 * EU_SPREAD + tax) * entry * qty   # target is profit after costs
                        tr.update(qty=qty, stop=0.0, target=math.ceil((entry + need / qty) * 100) / 100)
                    n += 1
                    traded.add(st["ticker"])
                    after = [b for b in s.days[d] if (b[0] + dt.timedelta(hours=1)).time() > t_dec]
                    if self.nostop:
                        later = [b for x in s.dates if d < x <= END for b in s.days[x]]
                        res = self.walk(mk, tr, after + later)
                        if not res:
                            tr["last"] = (later or after or [[None] * 5])[-1][4]
                            self.open[name] = tr
                            break
                        if res[2].date() != d:            # closed on a later day: replay continues there
                            self.finish(mk, tr, *res)
                            stopped = True
                            break
                    else:
                        res = self.walk(mk, tr, after)
                    if not res:                           # signal on the day's last bar: out at the same price
                        res = (st["close"], "close", s.days[d][-1][0])
                    done = self.finish(mk, tr, *res)
                    t_free = (res[2] + dt.timedelta(hours=1)).time()
                    if self.cfg.get("stop_after_loss") and not self.nostop and done["pnl_eur"] < 0:
                        stopped = True
                    break
            # no-stop bots that closed on a later day: skip ahead to that day
            if self.nostop and self.trades and self.trades[-1]["closed"][:10] > d.isoformat():
                self.skip_until = self.trades[-1]["closed"][:10]
        return

    def run(self, fxs):
        for name, mk in self.cfg["markets"].items():
            if mk.get("enabled") is False:
                continue
            mk = {**mk, "name": name}
            if self.nostop:
                self.run_nostop(name, mk, fxs)
            else:
                self.run_market(name, mk, fxs)

    def run_nostop(self, name, mk, fxs):
        """Bots C/E: one trade at a time, no stop, held until the profit target fills (can take days)."""
        busy_until = None
        orig = self.run_market
        # simple driver: reuse run_market day by day but block days while a trade is open
        tz = ZoneInfo(mk["tz"])
        uni = load(mk["universe"], {})
        syms = {}
        for ysym, ticker in uni.items():
            s = SYMS.get((ysym, mk["tz"])) or Sym(ysym, tz)
            SYMS[(ysym, mk["tz"])] = s
            if s.dates and ysym not in NEVER:
                syms[ysym] = (ticker, s)
        all_days = sorted({d for _, s in syms.values() for d in s.dates if START <= d <= END})
        e0, e1 = hm(mk["entry"][0]), ceil_hour_end(hm(mk["entry"][1]), 0)
        maxn = self.cfg.get("max_trades_per_day", 1)
        for d in all_days:
            if d.weekday() >= 5:
                continue
            free_at = dt.time(0, 0)
            if busy_until:
                if busy_until.date() > d:
                    continue
                free_at = (busy_until + dt.timedelta(hours=1)).time()
                busy_until = None
            n, traded = 0, set()
            dec_times = sorted({(b[0] + dt.timedelta(hours=1)).time() for _, s in syms.values() for b in s.days.get(d, [])})
            for t_dec in dec_times:
                if n >= maxn or busy_until or name in self.open:
                    break
                if t_dec < e0 or t_dec > e1 or t_dec <= free_at:
                    continue
                for st in self.setups(mk, syms, d, t_dec, traded)[:3]:
                    s = syms[st["yahoo"]][1]
                    if not self.plan(mk, s, d, t_dec, st, 1.0):
                        continue
                    entry = st["close"] * 1.0002
                    qty = math.floor(0.97 * self.cfg["budget_eur"] / entry * 100) / 100
                    tax = code_tax(st["ticker"])
                    need = self.fixed_target + (2 * EU_SPREAD + tax) * entry * qty
                    tr = {"bot": self.name, "market": name, "date": d.isoformat(), "ticker": st["ticker"], "yahoo": st["yahoo"],
                          "opened": f"{d} {t_dec.strftime('%H:%M')}", "entry": entry, "stop": 0.0,
                          "target": math.ceil((entry + need / qty) * 100) / 100, "qty": qty, "fx": 1.0}
                    n += 1
                    traded.add(st["ticker"])
                    after = [b for b in s.days[d] if (b[0] + dt.timedelta(hours=1)).time() > t_dec]
                    later = [b for x in s.dates if d < x <= END for b in s.days[x]]
                    res = self.walk(mk, tr, after + later)
                    if not res:
                        last = (later or after)[-1]
                        tr["last"] = last[4]
                        fee_cost = (2 * EU_SPREAD + tax) * entry * qty
                        tr["open_pnl_eur"] = round((last[4] - entry) * qty - fee_cost, 2)
                        self.open[name] = tr
                    else:
                        self.finish(mk, tr, *res)
                        if res[2].date() != d:
                            busy_until = res[2]
                        else:
                            free_at = (res[2] + dt.timedelta(hours=1)).time()
                    break


SYMS = {}


def fx_series():
    return {r[0]: r[4] for r in daily("EURUSD=X", "2y")}


def summary(trades, open_pos=None):
    pn = [t["pnl_eur"] for t in trades]
    eq = peak = dd = 0.0
    for p in pn:
        eq += p; peak = max(peak, eq); dd = min(dd, eq - peak)
    months = {}
    for t in trades:
        months[t["closed"][:7]] = round(months.get(t["closed"][:7], 0) + t["pnl_eur"], 2)
    out = {"trades": len(pn), "won": sum(p > 0 for p in pn), "lost": sum(p < 0 for p in pn),
           "total_eur": round(sum(pn), 2), "best_eur": max(pn, default=0), "worst_eur": min(pn, default=0),
           "worst_drawdown_eur": round(dd, 2), "months": months,
           "losing_months": sum(1 for v in months.values() if v < 0)}
    if open_pos:
        out["still_open_unrealised_eur"] = round(sum(o.get("open_pnl_eur", 0) for o in open_pos), 2)
    return out


def run_day():
    fxs = fx_series()
    cfgs = {
        "Bot A": (load("trader/big1000.json"), {}),
        "Bot B": (load("trader/botB_paper.json"), {}),
        "Bot C": (load("trader/botC_paper.json"), {"nostop": True, "target_eur": 3.0}),
        "Bot D": (load("trader/botD_paper.json"), {}),
        "Bot E": (load("trader/botE_paper.json"), {"nostop": True, "target_eur": 0.15, "be_bars": 1}),
    }
    only = sys.argv[2:] or list(cfgs)
    out = load("trader/year_replay_day.json", {}) or {}
    for name in only:
        cfg, kw = cfgs[name]
        t0 = time.time()
        bot = DayBot(name, json.loads(json.dumps(cfg)), **kw)
        bot.run(fxs)
        out[name] = {"summary": summary(bot.trades, list(bot.open.values())), "trades": bot.trades,
                     "open": list(bot.open.values())}
        print(name, json.dumps(out[name]["summary"]), f"{time.time() - t0:.0f}s", flush=True)
        json.dump(out, open(os.path.join(ROOT, "trader/year_replay_day.json"), "w"), indent=1)


# ====================================================================== slow bots (daily)
def series_between(rows, a, b):
    return [r for r in rows if a <= r[0] <= b]


def first_days_of_months(days):
    seen, out = set(), []
    for d in days:
        if d.strftime("%Y-%m") not in seen:
            seen.add(d.strftime("%Y-%m")); out.append(d)
    return out


def momentum(market):
    """Monthly top-10 momentum, EUR 1,000 fixed each month (profits taken out)."""
    if market == "US":
        import gzip as gz
        big = os.environ.get("BIG_CACHE", "/tmp/bigcache")
        us = load("autopilot/universe_big_us.json", [])
        dv = []
        for s in us:
            p = os.path.join(big, s + ".json.gz")
            if os.path.exists(p):
                rows = json.load(gz.open(p, "rt"))
                if len(rows) > 260:
                    tail = rows[-60:]
                    dv.append((sum(r[6] * r[5] for r in tail) / len(tail), s))
        dv.sort(reverse=True)
        cands, fee = [s for _, s in dv[:400]], 0.0015
    else:
        cands, fee = list(load("autopilot/universe_big_eu.json", {})), 0.001
    data = {}
    for s in cands:
        if s in NEVER:
            continue
        rows = daily(s)
        if len(rows) > 300:
            data[s] = {r[0]: (r[6], r[4] * r[5]) for r in rows}
    idx = daily("SPY" if market == "US" else "EXS1.DE")
    days = [r[0] for r in idx if START <= r[0] <= END]
    rebal = first_days_of_months(days)
    allday = [r[0] for r in idx]
    months, picks_log, prev = [], [], set()
    for k, rd in enumerate(rebal):
        hist = [x for x in allday if x <= rd]
        if len(hist) < 253:
            continue
        d22, d253, d60 = hist[-22], hist[-253], hist[-60:]
        ok = {s: v for s, v in data.items() if rd in v and d22 in v and d253 in v}
        liq = sorted(ok, key=lambda s: -sum(v[1] for x, v in ((x, ok[s].get(x, (0, 0))) for x in d60)) / 60)[:200]
        score = sorted(((ok[s][d22][0] / ok[s][d253][0] - 1, s) for s in liq), reverse=True)
        picks = [s for _, s in score[:10]]
        end = rebal[k + 1] if k + 1 < len(rebal) else days[-1]
        rets = []
        for s in picks:
            v = data[s]
            e = v.get(end) or v[max(x for x in v if x <= end)]
            rets.append(e[0] / v[rd][0] - 1)
        turnover = len(set(picks) - prev) / 10
        r = sum(rets) / len(rets) - 2 * fee * turnover
        months.append({"from": rd.isoformat(), "to": end.isoformat(), "picks": picks, "ret_pct": round(100 * r, 2),
                       "pnl_eur": round(1000 * r, 2)})
        prev = set(picks)
    tot = round(sum(m["pnl_eur"] for m in months), 2)
    return {"months": months, "total_eur": tot, "losing_months": sum(m["pnl_eur"] < 0 for m in months),
            "worst_month_eur": min(m["pnl_eur"] for m in months), "best_month_eur": max(m["pnl_eur"] for m in months)}


def earnings_j():
    """Bot J: 8-K 2.02 results + close up >=5% on the reaction day -> EUR 100, sell 10 trading days later."""
    univ = load("autopilot/universe_earnings_us.json", {})
    sec = {"User-Agent": "PaperBot research-bot@example.org"}
    spy = [r[0] for r in daily("SPY")]
    sigs = []
    for s, info in univ.items():
        if s in NEVER:
            continue
        p = os.path.join(CACHE, f"sec_{info['cik']}.json")
        if not os.path.exists(p):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"https://data.sec.gov/submissions/CIK{int(info['cik']):010d}.json", headers=sec), timeout=20) as r:
                    rec = json.load(r)["filings"]["recent"]
                json.dump({k: rec[k] for k in ("form", "items", "acceptanceDateTime")}, open(p, "w"))
            except Exception:
                continue
            time.sleep(0.15)
        rec = json.load(open(p))
        rows = daily(s)
        px = {r[0]: r[6] for r in rows}
        for f, it, acc in zip(rec["form"], rec["items"], rec["acceptanceDateTime"]):
            if f != "8-K" or "2.02" not in it:
                continue
            t = dt.datetime.fromisoformat(acc.replace("Z", "+00:00")).astimezone(NY)
            rd = t.date() + (dt.timedelta(1) if t.hour >= 16 else dt.timedelta(0))
            rd = next((x for x in spy if x >= rd), None)
            if not rd or not (START <= rd <= END) or rd not in px:
                continue
            i = spy.index(rd)
            prevd = spy[i - 1]
            if prevd not in px:
                continue
            jump = px[rd] / px[prevd] - 1
            if jump >= 0.05:
                sigs.append((rd, jump, s))
    sigs = sorted(set(sigs), key=lambda x: (x[0], -x[1]))
    openp, closed, skipped = [], [], 0
    for d in [x for x in spy if START <= x <= END]:
        still = []
        for p in openp:
            if spy.index(d) - spy.index(p["d"]) >= 10:
                v = dict((r[0], r[6]) for r in daily(p["s"]))
                ex = v.get(d) or v[max(x for x in v if x <= d)]
                pnl = 100 * (ex / p["px"] - 1) - 2 * 0.0015 * 100
                closed.append({"sym": p["s"], "bought": p["d"].isoformat(), "sold": d.isoformat(), "jump_pct": round(100 * p["j"], 1),
                               "pnl_eur": round(pnl, 2)})
            else:
                still.append(p)
        openp = still
        for rd, j, s in [x for x in sigs if x[0] == d]:
            if len(openp) >= 10:
                skipped += 1; continue
            v = dict((r[0], r[6]) for r in daily(s))
            openp.append({"s": s, "d": d, "j": j, "px": v[d]})
    unreal = 0.0
    for p in openp:
        v = dict((r[0], r[6]) for r in daily(p["s"]))
        unreal += 100 * (v[max(v)] / p["px"] - 1) - 0.3
    pn = [c["pnl_eur"] for c in closed]
    return {"trades": len(pn), "won": sum(x > 0 for x in pn), "total_eur": round(sum(pn), 2), "skipped_full": skipped,
            "still_open_unrealised_eur": round(unreal, 2), "worst_eur": min(pn, default=0), "best_eur": max(pn, default=0),
            "trades_list": closed}


def cfd_bots():
    sys.path.insert(0, os.path.join(ROOT, "autopilot"))
    import cfd_paper as C
    res = {}
    # Bot G
    tr_all = []
    for name, (sym, spread) in C.G_MARKETS.items():
        b = [(r[0].isoformat(), r[1], r[2], r[3], r[4]) for r in daily(sym)]
        op = None
        for i, bar in enumerate(b):
            if i == 0 or bar[0] < START.isoformat() or bar[0] > END.isoformat():
                continue
            if op:
                x = C.step_trade(op, bar, 0.02, 0.08, 60)
                if x:
                    tr_all.append({"market": name, "opened": op["opened"], "closed": bar[0], "why": x[1],
                                   "pnl_eur": C.close_pnl("long", op["entry"], x[0], spread, op["opened"], bar[0])})
                    op = None
                continue
            if bar[4] <= b[i - 1][4] * 0.97:
                op = {"side": "long", "opened": bar[0], "entry": bar[4]}
        if op:
            last = b[-1]
            tr_all.append({"market": name, "opened": op["opened"], "closed": None, "why": "still open",
                           "pnl_eur": C.close_pnl("long", op["entry"], last[4], spread, op["opened"], last[0])})
    res["Bot G"] = tr_all
    # Bot G2
    name, sym, spread = C.G2_MARKET
    b = [(r[0].isoformat(), r[1], r[2], r[3], r[4]) for r in daily(sym)]
    closes = [x[4] for x in b]
    tr2, op = [], None
    for i, bar in enumerate(b):
        if i < 200 or bar[0] < START.isoformat() or bar[0] > END.isoformat():
            continue
        if op:
            x = C.step_trade(op, bar, 0.02, 0.06, 30)
            if x:
                tr2.append({"side": op["side"], "opened": op["opened"], "closed": bar[0], "why": x[1],
                            "pnl_eur": C.close_pnl(op["side"], op["entry"], x[0], spread, op["opened"], bar[0])})
                op = None
            continue
        ma = sum(closes[i - 199:i + 1]) / 200
        chg = bar[4] / closes[i - 1] - 1
        side = "long" if (bar[4] > ma and chg <= -0.03) else "short" if (bar[4] < ma and chg >= 0.03) else None
        if side:
            op = {"side": side, "opened": bar[0], "entry": bar[4]}
    if op:
        tr2.append({"side": op["side"], "opened": op["opened"], "closed": None, "why": "still open",
                    "pnl_eur": C.close_pnl(op["side"], op["entry"], b[-1][4], spread, op["opened"], b[-1][0])})
    res["Bot G2"] = tr2
    return res


def bot_h():
    a, g = daily("EQQQ.DE"), daily("4GLD.DE")
    pa, pg = {r[0]: r[4] for r in a}, {r[0]: r[4] for r in g}
    days = [d for d in sorted(set(pa) & set(pg)) if START <= d <= END]
    reb = first_days_of_months(days)
    months = []
    for k, d in enumerate(reb):
        e = reb[k + 1] if k + 1 < len(reb) else days[-1]
        r = 0.5 * (pa[e] / pa[d] - 1) + 0.5 * (pg[e] / pg[d] - 1) - 0.001
        months.append({"from": d.isoformat(), "to": e.isoformat(), "pnl_eur": round(1000 * r, 2)})
    return {"months": months, "total_eur": round(sum(m["pnl_eur"] for m in months), 2),
            "losing_months": sum(m["pnl_eur"] < 0 for m in months)}


def overnight_f():
    out = {}
    for t, cost in (("EXS1.DE", 0.0010), ("SPY", 0.0030), ("QQQ", 0.0030)):
        rows = daily(t)
        pn = []
        for a, b in zip(rows, rows[1:]):
            if START <= a[0] and b[0] <= END:
                pn.append(1000 * (b[1] / a[4] - 1 - cost))
        out[t] = {"nights": len(pn), "won": sum(p > 0 for p in pn), "total_eur": round(sum(pn), 2),
                  "worst_night_eur": round(min(pn), 2)}
    # pick track: German/Dutch stock with the best 60-session average overnight move (must beat 0.10%)
    uni = load("autopilot/zerotax_universe.json", {})
    data = {s: daily(s) for s in uni if s not in NEVER}
    data = {s: r for s, r in data.items() if len(r) > 100}
    on = {s: {r[i + 1][0]: (r[i][0], r[i + 1][1] / r[i][4] - 1) for i in range(len(r) - 1)} for s, r in data.items()}
    days = sorted({r[0] for rows in data.values() for r in rows if START <= r[0] <= END})
    pn, picks = [], {}
    for d in days[:-1]:
        best = None
        for s, rows in data.items():
            ds = [r[0] for r in rows]
            if d not in ds:
                continue
            i = ds.index(d)
            if i < 61 or i + 1 >= len(rows):
                continue
            moves = [rows[j + 1][1] / rows[j][4] - 1 for j in range(i - 60, i)]
            m = sum(moves) / 60
            if best is None or m > best[1]:
                best = (s, m, rows[i][4], rows[i + 1][1])
        if best and best[1] > 0.0010:
            pn.append(1000 * (best[3] / best[2] - 1 - 0.0010))
            picks[best[0]] = picks.get(best[0], 0) + 1
    out["pick"] = {"nights": len(pn), "won": sum(p > 0 for p in pn), "total_eur": round(sum(pn), 2),
                   "worst_night_eur": round(min(pn, default=0), 2), "most_picked": sorted(picks.items(), key=lambda x: -x[1])[:5]}
    return out


def swing():
    uni = load("autopilot/eu_universe.json", {})
    data = {s: daily(s) for s in uni if s not in NEVER}
    data = {s: r for s, r in data.items() if len(r) > 260}
    import bigsearch as B  # noqa
    import numpy as np
    ind = {}
    for s, r in data.items():
        c = np.array([x[4] for x in r])
        ind[s] = {"d": [x[0] for x in r], "c": c, "rsi": B.rsi(c, 3), "ma200": B.sma(c, 200), "ma3": B.sma(c, 3)}
    days = sorted({d for v in ind.values() for d in v["d"] if START <= d <= END})
    openp, closed = [], []
    for d in days:
        still = []
        for p in openp:
            v = ind[p["s"]]
            if d not in v["d"]:
                still.append(p); continue
            i = v["d"].index(d)
            p["held"] += 1
            if v["c"][i] > v["ma3"][i] or p["held"] >= 5:
                tax = code_tax(uni[p["s"]])
                r = v["c"][i] / p["px"] - 1 - 2 * EU_SPREAD - tax
                closed.append({"sym": p["s"], "bought": p["d"].isoformat(), "sold": d.isoformat(), "pnl_eur": round(1000 / 3 * r, 2)})
            else:
                still.append(p)
        openp = still
        sigs = []
        for s, v in ind.items():
            if d not in v["d"] or any(p["s"] == s for p in openp):
                continue
            i = v["d"].index(d)
            if v["rsi"][i] < 15 and v["c"][i] > v["ma200"][i]:
                sigs.append((v["rsi"][i], s, v["c"][i]))
        for r, s, px in sorted(sigs):
            if len(openp) >= 3:
                break
            openp.append({"s": s, "d": d, "px": px, "held": 0})
    pn = [c["pnl_eur"] for c in closed]
    return {"trades": len(pn), "won": sum(x > 0 for x in pn), "total_eur": round(sum(pn), 2),
            "worst_eur": min(pn, default=0), "best_eur": max(pn, default=0)}


def benchmarks():
    out = {}
    for name, t, cost in (("S&P 500 fund (in EUR)", "SPY", 0.0030), ("DAX fund", "EXS1.DE", 0.001)):
        r = [x for x in daily(t) if START <= x[0] <= END]
        ret = r[-1][6] / r[0][6] - 1 - cost
        if t == "SPY":
            fx = fx_series()
            f0 = fx.get(r[0][0]) or fx[min(fx, key=lambda x: abs((x - r[0][0]).days))]
            f1 = fx.get(r[-1][0]) or fx[min(fx, key=lambda x: abs((x - r[-1][0]).days))]
            ret = (1 + ret) * f0 / f1 - 1
        out[name] = round(1000 * ret, 2)
    return out


def run_slow():
    sys.path.insert(0, os.path.join(ROOT, "autopilot"))
    out = load("trader/year_replay_slow.json", {}) or {}
    jobs = {"Momentum US": lambda: momentum("US"), "Bot I (Momentum Europe)": lambda: momentum("EU"),
            "Bot J (earnings)": earnings_j, "CFD": cfd_bots, "Bot H": bot_h, "Bot F (overnight)": overnight_f,
            "Swing": swing, "Benchmarks (just buy and hold EUR 1,000)": benchmarks}
    for name in (sys.argv[2:] or list(jobs)):
        t0 = time.time()
        try:
            out[name] = jobs[name]()
        except Exception as e:
            import traceback; traceback.print_exc()
            out[name] = {"error": str(e)[:300]}
        short = {k: v for k, v in out[name].items() if k not in ("months", "trades_list")} if isinstance(out[name], dict) else out[name]
        print(name, json.dumps(short, default=str)[:600], f"{time.time() - t0:.0f}s", flush=True)
        json.dump(out, open(os.path.join(ROOT, "trader/year_replay_slow.json"), "w"), indent=1, default=str)


if __name__ == "__main__":
    {"day": run_day, "slow": run_slow}[sys.argv[1]]()
