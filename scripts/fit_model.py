#!/usr/bin/env python3
"""RQ4: fit T(p) = T1 * (s + (1 - s) / p) + c * (p - 1) per series and predict unseen p.

T1 is the measured one-thread time of the same series, so only s and c (contention cost
per extra thread, seconds) are fitted, by non-negative least squares on the median wall
times. s is not capped at 1: s > 1 means the serialized part (updates to a few hot cache
lines) costs more than the whole one-thread run once the lines bounce between cores. Two splits:
  fit p <= 4, predict p = 8 (all physical cores; the meaningful test);
  fit p <= 8, predict p = 16 (SMT: two threads per core, outside the model's assumptions).
Writes results/summary/model.csv and paper/figures/fig7_model.{pdf,png}.
"""
import csv

import numpy as np

from common import COLOR, MARK, NAME, SUMMARY, save, style, write_csv

FIT_SERIES = ["F64_LOCK", "F64_CAS", "F32_CAS", "FIX64", "BF16_CAS", "root"]
SPLITS = [((1, 2, 4), 8), ((1, 2, 4, 8), 16)]


def nnls2(a, y):
    """Least squares for two non-negative unknowns by checking the active sets."""
    best = None
    for cols in ([0, 1], [0], [1], []):
        x = np.zeros(2)
        if cols:
            sol, *_ = np.linalg.lstsq(a[:, cols], y, rcond=None)
            if (sol < 0).any():
                continue
            x[cols] = sol
        r = float(((a @ x - y) ** 2).sum())
        if best is None or r < best[0]:
            best = (r, x)
    return best[1]


def fit(times, ps):
    t1 = times[1]
    p = np.array(ps, float)
    a = np.column_stack([t1 * (1 - 1 / p), p - 1])
    y = np.array([times[q] for q in ps]) - t1 / p
    s_t1, c = nnls2(a, y)
    return t1, s_t1, c


def predict(t1, s, c, p):
    return t1 * (s + (1 - s) / p) + c * (p - 1)


def main():
    rows = list(csv.DictReader(open(SUMMARY / "scaling.csv")))
    serial = {(r["playouts"], r["budget"]): None for r in rows}
    times = {}
    for r in rows:
        times.setdefault((r["playouts"], r["budget"], r["series"]), {})[int(r["threads"])] = (
            float(r["time_med_s"]))
    out = []
    for (m, b, s), t in sorted(times.items()):
        if s not in FIT_SERIES:
            continue
        for ps, target in SPLITS:
            t1, sf, c = fit(t, ps)
            pred = predict(t1, sf, c, target)
            out.append(dict(playouts=m, budget=b, series=s, fit_threads="/".join(map(str, ps)),
                            target_threads=target, amdahl_s=sf, contention_s=c,
                            contention_over_t1=c / t1, measured_s=t[target], predicted_s=pred,
                            rel_error=(pred - t[target]) / t[target]))
    del serial
    write_csv("model.csv", out)

    # Mean absolute relative error per split, for the text.
    summ = []
    for ps, target in SPLITS:
        key = "/".join(map(str, ps))
        for grp in ("tree", "root"):
            e = [abs(r["rel_error"]) for r in out if r["fit_threads"] == key and
                 ((r["series"] == "root") == (grp == "root"))]
            summ.append(dict(fit_threads=key, target_threads=target, group=grp, cases=len(e),
                             mean_abs_rel_error=float(np.mean(e)),
                             max_abs_rel_error=float(np.max(e))))
    write_csv("model_error.csv", summ)

    # Figure 7: measured vs. predicted speedup over own one-thread time, budget 10^6.
    plt = style()
    fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.5), sharey=True)
    for ax, m in zip(axes, ["1", "8", "64"]):
        for s in FIT_SERIES:
            t = times[m, "1000000", s]
            ps = sorted(t)
            ax.plot(ps, [t[1] / t[q] for q in ps], color=COLOR[s], marker=MARK[s], ms=4, lw=1.5,
                    label=NAME[s] + " (measured)")
            t1, sf, c = fit(t, (1, 2, 4))
            grid = np.geomspace(1, 16, 40)
            ax.plot(grid, t1 / predict(t1, sf, c, grid), color=COLOR[s], lw=1, ls="--")
        ax.axvspan(4.5, 17, color="0.92", zorder=0)
        ax.set_xscale("log", base=2)
        ax.set_yscale("log", base=2)
        ax.set_xticks([1, 2, 4, 8, 16], [1, 2, 4, 8, 16])
        ax.set_yticks([0.25, 0.5, 1, 2, 4, 8], ["0.25", "0.5", "1", "2", "4", "8"])
        ax.set_xlabel("Threads (shaded: predicted)")
        ax.set_title(f"m = {m} rollout{'s' if m != '1' else ''} per leaf")
    axes[0].set_ylabel("Self-speedup")
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, [x.replace(" (measured)", "") for x in l], loc="outside upper center", ncol=6,
               frameon=False)
    save(fig, "fig7_model")


if __name__ == "__main__":
    main()
