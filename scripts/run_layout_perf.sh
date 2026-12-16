#!/usr/bin/env bash
# Hardware counters for the layout and closed-loop runs at 8, 36 and 72 threads (shared
# workstation, perf_event_paranoid <= 2). Which loads miss L2, and why: capacity/conflict
# (the line is not in this core's caches) or coherence (another core holds it modified)?
#   set A: mem_load_retired.l2_miss / l3_miss; mem_load_l3_hit_retired.xsnp_fwd (L3 hit,
#          line forwarded from another core on this socket); mem_load_l3_miss_retired.remote_hitm
#          (line modified in the other socket's caches)
#   set B: mem_load_retired.l1_miss; l2_rqsts.rfo_miss (write ownership missing L2);
#          dtlb_load_misses.walk_completed (page walks); mem_load_l3_hit_retired.xsnp_no_fwd
# Four programmable events per set, so nothing is multiplexed with SMT on. cycles and
# instructions use fixed counters.
# Layouts: al8, al64, al4k (scripts/run_layout.sh) and closed (al8 build, --closed-loop 1).
# One process per (layout, series, threads, event set, repetition), all in random order;
# a process runs NSTATES states, seed 1000, N = 10^6, m = 1.
# Usage: [LAYOUTS=...] [POOL=...] scripts/run_layout_perf.sh [NSTATES] [REPS]
#   (default layouts "al8 al64 al4k closed", 20 states, 2 repetitions, pool 24576)
set -uo pipefail
cd "$(dirname "$0")/.."
. scripts/guard.sh
ns=${1:-20}; reps=${2:-2}
declare -A bin=([al8]=build/main_bench [al64]=build-al64/main_bench [al4k]=build-al4k/main_bench
                [closed]=build/main_bench [al64k]=build-al64k/main_bench)
layouts=${LAYOUTS:-al8 al64 al4k closed}; pool=${POOL:-24576}
out=results/layout/perf; env=results/env/layout
mkdir -p "$out" "$env"
[ "$(cat /proc/sys/kernel/perf_event_paranoid)" -le 2 ] || { echo "perf not permitted" >&2; exit 4; }
load=$(cut -d' ' -f1 /proc/loadavg)
if awk -v l="$load" 'BEGIN{exit !(l > 36)}'; then echo "load $load > 36: not starting" >&2; exit 3; fi
snap() { { date +%F_%T; uptime; top -b -n 1 | head -30; for l in $layouts; do md5sum "${bin[$l]}"; done; echo "pool $pool"; } \
    > "$env/$(date +%Y%m%d_%H%M%S)_perf_$1.txt" 2>&1; }
snap before
trap 'snap after; pkill -P $$ 2>/dev/null' EXIT
evA=mem_load_retired.l2_miss:u,mem_load_retired.l3_miss:u,mem_load_l3_hit_retired.xsnp_fwd:u,mem_load_l3_miss_retired.remote_hitm:u
evB=mem_load_retired.l1_miss:u,l2_rqsts.rfo_miss:u,dtlb_load_misses.walk_completed:u,mem_load_l3_hit_retired.xsnp_no_fwd:u
export OMP_PLACES=cores
cfgs=$(for r in $(seq 0 $((reps - 1))); do for set in A B; do for lay in $layouts; do
         echo "$r/$set/$lay/serial/1"
         for s in tree:F64_CAS tree:FIX64; do for p in 8 36 72; do echo "$r/$set/$lay/$s/$p"; done; done
       done; done; done | shuf)
for c in $cfgs; do
  IFS=/ read -r r set lay s p <<< "$c"
  f="$out/${lay}_${s/:/_}_p${p}_${set}_r${r}"
  [ -f "$f.csv" ] && continue
  ev=$evA; [ "$set" = B ] && ev=$evB
  extra=(--pool-nodes "$pool"); [ "$lay" = closed ] && extra=(--closed-loop 1)
  if [ "$p" -le 36 ]; then place=(numactl --cpunodebind=0 --membind=0); export OMP_PROC_BIND=close
  else place=(); export OMP_PROC_BIND=spread; fi
  "${place[@]}" perf stat -x, -e "cycles:u,instructions:u,$ev" -o "$f.perf" "${bin[$lay]}" --count 100 \
    --begin 0 --end "$ns" --playouts 1 --rep-begin 0 --rep-end 1 --budgets 1000000 --threads "$p" \
    --schemes "$s" --c 0.25 "${extra[@]}" --out "$f.part" < /dev/null && mv "$f.part" "$f.csv"
  echo "$(date +%F_%T) $lay $s p$p set$set r$r load $(cut -d' ' -f1 /proc/loadavg)" | tee -a "$out/run.log"
done
