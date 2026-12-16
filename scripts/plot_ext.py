#!/usr/bin/env python3
"""Figure 9 (extension): sensitivity to the combining depth D and interval B.
(The speedup of PACK64 and write combining against threads is now part of Fig. 2.)"""
import csv

from common import COLOR, MARK, NAME, SUMMARY, save, style

plt = style()
# Fig. 9: sweep. Left: speedup against D (B = 64); middle: against B (D = 4);
# right: agreement minus F64-CAS at N = 1e5, 8 threads, with 95% intervals.
sw = list(csv.DictReader(open(SUMMARY / "ext_sweep_scaling.csv")))
sq = list(csv.DictReader(open(SUMMARY / "ext_sweep_quality.csv")))
DS = [0, 1, 2, 3, 4, 6, 32]
BS = [1, 4, 16, 64, 256]


def cfg(d, b):
    return "PACK64" if d == 0 else f"PACK64_D{d}B{b}"


def sp(m, p, s):
    r = [x for x in sw if x["playouts"] == m and x["threads"] == str(p) and x["series"] == s]
    return float(r[0]["speedup_med"]) if r else None


fig, axes = plt.subplots(1, 3, figsize=(7.0, 2.1))
STY = {("1", 8): ("#2a78d6", "o", "-"), ("1", 16): ("#2a78d6", "o", "--"),
       ("64", 8): ("#c42b5a", "s", "-"), ("64", 16): ("#c42b5a", "s", "--")}
for (m, p), (c, mk, ls) in STY.items():
    lab = f"m = {m}, {p} threads"
    y = [sp(m, p, cfg(d, 64)) for d in DS]
    axes[0].plot(range(len(DS)), y, color=c, marker=mk, ls=ls, label=lab)
    y = [sp(m, p, cfg(4, b)) for b in BS]
    axes[1].plot(BS, y, color=c, marker=mk, ls=ls, label=lab)
axes[0].set_xticks(range(len(DS)), ["0" if d == 0 else ("all" if d == 32 else str(d)) for d in DS])
axes[0].set_xlabel("Combined levels D (B = 64)")
axes[1].set_xscale("log", base=4)
axes[1].set_xticks(BS, BS)
axes[1].set_xlabel("Publish interval B (D = 4)")
for ax in axes[:2]:
    ax.set_yscale("log", base=2)
    ticks = [0.5, 1, 2, 4, 8, 16]
    ax.set_yticks(ticks, [f"{t:g}" for t in ticks])
axes[0].set_ylabel("Speedup over sequential")
order = ["PACK64"] + [cfg(d, 64) for d in DS[1:]] + [cfg(4, b) for b in BS if b != 64]
rows = {x["series"]: x for x in sq if x["threads"] == "8"}
ys = [s for s in order if s in rows]
for i, s in enumerate(ys):
    v = rows[s]
    d, lo, hi = (float(v[k]) * 100 for k in ("agree_minus_f64", "diff_lo", "diff_hi"))
    axes[2].errorbar([d], [i], xerr=[[d - lo], [hi - d]], color="#333333", marker="o", ms=3,
                     capsize=2, lw=0.9)
axes[2].axvline(0, color="#888888", lw=0.7)
axes[2].set_yticks(range(len(ys)), ["D=0" if s == "PACK64" else
                                    s.replace("PACK64_", "").replace("D", "D=").replace("B", ",B=")
                                    for s in ys])
axes[2].invert_yaxis()
axes[2].set_xlabel("Agreement $-$ F64-CAS (pts)")
axes[2].grid(axis="y", visible=False)
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, loc="outside upper center", ncol=4, frameon=False)
save(fig, "fig9_sweep")
