#!/usr/bin/env python3
"""Root parallelization on the workstation versus the cluster.

Workstation (results/workstation/clock, perf stat per configuration, 10 states x 3 seeds):
  wall      sum of the program's per-run wall times
  util      task-clock / (wall x p): share of the time the p threads were on a CPU
  ghz       cycles:u / task-clock: clock rate while running (user cycles; lower bound)
  speedup   serial wall / root wall, and the cycle-based speedup serial cycles / (root cycles / p)
Cluster (results/rerun_v2/clock, /usr/bin/time -v): wall, CPU time (user + sys), utilization,
context switches, and mhz: the clock of the job's busy cores, sampled every 0.2 s from
/proc/cpuinfo (scripts/with_mhz.sh); per sample, each of the cores 0..p-1 counts with the
faster of its two hardware threads (c, c+72), averaged over cores and samples.
Writes results/summary/clock.csv.
"""
import csv
import pathlib
import re

from common import ROOT, SUMMARY


def mean_mhz(path, p):
    vals = []
    for line in open(path):
        if line.startswith("#"):
            continue
        f = dict(x.split(":") for x in line.split()[1:])
        per = [max(float(f.get(str(c), 0)), float(f.get(str(c + 72), 0))) for c in range(p)]
        vals.append(sum(per) / p)
    return sum(vals) / len(vals) if vals else ""

out = []
ws = ROOT / "results" / "workstation" / "clock"
for pf in sorted(ws.glob("*.perf")):
    c = pf.with_suffix(".csv")
    if not c.exists():
        continue
    runs = list(csv.DictReader(open(c)))
    ev = {}
    for line in open(pf):
        f = line.strip().split(",")
        if len(f) > 2 and f[0] not in ("<not counted>", "<not supported>") and f[0]:
            ev[f[2].split(":")[0]] = float(f[0])
    m, s, p = re.match(r"m(\d+)_(\w+?)_p(\d+)", pf.stem).groups()
    wall = sum(float(r["wall_time_s"]) for r in runs)
    task = ev["task-clock"] / 1e3
    out.append(dict(machine="ws", playouts=m, scheme=s, threads=int(p), runs=len(runs),
                    wall_s=wall, cpu_s=task, util=task / (wall * int(p)),
                    ghz=ev["cycles"] / task / 1e9, cycles=ev["cycles"],
                    page_faults=ev.get("page-faults", ""), ctx_switches="", mhz=""))
cl = ROOT / "results" / "rerun_v2" / "clock"
for tf in sorted(cl.glob("*.time")) if cl.exists() else []:
    c = tf.with_suffix(".csv")
    if not c.exists():
        continue
    runs = list(csv.DictReader(open(c)))
    t = tf.read_text()
    g = lambda k: float(re.search(re.escape(k) + r": ([\d.]+)", t).group(1))
    m, s, p = re.match(r"m(\d+)_(\w+?)_p(\d+)", tf.stem).groups()
    wall = sum(float(r["wall_time_s"]) for r in runs)
    cpu = g("User time (seconds)") + g("System time (seconds)")
    out.append(dict(machine="cluster", playouts=m, scheme=s, threads=int(p), runs=len(runs),
                    wall_s=wall, cpu_s=cpu, util=cpu / (wall * int(p)), ghz="", cycles="",
                    mhz=mean_mhz(tf.with_suffix(".mhz"), int(p)) if tf.with_suffix(".mhz").exists() else "",
                    page_faults=g("Minor (reclaiming a frame) page faults"),
                    ctx_switches=g("Voluntary context switches") + g("Involuntary context switches")))
# Speedups against the sequential search of the same machine and m.
ser = {(r["machine"], r["playouts"]): r for r in out if r["scheme"] == "serial"}
for r in out:
    s = ser.get((r["machine"], r["playouts"]))
    r["speedup"] = s["wall_s"] / r["wall_s"] if s else ""
    r["cycle_speedup"] = (s["cycles"] / (r["cycles"] / r["threads"])
                          if s and r["cycles"] != "" else "")
out.sort(key=lambda r: (r["machine"], int(r["playouts"]), r["scheme"] != "serial", r["threads"]))
with open(SUMMARY / "clock.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
for r in out:
    print(f"{r['machine']:7s} m{r['playouts']:>2} {r['scheme']:6s} p{r['threads']:>2} "
          f"wall {r['wall_s']:6.2f}s util {r['util']:.2f} "
          f"ghz {r['ghz'] if r['ghz'] == '' else round(r['ghz'], 2)} "
          f"sp {r['speedup'] if r['speedup'] == '' else round(r['speedup'], 2)} "
          f"cyc-sp {r['cycle_speedup'] if r['cycle_speedup'] == '' else round(r['cycle_speedup'], 2)} "
          f"pf {r['page_faults']} cs {r['ctx_switches']} mhz {r['mhz'] if r['mhz'] == '' else round(r['mhz'])}")
