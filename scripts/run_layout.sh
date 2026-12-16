#!/usr/bin/env bash
# Same open-loop tree, three node layouts (camera-ready, follow-up to the closed-loop run):
# does the FIX64 speed gap survive when the tree's nodes miss in L2, with the tree itself,
# its contention and its instruction stream unchanged?
#   al8   packed nodes (the paper's build)
#   al64  one node per cache line (no false sharing between nodes)
#   al4k  one node per 4 KiB page: every node maps to one L1 set and 16 of the 1024 L2 sets
#         (320 lines). Measured (run_layout_perf.sh): L1 misses, but no L2 misses - the hot
#         part of the tree fits in 320 lines.
#   al64k one node per 64 KiB: every node maps to one L2 set (20 lines). Measured: the
#         sequential search misses L2 (0.56 per iteration, served from L3); shared trees on
#         8-72 threads get no extra L2 misses (theirs already come from other cores), and
#         nothing misses L3.
# al4k/al64k vs al64 change only which cache sets the nodes use; al64 vs al8 changes sharing.
# LAYOUTS (default "al8 al64 al4k") picks the builds; POOL the node pool per tree.
# Usage: [LAYOUTS=...] [POOL=...] scripts/run_layout.sh TAG THREADS NSTATES REP_BEGIN REP_END
# Per (state, seed) one process per layout in random order; inside each, every configuration in
# random order (--shuffle 1). N = 10^6, m = 1. Builds: build, build-al64, build-al4k.
# Placement and the workstation guard as in run_closed.sh.
set -uo pipefail
cd "$(dirname "$0")/.."
. scripts/guard.sh
tag=${1:?tag}; threads=${2:?threads}; ns=${3:?nstates}; r0=${4:?rep begin}; r1=${5:?rep end}
schemes=serial,tree:F64_CAS,tree:FIX64
declare -A bin=([al8]=build/main_bench [al64]=build-al64/main_bench [al4k]=build-al4k/main_bench
                [al64k]=build-al64k/main_bench)
layouts=${LAYOUTS:-al8 al64 al4k}; pool=${POOL:-24576}
out=results/layout/$tag; env=results/env/layout
mkdir -p "$out" "$env"
snap() { { date +%F_%T; uptime; nproc; lscpu; top -b -n 1 | head -30; for l in $layouts; do md5sum "${bin[$l]}"; done; echo "pool $pool";
           cat /sys/kernel/mm/transparent_hugepage/enabled; } \
    > "$env/$(date +%Y%m%d_%H%M%S)_${tag}_$1.txt" 2>&1; }
if [ -z "${SLURM_JOB_ID:-}" ]; then
  load=$(cut -d' ' -f1 /proc/loadavg)
  if awk -v l="$load" 'BEGIN{exit !(l > 36)}'; then echo "load $load > 36: not starting" >&2; snap busy; exit 3; fi
fi
snap before
trap 'snap after; pkill -P $$ 2>/dev/null' EXIT
export OMP_PLACES=cores
pmax=$(tr , '\n' <<< "$threads" | sort -n | tail -1)
place=()
if [ "$pmax" -le 36 ]; then
  export OMP_PROC_BIND=close
  command -v numactl > /dev/null && [ -z "${SLURM_JOB_ID:-}" ] && place=(numactl --cpunodebind=0 --membind=0)
else
  export OMP_PROC_BIND=spread
fi
log=$out/run.log
for rep in $(seq "$r0" $((r1 - 1))); do
  for i in $(seq 0 $((ns - 1))); do
    t0=$SECONDS; l0=$(cut -d' ' -f1 /proc/loadavg)
    for lay in $(printf "%s\n" $layouts | shuf); do
      f="$out/p${threads//,/-}_rep${rep}_s${i}_${lay}.csv"
      [ -f "$f" ] && continue
      "${place[@]}" "${bin[$lay]}" --count 100 --begin "$i" --end $((i + 1)) --playouts 1 \
        --rep-begin "$rep" --rep-end $((rep + 1)) --budgets 1000000 --shuffle 1 --c 0.25 \
        --threads "$threads" --schemes "$schemes" --pool-nodes "$pool" --out "$f.part" < /dev/null \
        && mv "$f.part" "$f"
    done
    echo "$(date +%F_%T) $tag p$threads rep$rep s$i $((SECONDS - t0))s load $l0->$(cut -d' ' -f1 /proc/loadavg)" | tee -a "$log"
  done
done
