#!/usr/bin/env python3
"""select() read-order sensitivity (appendix): median wall time with the one-pass read
(paper code) divided by the two-pass read, per format and thread count.
Data: results/raw/diag_select/{onepass,twopass}_*.csv. Writes results/summary/select_order.csv."""
import collections
import csv
import glob
import statistics as st

from common import RAW, SUMMARY

t = collections.defaultdict(list)
for f in glob.glob(str(RAW / "diag_select" / "*.csv")):
    v = f.rsplit("/", 1)[1].split("_")[0]
    for r in csv.DictReader(open(f)):
        if r["scheme"] == "tree":
            t[v, r["format"], r["threads"]].append(float(r["wall_time_s"]))
out = []
for (v, fmt, p) in sorted(t):
    if v != "onepass":
        continue
    a, b = st.median(t[v, fmt, p]), st.median(t["twopass", fmt, p])
    out.append(dict(format=fmt, threads=p, states=len(t[v, fmt, p]), onepass_s=a, twopass_s=b,
                    ratio=a / b))
with open(SUMMARY / "select_order.csv", "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(out[0]))
    w.writeheader()
    w.writerows(out)
for r in out:
    print(r)
