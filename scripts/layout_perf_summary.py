"""Hardware counters of scripts/run_layout_perf.sh: user-space events per iteration for the
node layouts (al8, al64, al4k) and the closed-loop tree, 1 (serial) and 8/36/72 threads.
A process runs a 10^5-iteration warm-up and then 10^6 iterations per state; events are divided
by all iterations (the warm-up is < 1% of them). Each (layout, series, threads) has REPS
processes per event set; reported: mean over them, and the relative spread (max-min)/mean.
pct < 100 in perf's output means the event was multiplexed: it is reported as min_pct.
Writes summary/layout_perf.csv."""
import collections
import csv
import glob
import os

import numpy as np

from common import RAW, write_csv

NAMES = {"mem_load_retired.l2_miss": "l2_miss", "mem_load_retired.l3_miss": "l3_miss",
         "mem_load_l3_hit_retired.xsnp_fwd": "l3hit_fwd_other_core",
         "mem_load_l3_miss_retired.remote_hitm": "remote_hitm",
         "mem_load_retired.l1_miss": "l1_miss", "l2_rqsts.rfo_miss": "rfo_miss",
         "dtlb_load_misses.walk_completed": "dtlb_walks",
         "mem_load_l3_hit_retired.xsnp_no_fwd": "l3hit_nofwd_other_core",
         "cycles": "cycles", "instructions": "instructions"}

acc = collections.defaultdict(lambda: collections.defaultdict(list))
pct = collections.defaultdict(lambda: 100.0)
for perf in sorted(glob.glob(str(RAW / "../layout/perf/*.perf"))):
    if not os.path.exists(perf[:-5] + ".csv"):
        continue
    rows = list(csv.DictReader(open(perf[:-5] + ".csv")))
    iters = 100000 + sum(int(r["budget"]) for r in rows)
    lay = os.path.basename(perf).split("_")[0]
    r0 = rows[0]
    k = (lay, r0["format"] if r0["scheme"] == "tree" else r0["scheme"], int(r0["threads"]))
    for line in open(perf):
        f = line.strip().split(",")
        if len(f) < 5 or f[0] in ("<not counted>", "<not supported>"):
            continue
        name = f[2].split(":")[0]
        if name in NAMES:
            acc[k][NAMES[name]].append(int(f[0]) / iters)
            pct[k] = min(pct[k], float(f[4] or 100))
    acc[k]["wall_s_per_state"].append(np.mean([float(r["wall_time_s"]) for r in rows]))

out = []
for k in sorted(acc):
    rec = dict(layout=k[0], series=k[1], threads=k[2])
    for name, v in acc[k].items():
        m = float(np.mean(v))
        rec[name] = round(m, 4) if name != "wall_s_per_state" else round(m, 5)
        if name in ("l2_miss", "cycles", "wall_s_per_state"):
            rec[name + "_spread"] = round((max(v) - min(v)) / m, 3) if m else 0.0
    rec["min_pct"] = pct[k]
    rec["processes_cycles"] = len(acc[k]["cycles"])
    out.append(rec)
cols = ["layout", "series", "threads", "processes_cycles", "min_pct", "wall_s_per_state",
        "wall_s_per_state_spread", "cycles", "cycles_spread", "instructions", "l1_miss",
        "l2_miss", "l2_miss_spread", "l3_miss", "l3hit_fwd_other_core", "l3hit_nofwd_other_core",
        "remote_hitm", "rfo_miss", "dtlb_walks"]
out = [{c: r.get(c, "") for c in cols} for r in out]
write_csv("layout_perf.csv", out)
for r in out:
    print(r)
