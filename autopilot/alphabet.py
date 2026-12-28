#!/usr/bin/env python3
"""The A-Z bot line-up (user, Mon 28 Dec 2026: "make as many bots up to Z, keep making them learn off each other /
set all original bots as their proper title / there should be a bot for every letter").
PRETEND money only - nothing here sends an order. Never NVDA.

Every bot gets one letter and a plain title. Each night `run` reads every bot's own pretend book, stores the totals
in trader/alphabet_history.json and runs Bot Z.

Bot Z "Team Captain" is how the bots learn from each other. Each Friday it looks at how every other bot did over the
last 20 nights and backs the 3 bots in best form (EUR 1,000 split 3 ways, copying their next week). The scores come
only from results already seen, never later ones. The other bots also share the trader/shared_memory.json avoid list.
Their own rules stay FIXED (tested with no hindsight); changing them on the fly would just fit noise.

  python3 autopilot/alphabet.py run     # nightly: snapshot + Bot Z
  python3 autopilot/alphabet.py list    # print the line-up with each bot's latest total
"""
import datetime as dt
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TR = os.path.join(ROOT, "trader")
HIST = os.path.join(TR, "alphabet_history.json")
Z_START = "2026-12-28"   # user Mon 28 Dec 2026: every bot EUR 1,000 pretend from today
# Bots with their own older books: their total on 28 Dec 2026 is the zero line, so every letter counts from today.
BASE = {"U": 90.39, "I": 1.14, "O": 28.71}

TITLES = {
    "A": "Breakout - German/Dutch stocks breaking their first-hour high, held up to 3 days",
    "B": "Pullback - buys a dip back into an uptrend (watch)",
    "C": "Bigger Win - breakout held up to 10 days for a 4x target",
    "D": "Red-Day Leader - when most stocks are red, buys the strongest one",
    "E": "Uptrend Dip - buys a 2% drop in an uptrend stock (watch)",
    "F": "S&P Trend - S&P 500 fund: in on a 20-day high, out on a 10-day low",
    "G": "Gold Calendar - gold held around the turn of each month",
    "H": "Nasdaq + Gold - 50/50, rebalanced monthly",
    "I": "Momentum Europe - top 10 European stocks of the past year",
    "J": "Earnings Winners - buys a 5%+ results-day jump, holds 2 weeks",
    "K": "Long-term Builder - the whole world stock market (MSCI World fund), bought and held; for the girlfriend's EUR 1,000",
    "L": "Lab Team - the 6 night-lab strategies (gap-down recover, 7% drop ...)",
    "M": "Market Rotation - the 3 strongest of 10 world markets, monthly",
    "N": "Nasdaq Swing - Nasdaq CFD after a 2% day move (was G2)",
    "O": "Overnight - DAX fund bought at the close, sold next morning",
    "P": "Pacific - the strongest Asian fund each month",
    "Q": "Japan Dip - Nikkei fund after a 1% down day, held 20 days",
    "R": "Reversal - each Friday the 3 biggest 2-week fallers among strong US stocks",
    "S": "Sectors - the 2 strongest US sectors each month",
    "T": "Gap-and-Go - EU stock gapping up in an uptrend",
    "U": "Momentum US - top 5 US stocks of the past year, monthly",
    "V": "Gold Vault - gold while its 12-month trend is up (watch, failed 2026 test)",
    "W": "Swing - EU dip-buy (RSI) above the 200-day average, up to 10 days",
    "X": "Early Breakout - EU breakout in the first hours",
    "Y": "Strong Close - EU stock closing near its high in an uptrend",
    "Z": "Team Captain - backs the 3 bots in best form each week (learns from the others)",
}


def _j(name, default=None):
    try:
        return json.load(open(os.path.join(TR, name)))
    except Exception:  # noqa: BLE001
        return default


def snapshot():
    """Latest pretend total (EUR, since that bot's start) for every lettered bot that has a book."""
    out = {}
    team = (_j("team_paper_state.json", {}) or {}).get("bots", {})
    tmap = {"A": "Bot A (day breakout)", "B": "Bot B (pullback, watch)", "C": "Bot C (hold for a bigger win)",
            "E": "Bot E (dip, watch)", "F": "Bot F", "G": "Bot G", "H": "Bot H", "N": "Bot G2", "W": "Swing",
            "J": "Bot J", "T": "Day bot: gap-and-go (new)", "X": "Day bot: early breakout (new)",
            "Y": "Day bot: strong close (new)"}
    for k, name in tmap.items():
        if name in team and "total_eur" in team[name]:
            out[k] = team[name]["total_eur"]
    d = _j("botD_red_state.json")
    if d:
        out["D"] = d.get("total_eur", 0.0)
    for k, f in (("I", "eu_momentum_paper_state.json"), ("U", "momentum_paper_state.json")):
        b = _j(f)
        if b:
            eq = (b.get("last_mark") or {}).get("equity_eur") or b.get("equity_eur")
            if eq:
                out[k] = round(eq - 1000, 2)
    lab = _j("lab_team.json")
    if lab:
        out["L"] = lab.get("team_total_eur", 0.0)
    nb = (_j("new_bots_paper.json", {}) or {}).get("bots", {})
    for k, name in (("K", "Bot K (world fund, held)"), ("M", "Bot M (market rotation)"), ("R", "Bot R (US weekly reversal)"), ("S", "Bot S (US sector rotation)")):
        if name in nb:
            out[k] = nb[name]["total_eur"]
    ga = (_j("gold_asia_paper.json", {}) or {}).get("bots", {})
    for k, name in (("P", "Bot Asia (rotation)"), ("Q", "Bot Asia (Nikkei dip)"), ("V", "Bot Gold (watch - failed 2026 test)")):
        if name in ga:
            out[k] = ga[name]["total_eur"]
    o = _j("overnight_paper_state.json")
    if o:
        out["O"] = round(sum(n.get("cost_0.05pct", 0) for n in o["tracks"]["etf"]["nights"]), 2)
    return {k: round(float(v or 0) - BASE.get(k, 0), 2) for k, v in out.items()}


def kill_switch(h, snap, today):
    """User rule 6 (Mon 28 Dec 2026): if a bot falls 1.5x its worst tested drop from its best value, close everything
    and stop it until the user says. Pretend bots: its value is frozen and Bot Z won't back it.
    Limits: trader/kill_switch.json (from autopilot/robust.py). To restart a bot the user names, add its letter to
    "resume" in trader/kill_switch.json (its peak then restarts from the frozen value)."""
    ks = _j("kill_switch.json", {})
    lim = ks.get("limits", {})
    st = h.setdefault("kill", {"peak": {}, "killed": {}})
    for L in ks.get("resume", []):
        if L in st["killed"]:
            st["killed"].pop(L)
            st["peak"][L] = snap.get(L, 0)
    for L, v in list(snap.items()):
        if L in st["killed"]:
            snap[L] = st["killed"][L]["frozen_eur"]
            continue
        st["peak"][L] = max(st["peak"].get(L, 0.0), v)
        if L in lim and st["peak"][L] - v >= lim[L]["limit_eur"]:
            st["killed"][L] = {"date": today, "frozen_eur": v, "drop_eur": round(st["peak"][L] - v, 2),
                               "limit_eur": lim[L]["limit_eur"]}


def run(today=None):
    today = (today or dt.date.today()).isoformat()
    h = _j("alphabet_history.json", {"snapshots": {}, "z": {"picks": [], "since": None, "total_eur": 0.0, "log": []}})
    snaps = h["snapshots"]
    prev_day = max((d for d in snaps if d < today), default=None)
    snaps[today] = snapshot()
    kill_switch(h, snaps[today], today)
    z = h["z"]
    if today < Z_START:        # the 2027 team books restart on 4 Jan; Z only scores from then (no reset jumps)
        snaps[today]["Z"] = 0.0
        json.dump(h, open(HIST, "w"), indent=1)
        return h
    # Z's P&L tonight: average change of the bots it backs (copying EUR 333 behind each)
    if prev_day and z["picks"]:
        ch = [snaps[today].get(k, 0) - snaps[prev_day].get(k, 0) for k in z["picks"]
              if k in snaps[today] and k in snaps[prev_day]]
        day = round(sum(ch) / 3, 2) if ch else 0.0
        z["total_eur"] = round(z["total_eur"] + day, 2)
        z["log"].append({"date": today, "picks": z["picks"], "eur": day})
    # Fridays: re-pick the 3 bots in best form over the last 20 nights (needs 5+ nights of history)
    days = sorted(snaps)
    if dt.date.fromisoformat(today).weekday() == 4 and len(days) >= 5:
        base = days[max(0, len(days) - 21)]
        form = sorted(((snaps[today][k] - snaps[base].get(k, 0), k) for k in snaps[today]
                       if k not in ("Z", "V", "B", "E") and k not in h.get("kill", {}).get("killed", {})), reverse=True)
        z["picks"] = [k for f, k in form[:3] if f > 0]
        z["since"] = z["since"] or today
        z["last_pick"] = {"date": today, "form_eur": {k: round(f, 2) for f, k in form[:6]}}
    snaps[today]["Z"] = z["total_eur"]
    json.dump(h, open(HIST, "w"), indent=1)
    return h


def listing():
    h = _j("alphabet_history.json", {"snapshots": {}})
    last = h["snapshots"][max(h["snapshots"])] if h.get("snapshots") else snapshot()
    for k, t in TITLES.items():
        v = last.get(k)
        dead = " [KILL SWITCH - stopped until you say]" if k in h.get("kill", {}).get("killed", {}) else ""
        print(f"{k}  {t}  ->  {'n/a' if v is None else f'{v:+.2f} EUR'}{dead}")


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "list"
    if cmd == "run":
        h = run()
        print(json.dumps(h["snapshots"][max(h["snapshots"])]))
    else:
        listing()
