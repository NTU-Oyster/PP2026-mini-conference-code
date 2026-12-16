#!/usr/bin/env bash
# Hardware counters for representative configurations on the shared workstation
# (needs perf_event_paranoid <= 2; user-space events only). One process per configuration
# (perf stat counts a whole process), configurations in random order.
# Events: cycles and instructions (fixed counters) plus four general counters, so nothing is
# multiplexed with SMT on:
#   ocr.demand_rfo.l3_hit.snoop_hitm     write-ownership requests served from another core's
#                                        modified line (what a contended atomic RMW causes)
#   mem_load_l3_hit_retired.xsnp_fwd     loads served from another core's modified line
#   mem_load_l3_miss_retired.remote_hitm loads served from a modified line on the other socket
#   l2_rqsts.rfo_miss                    write-ownership requests that miss the private L2
# Usage: scripts/run_ws_perf.sh M [STATES]   (default 10 states, seed 1000)
set -uo pipefail
cd "$(dirname "$0")/.."
m=${1:?m}; ns=${2:-10}
out=results/workstation/perf; env=results/env/workstation
mkdir -p "$out" "$env"
[ "$(cat /proc/sys/kernel/perf_event_paranoid)" -le 2 ] || { echo "perf not permitted" >&2; exit 4; }
load=$(cut -d' ' -f1 /proc/loadavg)
if awk -v l="$load" 'BEGIN{exit !(l > 36)}'; then echo "load $load > 36: not starting" >&2; exit 3; fi
snap() { { date +%F_%T; uptime; top -b -n 1 | head -30; } > "$env/$(date +%Y%m%d_%H%M%S)_perf_$1.txt" 2>&1; }
snap before
trap 'snap after; pkill -P $$ 2>/dev/null' EXIT
ev=cycles:u,instructions:u,ocr.demand_rfo.l3_hit.snoop_hitm:u,mem_load_l3_hit_retired.xsnp_fwd:u
ev=$ev,mem_load_l3_miss_retired.remote_hitm:u,l2_rqsts.rfo_miss:u
export OMP_PLACES=cores
cfgs=$(for s in serial tree:F64_LOCK tree:F64_CAS tree:FIX64 tree:PACK64 tree:PACK64_D4B64 root; do
         for p in 1 8 36 72; do
           [ "$s" = serial ] && [ "$p" != 1 ] && continue
           echo "$s/$p"
         done
       done | shuf)
for c in $cfgs; do
  s=${c%/*}; p=${c#*/}; f="$out/m${m}_${s/:/_}_p${p}"
  [ -f "$f.csv" ] && continue
  if [ "$p" = 72 ]; then pre=(env OMP_PROC_BIND=spread)
  else pre=(env OMP_PROC_BIND=close numactl --cpunodebind=0 --membind=0); fi
  "${pre[@]}" perf stat -x, -e "$ev" -o "$f.perf" ./build/main_bench --count 100 --begin 0 \
    --end "$ns" --playouts "$m" --rep-begin 0 --rep-end 1 --budgets 1000000 --threads "$p" \
    --schemes "$s" --c 0.25 --out "$f.part" && mv "$f.part" "$f.csv"
  echo "$(date +%F_%T) perf m$m $s p$p load $(cut -d' ' -f1 /proc/loadavg)"
done
