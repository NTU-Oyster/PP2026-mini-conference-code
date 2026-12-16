#!/usr/bin/env python3
"""Why the fourth combined level matters (RQ5): how often the hottest node that is NOT
buffered is updated, against the combining depth D.

Data: results/raw/rerun/depth_profile.csv (50 states, seed 1000, m = 1, 8 threads, N = 1e6,
PACK64 with C(D, 64)). Levels are counted from the root's children (level 1); combining D
levels buffers levels 1..D, so the hottest shared node is the most visited node of level D+1
(0 if the tree has no such level). Its share is taken from the D = 0 tree, whose visit
counts are exact. Writes results/summary/depth.csv and the appendix figure fig_depth.
"""
import csv
import statistics as st

import numpy as np

from common import RAW, SUMMARY, save, style

rows = list(csv.DictReader(open(RAW / "rerun" / "depth_profile.csv")))
states = sorted({r["state_id"] for r in rows}, key=int)
depths = sorted({int(r["combine_depth"]) for r in rows})
by = {(r["state_id"], int(r["combine_depth"]), int(r["level"])): r for r in rows}


def share(s, level):
    r = by.get((s, 0, level))
    return int(r["max_visits"]) / 1e6 if r else 0.0


out = []
for d in depths:
    sh = [share(s, d + 1) for s in states]
    # Shared updates per iteration left after buffering levels 1..d (D = 0 tree).
    left = [sum(int(r["visits"]) for k, r in by.items() if k[0] == s and k[1] == 0 and k[2] > d)
            / 1e6 for s in states]
    t = [float(by[(s, d, 1)]["wall_time_s"]) for s in states if (s, d, 1) in by]
    q = np.percentile(sh, [25, 50, 75])
    out.append(dict(depth=d, states=len(states), hot_share_med=q[1], hot_share_q1=q[0],
                    hot_share_q3=q[2], hot_share_mean=st.mean(sh),
                    shared_updates_med=st.median(left), time_med_s=st.median(t)))
with open(SUMMARY / "depth.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)

plt = style()
fig, axes = plt.subplots(1, 2, figsize=(3.4, 1.7))
x = [r["depth"] for r in out]
axes[0].plot(x, [r["time_med_s"] for r in out], color="#c42b5a", marker="o")
axes[0].set_ylabel("Median time (s)")
axes[0].set_ylim(0, None)
axes[1].plot(x, [100 * r["hot_share_med"] for r in out], color="#2a78d6", marker="o")
axes[1].fill_between(x, [100 * r["hot_share_q1"] for r in out],
                     [100 * r["hot_share_q3"] for r in out], color="#2a78d6", alpha=0.15, lw=0)
axes[1].set_ylabel("Hottest shared node\n(% of iterations)")
axes[1].set_ylim(0, 100)
for ax in axes:
    ax.set_xlabel("Combined levels D")
    ax.set_xticks(x, x)
save(fig, "fig_depth")
for r in out:
    print(r)
