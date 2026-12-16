#!/usr/bin/env python3
"""Hardware counters on the workstation (revision, RQ2): one perf-stat process per
(scheme, threads), user-space events, N = 1e6 per state. Normalized per search iteration.

  rfo_hitm   ocr.demand_rfo.l3_hit.snoop_hitm   write-ownership requests served from another
                                                core's modified line (contended atomic RMW)
  fwd        mem_load_l3_hit_retired.xsnp_fwd   loads served from another core's modified line
  remote     mem_load_l3_miss_retired.remote_hitm  same, from the other socket
  ipc        instructions / cycles (summed over all threads)

Usage: perf_summary.py [dir=results/workstation/perf]. Writes results/summary/ws_perf.csv.
"""
import csv
import glob
import pathlib
import sys

from common import ROOT, SUMMARY, series_of

EV = {"cycles:u": "cycles", "instructions:u": "instructions",
      "ocr.demand_rfo.l3_hit.snoop_hitm:u": "rfo_hitm",
      "mem_load_l3_hit_retired.xsnp_fwd:u": "fwd",
      "mem_load_l3_miss_retired.remote_hitm:u": "remote", "l2_rqsts.rfo_miss:u": "l2_rfo_miss"}

d = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results" / "workstation" / "perf"
out = []
for pf in sorted(glob.glob(str(d / "*.perf"))):
    c = pathlib.Path(pf).with_suffix(".csv")
    if not c.exists():
        continue  # unfinished configuration
    runs = list(csv.DictReader(open(c)))
    if not runs:
        continue
    ev = {}
    for line in open(pf):
        f = line.strip().split(",")
        if len(f) > 2 and f[2] in EV and f[0] not in ("<not counted>", "<not supported>"):
            ev[EV[f[2]]] = float(f[0])
            ev[EV[f[2]] + "_pct"] = float(f[4]) if f[4] else 100.0
    iters = sum(int(r["budget"]) for r in runs)
    r0 = runs[0]
    out.append(dict(
        playouts=r0["playouts"], series=series_of(r0), threads=r0["threads"], states=len(runs),
        wall_s=sum(float(r["wall_time_s"]) for r in runs),
        ipc=ev["instructions"] / ev["cycles"],
        cycles_per_iter=ev["cycles"] / iters,
        rfo_hitm_per_iter=ev["rfo_hitm"] / iters, fwd_per_iter=ev["fwd"] / iters,
        remote_per_iter=ev["remote"] / iters, l2_rfo_miss_per_iter=ev["l2_rfo_miss"] / iters,
        min_counted_pct=min(v for k, v in ev.items() if k.endswith("_pct"))))
out.sort(key=lambda r: (int(r["playouts"]), r["series"], int(r["threads"])))
with open(SUMMARY / "ws_perf.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
for r in out:
    print(f"m{r['playouts']} {r['series']:14s} p{r['threads']:>2} ipc {r['ipc']:.3f} "
          f"cyc/it {r['cycles_per_iter']:8.0f} hitm/it {r['rfo_hitm_per_iter']:.3f} "
          f"fwd/it {r['fwd_per_iter']:.3f} remote/it {r['remote_per_iter']:.3f} "
          f"counted {r['min_counted_pct']:.0f}%")
