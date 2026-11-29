#!/usr/bin/env bash
# The one EUR 1,000 day trade of Mon 30 Nov 2026 (trader/big1000.json). Runs ~55 minutes per start;
# a lock makes sure two copies never run.
cd "$(dirname "$0")/.."
exec 9>trader/.big1000.lock
flock -n 9 || { echo "already running"; exit 0; }
export AUTOPILOT_TAG=big1000 AUTOPILOT_CFG=trader/big1000.json AUTOPILOT_STATE=trader/big1000_state.json LOOP_MINUTES=${LOOP_MINUTES:-55}
exec python3 -W ignore autopilot/autopilot.py --loop 1 "$@"
