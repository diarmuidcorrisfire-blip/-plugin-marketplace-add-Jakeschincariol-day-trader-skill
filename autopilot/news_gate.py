#!/usr/bin/env python3
"""Daily news gate for the autopilot (uses the trader-news skill's own fetch / tag code).

Reads the last 36 hours of Yahoo Finance headlines for every stock the autopilot may trade and
writes trader/avoid.json: stocks with earnings, legal, risk, halt or downgrade news are skipped
that day (news makes the replay odds meaningless). Claude adds names from its forum / news search
under "manual" (kept between runs, each with a reason and an expiry date).
  python3 autopilot/news_gate.py
"""
import datetime as dt, json, os, re, sys, urllib.request
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "skills", "trader-news"))
import news as N  # noqa: E402

EVENT = [  # headline-only patterns for news that makes a stock unpredictable today
    ("earnings", re.compile(r"\b(reports?|reported|posts?|beats?|miss(es|ed)?|tops)\b.{0,40}\b(earnings|results|quarter|estimates)\b"
                            r"|\bearnings (call|date|preview|report|this week|on (mon|tues|wednes|thurs|fri)day)\b"
                            r"|\bheads? into\b.{0,30}\bearnings\b|\bQ[1-4] (results|earnings)\b|\bguidance\b", re.I)),
    ("downgrade", re.compile(r"\bdowngrade[sd]?\b|\bcuts? (its |the )?(price )?target\b|\b(cut|lowered|downgraded) to (sell|underperform|neutral)\b", re.I)),
    ("legal", re.compile(r"\blawsuit\b|\bsued\b|\bprobe\b|\binvestigation\b|\bSEC charges\b|\bantitrust\b", re.I)),
    ("risk", re.compile(r"\brecall\b|\bbankruptcy filing\b|\bfiles? for bankruptcy\b|\bdefault(s|ed)?\b|\bdelist|\bhack(ed)?\b|\bdata breach\b|\bpauses?\b.{0,30}\b(shipments|production)\b", re.I)),
    ("halt", re.compile(r"\btrading (halt|pause|suspen)|\bhalted\b", re.I)),
    ("plunge", re.compile(r"\b(plunges?|plummets?|crash(es)?|tumbles?|sinks?)\b", re.I)),
]

STOPWORDS = {"the", "inc", "corp", "corporation", "company", "co", "group", "holdings", "plc", "sa", "se", "ag", "nv", "ab", "asa", "spa"}


def names(syms):
    """First distinctive word of each company name (cached in trader/names.json), e.g. AMD -> 'Advanced', MRVL -> 'Marvell'."""
    path = os.path.join(ROOT, "trader", "names.json")
    cache = N.load_json(path) or {}
    for s in syms:
        if s in cache:
            continue
        try:
            url = f"https://query1.finance.yahoo.com/v8/finance/chart/{s}?range=1d&interval=1d"
            meta = json.load(urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=20))["chart"]["result"][0]["meta"]
            cache[s] = meta.get("shortName") or meta.get("longName") or ""
        except Exception:
            cache[s] = ""
    json.dump(cache, open(path, "w"), indent=0)
    out = {}
    for s, nm in cache.items():
        words = [w for w in re.findall(r"[A-Za-z][A-Za-z&'.-]+", nm) if w.lower().strip(".") not in STOPWORDS]
        out[s] = words[0] if words else ""
    return out


def mentions(title, sym, word):
    base = sym.split(".")[0]
    if len(base) >= 2 and re.search(r"(?<![A-Za-z])\$?%s(?![A-Za-z])" % re.escape(base), title):
        return True
    return bool(word) and len(word) >= 3 and re.search(r"\b%s" % re.escape(word), title, re.I) is not None


def main():
    path = os.path.join(ROOT, "trader", "avoid.json")
    old = N.load_json(path) or {}
    today = dt.date.today().isoformat()
    manual = [m for m in old.get("manual", []) if m.get("until", today) >= today]
    syms = {}
    for f in ("eu_universe.json", "us_universe.json", "us_dip_universe.json"):
        if os.path.exists(os.path.join(ROOT, "autopilot", f)):
            syms.update(json.load(open(os.path.join(ROOT, "autopilot", f))))
    fetcher = N.Fetcher(pause=0.1)
    now = dt.datetime.now(dt.timezone.utc)
    flagged, errors = {}, []
    items = N.collect(fetcher, set(syms), {}, sec=False, errors=errors)
    word = names(syms)
    word.update({"AMD": "AMD", "GOOGL": "Alphabet", "META": "Meta"})
    for it in items:
        if not mentions(it["title"], it["ticker"], word.get(it["ticker"], "")):
            continue                     # the feed often carries stories about other companies
        if not it.get("time") or now - it["time"] > dt.timedelta(hours=36):
            continue
        why = {label for label, rx in EVENT if rx.search(it["title"])}
        if why:
            flagged.setdefault(it["ticker"], []).append({"why": sorted(why), "title": it["title"][:140]})
    avoid = sorted(set(flagged) | {m["sym"] for m in manual})
    out = {"date": today, "avoid": avoid, "news": flagged, "manual": manual, "errors": errors[:10]}
    json.dump(out, open(path, "w"), indent=1, default=str)
    print(json.dumps({"date": today, "checked": len(syms), "avoid": avoid, "errors": len(errors)}))

if __name__ == "__main__":
    main()
