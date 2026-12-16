#!/usr/bin/env python3
"""Print the shards of the experiments, one per line:  est_seconds <TAB> output <TAB> command.

Usage: worklist.py {all|scaling|quality|match|ext|rerun|v2|v2seeds|v2all|v2trial|clock}. Shards are independent and resumable;
scripts/run_queue.sh executes those whose output file does not exist yet.
"""
import sys

FORMATS = "F64_LOCK,F64_CAS,F32_CAS,FIX64,BF16_CAS"
UCB = "--c 0.25"


def scaling():
    # 100 states x 5 seeds x m in {1, 8, 64}; blocks of 25 states per shard. Ordered by
    # repetition so that a partial run is already balanced over m and states.
    est = {1: 300, 8: 360, 64: 720}
    for rep in range(5):
        for b in range(0, 100, 25):
            for m in (1, 8, 64):
                out = f"results/raw/scaling/m{m}_rep{rep}_b{b}.csv"
                yield est[m], out, (
                    f"./build/main_bench --count 100 --begin {b} --end {b + 25} --playouts {m} "
                    f"--rep-begin {rep} --rep-end {rep + 1} --budgets 100000,1000000 "
                    f"--threads 1,2,4,8,16 {UCB}")


def quality():
    for b in range(0, 1000, 250):
        # Reference: seeds 100..102 are disjoint from the test seeds 0..2.
        yield 400, f"results/raw/quality/ref_b{b}.csv", (
            f"./build/main_quality --begin {b} --end {b + 250} --workers 16 --formats F64_CAS "
            f"--budgets 10000000 --seed-begin 100 --seed-end 103 {UCB}")
    for budget, est in ((10000, 60), (100000, 60), (1000000, 120), (10000000, 1200)):
        for b in range(0, 1000, 250):
            yield est, f"results/raw/quality/p1_N{budget}_b{b}.csv", (
                f"./build/main_quality --begin {b} --end {b + 250} --workers 16 "
                f"--formats F64_CAS,F32_CAS,FIX64,BF16_CAS --budgets {budget} "
                f"--seed-begin 0 --seed-end 3 {UCB}")
    for budget, est in ((10000, 60), (100000, 180), (1000000, 600)):
        for b in range(0, 1000, 100):
            yield est, f"results/raw/quality/p8_N{budget}_b{b}.csv", (
                f"./build/main_quality --begin {b} --end {b + 100} --threads 8 "
                f"--formats {FORMATS},root,pimc --budgets {budget} --seed-begin 0 --seed-end 3 {UCB}")
    # 1e7 with 8 threads is restricted to 250 states and one seed (calibrated cost).
    for b in range(0, 250, 50):
        yield 900, f"results/raw/quality/p8_N10000000_b{b}.csv", (
            f"./build/main_quality --begin {b} --end {b + 50} --threads 8 "
            f"--formats {FORMATS},root,pimc --budgets 10000000 --seed-begin 0 --seed-end 1 {UCB}")
    # Equal wall-clock time, for the speed-quality Pareto plot.
    for m in (1, 8, 64):
        for t in (0.001, 0.01, 0.1):
            for b in range(0, 1000, 250):
                yield max(40, int(250 * 7 * t * 1.2)), f"results/raw/quality/t{t}_m{m}_b{b}.csv", (
                    f"./build/main_quality --begin {b} --end {b + 250} --threads 8 "
                    f"--formats {FORMATS},root,pimc --budgets 1 --seconds {t} --playouts {m} "
                    f"--seed-begin 0 --seed-end 1 {UCB}")


def match():
    # Seed differs from every calibration match.
    for agent in ("ismcts:10000", "ismcts:100000", "pimc:10000", "pimc:100000"):
        yield 400, f"results/raw/match/{agent.replace(':', '_')}.csv", (
            f"./build/main_match --agents {agent} --opponents random,call,rule --c 0.25 "
            f"--pairs 5000 --threads 16 --seed 777")


# Extension (added after the main study): the fused PACK64 word and write combining.
PACK = "PACK64,PACK64_D2B16,PACK64_D4B64"
SWEEP = ("PACK64_D1B64,PACK64_D2B64,PACK64_D3B64,PACK64_D4B64,PACK64_D6B64,PACK64_D32B64,"
         "PACK64_D4B1,PACK64_D4B4,PACK64_D4B16,PACK64_D4B256")


def ext():
    # Scaling: same design as scaling(), with F64_CAS and FIX64 rerun alongside so that
    # every comparison is paired within the same shard.
    yield 900, "results/raw/ext/tsan.txt", "scripts/tsan_check.sh"
    est = {1: 200, 8: 250, 64: 500}
    tree = ",".join(f"tree:{f}" for f in ("F64_CAS,FIX64," + PACK).split(","))
    for rep in range(5):
        for b in range(0, 100, 25):
            for m in (1, 8, 64):
                yield est[m], f"results/raw/ext/scaling/m{m}_rep{rep}_b{b}.csv", (
                    f"./build/main_bench --count 100 --begin {b} --end {b + 25} --playouts {m} "
                    f"--rep-begin {rep} --rep-end {rep + 1} --budgets 100000,1000000 "
                    f"--threads 1,2,4,8,16 --schemes serial,{tree} {UCB}")
        if rep == 0:
            yield from ext_quality()
    # Sensitivity to the combining depth D and interval B (8 and 16 threads).
    sweep = ",".join(f"tree:{f}" for f in ("PACK64," + SWEEP).split(","))
    for m in (1, 64):
        for rep in range(2):
            yield 600, f"results/raw/ext/sweep/m{m}_rep{rep}.csv", (
                f"./build/main_bench --count 100 --begin 0 --end 50 --playouts {m} "
                f"--rep-begin {rep} --rep-end {rep + 1} --budgets 1000000 --threads 8,16 "
                f"--schemes serial,{sweep} {UCB}")
    for b in range(0, 1000, 250):
        yield 200, f"results/raw/ext/sweep/q_N100000_b{b}.csv", (
            f"./build/main_quality --begin {b} --end {b + 250} --threads 8 "
            f"--formats F64_CAS,PACK64,{SWEEP} --budgets 100000 --seed-begin 0 --seed-end 1 {UCB}")


def ext_quality():
    # p = 1: combining has no effect with one thread, so PACK64 alone.
    for budget, est in ((10000, 20), (100000, 20), (1000000, 40), (10000000, 400)):
        for b in range(0, 1000, 250):
            yield est, f"results/raw/ext/quality/p1_N{budget}_b{b}.csv", (
                f"./build/main_quality --begin {b} --end {b + 250} --workers 16 "
                f"--formats PACK64 --budgets {budget} --seed-begin 0 --seed-end 3 {UCB}")
    for budget, est in ((10000, 30), (100000, 80), (1000000, 300)):
        for b in range(0, 1000, 100):
            yield est, f"results/raw/ext/quality/p8_N{budget}_b{b}.csv", (
                f"./build/main_quality --begin {b} --end {b + 100} --threads 8 "
                f"--formats F64_CAS,{PACK} --budgets {budget} --seed-begin 0 --seed-end 3 {UCB}")
    for b in range(0, 250, 50):
        yield 450, f"results/raw/ext/quality/p8_N10000000_b{b}.csv", (
            f"./build/main_quality --begin {b} --end {b + 50} --threads 8 "
            f"--formats F64_CAS,{PACK} --budgets 10000000 --seed-begin 0 --seed-end 1 {UCB}")
    for m in (1, 8, 64):
        for t in (0.001, 0.01, 0.1):
            for b in range(0, 1000, 250):
                yield max(30, int(250 * 5 * t * 1.2)), f"results/raw/ext/quality/t{t}_m{m}_b{b}.csv", (
                    f"./build/main_quality --begin {b} --end {b + 250} --threads 8 "
                    f"--formats FIX64,{PACK},root --budgets 1 --seconds {t} --playouts {m} "
                    f"--seed-begin 0 --seed-end 1 {UCB}")


# Revision rerun (2026-11-30): every scheme compared in the paper's scaling results, in one
# binary and one queue, interleaved in random order within each (state, seed).
RERUN = ("serial,tree:F64_LOCK,tree:F64_CAS,tree:F32_CAS,tree:FIX64,tree:PACK64,"
         "tree:PACK64_D2B16,tree:PACK64_D4B64,root")


def rerun():
    # Hardware evidence first (short): contended-update microbenchmark (cluster part), and
    # visits per tree level after PACK64 + combining searches (Appendix, depth D). Built
    # into build-mb/ so that build/ stays the binary of the scaling runs.
    yield 200, "results/raw/rerun/microbench_cluster.csv", (
        "./build-mb/contended_update --threads 1,2,4,8,16 --reps 5")
    yield 200, "results/raw/rerun/depth_profile.csv", (
        f"./build-mb/depth_profile --count 100 --states-used 50 --threads 8 --playouts 1 "
        f"--budget 1000000 --depths 0,1,2,3,4,5,6 {UCB}")
    est = {1: 250, 8: 330, 64: 780}
    for m in (1, 64, 8):  # m = 8 last: it is run only if time allows
        for rep in range(5):
            for b in range(0, 100, 25):
                # F32 with 32-byte-aligned nodes tests the cache-line-straddle explanation (m = 1).
                schemes = RERUN + (",tree:F32_CAS_A32" if m == 1 else "")
                yield est[m], f"results/raw/rerun/scaling/m{m}_rep{rep}_b{b}.csv", (
                    f"./build/main_bench --count 100 --begin {b} --end {b + 25} --playouts {m} "
                    f"--rep-begin {rep} --rep-end {rep + 1} --budgets 1000000 --threads 1,2,4,8,16 "
                    f"--shuffle 1 --schemes {schemes} {UCB}")


# Second rerun (2026-12-01): every result that came from a binary other than the one of the
# interleaved rerun, with that same executable (build/ is not rebuilt). Same states, seeds,
# budgets and parameters as the original lists; all schemes of one comparison in one process.
V2 = "results/rerun_v2"
QALL = ("F64_LOCK,F64_CAS,F32_CAS,FIX64,BF16_CAS,PACK64,PACK64_D2B16,PACK64_D4B64,root,pimc")


def v2(trial=False):
    n = 4 if trial else None  # trial: a few states of every item, for the time estimate
    def rng(b, e, step):
        return [(b, b + n)] if trial else [(x, x + step) for x in range(b, e, step)]
    tag = "trial_" if trial else ""
    # 0. p = 1 decisions do not depend on the read order: must match the old shard bit for bit.
    if not trial:
        yield 120, f"{V2}/check/p1_N100000_b0.csv", (
            "./build/main_quality --begin 0 --end 250 --workers 16 "
            f"--formats F64_CAS,F32_CAS,FIX64,BF16_CAS --budgets 100000 --seed-begin 0 --seed-end 3 {UCB}")
        yield 60, f"{V2}/check/ext_p1_N100000_b0.csv", (
            "./build/main_quality --begin 0 --end 250 --workers 16 "
            f"--formats PACK64 --budgets 100000 --seed-begin 0 --seed-end 3 {UCB}")
    # 1. Equal wall-clock time (Fig. 4, Sec. 5.3 and 5.5).
    for m in (1, 8, 64):
        for t in (0.001, 0.01, 0.1):
            for b, e in rng(0, 1000, 250):
                yield max(30, int((e - b) * 10 * t * 1.4)), f"{V2}/timed/{tag}t{t}_m{m}_b{b}.csv", (
                    f"./build/main_quality --begin {b} --end {e} --threads 8 "
                    f"--formats {QALL} --budgets 1 --seconds {t} --playouts {m} "
                    f"--seed-begin 0 --seed-end 1 {UCB}")
    # 2+3. Decision quality with 8 threads (Sec. 5.3 and 5.5), one list for all schemes.
    # Estimates from the 4-state trial of 2026-12-01 (x 1.3).
    for budget, est in ((10000, 15), (100000, 70), (1000000, 620)):
        for b, e in rng(0, 1000, 100):
            yield est, f"{V2}/quality/{tag}p8_N{budget}_b{b}.csv", (
                f"./build/main_quality --begin {b} --end {e} --threads 8 "
                f"--formats {QALL} --budgets {budget} --seed-begin 0 --seed-end 3 {UCB}")
    for b, e in rng(0, 250, 50):
        yield 1120, f"{V2}/quality/{tag}p8_N10000000_b{b}.csv", (
            f"./build/main_quality --begin {b} --end {e} --threads 8 "
            f"--formats {QALL} --budgets 10000000 --seed-begin 0 --seed-end 1 {UCB}")
    # 4. Combining depth/interval sweep (Fig. 12).
    sweep = ",".join(f"tree:{f}" for f in ("PACK64," + SWEEP).split(","))
    for m in (1, 64):
        for rep in range(2):
            b, e = (0, 4) if trial else (0, 50)
            yield (170 if m == 1 else 260), f"{V2}/sweep/{tag}m{m}_rep{rep}.csv", (
                f"./build/main_bench --count 100 --begin {b} --end {e} --playouts {m} "
                f"--rep-begin {rep} --rep-end {rep + 1} --budgets 1000000 --threads 8,16 "
                f"--shuffle 1 --schemes serial,{sweep} {UCB}")
            if trial:
                break
    for b, e in rng(0, 1000, 250):
        yield 200, f"{V2}/sweep/{tag}q_N100000_b{b}.csv", (
            f"./build/main_quality --begin {b} --end {e} --threads 8 "
            f"--formats F64_CAS,PACK64,{SWEEP} --budgets 100000 --seed-begin 0 --seed-end 1 {UCB}")
    # 5. BF16-CAS and PIMC scaling, with serial and F64-CAS in the same interleaved process.
    est = {1: 100, 8: 115, 64: 250}
    for m in (1, 64, 8):
        for rep in range(1 if trial else 5):
            for b, e in rng(0, 100, 25):
                yield est[m], f"{V2}/scaling/{tag}m{m}_rep{rep}_b{b}.csv", (
                    f"./build/main_bench --count 100 --begin {b} --end {e} --playouts {m} "
                    f"--rep-begin {rep} --rep-end {rep + 1} --budgets 1000000 --threads 1,2,4,8,16 "
                    f"--shuffle 1 --schemes serial,tree:F64_CAS,tree:BF16_CAS,pimc {UCB}")


def clock():
    # Cluster side of the root-parallel check (camera-ready check): perf is not permitted
    # there, so CPU time, context switches and page faults come from /usr/bin/time -v.
    for m in (1, 64):
        for s, ps in (("serial", (1,)), ("root", (1, 8))):
            for p in ps:
                f = f"{V2}/clock/m{m}_{s}_p{p}"
                yield 120, f + ".csv", (
                    f"/usr/bin/time -v -o {f}.time scripts/with_mhz.sh {f}.mhz "
                    f"./build/main_bench --count 100 --begin 0 "
                    f"--end 10 --playouts {m} --rep-begin 0 --rep-end 3 --budgets 1000000 "
                    f"--threads {p} --schemes {s} {UCB}")


def v2seeds():
    """Equal time, seeds 1 and 2 (camera-ready check): same executable and settings as the seed-0
    files of v2(); one shard per (deadline, m, seed, 250 states)."""
    for seed in (1, 2):
        for m in (1, 8, 64):
            for t in (0.001, 0.01, 0.1):
                for b in range(0, 1000, 250):
                    yield max(30, int(250 * 10 * t * 1.4)), \
                        f"{V2}/timed/t{t}_m{m}_s{seed}_b{b}.csv", (
                        f"./build/main_quality --begin {b} --end {b + 250} --threads 8 "
                        f"--formats {QALL} --budgets 1 --seconds {t} --playouts {m} "
                        f"--seed-begin {seed} --seed-end {seed + 1} {UCB}")


LISTS = {"scaling": scaling, "quality": quality, "match": match, "ext": ext, "rerun": rerun,
         "v2": v2, "v2seeds": v2seeds, "v2trial": lambda: v2(trial=True),
         "clock": clock, "v2all": lambda: __import__("itertools").chain(
             v2(), clock())}
which = sys.argv[1] if len(sys.argv) > 1 else "all"
for name in (("scaling", "quality", "match") if which == "all" else [which]):
    for est, out, cmd in LISTS[name]():
        print(est, out, cmd, sep="\t")
