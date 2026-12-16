"""Rebuttal analyses on existing data: expected chip loss per decision instead of agreement.
loss = Q_ref(reference action) - Q_ref(chosen action), Q_ref = per-action mean of the three
10^7-iteration F64 reference searches; in milli-big-blinds (reward x 96 chips, 2 chips = 1 BB).
Per state: mean over seeds; reported as mean over states and as the paired difference to a
baseline with a 95% bootstrap interval over states."""
import collections
import sys

import numpy as np

from common import load, p8_quality, timed, write_csv, boot_ci, ORDER

MBB = 96 / 2 * 1000
ACT = ("fold", "call", "raise")


def refq():
    by = collections.defaultdict(list)
    for r in load("quality/ref_*.csv"):
        by[int(r["state_id"])].append(r)
    out = {}
    for sid, rs in by.items():
        q = np.mean([[float(r["mean_" + a]) for a in ACT] for r in rs], 0)
        acts = [int(r["action"]) for r in rs]
        top, n = collections.Counter(acts).most_common(1)[0]
        if n == 1:
            v = sum(np.array([int(r["visits_" + a]) for a in ACT]) for r in rs)
            top = int(v.argmax())
        out[sid] = (top, q)
    return out


def table(rows, ref, key):
    acc = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        sid = int(r["state_id"])
        if sid in ref:
            top, q = ref[sid]
            acc[key(r)][r["format"]].append((sid, (q[top] - q[int(r["action"])]) * MBB))
    return acc


def summarize(acc, base, label, out, rng):
    for k in sorted(acc, key=lambda k: tuple(float(x) for x in k)):
        fm = {f: collections.defaultdict(list) for f in acc[k]}
        for f, v in acc[k].items():
            for sid, l in v:
                fm[f][sid].append(l)
        fm = {f: {s: np.mean(x) for s, x in d.items()} for f, d in fm.items()}
        for f in [f for f in ORDER if f in fm]:
            states = sorted(set(fm[f]) & set(fm[base]))
            m, lo, hi = boot_ci([fm[f][s] for s in states], rng)
            d, dlo, dhi = boot_ci([fm[f][s] - fm[base][s] for s in states], rng)
            out.append(dict(set=label, key="/".join(k), series=f, base=base, states=len(states),
                            loss_mbb=round(m, 1), loss_lo=round(lo, 1), loss_hi=round(hi, 1),
                            diff_mbb=round(d, 1), diff_lo=round(dlo, 1), diff_hi=round(dhi, 1)))


def main():
    rng = np.random.default_rng(7)
    ref = refq()
    out = []
    q = load("quality/p1_*.csv") + p8_quality("main")
    summarize(table(q, ref, lambda r: (r["threads"], r["budget"])), "F64_CAS", "budget", out, rng)
    t = timed("main") + [r for r in timed("ext") if r["format"].startswith("PACK64_D")]
    summarize(table(t, ref, lambda r: (r["seconds_limit"], r["playouts"])), "root", "time_p8",
              out, rng)
    ws = load("../workstation/timed/t0*.csv")
    if ws:
        summarize(table(ws, ref, lambda r: (r["seconds_limit"], r["playouts"])), "root",
                  "time_p72", out, rng)
    write_csv("rebuttal_loss.csv", out)
    for r in out:
        print(f"{r['set']:8} {r['key']:14} {r['series']:13} n={r['states']:4} "
              f"loss {r['loss_mbb']:7.1f} [{r['loss_lo']:7.1f},{r['loss_hi']:7.1f}]  "
              f"vs {r['base']:7} {r['diff_mbb']:+7.1f} [{r['diff_lo']:+7.1f},{r['diff_hi']:+7.1f}]")




def agreement_p72():
    """72-thread equal time (workstation, 1 seed): agreement minus root, paired by state,
    95% bootstrap over states, Holm over all shared-tree comparisons."""
    import analyze
    rows = load("../workstation/timed/t0*.csv")
    if not rows:
        return
    ref = {s: (a, 0) for s, (a, _) in refq().items()}
    rng = np.random.default_rng(11)
    groups = collections.defaultdict(list)
    for r in rows:
        groups[r["seconds_limit"], r["playouts"]].append(r)
    out, tests = [], []
    for (t, m), g in sorted(groups.items(), key=lambda kv: (float(kv[0][0]), int(kv[0][1]))):
        tab = analyze.per_state_table(g, ref)
        base = {s: np.mean([x[0] for x in v]) for s, v in tab["root"].items()}
        for f in ["F64_CAS", "FIX64", "PACK64_D2B16", "PACK64_D4B64", "root"]:
            st = sorted(set(tab[f]) & set(base))
            ag = [np.mean([x[0] for x in tab[f][s]]) for s in st]
            ips = np.median([x[2] for s in st for x in tab[f][s]]) / int(m)  # iterations/s
            d = np.array([ag[i] - base[s] for i, s in enumerate(st)]) * 100
            idx = rng.integers(0, len(d), (20000, len(d)))
            bm = d[idx].mean(1)
            lo, hi = np.percentile(bm, [2.5, 97.5])
            p = min(1.0, 2 * min((bm <= 0).mean(), (bm >= 0).mean()) + 1 / 20000)
            row = dict(seconds=t, playouts=m, series=f, states=len(st),
                       agreement=round(100 * np.mean(ag), 1), iters_per_s_M=round(ips / 1e6, 2),
                       diff_vs_root=round(d.mean(), 1), lo=round(lo, 1), hi=round(hi, 1), p=p,
                       wall_ms_med=round(1000 * np.median([float(r["wall_time_s"]) for r in g
                                                           if r["format"] == f]), 3))
            out.append(row)
            if f != "root":
                tests.append(row)
    # Holm step-down over the shared-tree comparisons.
    order = sorted(range(len(tests)), key=lambda i: tests[i]["p"])
    run = 0
    for k, i in enumerate(order):
        run = max(run, min(1.0, (len(tests) - k) * tests[i]["p"]))
        tests[i]["p_holm"] = round(run, 4)
    for r in out:
        r["p"] = round(r["p"], 4)
        r.setdefault("p_holm", "")
    write_csv("rebuttal_time_p72.csv", out)
    for r in out:
        print(f"{r['seconds']:>5} m{r['playouts']:>2} {r['series']:13} agree {r['agreement']:5.1f} "
              f"it/s {r['iters_per_s_M']:6.2f}M  vs root {r['diff_vs_root']:+5.1f} "
              f"[{r['lo']:+5.1f},{r['hi']:+5.1f}] holm {r['p_holm']}")


def by_street():
    """8-core m=1 runs (rerun/scaling): FIX64 vs F64-CAS time ratio (geometric mean of paired
    per-run ratios) and C(4,64) speedup over serial (median and geometric mean), per street.
    Writes summary/rebuttal_street.csv."""
    rows = load("rerun/scaling/*.csv")
    key = lambda r: r["format"] if r["scheme"] == "tree" else r["scheme"]
    t = {(r["playouts"], r["threads"], r["state_id"], r["seed"], key(r), r["budget"]):
         (float(r["wall_time_s"]), r["street"]) for r in rows}
    ratio, comb = collections.defaultdict(list), collections.defaultdict(list)
    for (m, p, s, sd, k, b), (w, st) in t.items():
        if m != "1" or p != "8":
            continue
        if k == "FIX64" and (m, p, s, sd, "F64_CAS", b) in t:
            ratio[st].append(np.log(t[(m, p, s, sd, "F64_CAS", b)][0] / w))
        if k == "PACK64_D4B64" and (m, "1", s, sd, "serial", b) in t:
            comb[st].append(t[(m, "1", s, sd, "serial", b)][0] / w)
    out = []
    for st in sorted(set(ratio) | {"all"}):
        r = sum(ratio.values(), []) if st == "all" else ratio[st]
        c = np.array(sum(comb.values(), []) if st == "all" else comb[st])
        out.append(dict(street=st, runs=len(r), fix64_over_f64cas_geo=round(float(np.exp(np.mean(r))), 3),
                        c464_speedup_med=round(float(np.median(c)), 3),
                        c464_speedup_geo=round(float(np.exp(np.log(c).mean())), 3)))
    write_csv("rebuttal_street.csv", out)
    for r in out:
        print(r)


def cycles():
    """Cycle-normalized speedups from the workstation counter run (summary/ws_perf.csv, m=1):
    speedup = serial cycles/iter / (cycles/iter / p); wall speedups from the same run."""
    d = {(r["series"], r["threads"]): r for r in load_summary("ws_perf.csv") if r["playouts"] == "1"}
    ser = d[("serial", "1")]
    out = []
    for p in ("8", "36", "72"):
        root, fx, cas = d[("root", p)], d[("FIX64", p)], d[("F64_CAS", p)]
        out.append(dict(threads=p,
                        root_cycle=round(float(ser["cycles_per_iter"]) / (float(root["cycles_per_iter"]) / int(p)), 2),
                        root_wall=round(float(ser["wall_s"]) / float(root["wall_s"]), 2),
                        fix64_over_cas_cycle=round(float(cas["cycles_per_iter"]) / float(fx["cycles_per_iter"]), 2),
                        fix64_over_cas_wall=round(float(cas["wall_s"]) / float(fx["wall_s"]), 2)))
    write_csv("rebuttal_cycles.csv", out)
    for r in out:
        print(r)


def load_summary(name):
    import csv
    from common import SUMMARY
    with open(SUMMARY / name) as f:
        return list(csv.DictReader(f))


if __name__ == "__main__" and len(sys.argv) == 1:
    main()
if __name__ == "__main__" and "p72" in sys.argv:
    agreement_p72()
if __name__ == "__main__" and "street" in sys.argv:
    by_street()
if __name__ == "__main__" and "cycles" in sys.argv:
    cycles()
