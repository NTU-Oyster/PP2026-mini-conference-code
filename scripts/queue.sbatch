#!/usr/bin/env bash
#SBATCH -J ismcts
#SBATCH -c 16
#SBATCH --mem=16G
#SBATCH -t 60
#SBATCH -d singleton
#SBATCH -o results/raw/slurm-%j.out
# Submit from the repository root: sbatch [-w NODE] scripts/queue.sbatch [list]
# When shards remain and no successor is queued, the job resubmits itself (same node),
# so a long list runs as a chain of one-hour jobs within the per-user job limit.
./scripts/record_env.sh
res=$(./scripts/run_queue.sh "${1:-all}")
echo "$res"
if [[ "$res" == *pending=1* ]] && \
   [ "$(squeue -u "$USER" -n ismcts -t PENDING -h | wc -l)" -eq 0 ]; then
  sbatch -w "$SLURMD_NODENAME" scripts/queue.sbatch "${1:-all}"
fi
