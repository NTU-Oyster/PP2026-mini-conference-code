#!/usr/bin/env bash
# Why is root parallelization slower on the workstation than on the cluster?
# Root parallelization and the sequential search only, m in {1, 64}, p in {1, 8, 36} on
# socket 0, 10 states x 3 seeds; one perf-stat process per configuration, in random order.
#   task-clock          CPU time of all threads (user + kernel)
#   cycles:u            user-mode cycles; cycles:u / task-clock = effective clock while running
#                       user code (lower bound when kernel time is large)
#   context-switches, cpu-migrations, page-faults   preemption and allocation
# CPU utilization = task-clock / (wall x p); wall time is summed from the program's own rows.
# Usage: scripts/run_ws_clock.sh [STATES=10] [SEEDS=3]
set -uo pipefail
cd "$(dirname "$0")/.."
ns=${1:-10}; nr=${2:-3}
out=results/workstation/clock; env=results/env/workstation
mkdir -p "$out" "$env"
load=$(cut -d' ' -f1 /proc/loadavg)
if awk -v l="$load" 'BEGIN{exit !(l > 18)}'; then echo "load $load > 18: not starting" >&2; exit 3; fi
snap() { { date +%F_%T; uptime; top -b -n 1 | head -30; } > "$env/$(date +%Y%m%d_%H%M%S)_clock_$1.txt" 2>&1; }
snap before
trap 'snap after; pkill -P $$ 2>/dev/null' EXIT
ev=task-clock,context-switches,cpu-migrations,page-faults,cycles:u,instructions:u
export OMP_PLACES=cores OMP_PROC_BIND=close
cfgs=$(for m in 1 64; do echo "serial/1/$m"; for p in 1 8 36; do echo "root/$p/$m"; done; done | shuf)
for c in $cfgs; do
  IFS=/ read -r s p m <<< "$c"; f="$out/m${m}_${s}_p${p}"
  [ -f "$f.csv" ] && continue
  l0=$(cut -d' ' -f1 /proc/loadavg)
  numactl --cpunodebind=0 --membind=0 perf stat -x, -e "$ev" -o "$f.perf" ./build/main_bench \
    --count 100 --begin 0 --end "$ns" --playouts "$m" --rep-begin 0 --rep-end "$nr" \
    --budgets 1000000 --threads "$p" --schemes "$s" --c 0.25 --out "$f.part" && mv "$f.part" "$f.csv"
  echo "$(date +%F_%T) clock m$m $s p$p load $l0->$(cut -d' ' -f1 /proc/loadavg)"
done
