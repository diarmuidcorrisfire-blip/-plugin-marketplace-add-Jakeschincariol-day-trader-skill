#!/usr/bin/env bash
# Runs the EUR 72 week challenge for up to ~55 minutes (the hourly schedule restarts it).
# A lock file makes sure two copies never run at once (pgrep -f week72.sh shows if it runs).
cd "$(dirname "$0")/.."
exec 9>trader/.week72.lock
flock -n 9 || { echo "already running"; exit 0; }
export AUTOPILOT_TAG=week72 AUTOPILOT_CFG=trader/week72.json AUTOPILOT_STATE=trader/week72_state.json LOOP_MINUTES=${LOOP_MINUTES:-55}
exec python3 -W ignore autopilot/autopilot.py --loop 1 "$@"
