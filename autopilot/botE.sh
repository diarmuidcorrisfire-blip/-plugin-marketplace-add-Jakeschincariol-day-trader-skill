#!/usr/bin/env bash
# Bot E with REAL money (user, Dec 7 2026): quick tiny wins. ~EUR 250 per trade, German/Dutch (fee-free) breakouts,
# no stop-loss, one GTC limit sell at +EUR 0.15; if unsold after 30 min the sell drops to break-even (never a loss).
# Unlimited trades until 17:00 CET. State: trader/botE_state.json. Log lines carry "run": "botE".
cd "$(dirname "$0")/.."
exec 9>trader/.botE.lock
flock -n 9 || { echo "already running"; exit 0; }
export NOSTOP_TAG=botE NOSTOP_BUDGET=250 NOSTOP_STATE=trader/botE_state.json NOSTOP_FALLBACK=0 NOSTOP_STALE_MIN=30 NOSTOP_EXCH=d_EQ,a_EQ
exec python3 -W ignore autopilot/nostop.py 0.15 "${1:-17:00}"
