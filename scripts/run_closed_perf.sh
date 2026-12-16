#!/usr/bin/env bash
# Hardware evidence that the closed-loop tree leaves the private L2: user-space load misses
# per iteration, open vs closed loop, on the shared workstation (perf_event_paranoid <= 2).
#   mem_load_retired.l2_miss / l3_miss   retired loads that missed L2 / L3
#   l2_rqsts.rfo_miss                    write-ownership requests that missed L2
# One process per configuration (perf stat counts a whole process), random order.
# Usage: scripts/run_closed_perf.sh [STATES]   (default 10 states, seed 1000, N = 10^6, m = 1)
set -uo pipefail
cd "$(dirname "$0")/.."
. scripts/guard.sh
ns=${1:-10}
bin=${BIN:-build/main_bench}
out=results/closed/perf; env=results/env/closed
mkdir -p "$out" "$env"
[ "$(cat /proc/sys/kernel/perf_event_paranoid)" -le 2 ] || { echo "perf not permitted" >&2; exit 4; }
load=$(cut -d' ' -f1 /proc/loadavg)
if awk -v l="$load" 'BEGIN{exit !(l > 36)}'; then echo "load $load > 36: not starting" >&2; exit 3; fi
snap() { { date +%F_%T; uptime; top -b -n 1 | head -30; md5sum "$bin"; } > "$env/$(date +%Y%m%d_%H%M%S)_perf_$1.txt" 2>&1; }
snap before
trap 'snap after; pkill -P $$ 2>/dev/null' EXIT
ev=cycles:u,instructions:u,mem_load_retired.l2_miss:u,mem_load_retired.l3_miss:u,l2_rqsts.rfo_miss:u
export OMP_PLACES=cores OMP_PROC_BIND=close
cfgs=$(for cl in 0 1; do for s in serial tree:F64_CAS tree:FIX64; do for p in 1 8; do
         [ "$s" = serial ] && [ "$p" != 1 ] && continue
         echo "$cl/$s/$p"; done; done; done | shuf)
for c in $cfgs; do
  IFS=/ read -r cl s p <<< "$c"
  f="$out/cl${cl}_${s/:/_}_p${p}"
  [ -f "$f.csv" ] && continue
  numactl --cpunodebind=0 --membind=0 perf stat -x, -e "$ev" -o "$f.perf" "$bin" --count 100 \
    --begin 0 --end "$ns" --playouts 1 --rep-begin 0 --rep-end 1 --budgets 1000000 --threads "$p" \
    --schemes "$s" --c 0.25 --closed-loop "$cl" --out "$f.part" < /dev/null && mv "$f.part" "$f.csv"
  echo "$(date +%F_%T) perf closed=$cl $s p$p load $(cut -d' ' -f1 /proc/loadavg)"
done
