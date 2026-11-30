#!/usr/bin/env bash
# Waits for the next week-challenge trade event in the autopilot log and prints it (then exits),
# so the session can send a push notification. Remembers how far it has read in trader/.w72_log_offset.
cd "$(dirname "$0")/.."
LOG=trader/autopilot_log.jsonl; OFF=trader/.w72_log_offset
touch "$LOG"; [ -f "$OFF" ] || wc -c < "$LOG" > "$OFF"
while true; do
  start=$(cat "$OFF"); size=$(wc -c < "$LOG")
  if [ "$size" -gt "$start" ]; then
    hits=$(tail -c +"$((start + 1))" "$LOG" | grep -E '"msg": "(PICKED - buying now|TRADE OPENED|TRADE CLOSED|LOSS CAP HIT|SWING BUY REJECTED|BUY REJECTED|STOP REJECTED|SWING STOP REJECTED|SELL FAILED)')
    echo "$size" > "$OFF"
    if [ -n "$hits" ]; then echo "$hits"; exit 0; fi
  fi
  sleep 20
done
