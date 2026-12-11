# Making the bots better - for the talk (prepared Tue 8 Dec 2026)

Rule from the user: only **Bot A** trades real money when cash is freed. Bots B, C, D stay pretend. Bot E is on hold.
Nothing below is switched on yet - pick what you want in the talk.

## What the data says so far

| Bot | Data | Result | Pattern |
|---|---|---|---|
| Bot A (real) | 15 trades since 30 Nov | +€4.20 | Entries **09:30-09:59**: 8 trades, **+€20.9**. Entries **10:00 or later**: 7 trades, **-€16.7** (SAP -9.00, Deutsche Börse -5.91, VW -4.97) |
| Bot D (30-day replay) | 30 trades | +€46.58 | Entries in the **09:00 hour: +€69.5**; 10:00 and later: **-€22.9** |
| Bot B (30-day replay) | 29 trades | +€3.48 | No clear time edge; new rules replayed worse (-€28.28) |
| Bot E (real) | 3 trades + Randstad stuck | +€0.23 | Wins too small (€0.15 target); one stuck trade freezes all its money |
| Bot C (real, earlier) | 3 trades | +€2.68 | Profit-only works but slow; can get stuck for days |

Small samples - treat as hints, not proof (your 3-month rule from January still decides).

## Proposals

**Bot A (the real one)**
1. ✅ **SWITCHED ON 8 Dec (EU entries 09:15-10:30)** **Opening-hour focus**: new entries only 09:30-10:30 CET (both Bot A and Bot D's replay lose money on later entries).
2. ✅ **SWITCHED ON 8 Dec (max loss €7)** **Smaller worst case**: max stop €10 -> €7, so one bad trade (like SAP -€9) can't wipe out 3 wins.
3. **Keep** the break-even stop at 0.6R and "done for the day after a loss" - they're working (Porsche saved at +€0.41).

**Bot B** - give it a clearly different job: e.g. **afternoon / US-open trades only** (15:30-17:30 CET), so it doesn't copy Bot A/D's morning style.

**Bot C** - add a **time limit**: if a profit-only trade isn't at target in 3 trading days, lower the target to break-even + fees (never a loss), so money doesn't sit frozen.

**Bot D** - its replay is the best (+€46.58 / 30 days). Keep training it on pretend money as the main "next real bot" candidate.

**Bot E (quick wins)** - options to choose from:
- a) **Bigger quick wins**: target €1.00-€1.50 per trade (not €0.15), max 3 trades a day, only very liquid DAX stocks.
- b) **Time exit**: if not at target in 45 minutes, exit at break-even + fees; never hold overnight.
- c) **Opening-hour only** like Bot A's best trades.

**All bots** - the shared learning already skips losing stocks (E.ON, Philips, Siemens Energy) and favours BASF; add a shared "no new entries after 10:30" lesson if the pattern holds another 2 weeks.

**Switched ON Fri 11 Dec (user: "make the changes"), from Mon 14 Dec - Bot A:**
- Change 3: only take a trade when the target is at least 1.5x the distance to the stop (`min_reward_risk: 1.5`).
- Change 4: a trade closing within EUR 1 of break-even doesn't count as the day's loss (`scratch_eur: 1`).
