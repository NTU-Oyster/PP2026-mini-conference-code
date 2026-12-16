#!/usr/bin/env python3
"""Contended-update microbenchmark (revision, RQ2): median over 5 repetitions of the time a
thread spends in one update of a shared cache line beyond its private work, per operation,
private work between updates and thread count.

Data: results/raw/rerun/microbench_cluster.csv (cluster: 8 cores, 16 = SMT) and
results/workstation/microbench_{socket0,72}.csv (1..36 threads on one socket, 72 on two).
Writes results/summary/microbench.csv and the appendix figure fig_micro.
"""
import collections
import csv
import statistics as st

from common import RAW, ROOT, SUMMARY, save, style

SRC = {"cluster": [RAW / "rerun" / "microbench_cluster.csv"],
       "ws": [ROOT / "results" / "workstation" / "microbench_socket0.csv",
              ROOT / "results" / "workstation" / "microbench_72.csv"]}
OPS = ["lock", "cas_f64", "cas_f32", "faa", "faa2", "private"]
NAME = {"lock": "spinlock + add", "cas_f64": "CAS loop (double)", "cas_f32": "CAS loop (float)",
        "faa": "fetch_add", "faa2": "2 x fetch_add", "private": "private line"}
COLOR = {"lock": "#2a78d6", "cas_f64": "#eb6834", "cas_f32": "#1baf7a", "faa": "#eda100",
         "faa2": "#7a4f2a", "private": "#888888"}

out = []
for mach, paths in SRC.items():
    ns = collections.defaultdict(list)
    fail = collections.defaultdict(list)
    for path in paths:
        if not path.exists():
            continue
        for r in csv.DictReader(open(path)):
            k = (r["op"], int(float(r["work_ns"])), int(r["threads"]))
            ns[k].append(float(r["ns_per_update"]))
            fail[k].append(float(r["fail_rate"]))
    for k in sorted(ns):
        out.append(dict(machine=mach, op=k[0], work_ns=k[1], threads=k[2], reps=len(ns[k]),
                        ns_per_update_med=st.median(ns[k]), fail_rate_med=st.median(fail[k])))
with open(SUMMARY / "microbench.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)

plt = style()
# Workstation runs only without private work: there the spin calibration and the timed loop
# disagree (negative overhead at 1-4 threads with 250 ns), so the subtraction is unreliable.
PANELS = [("cluster", 0), ("cluster", 250), ("ws", 0)]
PANELS = [(m, w) for m, w in PANELS if any(r["machine"] == m for r in out)]
fig, axes = plt.subplots(1, len(PANELS), figsize=(7.0, 2.3), squeeze=False)
for ax, (mach, work) in zip(axes[0], PANELS):
    for op in OPS:
        d = sorted((r["threads"], r["ns_per_update_med"]) for r in out
                   if r["machine"] == mach and r["op"] == op and r["work_ns"] == work)
        if d:
            ax.plot([a for a, _ in d], [b for _, b in d], color=COLOR[op], marker="o", ms=3,
                    label=NAME[op])
    ax.set_xscale("log", base=2)
    ax.set_yscale("log")
    ps = sorted({r["threads"] for r in out if r["machine"] == mach})
    ax.set_xticks(ps, ps)
    ax.set_title(("Cluster" if mach == "cluster" else "Workstation") + f", {work} ns work")
    ax.set_xlabel("Threads (16 = SMT)" if mach == "cluster" else "Threads (72 = two sockets)")
axes[0][0].set_ylabel("ns per update")
h, l = axes[0][0].get_legend_handles_labels()
fig.legend(h, l, loc="outside upper center", ncol=6, frameon=False, fontsize=7)
save(fig, "fig_micro")
for r in out:
    if r["work_ns"] in (0, 250) and r["threads"] in (8, 16, 36, 72) and r["op"] != "cas_f32":
        print(r["machine"], r["op"], r["work_ns"], r["threads"],
              round(r["ns_per_update_med"], 1), round(r["fail_rate_med"], 2))
