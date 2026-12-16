#!/usr/bin/env bash
# Contended-update microbenchmark (src/bench/contended_update.cpp), inside a Slurm job.
# Usage: scripts/run_microbench.sh OUT.csv [THREADS] [extra args]
# Thread binding as in the search experiments (OMP_PLACES=cores, OMP_PROC_BIND=close,
# unless the caller sets them); placement goes to stderr.
set -euo pipefail
cd "$(dirname "$0")/.."
source scripts/guard.sh
out=${1:?output csv}; threads=${2:-1,2,4,8,16}; shift $(( $# >= 2 ? 2 : 1 ))
export OMP_PROC_BIND=${OMP_PROC_BIND:-close} OMP_PLACES=${OMP_PLACES:-cores}
export OMP_DISPLAY_AFFINITY=true OMP_AFFINITY_FORMAT='omp tid %n core %A'
mkdir -p "$(dirname "$out")"
echo "load before: $(cat /proc/loadavg)" >&2
"${BIN:-./build-mb/contended_update}" --threads "$threads" --out "$out.part" "$@"
mv "$out.part" "$out"
echo "load after: $(cat /proc/loadavg)" >&2
