#!/usr/bin/env bash
# Closed-loop vs open-loop tree (camera-ready): does the FIX64
# speed gap survive a tree that no longer fits in the private L2?
# Usage: scripts/run_closed.sh TAG THREADS NSTATES REP_BEGIN REP_END [M]
#   TAG: output subdirectory (cluster | ws); THREADS: comma list, e.g. 1,8 or 1,8,36,72
#   states: the first NSTATES of the 100 used by the scaling runs; seeds 1000+REP.
# Per (state, seed) two processes in random order, identical except --closed-loop 0/1;
# inside each process every configuration runs in random order (--shuffle 1).
# Placement: up to 36 threads on socket 0 (cores, close; numactl if present), 72 threads
# over both sockets (cores, spread) - as in the workstation scaling runs.
# On a machine without Slurm (shared workstation): refuses to start if the 1-minute load is
# above 36, records the machine state before and after, leaves no process behind.
# Resumable: one CSV per (state, seed, loop) under results/closed/TAG/.
set -uo pipefail
cd "$(dirname "$0")/.."
. scripts/guard.sh
tag=${1:?tag}; threads=${2:?threads}; ns=${3:?nstates}; r0=${4:?rep begin}; r1=${5:?rep end}
m=${6:-1}
bin=${BIN:-build/main_bench}
schemes=serial,tree:F64_CAS,tree:FIX64,tree:PACK64,tree:PACK64_D4B64,root
out=results/closed/$tag; env=results/env/closed
mkdir -p "$out" "$env"
snap() { { date +%F_%T; uptime; nproc; lscpu; top -b -n 1 | head -30; md5sum "$bin"; } \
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
    for loop in $(printf "open\nclosed\n" | shuf); do
      f="$out/m${m}_p${threads//,/-}_rep${rep}_s${i}_${loop}.csv"
      [ -f "$f" ] && continue
      cl=0; [ "$loop" = closed ] && cl=1
      "${place[@]}" "$bin" --count 100 --begin "$i" --end $((i + 1)) --playouts "$m" \
        --rep-begin "$rep" --rep-end $((rep + 1)) --budgets 1000000 --shuffle 1 --c 0.25 \
        --threads "$threads" --schemes "$schemes" --closed-loop "$cl" --out "$f.part" < /dev/null \
        && mv "$f.part" "$f"
    done
    echo "$(date +%F_%T) $tag p$threads m$m rep$rep s$i $((SECONDS - t0))s load $l0->$(cut -d' ' -f1 /proc/loadavg)" | tee -a "$log"
  done
done
