#!/usr/bin/env bash
# Local driver: contended-update microbenchmark on the least-loaded workstation.
# 1..36 threads on socket 0 (numactl node 0, cores, close), 72 over both sockets (spread).
# Usage: WS_USER=... WS_HOSTS="..." scripts/ws_microbench.sh START_HH:MM
set -uo pipefail
start=${1:-04:30}
now=$(date +%s); t=$(date -d "$start" +%s); (( t < now )) && t=$(date -d "tomorrow $start" +%s)
echo "waiting until $(date -d @$t)"; sleep $(( t - now ))
best=; bl=999
for h in $WS_HOSTS; do
  l=$(timeout 15 ssh -o BatchMode=yes -o ConnectTimeout=6 "$WS_USER@$h" 'cut -d" " -f1 /proc/loadavg' 2>/dev/null) || continue
  awk -v a="$l" -v b="$bl" 'BEGIN{exit !(a < b)}' && { best=$h; bl=$l; }
done
[ -n "$best" ] || { echo "no host reachable"; exit 1; }
echo "$(date +%F_%T) using $best (load $bl)"
timeout 2000 ssh -o BatchMode=yes "$WS_USER@$best" "cd ${WS_DIR:-pp-final}"' &&
  l=$(cut -d" " -f1 /proc/loadavg); awk -v l="$l" "BEGIN{exit !(l > 36)}" && { echo busy $l; exit 3; }
  mkdir -p results/workstation results/env/workstation
  { date; uptime; top -b -n 1 | head -30; } > results/env/workstation/$(date +%Y%m%d_%H%M%S)_mb_before.txt
  BIN=./build/contended_update OMP_PROC_BIND=close timeout 900 numactl --cpunodebind=0 --membind=0 \
    scripts/run_microbench.sh results/workstation/microbench_socket0.csv 1,2,4,8,16,24,36 --reps 5 2> results/workstation/microbench_socket0.log
  BIN=./build/contended_update OMP_PROC_BIND=spread timeout 600 \
    scripts/run_microbench.sh results/workstation/microbench_72.csv 72 --reps 5 2> results/workstation/microbench_72.log
  { date; uptime; top -b -n 1 | head -30; } > results/env/workstation/$(date +%Y%m%d_%H%M%S)_mb_after.txt
  ls -la results/workstation/microbench_*.csv; pgrep -u $(id -u) -af "[c]ontended_update" || echo none-left'
echo "$(date +%F_%T) microbench done on $best"
