"""Hardware counters of scripts/run_closed_perf.sh: user-space events per iteration, open vs
closed loop. A process runs a 10^5-iteration warm-up per scheme and then 10^6 iterations per
state; events are divided by all iterations, so the warm-up is included (< 1% of them).
Writes summary/closed_perf.csv."""
import csv
import glob

from common import RAW, write_csv

EVENTS = ["cycles:u", "instructions:u", "mem_load_retired.l2_miss:u",
          "mem_load_retired.l3_miss:u", "l2_rqsts.rfo_miss:u"]

out = []
for perf in sorted(glob.glob(str(RAW / "../closed/perf/*.perf"))):
    rows = list(csv.DictReader(open(perf[:-5] + ".csv")))
    iters = 100000 + sum(int(r["budget"]) for r in rows)
    ev = {}
    for line in open(perf):
        f = line.strip().split(",")
        if len(f) > 2 and f[2] in EVENTS and f[0] not in ("<not counted>", "<not supported>"):
            ev[f[2]] = int(f[0])
    r0 = rows[0]
    rec = dict(loop="closed" if r0["closed_loop"] == "1" else "open",
               series=r0["format"] if r0["scheme"] == "tree" else r0["scheme"],
               threads=int(r0["threads"]), states=len(rows), iterations=iters)
    for e in EVENTS:
        rec[e.split(":")[0].replace("mem_load_retired.", "load_") + "_per_iter"] = round(ev.get(e, float("nan")) / iters, 3)
    rec["ipc"] = round(ev["instructions:u"] / ev["cycles:u"], 3)
    out.append(rec)
out.sort(key=lambda r: (r["series"], r["threads"], r["loop"]))
write_csv("closed_perf.csv", out)
for r in out:
    print(r)
