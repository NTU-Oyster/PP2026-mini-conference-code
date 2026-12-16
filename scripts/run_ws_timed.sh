#!/usr/bin/env bash
# Equal-time runs with 72 threads on the shared two-socket workstation (rebuttal).
# Same executable as the workstation scaling runs; every scheme in one process per shard.
# Usage: scripts/run_ws_timed.sh BEGIN END STEP [PREFIX] [SEED]
#   states BEGIN..END in shards of STEP, deadlines 1/10/100 ms, m in {1, 64}, one seed
#   (default 0; seed 0 keeps the original file names, other seeds add _s<SEED>).
# Shared machine: refuses to start if the 1-minute load is above 36, records the machine
# state before and after, logs load per shard, leaves no process behind.
set -uo pipefail
cd "$(dirname "$0")/.."
b0=${1:?begin}; b1=${2:?end}; step=${3:?step}; pre=${4:-t}; seed=${5:-0}
sx=""; [ "$seed" != 0 ] && sx="_s$seed"
out=results/workstation/timed; env=results/env/workstation
mkdir -p "$out" "$env"
snap() { { date +%F_%T; uptime; nproc; lscpu; numactl --hardware; top -b -n 1 | head -30; } \
    > "$env/$(date +%Y%m%d_%H%M%S)_timed_$1.txt" 2>&1; }
load=$(cut -d' ' -f1 /proc/loadavg)
if awk -v l="$load" 'BEGIN{exit !(l > 36)}'; then echo "load $load > 36: not starting" >&2; snap busy; exit 3; fi
snap before
trap 'snap after; pkill -P $$ 2>/dev/null' EXIT
export OMP_PLACES=cores OMP_PROC_BIND=spread
log=$out/run.log
for b in $(seq "$b0" "$step" $((b1 - 1))); do
  e=$((b + step)); [ $e -gt $b1 ] && e=$b1
  for m in 1 64; do
    for t in 0.001 0.01 0.1; do
      f="$out/${pre}${t}_m${m}_p72${sx}_b${b}.csv"; [ -f "$f" ] && continue
      t0=$SECONDS; l0=$(cut -d' ' -f1 /proc/loadavg)
      ./build/main_quality --begin "$b" --end "$e" --threads 72 \
        --formats F64_CAS,FIX64,PACK64_D2B16,PACK64_D4B64,root --budgets 1 --seconds "$t" \
        --playouts "$m" --seed-begin "$seed" --seed-end $((seed + 1)) --c 0.25 --out "$f.part" && mv "$f.part" "$f"
      echo "$(date +%F_%T) $f $((SECONDS - t0))s load $l0->$(cut -d' ' -f1 /proc/loadavg)" | tee -a "$log"
    done
  done
done
