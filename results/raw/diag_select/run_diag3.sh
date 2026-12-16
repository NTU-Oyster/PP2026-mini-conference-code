#!/usr/bin/env bash
# Interleaved A/B/C: main-run code (old), extension-run code (ext), fixed counters (fix).
set -u
cd "$(dirname "$0")"
[ -n "${SLURM_JOB_ID:-}" ] || { echo "run under srun"; exit 2; }
export OMP_PROC_BIND=close OMP_PLACES=cores
mkdir -p out; rm -f out/*.csv
for blk in $(seq 0 19); do
  for v in $(printf "old\nvA\nvB\nvC\n" | shuf --random-source=<(yes $blk)); do
    $v/build/main_bench --states ../final/results/states.txt --count 100 --begin $blk --end $((blk+1)) \
      --playouts 1 --rep-begin 0 --rep-end 1 --budgets 1000000 --threads 1,8 --c 0.25 \
      --schemes serial,tree:F64_CAS,tree:FIX64,tree:F64_LOCK --out out/${v}_$blk.csv < /dev/null || echo FAIL $v $blk
  done
done
uptime
