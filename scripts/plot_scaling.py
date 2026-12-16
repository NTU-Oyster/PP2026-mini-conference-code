#!/usr/bin/env python3
"""Figures 2-4: speedup, efficiency and contention against threads.
Data: the interleaved rerun (results/summary/rerun_scaling.csv; every scheme of a
(state, seed) in one process, in random order). BF16-CAS and PIMC come from the second
rerun with the same executable (results/summary/v2s_scaling.csv: serial, F64-CAS, BF16-CAS
and PIMC interleaved in one process; speedups against that run's own sequential search)."""
import csv

from common import COLOR, MARK, NAME, SUMMARY, save, style

plt = style()
rows = list(csv.DictReader(open(SUMMARY / "rerun_scaling.csv")))
V2S = SUMMARY / "v2s_scaling.csv"
if V2S.exists():
    rows += [r for r in csv.DictReader(open(V2S)) if r["series"] in ("BF16_CAS", "pimc")]
PS = [1, 2, 4, 8, 16]
SERIES = ["F64_LOCK", "F64_CAS", "F32_CAS", "FIX64", "BF16_CAS", "PACK64", "PACK64_D2B16",
          "PACK64_D4B64", "root", "pimc"]
MS = ["1", "8", "64"]
BUDGET = "1000000"


def pick(m, s):
    r = {int(x["threads"]): x for x in rows
         if x["playouts"] == m and x["series"] == s and x["budget"] == BUDGET}
    return r


def frame(ax, m):
    ax.set_xscale("log", base=2)
    ax.set_xticks(PS, PS)
    ax.set_xlabel("Threads (8 cores; 16 uses SMT)")
    ax.set_title(f"m = {m} rollout{'s' if m != '1' else ''} per leaf")


def panels(name, col, ylabel, ideal, ylog):
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.2), sharey=ylog is not None)
    for ax, m in zip(axes, MS):
        frame(ax, m)
        if ideal:
            ax.plot(PS[:4], [ideal(p) for p in PS[:4]], color="#555555", lw=0.8, ls=":",
                    label="Ideal")
        for s in SERIES:
            r = pick(m, s)
            x = [p for p in PS if p in r]
            y = [float(r[p][col + "_med"]) for p in x]
            lo = [float(r[p][col + "_q1"]) for p in x]
            hi = [float(r[p][col + "_q3"]) for p in x]
            if not x:
                continue
            ax.plot(x, y, color=COLOR[s], marker=MARK[s], label=NAME[s])
            ax.fill_between(x, lo, hi, color=COLOR[s], alpha=0.07, lw=0)
        if ylog:
            ax.set_yscale("log", base=2)
            ticks = [0.25, 0.5, 1, 2, 4, 8, 16]
            ax.set_yticks(ticks, [f"{t:g}" for t in ticks])
    axes[0].set_ylabel(ylabel)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncol=6, frameon=False)
    save(fig, name)


panels("fig2_speedup", "speedup", "Speedup over sequential", lambda p: p, True)
panels("fig3_efficiency", "efficiency", "Parallel efficiency", lambda p: 1, None)

fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.3), sharey=True)
for ax, m in zip(axes, MS):
    frame(ax, m)
    for s in ["F64_CAS", "F32_CAS", "F64_LOCK"]:
        r = pick(m, s)
        x = [p for p in PS if p in r]
        col = "lock_waits_per_update" if s == "F64_LOCK" else "cas_retries_per_update"
        ax.plot(x, [float(r[p][col]) for p in x], color=COLOR[s], marker=MARK[s],
                label=NAME[s] + (" (lock waits)" if s == "F64_LOCK" else " (retries)"))
axes[0].set_ylabel("Events per reward update")
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="outside upper center", ncol=4, frameon=False)
save(fig, "fig4_contention")
