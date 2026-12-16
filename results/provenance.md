# Provenance of every result in the paper (code version of the selection step)

**Numbering.** This file uses the numbers of the submitted version. In `paper.pdf`
(camera-ready): Fig. 4 → Figure 8, Fig. 5 → Figure 4, Fig. 6 → Figure 5, Fig. 7 → Figure 6,
Fig. 8 → Figure 7, Table 4 → Table 6, §5.5 → §5.4, §5.6 → §5.5, Appendix B → Appendix D.
All other numbers are unchanged. The camera-ready additions (closed-loop and node-layout
runs, §5.6 and Appendix B) come from `results/closed/` and `results/layout/`.

**Commit X = `ff67f02` (2026-11-28 22:28 +0800).** It changed `select()` in
`src/search/tree.hpp` from two passes (read all child visit counts, then read each reward
sum while computing UCB) to one pass (read visit count and sum of a child together).
Appendix B measures the effect of exactly this change (`results/raw/diag_select`).

**Status after the second rerun (2026-12-01):** every timed result and every multi-threaded
quality result in the paper now comes from code after X; all cluster runs of the search use
one executable (cluster `build/main_bench` md5 `5e048e4f…`, `build/main_quality` md5
`3324c7de…`, mtime 2026-11-30 13:07:50 +0800, recorded in every `results/env/env_20261201_*.txt`).
Only single-thread results (p = 1 quality, reference actions, matches) still come from the
build before X; a bit-for-bit check shows that they are unaffected (row "check" below).

Binaries before the second rerun never recorded a git hash (record_env.sh logged compiler,
flags and lscpu only); since 2026-12-01 it also logs md5 and mtime of both binaries. The
version is established from the evidence listed per row, strongest first:

* **commit** — the raw CSVs were first committed in a commit whose `tree.hpp` has only one
  `select()` variant; a binary cannot be newer than the source that existed when its output
  was committed.
* **feature** — the CSV contains schemes (PACK64, combining) whose code was introduced in
  commit X together with the one-pass `select()`.
* **build time / md5** — cluster build `final/build/`, from sources whose search code equals
  `f32cc08`/`4503669` (one-pass; the only difference to HEAD is the analysis-only
  `depth_profile()`); unchanged since, i.e. the executable of the first interleaved rerun
  (first shard 11-30 14:27 +0800) and of the second rerun is the same file.
* **queue.log** — `results/raw/queue.log`, `results/rerun_v2/queue.log` (job-side clock is
  UTC; add 8 h).

Figure and table numbers refer to the submitted PDF (2026-12-01 build).

| Paper location | Data | Code version | Before/after X | Evidence |
|---|---|---|---|---|
| Fig. 2 (all schemes except BF16-CAS, PIMC), Fig. 6 (efficiency), Fig. 7 (retries), §5.1, §5.2 retries / time per visit, Table 3 | `raw/rerun/scaling` → `summary/rerun_scaling.csv` | cluster build 11-30 13:07 | after | build time, queue.log 11-30 06:27–12:16 UTC |
| Fig. 2 and Fig. 6 BF16-CAS and PIMC, §5.1 (`vsp`, `vssp`), §4 `v2sdev` | `rerun_v2/scaling` → `summary/v2s_scaling.csv` | same executable | after | md5 in env records, rerun_v2/queue.log |
| Table 1 (bytes per node) | node size | n/a | n/a | compile-time constant |
| §5.2 microbenchmark, Fig. 8 | `raw/rerun/microbench_cluster.csv`, `workstation/microbench_*.csv` | `build-mb/contended_update` | n/a | program does not contain `select()` |
| Fig. 12 (depth), `dshare`, `dupd` | `raw/rerun/depth_profile.csv` | `build-mb/depth_profile` 11-30 13:32 (one-pass tree.hpp + profile) | after | build time |
| RQ4 USL (Fig. 9, `u…`) | `summary/rerun_scaling.csv` | rerun build | after | derived |
| §5.3 noise floor, FIX64/FP32/BF16 at p = 1, Fig. 3 left, reference actions, TOST at p = 1 | `raw/quality/p1_*`, `raw/quality/ref_*` | ≤ b2be13b | **before**, values unaffected | `rerun_v2/check`: 3750 runs (N = 1e5, 250 states × 3 seeds, 5 formats) identical in every column but wall time (`chkrows`, `chkdiff` = 0) |
| §5.3 p = 8 (Fig. 3 right, "Parallel nondeterminism", FP32 at 1e7 with 8 threads), TOST at p = 8 | `rerun_v2/quality/p8_*` | same executable | after | rerun_v2 |
| §5.3 / Fig. 4 equal time (`prps`, `pag`, `pdr`), Holm (`htn`, `htsig`, `htpos`, `htneg`, `hth`) | `rerun_v2/timed` (seeds 0–2) → `summary/pareto.csv`, `summary/holm_time.csv` | same executable | after | rerun_v2 |
| §5.5 quality per iteration, Holm (`xagd`, `hph`, `holmsig`) | `rerun_v2/quality/p8_*` (+ PACK64 p = 1 from `raw/ext/quality/p1_*`, checked bit-for-bit) | same executable | after | rerun_v2 |
| §5.5 equal time (`xprps`, `xpdf`, `xpdr`, `xpitp`), Holm | `rerun_v2/timed` (seeds 0–2) → `summary/ext_pareto.csv`, `summary/holm_time.csv` | same executable | after | rerun_v2 |
| §5.5 packing/combining speed (`ratom`, `rratio …PACK64…`) | rerun | rerun build | after | build time |
| Fig. 11 D/B sweep (`swsp`, `swagd`) | `rerun_v2/sweep` | same executable | after | rerun_v2 |
| §5.6 cluster clock (`clkghz:cluster…`) | `rerun_v2/clock` → `summary/clock.csv` | same executable | after | rerun_v2 |
| Appendix B (`selpct`, `chkrows`, `chkdiff`) | `raw/diag_select/{onepass,twopass}`, `rerun_v2/check` | both variants by design | both | README in diag_select |
| Table 4 match | `raw/match` | ≤ b2be13b | **before** (single-threaded searches; read order irrelevant with one thread) | commit; same argument as the p = 1 check |
| Fig. 5, Fig. 10, §5.6 workstation scaling, perf, clock | `workstation/raw`, `workstation/perf`, `workstation/clock` | workstation build from local sources 11-30 (one-pass) | after | build time on the workstation |
| Table 2 | `results/env` | n/a | n/a | — |

Superseded data (kept, no longer cited): `raw/quality/p8_*`, `raw/quality/t*`,
`raw/ext/quality/p8_*`, `raw/ext/quality/t*`, `raw/ext/sweep`, `raw/scaling` (BF16, PIMC).
`PM_V1=1` makes the analysis scripts use them again; the resulting `values.tex` equals
`rerun_v2/values_v1.tex`. Old against new values: `rerun_v2/compare.md`.

## Second rerun (`results/rerun_v2/`)

Same executable as Fig. 2 (cluster `build/`, not rebuilt), one Slurm chain on one node,
147 shards, 6.0 h, 0 failures (`rerun_v2/queue.log`, load before → after per shard).

1. Check: p = 1, N = 1e5, 250 states × 3 seeds, F64/F32/FIX64/BF16 and PACK64 — identical.
2. Equal time: all schemes of Fig. 4 and §5.5 in one list per shard.
3. p = 8 quality: all formats, PACK64 variants, root and PIMC in one process per state.
4. D/B sweep.
5. BF16-CAS and PIMC scaling, interleaved with serial and F64-CAS (F64-CAS within 2 % of the
   main rerun).
6. Root-parallel clock check (/proc/cpuinfo sampling, `/usr/bin/time -v`).
7. Equal-time seeds 1 and 2 (`worklist.py v2seeds`, 72 shards, 12-01 17:48–19:40 +0800, 0 failures),
   same executable and settings as seed 0; files `timed/t{t}_m{m}_s{seed}_b{b}.csv`. The analysis
   averages the seeds per state and bootstraps over states; `trial_t*.csv` (4-state trial) is excluded.
