#!/usr/bin/env bash
# Run pending shards of an experiment list until LIMIT seconds have passed.
# Usage (inside a Slurm job): scripts/run_queue.sh {scaling|quality|match|all}
set -uo pipefail
cd "$(dirname "$0")/.."
source scripts/guard.sh
LIMIT=${LIMIT:-3300}
export OMP_PROC_BIND=close OMP_PLACES=cores
# Thread placement of the first program of the job goes to the job log (stderr); later
# programs use the same binding (printing it every time would flood the log).
export OMP_AFFINITY_FORMAT='omp tid %n core %A'
show=true
start=$SECONDS
mkdir -p results/raw/scaling results/raw/quality results/raw/match \
         results/raw/ext/scaling results/raw/ext/quality results/raw/ext/sweep \
         results/raw/rerun/scaling \
         results/rerun_v2/check results/rerun_v2/timed results/rerun_v2/quality \
         results/rerun_v2/sweep results/rerun_v2/scaling results/rerun_v2/clock
[ -f results/states.txt ] || ./build/main_gen_states
pending=0
QLOG=${QLOG:-results/raw/queue.log}
while IFS=$'\t' read -r est out cmd; do
  [ -f "$out" ] && continue
  if (( SECONDS - start + est > LIMIT )); then pending=1; continue; fi
  t0=$SECONDS
  load0=$(cut -d' ' -f1 /proc/loadavg)
  # A shard counts as done only once it has finished cleanly and been renamed.
  if OMP_DISPLAY_AFFINITY=$show $cmd --out "$out.part" < /dev/null; then
    show=false
    mv "$out.part" "$out"
    echo "$(date +%F_%T) ok $((SECONDS - t0))s load $load0->$(cut -d' ' -f1 /proc/loadavg) cpus $(grep Cpus_allowed_list /proc/self/status | cut -f2) $out" >> "$QLOG"
  else
    echo "$(date +%F_%T) FAILED $out" >> "$QLOG"
  fi
done < <(python3 scripts/worklist.py "${1:-all}")
echo "pending=$pending after $((SECONDS - start))s"
