#!/usr/bin/env python3
"""RQ4 (revision): Universal Scalability Law, X(p) = lambda p / (1 + sigma (p-1) + kappa p (p-1)).

Fixed work, so throughput X is proportional to 1/T and lambda = X(1). The model is then
linear in its two parameters (Gunther's linearization):
    p T(p) / T(1) - 1 = sigma (p - 1) + kappa p (p - 1),
fitted by least squares with sigma, kappa >= 0 on median wall times. sigma is contention
(serialization); kappa > 0 is coherency and lets throughput fall as threads are added.
The Amdahl + linear-contention model of fit_model.py is refitted on the same data and splits.

Usage: fit_usl.py [summary prefix] [fit threads] [target threads] [figure name]
  default: rerun_  1,2,4  8,16  fig7_usl
Writes results/summary/<prefix>usl.csv, <prefix>usl_error.csv and the figure.
"""
import csv
import sys

import numpy as np

from common import COLOR, MARK, NAME, SUMMARY, save, style, write_csv
from fit_model import fit as amdahl_fit, nnls2, predict as amdahl_predict

SERIES = ["F64_LOCK", "F64_CAS", "F32_CAS", "FIX64", "PACK64", "PACK64_D4B64", "root"]


def usl_fit(t, ps):
    p = np.array(ps, float)
    y = p * np.array([t[q] for q in ps]) / t[1] - 1
    a = np.column_stack([p - 1, p * (p - 1)])
    sigma, kappa = nnls2(a, y)
    return sigma, kappa


def usl_time(t1, sigma, kappa, p):
    return t1 * (1 + sigma * (p - 1) + kappa * p * (p - 1)) / p


def main():
    prefix = sys.argv[1] if len(sys.argv) > 1 else "rerun_"
    fit_ps = tuple(int(x) for x in (sys.argv[2] if len(sys.argv) > 2 else "1,2,4").split(","))
    targets = [int(x) for x in (sys.argv[3] if len(sys.argv) > 3 else "8,16").split(",")]
    fig_name = sys.argv[4] if len(sys.argv) > 4 else "fig7_usl"
    rows = list(csv.DictReader(open(SUMMARY / f"{prefix}scaling.csv")))
    times = {}
    for r in rows:
        if r["budget"] == "1000000":
            times.setdefault((r["playouts"], r["series"]), {})[int(r["threads"])] = float(
                r["time_med_s"])
    out = []
    for (m, s), t in sorted(times.items()):
        if s not in SERIES or not all(q in t for q in fit_ps):
            continue
        sigma, kappa = usl_fit(t, fit_ps)
        t1a, sa, ca = amdahl_fit(t, fit_ps)
        # Throughput peak of the fitted USL: p* = sqrt((1 - sigma) / kappa).
        peak = np.sqrt((1 - sigma) / kappa) if kappa > 0 and sigma < 1 else float("inf")
        for q in targets:
            if q not in t:
                continue
            pu = usl_time(t[1], sigma, kappa, q)
            pa = amdahl_predict(t1a, sa, ca, q)
            out.append(dict(playouts=m, series=s, fit_threads="/".join(map(str, fit_ps)),
                            target_threads=q, sigma=sigma, kappa=kappa, peak_threads=peak,
                            measured_s=t[q], usl_s=pu, usl_rel_error=(pu - t[q]) / t[q],
                            amdahl_s=pa, amdahl_rel_error=(pa - t[q]) / t[q]))
    write_csv(f"{prefix}usl.csv", out)
    summ = []
    for q in targets:
        for grp in ("tree", "root"):
            sel = [r for r in out if r["target_threads"] == q and (r["series"] == "root") == (grp == "root")]
            if not sel:
                continue
            for model in ("usl", "amdahl"):
                e = [abs(r[f"{model}_rel_error"]) for r in sel]
                summ.append(dict(target_threads=q, group=grp, model=model, cases=len(e),
                                 mean_abs_rel_error=float(np.mean(e)),
                                 max_abs_rel_error=float(np.max(e))))
    write_csv(f"{prefix}usl_error.csv", summ)

    plt = style()
    ms = sorted({m for m, _ in times}, key=int)
    fig, axes = plt.subplots(1, len(ms), figsize=(7.0, 2.4), sharey=True, squeeze=False)
    pmax = max(max(t) for t in times.values())
    for ax, m in zip(axes[0], ms):
        for s in SERIES:
            t = times.get((m, s))
            if not t or not all(q in t for q in fit_ps):
                continue
            ps = sorted(t)
            ax.plot(ps, [t[1] / t[q] for q in ps], color=COLOR[s], marker=MARK[s], ms=4,
                    lw=1.3, label=NAME[s])
            sigma, kappa = usl_fit(t, fit_ps)
            grid = np.geomspace(1, pmax, 60)
            ax.plot(grid, t[1] / usl_time(t[1], sigma, kappa, grid), color=COLOR[s], lw=0.9, ls="--")
        ax.axvspan(max(fit_ps) + 0.5, pmax * 1.1, color="0.92", zorder=0)
        ax.set_xscale("log", base=2)
        ax.set_yscale("log", base=2)
        ticks = sorted(set([1, 2, 4, 8, 16] + targets))
        ax.set_xticks(ticks, ticks)
        ax.set_yticks([0.25, 0.5, 1, 2, 4, 8, 16, 32], ["0.25", "0.5", "1", "2", "4", "8", "16", "32"])
        ax.set_xlabel("Threads (shaded: predicted)")
        ax.set_title(f"m = {m} rollout{'s' if m != '1' else ''} per leaf")
    axes[0][0].set_ylabel("Self-speedup")
    h, l = axes[0][0].get_legend_handles_labels()
    fig.legend(h, l, loc="outside upper center", ncol=4, frameon=False)
    save(fig, fig_name)


if __name__ == "__main__":
    main()
