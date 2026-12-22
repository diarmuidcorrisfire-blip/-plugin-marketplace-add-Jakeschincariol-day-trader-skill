#!/usr/bin/env python3
"""Daily learning for the 5 bots (user, Mon 7 Dec 2026: "I want the 5 bots to talk to each other and learn from each
other; each bot needs to be improving daily").

Every evening this pools the trades of ALL bots, real and pretend (Bot A real, Bots B-E pretend, plus the old
challenge bots' history), and writes what they learned to trader/shared_memory.json. Every bot reads that file
when it looks for a trade (autopilot.find_setups), so a lesson one bot paid for protects all of them:

  avoid       a stock that keeps losing for the bots (>= 3 trades, under 34% wins, net loss)  -> skipped 5 days
  favourites  a stock that keeps winning (>= 3 trades, >= 67% wins, net profit)            -> looked at first, 5 days
  bad_hours   an hour of the day that keeps losing in a market (>= 5 trades, < 30% wins)   -> no entries, 5 days
  odds        if a bot's lower-odds trades (replay p_target < 0.65) lose over >= 6 trades,
              that bot's minimum odds go up by 0.02 (max 0.72). It only ever gets PICKIER.

Guardrails: it never raises a trade size, a risk per trade or a loss cap, never touches Nvidia or the user's own
holdings, makes at most 3 new rules a day, and every rule expires unless the evidence stays. Plain-English notes go
to trader/learning_log.md for the user.

  python3 autopilot/learn.py            # once a day after the close
"""
import datetime as dt, json, os, sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CET = ZoneInfo("Europe/Berlin")
MEM = os.path.join(ROOT, "trader", "shared_memory.json")
LOGMD = os.path.join(ROOT, "trader", "learning_log.md")
LOOKBACK = 30
HOLD_DAYS = 5
MAX_NEW = 3
SOURCES = [  # (state file, bot, real?, config the odds rule may tune)
    ("trader/big1000_state.json", "Bot A", True, "trader/big1000.json"),
    ("trader/botB_paper_state.json", "Bot B", False, "trader/botB_paper.json"),
    ("trader/botC_paper_state.json", "Bot C", False, None),
    ("trader/botD_paper_state.json", "Bot D", False, "trader/botD_paper.json"),
    ("trader/botE_paper_state.json", "Bot E", False, None),
    ("trader/botB_state.json", "Bot B", True, "trader/botB.json"),
    ("trader/botD_state.json", "Bot D", True, "trader/botD.json"),
    ("trader/botE_state.json", "Bot E", True, None),
    ("trader/de1000_state.json", "Bot B (old)", True, None),
    ("trader/week72_state.json", "Bot D (old)", True, None),
    ("trader/nostop_state.json", "Bot C", True, None),
    ("trader/botB_history.json", "Bot B", False, "trader/botB_paper.json"),   # 30-day replay of each bot's rules,
    ("trader/botD_history.json", "Bot D", False, "trader/botD_paper.json"),   # so the bots start with experience
]


def load(p, d):
    try:
        return json.load(open(os.path.join(ROOT, p)))
    except (OSError, ValueError):
        return d


def save(p, obj):
    path = os.path.join(ROOT, p)
    tmp = path + ".tmp"
    json.dump(obj, open(tmp, "w"), indent=1)
    os.replace(tmp, path)


def trades():
    out = []
    for f, bot, real, cfgp in SOURCES:
        for t in load(f, {}).get("trades", []):
            if "pnl_eur" not in t:
                continue
            if t.get("exit_reason", "").startswith("sold by the user"):
                continue                                   # not the bot's own decision
            when = t.get("opened_at") or t.get("opened")
            try:
                w = dt.datetime.fromisoformat(when) if "T" in when else dt.datetime.strptime(when, "%Y-%m-%d %H:%M").replace(tzinfo=CET)
            except (TypeError, ValueError):
                continue
            w = w.astimezone(CET)
            out.append({"bot": bot, "real": real, "cfg": cfgp, "ticker": t["ticker"], "market": t.get("market", "EU"),
                        "date": w.date(), "hour": w.strftime("%H"), "pnl": t["pnl_eur"],
                        "p": (t.get("replay") or {}).get("p_target")})
    return out


def stats(rows):
    n = len(rows)
    w = sum(r["pnl"] > 0 for r in rows)
    return n, w, (w / n if n else 0), round(sum(r["pnl"] for r in rows), 2)


def main():
    today = dt.datetime.now(CET).date()
    until = (today + dt.timedelta(days=HOLD_DAYS + 2)).isoformat()    # ~5 trading days
    rows = [r for r in trades() if (today - r["date"]).days <= LOOKBACK]
    mem = load("trader/shared_memory.json", {"avoid": {}, "favourites": {}, "bad_hours": {}, "odds": {}})
    for k in ("avoid", "favourites", "bad_hours", "odds"):
        mem.setdefault(k, {})
    ts = today.isoformat()
    # expire old rules
    mem["avoid"] = {k: v for k, v in mem["avoid"].items() if v["until"] >= ts}
    mem["favourites"] = {k: v for k, v in mem["favourites"].items() if v["until"] >= ts}
    mem["bad_hours"] = {m: {h: v for h, v in hs.items() if v["until"] >= ts} for m, hs in mem["bad_hours"].items()}
    notes, new = [], 0

    by_t = {}
    for r in rows:
        by_t.setdefault(r["ticker"], []).append(r)
    for tk, rs in sorted(by_t.items(), key=lambda kv: sum(x["pnl"] for x in kv[1])):
        n, w, wr, net = stats(rs)
        bots = sorted({x["bot"] for x in rs})
        if n >= 3 and wr < 0.34 and net < 0 and tk not in mem["avoid"] and new < MAX_NEW:
            mem["avoid"][tk] = {"until": until, "why": f"{w}/{n} wins, {net:+.2f} EUR across {', '.join(bots)}"}
            mem["favourites"].pop(tk, None)
            notes.append(f"🚫 **{tk}** keeps losing ({w}/{n} wins, {net:+.2f} €, {', '.join(bots)}) - every bot skips it for 5 days.")
            new += 1
    for tk, rs in sorted(by_t.items(), key=lambda kv: -sum(x["pnl"] for x in kv[1])):
        n, w, wr, net = stats(rs)
        bots = sorted({x["bot"] for x in rs})
        if n >= 3 and wr >= 0.67 and net > 0 and tk not in mem["favourites"] and tk not in mem["avoid"] and new < MAX_NEW:
            mem["favourites"][tk] = {"until": until, "why": f"{w}/{n} wins, {net:+.2f} EUR across {', '.join(bots)}"}
            notes.append(f"⭐ **{tk}** keeps winning ({w}/{n} wins, {net:+.2f} €, {', '.join(bots)}) - every bot looks at it first for 5 days.")
            new += 1
    by_h = {}
    for r in rows:
        by_h.setdefault((r["market"], r["hour"]), []).append(r)
    for (mkt, h), rs in sorted(by_h.items()):
        n, w, wr, net = stats(rs)
        if n >= 5 and wr < 0.30 and net < 0 and h not in mem["bad_hours"].get(mkt, {}) and new < MAX_NEW:
            mem["bad_hours"].setdefault(mkt, {})[h] = {"until": until, "why": f"{w}/{n} wins, {net:+.2f} EUR"}
            notes.append(f"⏰ Entries at **{h}:00-{h}:59 CET** ({mkt}) keep losing ({w}/{n} wins, {net:+.2f} €) - no new trades in that hour for 5 days.")
            new += 1
    # odds rule per bot (only ever pickier)
    by_bot = {}
    for r in rows:
        if r["cfg"] and r["p"] is not None:
            by_bot.setdefault((r["bot"], r["cfg"]), []).append(r)
    for (bot, cfgp), rs in by_bot.items():
        # only trades AFTER this bot's last odds change count as new evidence (stops re-raising on the same old trades)
        last = mem["odds"].get(bot, {}).get("date")
        low = [r for r in rs if r["p"] < 0.65 and (not last or r["date"].isoformat() > last)]
        n, w, wr, net = stats(low)
        cfg = load(cfgp, None)
        if not cfg or n < 6 or net >= 0 or new >= MAX_NEW or mem["odds"].get(bot, {}).get("date") == ts:   # once a day
            continue
        changed = []
        for name, mk in cfg.get("markets", {}).items():
            cur = mk.get("min_p_target")
            if cur is not None and cur < 0.72:
                mk["min_p_target"] = round(min(0.72, cur + 0.02), 2)
                changed.append(f"{name} {cur:.2f}→{mk['min_p_target']:.2f}")
        if changed:
            cfg.setdefault("_learned", []).append(f"{ts}: min odds {', '.join(changed)} (low-odds trades {w}/{n} wins, {net:+.2f} EUR)")
            save(cfgp, cfg)
            mem["odds"][bot] = {"date": ts, "change": changed}
            notes.append(f"🎯 **{bot}**'s lower-odds trades lost ({w}/{n} wins, {net:+.2f} €) - it now needs better odds: {', '.join(changed)}.")
            new += 1

    # scoreboard the bots share
    board = []
    for bot in sorted({r["bot"] for r in rows}):
        n, w, wr, net = stats([r for r in rows if r["bot"] == bot])
        board.append((net, bot, n, w))
    # the user's own trades (trader/journal.json) join the leaderboard only - never the bots' lessons
    # (user Tue 22 Dec 2026: "On the leader board can you have my trades?")
    cutoff = (today - dt.timedelta(days=30)).isoformat()
    mine = [t for t in load("trader/journal.json", {"trades": []}).get("trades", [])
            if str(t.get("closed", ""))[:10] >= cutoff and t.get("profit_after_fees_eur") is not None]
    if mine:
        net = round(sum(t["profit_after_fees_eur"] for t in mine), 2)
        board.append((net, "You", len(mine), sum(1 for t in mine if t["profit_after_fees_eur"] > 0)))
    board.sort(reverse=True)
    mem["updated"] = ts
    mem["scoreboard_30d"] = [{"bot": b, "trades": n, "wins": w, "net_eur": net} for net, b, n, w in board]
    save("trader/shared_memory.json", mem)

    out = [f"## {today:%a %d %b %Y}", ""]
    out += notes or ["No new lessons today - not enough evidence yet (rules need at least 3-6 trades)."]
    active = len(mem["avoid"]) + len(mem["favourites"]) + sum(len(v) for v in mem["bad_hours"].values())
    out += ["", f"Active shared rules: {len(mem['avoid'])} avoid, {len(mem['favourites'])} favourites, "
            f"{sum(len(v) for v in mem['bad_hours'].values())} bad hours ({active} total).",
            "Scoreboard (last 30 days, real + pretend): " + "; ".join(f"{b} {net:+.2f} € ({w}/{n})" for net, b, n, w in board), ""]
    old = open(LOGMD).read() if os.path.exists(LOGMD) else "# What the bots learned\n\nOne entry per trading day, newest first.\n\n"
    head, _, rest = old.partition("\n\n")
    head2, _, rest2 = rest.partition("\n\n") if rest.startswith("One entry") else ("", "", rest)
    body = rest2 if head2 else rest
    tag = f"## {today:%a %d %b %Y}"                 # re-run on the same day: replace that day's entry, don't duplicate
    if body.startswith(tag):
        nxt = body.find("\n## ", len(tag))
        body = body[nxt + 1:] if nxt >= 0 else ""
    open(LOGMD, "w").write(head + "\n\n" + "One entry per trading day, newest first.\n\n" + "\n".join(out) + "\n" + body)
    print("\n".join(out))


if __name__ == "__main__":
    main()
