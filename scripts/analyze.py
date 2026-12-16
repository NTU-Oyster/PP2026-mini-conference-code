#!/usr/bin/env python3
"""Raw CSVs -> results/summary/*.csv. Every number in the paper comes from these."""
import collections

import numpy as np

from common import (ORDER, SERIES, V2, V2DIR, boot_ci, load, median_iqr, p8_quality, series_of,
                    timed, write_csv)


def scaling(pattern="scaling/*.csv", prefix=""):
    rows = load(pattern)
    serial = {}
    for r in rows:
        if r["scheme"] == "serial":
            serial[r["playouts"], r["budget"], r["state_id"], r["seed"]] = float(r["wall_time_s"])
    group = collections.defaultdict(list)
    own1 = {}
    for r in rows:
        key = (r["playouts"], r["budget"], series_of(r), int(r["threads"]))
        group[key].append(r)
        if r["threads"] == "1":
            own1[r["playouts"], r["budget"], series_of(r), r["state_id"], r["seed"]] = float(
                r["wall_time_s"])
    out = []
    for (m, b, s, p), g in sorted(group.items(), key=lambda kv: str(kv[0])):
        if s == "serial":
            continue
        t = np.array([float(r["wall_time_s"]) for r in g])
        sp = [serial[m, b, r["state_id"], r["seed"]] / float(r["wall_time_s"]) for r in g]
        # The sweep has no one-thread runs; its self-speedup is left undefined.
        self_sp = [own1.get((m, b, s, r["state_id"], r["seed"]), np.nan) / float(r["wall_time_s"])
                   for r in g]
        up = sum(int(r["updates"]) for r in g)
        med, lo, hi = median_iqr(sp)
        smed, slo, shi = median_iqr(self_sp)
        tmed, tlo, thi = median_iqr(t)
        out.append(dict(
            playouts=m, budget=b, series=s, threads=p, runs=len(g),
            speedup_med=med, speedup_q1=lo, speedup_q3=hi,
            efficiency_med=med / p, efficiency_q1=lo / p, efficiency_q3=hi / p,
            self_speedup_med=smed, self_speedup_q1=slo, self_speedup_q3=shi,
            time_med_s=tmed, time_q1_s=tlo, time_q3_s=thi,
            rollouts_per_s_med=np.median([float(r["rollouts_per_s"]) for r in g]),
            cas_retries_per_update=sum(int(r["cas_retries"]) for r in g) / up,
            lock_waits_per_update=sum(int(r["lock_waits"]) for r in g) / up,
            updates_per_iteration=up / sum(int(r["budget"]) for r in g),
            # Tree searches update a node twice per visit (virtual loss, then result). Formats
            # and schemes walk paths of different length, so time per visit is the fair
            # unit when comparing update costs; speedup alone mixes the two effects.
            visits_per_iteration=up / sum(int(r["budget"]) for r in g)
            / (1 if s in ("root", "pimc") else 2),
            ns_per_visit_med=np.median([
                float(r["wall_time_s"]) * 1e9
                / (int(r["updates"]) / (1 if s in ("root", "pimc") else 2)) for r in g]),
            nodes_med=np.median([int(r["node_count"]) for r in g]),
            # Shared read-modify-writes on node statistics (extension runs only).
            atomics_per_iteration=(sum(int(r["atomics"]) for r in g)
                                   / sum(int(r["budget"]) for r in g)) if "atomics" in g[0] else "",
            bytes_per_node=g[0]["bytes_per_node"]))
    write_csv(prefix + "scaling.csv", out)
    # The serial baseline itself, in absolute terms.
    ser = collections.defaultdict(list)
    for r in rows:
        if r["scheme"] == "serial":
            ser[r["playouts"], r["budget"]].append(float(r["rollouts_per_s"]))
    write_csv(prefix + "serial.csv", [dict(playouts=m, budget=b, runs=len(v),
                                  rollouts_per_s_med=np.median(v))
                             for (m, b), v in sorted(ser.items())])
    # Per street, to show how the tree size changes contention.
    st = collections.defaultdict(list)
    for r in rows:
        if r["scheme"] == "tree" and r["threads"] == "8":
            st[r["playouts"], r["budget"], r["format"], r["street"]].append(
                serial[r["playouts"], r["budget"], r["state_id"], r["seed"]]
                / float(r["wall_time_s"]))
    write_csv(prefix + "scaling_by_street.csv",
              [dict(playouts=k[0], budget=k[1], series=k[2], street=k[3], runs=len(v),
                    speedup_med=np.median(v)) for k, v in sorted(st.items())])


PAIRS = [("F64_CAS", "FIX64"), ("F64_LOCK", "FIX64"), ("F64_LOCK", "F64_CAS"),
         ("F64_CAS", "F32_CAS"), ("F64_CAS", "BF16_CAS"), ("F64_CAS", "root")]


def paired(pattern="scaling/*.csv", pairs=PAIRS, name="paired.csv"):
    """Time ratio of two series on the same (state, seed, m, budget, p): ratio > 1 means the
    second series is faster. Median ratio, with a 95% bootstrap interval resampling states."""
    rng = np.random.default_rng(3)
    t = {}
    for r in load(pattern):
        t[r["playouts"], r["budget"], int(r["threads"]), series_of(r), r["state_id"], r["seed"]] = (
            float(r["wall_time_s"]))
    out = []
    keys = sorted({k[:3] for k in t})
    for m, b, p in keys:
        for a, c in pairs:
            per = collections.defaultdict(list)
            for k, v in t.items():
                if k[:4] == (m, b, p, a) and (m, b, p, c, k[4], k[5]) in t:
                    per[k[4]].append(np.log(v / t[m, b, p, c, k[4], k[5]]))
            if not per:
                continue
            # Geometric mean of the per-run ratios, per state; bootstrap over states.
            st = np.array([np.mean(x) for x in per.values()])
            idx = rng.integers(0, len(st), (2000, len(st)))
            lo, hi = np.percentile(st[idx].mean(1), [2.5, 97.5])
            out.append(dict(playouts=m, budget=b, threads=p, slower=a, faster=c, states=len(st),
                            ratio=float(np.exp(st.mean())), ratio_lo=float(np.exp(lo)),
                            ratio_hi=float(np.exp(hi))))
    write_csv(name, out)


def reference():
    """Majority action per state over the three reference seeds. If all three differ,
    the action with the largest total visit count. Value: mean over the seeds."""
    by = collections.defaultdict(list)
    for r in load("quality/ref_*.csv"):
        by[int(r["state_id"])].append(r)
    ref, unanimous = {}, 0
    for sid, rs in by.items():
        acts = [int(r["action"]) for r in rs]
        top, n = collections.Counter(acts).most_common(1)[0]
        if n == 1:
            v = np.zeros(3)
            for r in rs:
                v += [int(r["visits_" + k]) for k in ("fold", "call", "raise")]
            top = int(v.argmax())
        unanimous += n == len(rs)
        ref[sid] = (top, np.mean([float(r["value"]) for r in rs]))
    write_csv("reference.csv", [dict(states=len(ref), seeds=len(rs), unanimous=unanimous,
                                     unanimous_frac=unanimous / len(ref))])
    return ref


def per_state_table(rows, ref):
    """{key: {state: (agreement over seeds, abs value error, rollouts/s, spread)}}"""
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        sid = int(r["state_id"])
        if sid not in ref:
            continue
        # iterations is what the search really ran; playouts turns it into rollouts.
        rps = int(r["iterations"]) * int(r["playouts"]) / float(r["wall_time_s"])
        acc[r["format"]][sid].append((float(int(r["action"]) == ref[sid][0]),
                                      abs(float(r["value"]) - ref[sid][1]), rps))
    return acc


def quality(ref, rows=None, name="quality.csv"):
    rng = np.random.default_rng(1)
    groups = collections.defaultdict(list)
    if rows is None:
        rows = load("quality/p1_*.csv") + p8_quality("main")
    for r in rows:
        groups[r["threads"], r["budget"]].append(r)
    out = []
    for (p, b), rows in sorted(groups.items(), key=lambda kv: (int(kv[0][0]), int(kv[0][1]))):
        table = per_state_table(rows, ref)
        base = {s: np.mean([x[0] for x in v]) for s, v in table["F64_CAS"].items()}
        for f in ORDER:
            if f not in table:
                continue
            states = sorted(set(table[f]) & set(base))
            agree = [np.mean([x[0] for x in table[f][s]]) for s in states]
            err = [np.mean([x[1] for x in table[f][s]]) for s in states]
            a, lo, hi = boot_ci(agree, rng)
            e, elo, ehi = boot_ci(err, rng)
            d, dlo, dhi = boot_ci([np.mean([x[0] for x in table[f][s]]) - base[s] for s in states], rng)
            out.append(dict(threads=p, budget=b, series=f, states=len(states),
                            seeds=len(table[f][states[0]]), agreement=a, agree_lo=lo, agree_hi=hi,
                            value_mae=e, value_lo=elo, value_hi=ehi,
                            agree_minus_f64=d, diff_lo=dlo, diff_hi=dhi))
    write_csv(name, out)


def confusion(ref):
    """Disagreements with the reference by (reference action, chosen action), p = 1."""
    act = ("fold", "call", "raise")
    out = []
    for budget in ("10000", "100000", "1000000", "10000000"):
        rows = [r for r in load(f"quality/p1_N{budget}_*.csv") if int(r["state_id"]) in ref]
        for f in ("F64_CAS", "F32_CAS", "FIX64", "BF16_CAS"):
            c = collections.Counter((ref[int(r["state_id"])][0], int(r["action"]))
                                    for r in rows if r["format"] == f)
            for (a, b), n in sorted(c.items()):
                if a != b:
                    out.append(dict(budget=budget, series=f, reference=act[a], chosen=act[b],
                                    runs=n))
    write_csv("confusion.csv", out)


def pareto(ref, kind="main", name="pareto.csv", fix_pair=False):
    rng = np.random.default_rng(2)
    rng_fix = np.random.default_rng(3)
    groups = collections.defaultdict(list)
    for r in timed(kind):
        groups[r["seconds_limit"], r["playouts"]].append(r)
    out = []
    for (t, m), rows in sorted(groups.items()):
        table = per_state_table(rows, ref)
        for f in ORDER:
            if f not in table:
                continue
            states = sorted(table[f])
            a, lo, hi = boot_ci([np.mean([x[0] for x in table[f][s]]) for s in states], rng)
            e = np.mean([np.mean([x[1] for x in table[f][s]]) for s in states])
            rps = np.median([x[2] for s in states for x in table[f][s]])
            # Paired against root parallelization on the same states.
            d, dlo, dhi = boot_ci([np.mean([x[0] for x in table[f][s]])
                                   - np.mean([x[0] for x in table["root"][s]]) for s in states], rng)
            row = dict(seconds=t, playouts=m, series=f, states=len(states), agreement=a,
                       agree_lo=lo, agree_hi=hi, value_mae=e, rollouts_per_s_med=rps,
                       minus_root=d, minus_root_lo=dlo, minus_root_hi=dhi)
            if fix_pair:
                # Paired against FIX64 (extension runs); a separate generator keeps the
                # intervals against root unchanged.
                d, dlo, dhi = boot_ci([np.mean([x[0] for x in table[f][s]])
                                       - np.mean([x[0] for x in table["FIX64"][s]])
                                       for s in states], rng_fix)
                row.update(minus_fix=d, minus_fix_lo=dlo, minus_fix_hi=dhi)
            out.append(row)
    write_csv(name, out)


def match():
    rows = load("match/*.csv")
    write_csv("match.csv", rows)


def ext(ref):
    """Extension: PACK64 and write combining (results/raw/ext)."""
    import glob
    from common import RAW
    if not glob.glob(str(RAW / "ext/scaling/*.csv")):
        return
    scaling("ext/scaling/*.csv", "ext_")
    paired("ext/scaling/*.csv", [
        ("F64_CAS", "FIX64"), ("FIX64", "PACK64"), ("F64_CAS", "PACK64"),
        ("PACK64", "PACK64_D2B16"), ("PACK64", "PACK64_D4B64"), ("F64_CAS", "PACK64_D2B16"),
        ("F64_CAS", "PACK64_D4B64"), ("FIX64", "PACK64_D4B64")], "ext_paired.csv")
    sweep = (V2DIR + "/sweep" if V2 else "ext/sweep")
    scaling(sweep + "/m*.csv", "ext_sweep_")
    # One thread: decisions are deterministic, so PACK64 is paired with the F64_CAS runs
    # of the main study (same states and seeds).
    p1 = load("ext/quality/p1_*.csv") + [r for r in load("quality/p1_*.csv")
                                         if r["format"] in ("F64_CAS", "FIX64")]
    quality(ref, p1 + p8_quality("ext"), "ext_quality.csv")
    quality(ref, load(sweep + "/q_*.csv"), "ext_sweep_quality.csv")
    pareto(ref, "ext", "ext_pareto.csv", fix_pair=True)


RERUN_PAIRS = [("F64_CAS", "FIX64"), ("F64_LOCK", "FIX64"), ("F64_LOCK", "F64_CAS"),
               ("F64_CAS", "F32_CAS"), ("F32_CAS", "F32_CAS_A32"), ("F64_CAS", "F32_CAS_A32"),
               ("F64_CAS", "root"), ("FIX64", "PACK64"), ("F64_CAS", "PACK64"),
               ("PACK64", "PACK64_D2B16"), ("PACK64", "PACK64_D4B64"),
               ("F64_CAS", "PACK64_D2B16"), ("F64_CAS", "PACK64_D4B64"), ("FIX64", "PACK64_D4B64"),
               ("PACK64_D4B64", "root")]


def rerun():
    """Revision: all compared schemes in one interleaved queue (results/raw/rerun)."""
    import glob
    from common import RAW
    if glob.glob(str(RAW / "rerun/scaling/*.csv")):
        scaling("rerun/scaling/*.csv", "rerun_")
        paired("rerun/scaling/*.csv", RERUN_PAIRS, "rerun_paired.csv")
    if V2:
        # BF16-CAS and PIMC scaling, with serial and F64-CAS in the same interleaved runs.
        scaling(V2DIR + "/scaling/m*.csv", "v2s_")
        paired(V2DIR + "/scaling/m*.csv", [("F64_CAS", "BF16_CAS"), ("F64_CAS", "pimc")],
               "v2s_paired.csv")
    if glob.glob(str(RAW / "../workstation/raw/*.csv")):
        scaling("../workstation/raw/*.csv", "ws_")
        paired("../workstation/raw/*.csv", RERUN_PAIRS, "ws_paired.csv")
        import shutil
        from common import SUMMARY
        shutil.copy(SUMMARY / "ws_scaling.csv", RAW / "../workstation/scaling.csv")


if __name__ == "__main__":
    scaling()
    paired()
    ref = reference()
    quality(ref)
    confusion(ref)
    pareto(ref)
    match()
    ext(ref)
    rerun()
