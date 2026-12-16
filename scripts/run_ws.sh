#!/usr/bin/env bash
# Scaling runs on a shared two-socket workstation (2 x 36 cores, no Slurm).
# Usage: scripts/run_ws.sh M REP_BEGIN REP_END [STATES] [SCHEMES]
#   M: rollouts per leaf; seeds 1000+REP; STATES: number of states (default 50, the first
#   50 of the 100 used on the cluster, same selection).
# Per (state, seed) two processes, in random order:
#   A: threads 1..36 on socket 0 (numactl --cpunodebind=0 --membind=0, cores, close)
#   B: 72 threads over both sockets (cores, spread); the tree is first-touched by the
#      main thread on socket 0, so socket-1 threads reach the hot nodes across the link.
# Inside each process every configuration runs in random order (main_bench --shuffle 1).
# Resumable: one CSV per (state, seed, group) under results/workstation/raw/.
# Shared machine: refuses to start if the 1-minute load is above half the cores used,
# records the machine state before and after, prints progress, leaves no process behind.
set -uo pipefail
cd "$(dirname "$0")/.."
m=${1:?m}; r0=${2:?rep begin}; r1=${3:?rep end}; ns=${4:-50}
schemes=${5:-serial,tree:F64_LOCK,tree:F64_CAS,tree:FIX64,tree:PACK64,tree:PACK64_D4B64,root}
out=results/workstation/raw; env=results/env/workstation
mkdir -p "$out" "$env"
snap() {  # machine state, for the shared-use log
  { date +%F_%T; uptime; nproc; lscpu; numactl --hardware; top -b -n 1 | head -30; } \
    > "$env/$(date +%Y%m%d_%H%M%S)_$1.txt" 2>&1
}
load=$(cut -d' ' -f1 /proc/loadavg)
if awk -v l="$load" 'BEGIN{exit !(l > 36)}'; then
  echo "load $load > 36 (half of the 72 cores used): not starting" >&2; snap busy; exit 3
fi
snap before
trap 'snap after; pkill -P $$ 2>/dev/null' EXIT
export OMP_PLACES=cores OMP_AFFINITY_FORMAT='omp tid %n core %A'
show=true  # placement of the first state of the batch only
log=results/workstation/run.log
for rep in $(seq "$r0" $((r1 - 1))); do
  for i in $(seq 0 $((ns - 1))); do
    a="$out/m${m}_rep${rep}_s${i}_A.csv"; b="$out/m${m}_rep${rep}_s${i}_B.csv"
    [ -f "$a" ] && [ -f "$b" ] && continue
    t0=$SECONDS; l0=$(cut -d' ' -f1 /proc/loadavg)
    common=(--count 100 --begin "$i" --end $((i + 1)) --playouts "$m" --rep-begin "$rep"
            --rep-end $((rep + 1)) --budgets 1000000 --shuffle 1 --c 0.25)
    for g in $(printf "A\nB\n" | shuf); do
      if [ "$g" = A ] && [ ! -f "$a" ]; then
        OMP_DISPLAY_AFFINITY=$show OMP_PROC_BIND=close numactl --cpunodebind=0 --membind=0 ./build/main_bench "${common[@]}" \
          --threads 1,2,4,8,16,24,36 --schemes "$schemes" --out "$a.part" 2>> "$out/affinity_A.log" \
          && mv "$a.part" "$a"
      elif [ "$g" = B ] && [ ! -f "$b" ]; then
        OMP_DISPLAY_AFFINITY=$show OMP_PROC_BIND=spread ./build/main_bench "${common[@]}" --threads 72 \
          --schemes "${schemes#serial,}" --out "$b.part" 2>> "$out/affinity_B.log" && mv "$b.part" "$b"
      fi
    done
    show=false
    echo "$(date +%F_%T) m$m rep$rep s$i $((SECONDS - t0))s load $l0->$(cut -d' ' -f1 /proc/loadavg)" | tee -a "$log"
  done
done
