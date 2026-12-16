"""Node-layout runs (scripts/run_layout.sh): the same open-loop tree packed (al8), one node per
cache line (al64) and one node per page (al4k, nodes confined to 16 of the 1024 L2 sets) and one node per 64 KiB
(al64k, nodes confined to one L2 set).

Every (state, seed) ran three processes, identical except the build, schemes interleaved.
  time X/Y:    paired wall-time ratio of one series between two layouts (same state, seed,
               threads): > 1 means the layout X is slower.
  ratio A/B:   time(B) / time(A) in one layout: > 1 means A is faster (FIX64/F64_CAS is the
               paper's gap).
  X/Y change:  the paired change of that ratio from layout Y to layout X.
Geometric means; 95% bootstrap intervals over states (seeds averaged per state in log space).
Subsets: street 0-3, and "big" = states whose tree has at least 1024 nodes (al4k: more than
three times the 320 lines those 16 sets hold).
Usage: layout_stats.py [TAG ...]   (default: every directory under results/layout/ but perf)
Writes summary/layout_<TAG>.csv."""
import collections
import sys

import numpy as np

from common import RAW, load, write_csv

B = 20000
ORDER = ("al8", "al64", "al4k", "al64k")
ALL_CHANGES = [("al4k", "al64"), ("al64k", "al64"), ("al64", "al8"), ("al4k", "al8")]


def key(r):
    return r["format"] if r["scheme"] == "tree" else r["scheme"]


def boot(per_state, rng):
    x = np.array(per_state)
    idx = rng.integers(0, len(x), (B, len(x)))
    lo, hi = np.percentile(x[idx].mean(1), [2.5, 97.5])
    return float(np.exp(x.mean())), float(np.exp(lo)), float(np.exp(hi))


def summarize(tag):
    t = {}
    for path in sorted((RAW / f"../layout/{tag}").resolve().glob("*.csv")):
        lay = path.stem.rsplit("_", 1)[1]
        for r in load(f"../layout/{tag}/{path.name}"):
            t[(lay, key(r), int(r["threads"]), r["state_id"], r["seed"])] = r
    if not t:
        return
    rng = np.random.default_rng(5)
    LAYOUTS = [l for l in ORDER if any(k[0] == l for k in t)]
    CHANGES = [c for c in ALL_CHANGES if c[0] in LAYOUTS and c[1] in LAYOUTS]
    base = LAYOUTS[0]  # tree size and street from the first layout (identical in all)
    nodes = {(k[3], k[4]): int(r["node_count"]) for k, r in t.items() if k[0] == base and k[1] == "serial"}
    threads = sorted({k[2] for k in t if k[1] != "serial"})
    states = sorted({k[3] for k in t}, key=int)
    seeds = sorted({k[4] for k in t})
    out = []

    def add(st, p, layout, measure, per_state):
        per_state = {s: v for s, v in per_state.items() if v}
        if not per_state:
            return
        g, lo, hi = boot([np.mean(per_state[s]) for s in sorted(per_state, key=int)], rng)
        out.append(dict(subset=st, threads=p, layout=layout, measure=measure, value=round(g, 3),
                        lo=round(lo, 3), hi=round(hi, 3), n=sum(map(len, per_state.values()))))

    def wall(lay, f, p, s, sd):
        r = t.get((lay, f, p, s, sd))
        return float(r["wall_time_s"]) if r else None

    for st in ["all", "big", "0", "1", "2", "3"]:
        def ok(s, sd):
            r = t.get((base, "serial", 1, s, sd))
            if r is None:
                return False
            return st == "all" or (st == "big" and nodes[(s, sd)] >= 1024) or r["street"] == st
        # Tree size (same in every layout: checked by the regression run).
        nn = [nodes[(s, sd)] for s in states for sd in seeds if (s, sd) in nodes and ok(s, sd)]
        if nn:
            out.append(dict(subset=st, threads=1, layout=base, measure="nodes_serial",
                            value=float(np.median(nn)), lo=float(min(nn)), hi=float(max(nn)), n=len(nn)))
        series = [("serial", 1)] + [(f, p) for p in threads for f in ("F64_CAS", "FIX64")]
        for f, p in series:
            for x, y in CHANGES:
                d = collections.defaultdict(list)
                for s in states:
                    for sd in seeds:
                        a, b = wall(x, f, p, s, sd), wall(y, f, p, s, sd)
                        if a and b and ok(s, sd):
                            d[s].append(np.log(a / b))
                add(st, p, f"{x}/{y}", f"time {f}", d)
        for p in threads:
            per = {lay: collections.defaultdict(list) for lay in LAYOUTS}
            for lay in LAYOUTS:
                for s in states:
                    for sd in seeds:
                        a, b = wall(lay, "FIX64", p, s, sd), wall(lay, "F64_CAS", p, s, sd)
                        if a and b and ok(s, sd):
                            per[lay][s].append(np.log(b / a))
                add(st, p, lay, "ratio FIX64/F64_CAS", per[lay])
            for x, y in CHANGES:
                d = collections.defaultdict(list)
                for s in states:
                    for sd in seeds:
                        w = [wall(l, f, p, s, sd) for l in (x, y) for f in ("FIX64", "F64_CAS")]
                        if all(w) and ok(s, sd):
                            d[s].append(np.log(w[1] / w[0]) - np.log(w[3] / w[2]))
                add(st, p, f"{x}/{y}", "change ratio FIX64/F64_CAS", d)
    write_csv(f"layout_{tag}.csv", out)
    for r in out:
        if r["subset"] in ("all", "big") or "ratio" in r["measure"]:
            print(f"{tag:8} {r['subset']:3} p{r['threads']:<3} {r['layout']:9} {r['measure']:28} "
                  f"{r['value']:9.3f} [{r['lo']:.3f}, {r['hi']:.3f}] n={r['n']}")


if __name__ == "__main__":
    tags = sys.argv[1:] or sorted(p.name for p in (RAW / "../layout").resolve().glob("*")
                                  if p.is_dir() and p.name != "perf")
    for tag in tags:
        summarize(tag)
