# Numeric Precision of Node Statistics in Parallel ISMCTS for Texas Hold'em

Code, raw data and paper for *Numeric Precision of Node Statistics in Parallel ISMCTS for
Texas Hold'em: Speed, Synchronization, and Decision Quality* (NTU Parallel Programming 2026
mini-conference). The camera-ready paper is [`paper.pdf`](paper.pdf).

The code is single-observer ISMCTS for heads-up limit Texas Hold'em, with interchangeable
formats for the shared reward sum:

| Format | Storage and update |
|---|---|
| `F64_LOCK` | `double` under a per-node spinlock |
| `F64_CAS` | `std::atomic<double>`, updated by a CAS loop |
| `F32_CAS` | `std::atomic<float>`, updated by a CAS loop |
| `FIX64` | 64-bit fixed point, updated by one `fetch_add` |
| `BF16_CAS` | bfloat16, updated by a 16-bit CAS loop |
| `PACK64` | visit count and exact integer sum in one 64-bit word |

Other components:

- Write combining on the hot levels: `PACK64+C(D,B)`.
- Two baselines that need no synchronization: root parallelization and PIMC.
- An optional closed-loop tree.

**Every number in the paper is generated from `results/` by the scripts in `scripts/`.**

## Repository layout

| Path | Contents |
|---|---|
| `paper.pdf` | camera-ready paper |
| `src/game/` | HULH and Leduc rules, 7-card hand evaluator (own code, no third-party tables) |
| `src/stats/policies.hpp` | the reward-sum formats (one policy class each) |
| `src/search/` | tree (open and closed loop), ISMCTS iteration, serial / tree / root / PIMC drivers, agents |
| `src/bench/` | contended-update microbenchmark |
| `src/main_*.cpp` | experiment programs: `main_bench` (speed), `main_quality`, `main_match`, `main_gen_states` |
| `tests/` | rule, evaluator, search and parallel-consistency tests; ThreadSanitizer negative control |
| `scripts/` | build, Slurm jobs, workstation drivers, analysis and plotting |
| `results/states.txt` | the 1000 fixed decision states (generator seed 2026) |
| `results/raw/`, `results/rerun_v2/` | cluster runs: one CSV per shard; `queue.log` has timing, load and CPU set |
| `results/workstation/` | two-socket runs: scaling, equal time with 72 threads, counters, clock, microbenchmark |
| `results/closed/` | closed-loop vs. open-loop tree (cluster and workstation, counters) |
| `results/layout/` | node-layout runs and their counters |
| `results/summary/` | aggregated CSVs that the paper reads |
| `results/env/` | `lscpu`, compiler, flags and machine load of every batch; binary checksums for the cluster batches from 2026-12-01 and the closed-loop and layout batches |
| `results/provenance.md` | which code version produced each figure and table |
| `paper/` | LaTeX source; `paper/generated/` and `paper/figures/` are script output |
| `results/calib*.csv`, `results/diag/`, `results/workstation/trial/`, `results/rerun_v2/{summary_v1/,values_v1.tex,compare.md}` | calibration, early diagnostics and pre-rerun snapshots; not cited in the paper (see `results/provenance.md`) |

**Notes on the data:**

- The commit hashes in `results/provenance.md` and `results/env/` refer to the development
  history, which this repository does not include. `results/provenance.md` uses the figure,
  table and section numbers of the submitted version; its first lines map them to `paper.pdf`.
- Appendix D (read order in `select()`) was measured with an earlier `select()` variant that
  is not part of this repository; only its analysis is reproducible.
- On the shared workstation, user and host names in the load snapshots were anonymized.

## Hardware and software environment

All measurements were made on one cluster node and on identically configured two-socket
department workstations (same processor). Each workstation batch ran on the least-loaded
workstation; as the paper states, the three seeds of the 72-thread equal-time runs and the
64 KiB-layout counter batch ran on different workstations.

|  | Cluster node (main runs) | Workstations (72 cores, hardware counters) |
|---|---|---|
| CPU | 2 x Intel Xeon Platinum 8352V, 2.10 GHz | 2 x Intel Xeon Platinum 8352V, 2.10 GHz |
| Cores | 2 x 36 cores, 2-way SMT (144 hardware threads) | 2 x 36 cores, 2-way SMT |
| Caches | L1d 48 KiB and L2 1.25 MiB per core; L3 54 MiB per socket | same |
| Memory | 751 GiB, 2 NUMA nodes | 755 GiB, 2 NUMA nodes |
| Used | one Slurm allocation of 16 CPUs: 8 cores of socket 0 and their SMT siblings (CPUs 0-7, 72-79) | 1-36 threads on socket 0 (`numactl --cpunodebind=0 --membind=0`); 72 threads on both sockets |
| OS | Linux 7.0.0 | Linux 6.18.65 |
| Compiler | GCC 15.2.0 | GCC 16.2.1 |
| Access | Slurm, node shared with other jobs, no `perf` | interactive, shared, `perf` available (`perf_event_paranoid <= 2`) |
| Transparent huge pages | `madvise` | `always` |

Workstation kernel and compiler were recorded once (`results/env/workstation/env_ws.txt`);
the THP setting only in `results/env/layout/`.

**Configuration on both machines:**

- Build flags: `-O3 -march=native -fopenmp -DNDEBUG`, C++17, CMake.
- OpenMP: `OMP_PLACES=cores` and `OMP_PROC_BIND=close` (`spread` for 72 threads).

**Shared machines:**

- Neither machine could be reserved exclusively, so every comparison in the paper is
  interleaved in random order within the same processes or jobs.
- The load before and after each batch is in `results/env/`.


## Requirements

- Linux x86-64.
- CMake 3.16 or later.
- A C++17 compiler with OpenMP.
- Python >= 3.12 (tested 3.12.3; `make_tex.py` uses PEP 701 f-strings), numpy (tested 1.26.4),
  matplotlib >= 3.7 (tested 3.11.1), for analysis and plots.
- TeX Live (tested 2023) with `latexmk` and TikZ, for the paper (`acmart.cls` is included).
- Optional: `numactl` and Linux `perf`, for the workstation scripts.

## Build and test

```sh
scripts/build.sh                 # release build in build/
./build/test_game                # rules and hand evaluator
./build/test_search              # search correctness, serial == tree-parallel at p = 1, formats, closed loop
TSAN=1 scripts/build.sh          # ThreadSanitizer build in build-tsan/ (std::thread instead of OpenMP)
./build-tsan/test_search         # expect no warnings
./build-tsan/tsan_negative_control  # deliberately racy; expect warnings

# Node-layout builds (one node per 64 B / 4 KiB / 64 KiB slot), used only by run_layout*.sh:
cmake -S . -B build-al64  -DNODE_ALIGN=64    && cmake --build build-al64  -j
cmake -S . -B build-al4k  -DNODE_ALIGN=4096  && cmake --build build-al4k  -j
cmake -S . -B build-al64k -DNODE_ALIGN=65536 && cmake --build build-al64k -j
```

**Running on a Slurm cluster:**

- Run every program through `srun`, for example `srun -c 16 --mem=16G -t 10 ./build/test_search`.
- On a machine where `/usr/bin/sbatch` exists, the programs refuse to start outside a Slurm job
  (`src/util/slurm_guard.hpp`), so nothing runs on a login node by accident.

## Reproduce the experiments

All runs are resumable: finished output files are skipped. **The repository already contains
every output**, so re-submitting the jobs below does nothing. To re-measure, start from an
empty results tree:

```sh
mv results results.paper && mkdir -p results/raw && cp results.paper/states.txt results/
```

### Cluster: scaling, decision quality, matches (§5.1–§5.4, Appendices A, C–E)

The experiments are split into independent shards (`scripts/worklist.py`). Each shard writes
one CSV under `results/raw/`.

```sh
scripts/gen_states.py                                  # results/states.txt (already included)
cmake -S . -B build-mb && cmake --build build-mb -j    # contended_update, depth_profile for "rerun"
sbatch scripts/queue.sbatch all        # scaling, quality, match -> results/raw/{scaling,quality,match}
sbatch scripts/queue.sbatch ext        # PACK64 and combining, TSan shard -> results/raw/ext
sbatch scripts/queue.sbatch rerun      # interleaved rerun (Fig. 2, Table 3), microbenchmark, depth -> results/raw/rerun
QLOG=results/rerun_v2/queue.log sbatch scripts/queue.sbatch v2all    # second rerun + clock check -> results/rerun_v2
QLOG=results/rerun_v2/queue.log sbatch scripts/queue.sbatch v2seeds  # equal time, seeds 1 and 2
```

Submit one list at a time and wait until its log shows `pending=0`. A job resubmits itself
only when no other `ismcts` job is pending, so two lists queued together can drop the rest of
the first. `results/provenance.md` lists which list produced each figure and table.

**How the jobs run:**

- `queue.sbatch` requests 16 CPUs, 16 GB and 60 minutes, records the environment
  (`scripts/record_env.sh`), and runs shards until its time is nearly used. Resubmit it until
  all shards are done.
- In the paper, all jobs ran on the same node.
- The first list took about 10 hours of run time and the second about 6 hours.
- Without Slurm, `LIMIT=1000000 scripts/run_queue.sh all` runs the same list directly (the default `LIMIT` stops after 55 minutes).

**Smaller cluster runs:**

These are also shards of the lists above; to run one alone (after building `build-mb/`):

```sh
srun -c 16 --mem=16G -t 20 scripts/run_microbench.sh results/raw/rerun/microbench_cluster.csv 1,2,4,8,16 --reps 5
srun -c 16 --mem=16G -t 20 scripts/tsan_check.sh --out results/raw/ext/tsan.txt
scripts/with_mhz.sh OUT.mhz CMD...   # samples the clock while CMD runs (used by the "clock" list)
```

### Workstation: two sockets, counters, equal time with 72 threads (§5.5)

Run on the workstation itself. Each script refuses to start when the machine is busy and
records its load before and after.

```sh
scripts/run_ws.sh 1 0 3           # scaling, m = 1, seeds 1000-1002 (also m = 8, 64)
scripts/run_ws_perf.sh 1          # hardware counters, m = 1
scripts/run_ws_clock.sh           # clock rate and CPU utilization of root parallelization
scripts/run_ws_timed.sh 0 1000 250 t 0   # equal time, 72 threads, seed 0 (also seeds 1, 2)
```

`scripts/ws_night.sh` and `scripts/ws_microbench.sh` drive these batches from another machine.
They read the host list and login from `WS_HOSTS` and `WS_USER`, and expect the repository at
`~/pp-final` on the workstation (`WS_DIR`, relative to the remote home, overrides it).

### Trees that do not fit in L2 (§5.6, Appendix B)

```sh
# Closed-loop vs open-loop tree: 100 states x 3 seeds on the cluster, 50 x 3 on the workstation
sbatch -c 16 --mem=32G -t 120 --wrap "scripts/run_closed.sh cluster 1,8 100 0 3"
scripts/run_closed.sh ws_a 1,8,36 50 0 3;  scripts/run_closed.sh ws_b 72 50 0 3
scripts/run_closed_perf.sh

# Node layouts (same open-loop tree, nodes in 64 B / 4 KiB / 64 KiB slots)
LAYOUTS="al8 al64 al4k" scripts/run_layout.sh ws_a 1,8,36 50 0 3
LAYOUTS="al8 al64 al4k" scripts/run_layout.sh ws_b 72 50 0 3
LAYOUTS="al64 al64k" POOL=16384 scripts/run_layout.sh ws64k_a 1,8,36 50 0 3
LAYOUTS="al64 al64k" POOL=16384 scripts/run_layout.sh ws64k_b 72 50 0 3
LAYOUTS="al8 al64 al4k closed" scripts/run_layout_perf.sh 20 2
LAYOUTS="al64k" POOL=16384 scripts/run_layout_perf.sh 20 2
```

On the cluster, the layout runs used the same script inside a Slurm job:
`run_layout.sh cluster 1,8 100 0 3` (layouts al8, al64, al4k) and
`LAYOUTS="al64 al64k" POOL=16384 run_layout.sh cluster64k 1,8 100 0 3`. The Slurm logs, including the
tests of all layout builds and the bit-for-bit check of the al64k build, are in `results/raw/slurm-*.out`.

## Reproduce the tables, figures and paper

```sh
cd scripts
python3 analyze.py                 # results/raw -> results/summary/*.csv
python3 fit_model.py; python3 fit_usl.py          # RQ4 models
python3 fit_usl.py ws_ 1,2,4,8 16,24,36,72 fig_usl_ws   # workstation USL (Appendix A)
python3 diag_select.py             # read-order diagnostic (Appendix D)
python3 stats_equiv.py             # equivalence tests, Holm correction
python3 depth_summary.py; python3 microbench_summary.py
python3 perf_summary.py; python3 clock_summary.py # workstation counters, clock rates
python3 rebuttal_stats.py; python3 rebuttal_stats.py p72; python3 rebuttal_stats.py street; python3 rebuttal_stats.py cycles
python3 closed_stats.py; python3 closed_perf_summary.py
python3 layout_stats.py; python3 layout_perf_summary.py
python3 plot_scaling.py; python3 plot_quality.py; python3 plot_ext.py; python3 plot_ws.py
python3 make_tex.py                # paper/generated/{values,tab_*}.tex
cd ../paper && latexmk -pdf main.tex
```

In the LaTeX source, every experimental number is written as `\V{key}`. An undefined key
prints `??key` in bold, so a stale or missing value cannot go unnoticed.

## License of included files

`paper/acmart.cls` and `paper/ACM-Reference-Format.bst` come from the ACM `acmart` package
(LaTeX Project Public License). `src/util/rng.hpp` implements the public-domain xoshiro256**
and splitmix64 generators of Blackman and Vigna. All other code is original.
