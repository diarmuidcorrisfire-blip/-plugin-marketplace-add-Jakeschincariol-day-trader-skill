#!/usr/bin/env bash
# Bot D with REAL money (trader/botD.json), user Dec 6 2026. Started by the hourly check only once its start
# rule is met (trader/bot_names.json). Runs ~55 minutes per start; a lock makes sure two copies never run.
cd "$(dirname "$0")/.."
exec 9>trader/.botD.lock
flock -n 9 || { echo "already running"; exit 0; }
export AUTOPILOT_TAG=week72 AUTOPILOT_CFG=trader/botD.json AUTOPILOT_STATE=trader/botD_state.json LOOP_MINUTES=${LOOP_MINUTES:-55}
exec python3 -W ignore autopilot/autopilot.py --loop 1 "$@"
