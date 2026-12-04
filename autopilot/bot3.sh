#!/usr/bin/env bash
# EUR 250 test bot bot3 (user, Fri 4 Dec 2026) (trader/bot3.json). Runs ~55 minutes per start;
# a lock makes sure two copies never run.
cd "$(dirname "$0")/.."
exec 9>trader/.bot3.lock
flock -n 9 || { echo "already running"; exit 0; }
export AUTOPILOT_TAG=bot3 AUTOPILOT_CFG=trader/bot3.json AUTOPILOT_STATE=trader/bot3_state.json LOOP_MINUTES=${LOOP_MINUTES:-55}
exec python3 -W ignore autopilot/autopilot.py --loop 8 "$@"
