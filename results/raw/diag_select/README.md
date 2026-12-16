# select() read-order diagnostic (revision)

Interleaved in one Slurm job (random order per state block), 20 states x seed 1000, m = 1,
N = 1e6, threads 1 and 8, schemes serial, F64_CAS, FIX64, F64_LOCK.

- `onepass_*.csv`: the code used for every scaling result in the paper. UCB reads the visit
  count and the reward sum of one child together, child after child.
- `twopass_*.csv`: identical except for `select()` of the non-fused formats, which first
  reads the visit counts of all children, computes the log, then reads the sums in a second loop
  (the order of the first scaling runs).

`run_diag3.sh` is the job script (it also ran two other variants that are not used).
Summary: `scripts/diag_select.py` -> `results/summary/select_order.csv`.
