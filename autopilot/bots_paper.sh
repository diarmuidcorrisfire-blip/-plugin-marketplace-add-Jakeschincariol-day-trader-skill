#!/usr/bin/env bash
# Pretend-money training for Bots A-E (B-E since Sun 6 Dec 2026; Bot A moved to pretend Thu 17 Dec: user 'run every bot with pretend money for a week or two'): real prices, no orders ever.
# One pass every 5 minutes for ~55 minutes (the hourly check restarts it). Books: trader/bot{B,C,D}_paper_state.json
cd "$(dirname "$0")/.."
exec 9>trader/.bots_paper.lock
flock -n 9 || { echo "already running"; exit 0; }
end=$(( $(date +%s) + ${LOOP_MINUTES:-55} * 60 ))
while [ "$(date +%s)" -lt "$end" ]; do
  PAPER_CFG=trader/big1000.json PAPER_BOOK=trader/botA_paper_state.json python3 -W ignore autopilot/paper.py run 2>&1 | grep PAPER | sed 's/^/[Bot A] /'
  PAPER_CFG=trader/botB_paper.json PAPER_BOOK=trader/botB_paper_state.json python3 -W ignore autopilot/paper.py run 2>&1 | grep PAPER | sed 's/^/[Bot B] /'
  PAPER_CFG=trader/botC_paper.json PAPER_BOOK=trader/botC_paper_state.json PAPER_NOSTOP=1 PAPER_TARGET_EUR=3 python3 -W ignore autopilot/paper.py run 2>&1 | grep PAPER | sed 's/^/[Bot C] /'
  # Bot D's old breakout rule retired Sun 27 Dec 2026 (user: "Fix it") - Bot D now runs autopilot/botD_red.py nightly.
  # PAPER_CFG=trader/botD_paper.json PAPER_BOOK=trader/botD_paper_state.json python3 -W ignore autopilot/paper.py run 2>&1 | grep PAPER | sed 's/^/[Bot D] /'
  PAPER_CFG=trader/botE_paper.json PAPER_BOOK=trader/botE_paper_state.json PAPER_NOSTOP=1 PAPER_TARGET_EUR=0.15 PAPER_BE_MIN=15 python3 -W ignore autopilot/paper.py run 2>&1 | grep PAPER | sed 's/^/[Bot E] /'
  sleep 300
done
