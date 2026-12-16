#!/usr/bin/env bash
# Local driver for the overnight workstation batches (run from the editing machine).
# Picks the least-loaded reachable workstation once, then runs every batch on it, with
# breaks in between. Host list and login come from $WS_HOSTS and $WS_USER (not stored here).
# Usage: WS_USER=... WS_HOSTS="h1 h2 ..." scripts/ws_night.sh START_HH:MM ["batch" ...]
# Without batches: the scaling night of 2026-11-30.
set -uo pipefail
start=${1:-00:30}
now=$(date +%s); t=$(date -d "$start" +%s); (( t < now )) && t=$(date -d "tomorrow $start" +%s)
echo "waiting until $(date -d @$t)"; sleep $(( t - now ))
best=; bl=999
for h in $WS_HOSTS; do
  l=$(timeout 15 ssh -o BatchMode=yes -o ConnectTimeout=6 "$WS_USER@$h" 'cut -d" " -f1 /proc/loadavg' 2>/dev/null) || continue
  echo "$h load $l"
  awk -v a="$l" -v b="$bl" 'BEGIN{exit !(a < b)}' && { best=$h; bl=$l; }
done
[ -n "$best" ] || { echo "no host reachable"; exit 1; }
echo "$(date +%F_%T) using $best (load $bl)"
run() { timeout 4300 ssh -o BatchMode=yes "$WS_USER@$best" "cd ${WS_DIR:-pp-final} && timeout 4100 $1"; echo "$(date +%F_%T) batch done ($?): $1"; }
if [ $# -gt 1 ]; then
  first=1
  for b in "${@:2}"; do [ $first = 1 ] || sleep 600; first=0; run "$b"; done
else
run "scripts/run_ws.sh 1 0 3 50"
sleep 600; run "scripts/run_ws_perf.sh 1 10"
sleep 600; run "scripts/run_ws.sh 64 0 3 50"
sleep 600; run "scripts/run_ws.sh 8 0 3 50"
fi
timeout 30 ssh -o BatchMode=yes "$WS_USER@$best" 'pgrep -u $(id -u) -af "[m]ain_bench|[p]erf stat" || echo none-left'
echo "$(date +%F_%T) night done on $best"
