"""Closed-loop vs open-loop tree (scripts/run_closed.sh): tree size and the FIX64 speed gap.

Every (state, seed) ran twice, identical except --closed-loop, all schemes interleaved.
  footprint: node_count x bytes_per_node of the one-thread F64 search (serial), MiB.
  ratio X/Y: time(Y) / time(X) of the same (state, seed, threads, loop): > 1 means X faster.
             Geometric mean over runs; 95% bootstrap interval over states (seeds averaged per
             state in log space).
  closed/open: the paired change of that ratio, closed loop over open loop, same state and seed.
  speedup:   median of time(serial, same loop) / time(scheme).
Usage: closed_stats.py [TAG ...]  (default: every directory under results/closed/)
Writes summary/closed_<TAG>.csv."""
import collections
import sys
from pathlib import Path

import numpy as np

from common import RAW, load, write_csv

PAIRS = [("FIX64", "F64_CAS"), ("PACK64", "F64_CAS"), ("PACK64_D4B64", "FIX64")]
B = 20000


def key(r):
    return r["format"] if r["scheme"] == "tree" else r["scheme"]


def boot(per_state, rng):
    """Geometric mean and 95% interval of per-state mean log ratios."""
    x = np.array(per_state)
    idx = rng.integers(0, len(x), (B, len(x)))
    lo, hi = np.percentile(x[idx].mean(1), [2.5, 97.5])
    return float(np.exp(x.mean())), float(np.exp(lo)), float(np.exp(hi))


def summarize(tag):
    rows = load(f"../closed/{tag}/*.csv")
    if not rows:
        return
    rng = np.random.default_rng(5)
    t = {}
    for r in rows:
        loop = "closed" if r["closed_loop"] == "1" else "open"
        t[(loop, key(r), int(r["threads"]), r["state_id"], r["seed"])] = r
    out = []
    streets = ["all", "0", "1", "2", "3"]
    threads = sorted({k[2] for k in t if k[2] > 1})
    for st in streets:
        ok = lambda r: st == "all" or r["street"] == st
        # Tree size of the one-thread search.
        for loop in ("open", "closed"):
            mib = [int(r["node_count"]) * int(r["bytes_per_node"]) / 2**20
                   for k, r in t.items() if k[0] == loop and k[1] == "serial" and ok(r)]
            if mib:
                out.append(dict(street=st, threads=1, loop=loop, measure="footprint_MiB",
                                value=round(float(np.median(mib)), 3), lo=round(float(min(mib)), 3),
                                hi=round(float(max(mib)), 3), n=len(mib)))
        for p in [1] + threads:
            for a, b in PAIRS:
                lr = {"open": collections.defaultdict(list), "closed": collections.defaultdict(list)}
                diff = collections.defaultdict(list)
                for (loop, f, pp, s, sd), r in t.items():
                    if f != a or pp != p or not ok(r):
                        continue
                    rb = t.get((loop, b, p, s, sd))
                    if rb is None:
                        continue
                    lr[loop][s].append(np.log(float(rb["wall_time_s"]) / float(r["wall_time_s"])))
                for s in sorted(set(lr["open"]) & set(lr["closed"])):
                    pairs = []
                    for sd_r in [k for k in t if k[0] == "open" and k[1] == a and k[2] == p and k[3] == s]:
                        sd = sd_r[4]
                        o_a, o_b = t.get(("open", a, p, s, sd)), t.get(("open", b, p, s, sd))
                        c_a, c_b = t.get(("closed", a, p, s, sd)), t.get(("closed", b, p, s, sd))
                        if o_a and o_b and c_a and c_b:
                            pairs.append(np.log(float(c_b["wall_time_s"]) / float(c_a["wall_time_s"]))
                                         - np.log(float(o_b["wall_time_s"]) / float(o_a["wall_time_s"])))
                    if pairs:
                        diff[s] = pairs
                for loop in ("open", "closed"):
                    if lr[loop]:
                        g, lo, hi = boot([np.mean(v) for v in lr[loop].values()], rng)
                        out.append(dict(street=st, threads=p, loop=loop, measure=f"ratio {a}/{b}",
                                        value=round(g, 3), lo=round(lo, 3), hi=round(hi, 3),
                                        n=sum(map(len, lr[loop].values()))))
                if diff:
                    g, lo, hi = boot([np.mean(v) for v in diff.values()], rng)
                    out.append(dict(street=st, threads=p, loop="closed/open", measure=f"ratio {a}/{b}",
                                    value=round(g, 3), lo=round(lo, 3), hi=round(hi, 3),
                                    n=sum(map(len, diff.values()))))
            if p > 1:
                for loop in ("open", "closed"):
                    for f in ("F64_CAS", "FIX64", "PACK64", "PACK64_D4B64", "root"):
                        sp = [float(t[(loop, "serial", 1, s, sd)]["wall_time_s"]) / float(r["wall_time_s"])
                              for (lp, ff, pp, s, sd), r in t.items()
                              if lp == loop and ff == f and pp == p and ok(r) and (loop, "serial", 1, s, sd) in t]
                        if sp:
                            q = np.percentile(sp, [25, 50, 75])
                            out.append(dict(street=st, threads=p, loop=loop, measure=f"speedup {f}",
                                            value=round(float(q[1]), 3), lo=round(float(q[0]), 3),
                                            hi=round(float(q[2]), 3), n=len(sp)))
    write_csv(f"closed_{tag}.csv", out)
    for r in out:
        if r["street"] == "all" or r["measure"].startswith(("footprint", "ratio FIX64")):
            print(f"{tag:8} st {r['street']:3} p{r['threads']:<3} {r['loop']:12} {r['measure']:24} "
                  f"{r['value']:8.3f} [{r['lo']:.3f}, {r['hi']:.3f}] n={r['n']}")


if __name__ == "__main__":
    tags = sys.argv[1:] or sorted(p.name for p in (RAW / "../closed").resolve().glob("*")
                                  if p.is_dir() and p.name != "perf")
    for tag in tags:
        summarize(tag)
