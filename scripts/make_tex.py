#!/usr/bin/env python3
"""results/summary/*.csv + results/env -> paper/generated/*.tex.

Every number quoted in the paper text goes through \\V{key}; a key that does not exist
prints a bold "??key" in the PDF instead of a silent guess. Tables 1-3 are written whole.
"""
import csv
import glob
import pathlib
import re

ROOT = pathlib.Path(__file__).resolve().parent.parent
SUMMARY = ROOT / "results" / "summary"
OUT = ROOT / "paper" / "generated"
B = {"10000": "1e4", "100000": "1e5", "1000000": "1e6", "10000000": "1e7"}


def rows(name):
    return list(csv.DictReader(open(SUMMARY / name)))


def f2(x):
    return f"{float(x):.2f}"


def pct(x, d=1):
    return f"{100 * float(x):.{d}f}"


def sci(x):
    """1.5e-4 -> 1.5\\times10^{-4} (math mode)."""
    m, e = f"{float(x):.1e}".split("e")
    return f"\\ensuremath{{{m}\\times10^{{{int(e)}}}}}"


def main():
    v = {}
    for r in rows("scaling.csv"):
        k = f"m{r['playouts']}:b{B[r['budget']]}:p{r['threads']}:{r['series']}"
        v["sp:" + k] = f2(r["speedup_med"])
        v["spq1:" + k] = f2(r["speedup_q1"])
        v["spq3:" + k] = f2(r["speedup_q3"])
        v["ssp:" + k] = f2(r["self_speedup_med"])
        v["eff:" + k] = pct(r["efficiency_med"], 0)
        v["retry:" + k] = f2(r["cas_retries_per_update"])
        v["lockw:" + k] = f2(r["lock_waits_per_update"])
        v["upi:" + k] = f"{float(r['updates_per_iteration']):.1f}"
        v["nspv:" + k] = f"{float(r['ns_per_visit_med']):.1f}"
        v["nodes:" + k] = f"{float(r['nodes_med']):.0f}"
        v["runs:" + k] = r["runs"]
    for r in rows("paired.csv"):
        k = f"m{r['playouts']}:b{B[r['budget']]}:p{r['threads']}:{r['slower']}/{r['faster']}"
        v["ratio:" + k] = f2(r["ratio"])
        v["ratiolo:" + k] = f2(r["ratio_lo"])
        v["ratiohi:" + k] = f2(r["ratio_hi"])
    for r in rows("scaling_by_street.csv"):
        k = f"m{r['playouts']}:b{B[r['budget']]}:{r['series']}:s{r['street']}"
        v["stsp:" + k] = f2(r["speedup_med"])
    for r in rows("serial.csv"):
        v[f"srps:m{r['playouts']}:b{B[r['budget']]}"] = f"{float(r['rollouts_per_s_med']) / 1e6:.1f}"
        v[f"sruns:m{r['playouts']}:b{B[r['budget']]}"] = r["runs"]
        v[f"iterns:m{r['playouts']}:b{B[r['budget']]}"] = (
            f"{1e9 * int(r['playouts']) / float(r['rollouts_per_s_med']):.0f}")
    for r in rows("quality.csv"):
        k = f"p{r['threads']}:b{B[r['budget']]}:{r['series']}"
        v["ag:" + k] = pct(r["agreement"])
        v["aglo:" + k] = pct(r["agree_lo"])
        v["aghi:" + k] = pct(r["agree_hi"])
        v["agd:" + k] = pct(r["agree_minus_f64"])
        v["agdn:" + k] = pct(-float(r["agree_minus_f64"]))  # a loss, as a positive number
        v["agdlo:" + k] = pct(r["diff_lo"])
        v["agdhi:" + k] = pct(r["diff_hi"])
        v["mae:" + k] = sci(r["value_mae"])
        v["maelo:" + k] = sci(r["value_lo"])
        v["maehi:" + k] = sci(r["value_hi"])
        v["qstates:" + k] = r["states"]
        v["qseeds:" + k] = r["seeds"]
    for r in rows("confusion.csv"):
        v[f"conf:b{B[r['budget']]}:{r['series']}:{r['reference']}>{r['chosen']}"] = r["runs"]
    for r in rows("pareto.csv"):
        k = f"t{float(r['seconds']) * 1000:g}ms:m{r['playouts']}:{r['series']}"
        v["pag:" + k] = pct(r["agreement"])
        v["pdr:" + k] = pct(r["minus_root"])
        v["pdrlo:" + k] = pct(r["minus_root_lo"])
        v["pdrhi:" + k] = pct(r["minus_root_hi"])
        v["paglo:" + k] = pct(r["agree_lo"])
        v["paghi:" + k] = pct(r["agree_hi"])
        x = float(r["rollouts_per_s_med"]) / 1e6
        v["prps:" + k] = f"{x:.1f}" if x < 10 else f"{x:.0f}"
    r = rows("reference.csv")[0]
    v["ref:states"], v["ref:seeds"] = r["states"], r["seeds"]
    v["ref:unanimous"] = pct(r["unanimous_frac"])
    for r in rows("match.csv"):
        k = f"{r['agent'].replace(':', '')}:{r['opponent']}"
        v["mbb:" + k] = f"{float(r['mbb_per_hand']):+.0f}"
        v["mbbci:" + k] = f"{float(r['ci95']):.0f}"
        v["pairs"] = r["pairs"]
    for r in rows("model.csv"):
        k = f"m{r['playouts']}:b{B[r['budget']]}:{r['series']}:p{r['target_threads']}"
        v["moderr:" + k] = f"{100 * float(r['rel_error']):+.0f}"
        v["mods:" + k] = f2(r["amdahl_s"])
    fits = [r for r in rows("model.csv") if r["fit_threads"] == "1/2/4"]
    v["modczero"] = str(sum(float(r["contention_s"]) == 0 for r in fits))
    v["modfits"] = str(len(fits))
    v["modsgtone"] = str(sum(float(r["amdahl_s"]) > 1 for r in fits))
    v["modsgtonemle8"] = str(sum(float(r["amdahl_s"]) > 1 for r in fits if r["playouts"] != "64"))
    v["modfitsmle8"] = str(sum(r["playouts"] != "64" for r in fits))
    for r in rows("model_error.csv"):
        k = f"p{r['target_threads']}:{r['group']}"
        v["modmae:" + k] = pct(r["mean_abs_rel_error"], 0)
        v["modmax:" + k] = pct(r["max_abs_rel_error"], 0)
        v["modcases:" + k] = r["cases"]

    if (SUMMARY / "ext_scaling.csv").exists():
        ext_values(v)
    if (SUMMARY / "rerun_scaling.csv").exists():
        rerun_values(v)
        ratio_table()
    if (SUMMARY / "v2s_scaling.csv").exists():
        v2s_values(v)
    check_values(v)
    if (SUMMARY / "ws_scaling.csv").exists():
        ws_values(v)
    clock_values(v)
    camera_values(v)
    if (SUMMARY / "select_order.csv").exists():
        for r in rows("select_order.csv"):
            k = f"{r['format']}:p{r['threads']}"
            v["selr:" + k] = f2(r["ratio"])
            v["selpct:" + k] = f"{abs(100 * (float(r['ratio']) - 1)):.0f}"
            v["selstates"] = r["states"]
    if (SUMMARY / "microbench.csv").exists():
        for r in rows("microbench.csv"):
            k = f"{r['machine']}:{r['op']}:w{r['work_ns']}:p{r['threads']}"
            x = float(r["ns_per_update_med"])
            v["mb:" + k] = f"{x:,.0f}".replace(",", "\\,")
            v["mbf:" + k] = f2(r["fail_rate_med"])

    OUT.mkdir(parents=True, exist_ok=True)
    with open(OUT / "values.tex", "w") as f:
        f.write("% Generated by scripts/make_tex.py from results/summary. Do not edit.\n")
        for k in sorted(v):
            x = v[k]
            if x.startswith("-"):  # a real minus sign, not a hyphen
                x = "\\ensuremath{-}" + x[1:]
            f.write(f"\\expandafter\\def\\csname v@{k}\\endcsname{{{x}}}\n")
    env_table()
    format_table()
    match_table()
    print("values.tex", len(v))


def ext_values(v):
    """Extension runs (PACK64, write combining): the same keys with an x prefix."""
    for r in rows("ext_scaling.csv"):
        k = f"m{r['playouts']}:b{B[r['budget']]}:p{r['threads']}:{r['series']}"
        v["xsp:" + k] = f2(r["speedup_med"])
        v["xspq1:" + k] = f2(r["speedup_q1"])
        v["xspq3:" + k] = f2(r["speedup_q3"])
        v["xssp:" + k] = f2(r["self_speedup_med"])
        v["xatom:" + k] = f"{float(r['atomics_per_iteration']):.1f}"
        v["xretry:" + k] = f2(r["cas_retries_per_update"])
        v["xruns:" + k] = r["runs"]
    for r in rows("ext_paired.csv"):
        k = f"m{r['playouts']}:b{B[r['budget']]}:p{r['threads']}:{r['slower']}/{r['faster']}"
        v["xratio:" + k] = f2(r["ratio"])
        v["xratiolo:" + k] = f2(r["ratio_lo"])
        v["xratiohi:" + k] = f2(r["ratio_hi"])
    for r in rows("ext_sweep_scaling.csv"):
        k = f"m{r['playouts']}:p{r['threads']}:{r['series']}"
        v["swsp:" + k] = f2(r["speedup_med"])
        v["swatom:" + k] = f"{float(r['atomics_per_iteration']):.1f}"
        v["swruns:" + k] = r["runs"]
    for r in rows("ext_sweep_quality.csv"):
        k = f"{r['series']}"
        v["swag:" + k] = pct(r["agreement"])
        v["swagd:" + k] = pct(r["agree_minus_f64"])
        v["swagdlo:" + k] = pct(r["diff_lo"])
        v["swagdhi:" + k] = pct(r["diff_hi"])
    for r in rows("ext_quality.csv"):
        k = f"p{r['threads']}:b{B[r['budget']]}:{r['series']}"
        v["xag:" + k] = pct(r["agreement"])
        v["xagd:" + k] = pct(r["agree_minus_f64"])
        v["xagdn:" + k] = pct(-float(r["agree_minus_f64"]))  # a loss, as a positive number
        v["xagdlo:" + k] = pct(r["diff_lo"])
        v["xagdhi:" + k] = pct(r["diff_hi"])
        v["xmae:" + k] = sci(r["value_mae"])
        v["xqstates:" + k] = r["states"]
        v["xqseeds:" + k] = r["seeds"]
    for r in rows("ext_pareto.csv"):
        k = f"t{float(r['seconds']) * 1000:g}ms:m{r['playouts']}:{r['series']}"
        v["xpag:" + k] = pct(r["agreement"])
        v["xpdr:" + k] = pct(r["minus_root"])
        v["xpdrlo:" + k] = pct(r["minus_root_lo"])
        v["xpdrhi:" + k] = pct(r["minus_root_hi"])
        v["xpdf:" + k] = pct(r["minus_fix"])
        v["xpdfn:" + k] = pct(-float(r["minus_fix"]))
        v["xpdflo:" + k] = pct(r["minus_fix_lo"])
        v["xpdfhi:" + k] = pct(r["minus_fix_hi"])
        x = float(r["rollouts_per_s_med"]) / 1e6
        v["xprps:" + k] = f"{x:.1f}" if x < 10 else f"{x:.0f}"
        # Iterations per thread in the time limit (8 threads, m rollouts per iteration).
        v["xpitp:" + k] = f"{float(r['rollouts_per_s_med']) * float(r['seconds']) / int(r['playouts']) / 8:,.0f}".replace(",", "\\,")


def rerun_values(v):
    """Interleaved rerun (N = 1e6; every scheme of a (state, seed) in one process, random
    order). Keys carry an r prefix and no budget: rsp:m1:p8:FIX64."""
    for r in rows("rerun_scaling.csv"):
        k = f"m{r['playouts']}:p{r['threads']}:{r['series']}"
        v["rsp:" + k] = f2(r["speedup_med"])
        v["rspq1:" + k] = f2(r["speedup_q1"])
        v["rspq3:" + k] = f2(r["speedup_q3"])
        v["rssp:" + k] = f2(r["self_speedup_med"])
        v["reff:" + k] = pct(r["efficiency_med"], 0)
        v["rretry:" + k] = f2(r["cas_retries_per_update"])
        v["rlockw:" + k] = f2(r["lock_waits_per_update"])
        v["rupi:" + k] = f"{float(r['updates_per_iteration']):.1f}"
        v["rnspv:" + k] = f"{float(r['ns_per_visit_med']):.1f}"
        v["ratom:" + k] = f"{float(r['atomics_per_iteration']):.1f}"
        v["rruns:" + k] = r["runs"]
    for r in rows("rerun_paired.csv"):
        k = f"m{r['playouts']}:p{r['threads']}:{r['slower']}/{r['faster']}"
        v["rratio:" + k] = f2(r["ratio"])
        v["rratiolo:" + k] = f2(r["ratio_lo"])
        v["rratiohi:" + k] = f2(r["ratio_hi"])
    for r in rows("rerun_scaling_by_street.csv"):
        v[f"rstsp:m{r['playouts']}:{r['series']}:s{r['street']}"] = f2(r["speedup_med"])
    for r in rows("rerun_serial.csv"):
        m = r["playouts"]
        v[f"rsruns:m{m}"] = r["runs"]
        v[f"riterns:m{m}"] = f"{1e9 * int(m) / float(r['rollouts_per_s_med']):.0f}"
    usl_values(v, "rerun_", "u")
    if (SUMMARY / "equivalence.csv").exists():
        for r in rows("equivalence.csv"):
            k = f"p{r['threads']}:b{B[r['budget']]}:{r['series']}"
            v["eqlo:" + k] = pct(r["ci90_lo"])
            v["eqhi:" + k] = pct(r["ci90_hi"])
            v["eqok:" + k] = "yes" if r["equivalent"] == "1" else "no"
        eq = rows("equivalence.csv")
        for s in {r["series"] for r in eq}:
            ok = [r for r in eq if r["series"] == s and r["equivalent"] == "1"]
            v[f"eqn:{s}"] = str(len(ok))
            v[f"eqof:{s}"] = str(sum(r["series"] == s for r in eq))
    if (SUMMARY / "holm.csv").exists():
        h = rows("holm.csv")
        v["holmn"] = str(len(h))
        v["holmsig"] = str(sum(r["significant_holm"] == "1" for r in h))
        for r in h:
            k = f"b{B[r['budget']]}:{r['series']}"
            v["hp:" + k] = f"{float(r['p']):.3f}"
            v["hph:" + k] = f"{float(r['p_holm']):.3f}"
    if (SUMMARY / "holm_time.csv").exists():
        h = rows("holm_time.csv")
        for fam in {r["family"] for r in h}:
            g = [r for r in h if r["family"] == fam]
            v[f"htn:{fam}"] = str(len(g))
            v[f"htsig:{fam}"] = str(sum(r["significant_holm"] == "1" for r in g))
            sg = [r for r in g if r["significant_holm"] == "1"]
            v[f"htpos:{fam}"] = str(sum(float(r["diff"]) > 0 for r in sg))
            v[f"htneg:{fam}"] = str(sum(float(r["diff"]) < 0 for r in sg))
        v["htseeds"] = str(min(int(r["seeds"]) for r in h))
        for r in h:
            k = f"t{float(r['seconds']) * 1000:g}ms:m{r['playouts']}:{r['series']}"
            v["hth:" + k] = f"{float(r['p_holm']):.3f}"
            v["htsigq:" + k] = "yes" if r["significant_holm"] == "1" else "no"
    if (SUMMARY / "depth.csv").exists():
        for r in rows("depth.csv"):
            d = r["depth"]
            v[f"dshare:D{d}"] = pct(r["hot_share_med"])
            v[f"dshareq3:D{d}"] = pct(r["hot_share_q3"], 0)
            v[f"dupd:D{d}"] = f2(r["shared_updates_med"])
            v[f"dtime:D{d}"] = f"{1000 * float(r['time_med_s']):.0f}"
            v["dstates"] = r["states"]


def check_values(v):
    """Single-thread check of the second rerun: every column except timing must equal the
    original p = 1 shard. chkrows: rows compared; chkdiff: rows with any difference."""
    raw = ROOT / "results" / "raw"
    pairs = [("rerun_v2/check/p1_N100000_b0.csv", "quality/p1_N100000_b0.csv"),
             ("rerun_v2/check/ext_p1_N100000_b0.csv", "ext/quality/p1_N100000_b0.csv")]
    n = bad = 0
    for new, old in pairs:
        a, b = raw.parent / new, raw / old
        if not (a.exists() and b.exists()):
            return
        key = lambda r: (r["format"], r["state_id"], r["seed"])
        oldr = {key(r): r for r in csv.DictReader(open(b))}
        for r in csv.DictReader(open(a)):
            o = oldr.get(key(r))
            n += 1
            bad += o is None or any(r[c] != o[c] for c in r if c != "wall_time_s")
    v["chkrows"] = str(n)
    v["chkdiff"] = str(bad)


def v2s_values(v):
    """BF16-CAS and PIMC scaling from the second rerun (same executable as rerun_scaling.csv;
    serial, F64-CAS, BF16-CAS and PIMC interleaved). Keys: vsp:m1:p8:pimc. v2sdev: largest
    deviation (%) of its F64-CAS median speedups from those of rerun_scaling.csv."""
    main = {(r["playouts"], r["threads"]): float(r["speedup_med"])
            for r in rows("rerun_scaling.csv") if r["series"] == "F64_CAS"}
    dev = []
    for r in rows("v2s_scaling.csv"):
        k = f"m{r['playouts']}:p{r['threads']}:{r['series']}"
        v["vsp:" + k] = f2(r["speedup_med"])
        v["vssp:" + k] = f2(r["self_speedup_med"])
        v["veff:" + k] = pct(r["efficiency_med"], 0)
        v["vruns:" + k] = r["runs"]
        if r["series"] == "F64_CAS" and (r["playouts"], r["threads"]) in main:
            dev.append(abs(float(r["speedup_med"]) / main[(r["playouts"], r["threads"])] - 1))
    v["v2sdev"] = f"{100 * max(dev):.0f}"


def usl_values(v, prefix, key):
    """USL fits (fit_usl.py): sigma, kappa per (m, series) and the prediction errors."""
    for r in rows(prefix + "usl.csv"):
        k = f"m{r['playouts']}:{r['series']}"
        v[f"{key}sig:{k}"] = f"{float(r['sigma']):.2g}"
        v[f"{key}kap:{k}"] = f"{float(r['kappa']):.4f}"
        pk = float(r["peak_threads"])
        v[f"{key}peak:{k}"] = "--" if pk == float("inf") else f"{pk:.0f}"
        t = f"{k}:p{r['target_threads']}"
        v[f"{key}err:{t}"] = f"{100 * float(r['usl_rel_error']):+.0f}"
        v[f"{key}aerr:{t}"] = f"{100 * float(r['amdahl_rel_error']):+.0f}"
    allr = rows(prefix + "usl.csv")
    v[f"{key}kapzero"] = str(sum(float(r["kappa"]) == 0 for r in allr
                                  if r["target_threads"] == allr[0]["target_threads"]))
    v[f"{key}fits"] = str(sum(r["target_threads"] == allr[0]["target_threads"] for r in allr))
    for r in rows(prefix + "usl_error.csv"):
        k = f"p{r['target_threads']}:{r['group']}:{r['model']}"
        v[f"{key}mae:{k}"] = pct(r["mean_abs_rel_error"], 0)
        v[f"{key}max:{k}"] = pct(r["max_abs_rel_error"], 0)


def clock_values(v):
    """Root parallelization: clock rate and CPU utilization (results/summary/clock.csv)."""
    if not (SUMMARY / "clock.csv").exists():
        return
    for r in rows("clock.csv"):
        k = f"{r['machine']}:m{r['playouts']}:{r['scheme']}:p{r['threads']}"
        for col, key, fmt in (("ghz", "clkghz", "{:.2f}"), ("util", "clkutil", "{:.2f}"),
                              ("speedup", "clksp", "{:.2f}"), ("cycle_speedup", "clkcsp", "{:.2f}"),
                              ("mhz", "clkghz", "{:.2f}")):
            if r.get(col, "") not in ("", None):
                x = float(r[col]) / (1000 if col == "mhz" else 1)
                v[f"{key}:{k}"] = fmt.format(x)
        v[f"clkruns:{r['machine']}"] = r["runs"]


def camera_values(v):
    """Analyses added for the camera-ready version: per-street speedups, cycle-normalized
    speedups, chip loss, 72-thread equal time (3 seeds), closed-loop trees and node layout."""
    def have(n):
        return (SUMMARY / n).exists()
    if have("rebuttal_street.csv"):
        for r in rows("rebuttal_street.csv"):
            k = f"s{r['street']}"
            v["stfix:" + k] = f2(r["fix64_over_f64cas_geo"])
            v["stc464med:" + k] = f2(r["c464_speedup_med"])
            v["stc464geo:" + k] = f2(r["c464_speedup_geo"])
    if have("rebuttal_cycles.csv"):
        for r in rows("rebuttal_cycles.csv"):
            k = f"p{r['threads']}"
            v["cycroot:" + k] = f"{float(r['root_cycle']):.1f}"
            v["wallroot:" + k] = f"{float(r['root_wall']):.1f}"
            v["cycfix:" + k] = f2(r["fix64_over_cas_cycle"])
            v["wallfix:" + k] = f2(r["fix64_over_cas_wall"])
    if have("rebuttal_loss.csv"):
        for r in rows("rebuttal_loss.csv"):
            k = f"{r['set']}:{r['key']}:{r['series']}"
            for col in ("loss_mbb", "diff_mbb", "diff_lo", "diff_hi"):
                v[f"loss:{col}:{k}"] = f"{float(r[col]):.1f}"
            v[f"loss:absdiff:{k}"] = f"{abs(float(r['diff_mbb'])):.1f}"
        d = [abs(float(r["diff_mbb"])) for r in rows("rebuttal_loss.csv")
             if r["set"] == "budget" and r["key"] in ("1/100000", "1/1000000", "1/10000000")
             and r["series"] in ("FIX64", "F32_CAS")]
        v["loss:maxabs:p1"] = f"{max(d):.1f}"
        ci = [abs(float(r[c])) for r in rows("rebuttal_loss.csv") for c in ("diff_lo", "diff_hi")
              if r["set"] == "budget" and r["key"] in ("1/100000", "1/1000000", "1/10000000")
              and r["series"] in ("FIX64", "F32_CAS")]
        v["loss:maxci:p1"] = f"{max(ci):.1f}"
    if have("rebuttal_time_p72.csv"):
        for r in rows("rebuttal_time_p72.csv"):
            k = f"t{r['seconds']}:m{r['playouts']}:{r['series']}"
            v["tsf:ag:" + k] = r["agreement"]
            for col in ("diff_vs_root", "lo", "hi"):
                x = float(r[col])
                v[f"tsf:{col}:{k}"] = f"{x:+.1f}" if col == "diff_vs_root" else f"{x:.1f}"
            if r["p_holm"] != "":
                ph = float(r["p_holm"])
                v["tsf:ph:" + k] = "<0.002" if ph < 0.002 else (f"{ph:.3f}" if ph < 0.1 else f"{ph:.2f}")
            v["tsf:wall:" + k] = f"{float(r['wall_ms_med']):.2f}"
        w = {(r["seconds"], r["playouts"], r["series"]): float(r["wall_ms_med"])
             for r in rows("rebuttal_time_p72.csv")}
        over = [w["0.001", m, f] / w["0.001", m, "root"] - 1
                for m in ("1", "64") for f in ("F64_CAS", "FIX64")]
        v["tsf:overmax"] = f"{100 * max(over):.0f}"
        v["tsf:overmin"] = f"{100 * min(over):.0f}"
    for tag in ("cluster", "ws_a", "ws_b"):
        if have(f"closed_{tag}.csv"):
            for r in rows(f"closed_{tag}.csv"):
                meas = r["measure"].replace(" ", "_").replace("/", "_")
                k = f"cl:{tag}:{r['street']}:p{r['threads']}:{r['loop'].replace('/', '_')}:{meas}"
                fmt = ((lambda x: f"{float(x):.1f}") if meas == "footprint_MiB" else
                       (lambda x: f"{float(x):.2f}") if meas.startswith("speedup") else
                       (lambda x: f"{float(x):.3f}"))
                v[k] = fmt(r["value"])
                v[k + ":lo"] = fmt(r["lo"])
                v[k + ":hi"] = fmt(r["hi"])
    for tag in ("cluster", "ws_a", "ws_b", "cluster64k", "ws64k_a", "ws64k_b"):
        if have(f"layout_{tag}.csv"):
            for r in rows(f"layout_{tag}.csv"):
                meas = r["measure"].replace(" ", "_").replace("/", "_")
                k = f"lay:{tag}:{r['subset']}:p{r['threads']}:{r['layout'].replace('/', '_')}:{meas}"
                fmt = (lambda x: f"{float(x):.0f}") if meas == "nodes_serial" else (lambda x: f"{float(x):.3f}")
                v[k] = fmt(r["value"])
                v[k + ":lo"] = fmt(r["lo"])
                v[k + ":hi"] = fmt(r["hi"])
                v[k + ":n"] = r["n"]
    if have("layout_perf.csv"):
        for r in rows("layout_perf.csv"):
            k = f"lp:{r['layout']}:{r['series']}:p{r['threads']}"
            for col in ("l2_miss", "l3_miss", "l3hit_fwd_other_core", "cycles", "l1_miss", "dtlb_walks"):
                x = float(r[col])
                v[f"{k}:{col}"] = f"{x:,.0f}".replace(",", "\\,") if col == "cycles" else f"{x:.2f}"
            v[f"{k}:wall"] = f"{float(r['wall_s_per_state']):.4f}"


def ws_values(v):
    """Workstation runs (threads 1..36 on one socket, 72 over two)."""
    for r in rows("ws_scaling.csv"):
        k = f"m{r['playouts']}:p{r['threads']}:{r['series']}"
        v["wsp:" + k] = f2(r["speedup_med"])
        v["wssp:" + k] = f2(r["self_speedup_med"])
        v["wruns:" + k] = r["runs"]
    if (SUMMARY / "ws_paired.csv").exists():
        for r in rows("ws_paired.csv"):
            k = f"m{r['playouts']}:p{r['threads']}:{r['slower']}/{r['faster']}"
            v["wratio:" + k] = f2(r["ratio"])
            v["wratiolo:" + k] = f2(r["ratio_lo"])
            v["wratiohi:" + k] = f2(r["ratio_hi"])
    if (SUMMARY / "ws_usl.csv").exists():
        usl_values(v, "ws_", "wu")
    if (SUMMARY / "ws_perf.csv").exists():
        for r in rows("ws_perf.csv"):
            k = f"m{r['playouts']}:p{r['threads']}:{r['series']}"
            v["pipc:" + k] = f"{float(r['ipc']):.2f}" if float(r["ipc"]) >= 0.1 else f"{float(r['ipc']):.3f}"
            v["phitm:" + k] = f2(r["rfo_hitm_per_iter"])
            v["pfwd:" + k] = f2(r["fwd_per_iter"])
            v["premote:" + k] = f2(r["remote_per_iter"])
            v["pcyc:" + k] = f"{float(r['cycles_per_iter']):,.0f}".replace(",", "\\,")
            v["pstates"] = r["states"]


RATIO_ROWS = [("F64_LOCK", "F64_CAS"), ("F64_CAS", "F32_CAS"), ("F64_CAS", "FIX64"),
              ("F64_CAS", "PACK64_D4B64")]
RNAME = {"F64_LOCK": "\\Flock", "F64_CAS": "\\Fcas", "F32_CAS": "\\Fthirtytwo",
         "FIX64": "\\Fix", "PACK64_D4B64": "\\Fc{4}{64}"}


def ratio_table():
    """Table 3: paired time ratios from the interleaved rerun, every pair for m = 1, 8, 64."""
    d = {(r["playouts"], r["threads"], r["slower"], r["faster"]): r
         for r in rows("rerun_paired.csv")}
    with open(OUT / "tab_ratios.tex", "w") as f:
        f.write("% Generated by scripts/make_tex.py from results/summary/rerun_paired.csv\n")
        f.write("\\begin{tabular}{@{}lll@{}}\n\\toprule\n"
                " & 8 threads & 16 threads (SMT) \\\\\n\\midrule\n")
        for a, b in RATIO_ROWS:
            f.write(f"\\multicolumn{{3}}{{@{{}}l}}{{{RNAME[a]}\\,/\\,{RNAME[b]}}} \\\\\n")
            for m in ("1", "8", "64"):
                cells = []
                for p in ("8", "16"):
                    r = d[m, p, a, b]
                    cells.append(f"{f2(r['ratio'])} [{f2(r['ratio_lo'])}, {f2(r['ratio_hi'])}]")
                f.write(f"\\quad $m={m}$ & " + " & ".join(cells) + " \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n")


def env_table():
    """Table 1: the cluster node (latest results/env/env_*.txt) and the shared workstation
    (results/env/workstation/env_ws.txt), one column each, no machine names."""
    path = sorted(glob.glob(str(ROOT / "results" / "env" / "env_*.txt")))[-1]
    wpath = ROOT / "results" / "env" / "workstation" / "env_ws.txt"
    t = open(path).read()
    w = open(wpath).read() if wpath.exists() else ""

    def grab(pat, text=None):
        m = re.search(pat, t if text is None else text, re.M)
        return m.group(1).strip() if m else "??"

    def wgrab(pat):
        return grab(pat, w)
    cpu = grab(r"^Model name:\s+(.*)$").replace("(R)", "").replace(" CPU", "")
    wcpu = wgrab(r"^Model name:\s+(.*)$").replace("(R)", "").replace(" CPU", "")

    def cores(g):
        return (f"{g(r'^Socket.s.:\s+(.*)$')}$\\times${g(r'^Core.s. per socket:\s+(.*)$')} cores, "
                f"{g(r'^Thread.s. per core:\s+(.*)$')}-way SMT")
    rowsx = [
        ("CPU", cpu.replace(" @", ","), wcpu.replace(" @", ",")),
        ("Cores", cores(grab), cores(wgrab)),
        ("Used", f"8 cores + SMT siblings of one socket (CPUs {grab(r'^allowed cpus:\s+(.*)$')})",
         "1--36 cores of socket 0 (\\texttt{numactl}); 72 cores of both sockets"),
        ("Caches", cache_line(grab), cache_line(wgrab)),
        ("Memory", f"{grab(r'^Mem:\s+(\d+)')}\\,GiB", f"{wgrab(r'^Mem:\s+(\d+)')}\\,GiB"),
        ("OS", f"Linux {grab(r'^kernel: Linux (\S+)').split('-')[0]}",
         f"Linux {wgrab(r'^kernel: Linux (\S+)').split('-')[0]}"),
        ("Compiler", "GCC " + grab(r"^c\+\+ \(.*\) (\S+)$"),
         "GCC " + wgrab(r"^c\+\+ \(.*\) (\S+)")),
        ("Access", "Slurm, 16 CPUs per job, node shared; no \\texttt{perf}",
         "interactive, shared; \\texttt{perf} available"),
    ]
    with open(OUT / "tab_env.tex", "w") as f:
        f.write("% Generated by scripts/make_tex.py from " + pathlib.Path(path).name +
                " and workstation/env_ws.txt\n")
        f.write("\\begin{tabular}{@{}l>{\\raggedright\\arraybackslash}p{0.39\\columnwidth}"
                ">{\\raggedright\\arraybackslash}p{0.39\\columnwidth}@{}}\n\\toprule\n"
                " & Cluster node & Workstation \\\\\n\\midrule\n")
        for a_, b_, c_ in rowsx:
            f.write(f"{a_} & {b_} & {c_} \\\\\n")
        f.write("\\midrule\n\\multicolumn{3}{@{}p{0.97\\columnwidth}@{}}{\\raggedright Both: "
                "\\texttt{-O3 -march=native -fopenmp -DNDEBUG}, C++17; OpenMP with "
                "\\texttt{OMP\\_PLACES=cores} and \\texttt{OMP\\_PROC\\_BIND=close} "
                "(\\texttt{spread} for 72 threads).} \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n")


def cache_line(grab):
    """Per-core L1d/L2 and total L3 from lscpu's totals and instance counts."""
    def per(level):
        m = re.match(r"([\d.]+) (KiB|MiB) \((\d+) instances\)", grab(rf"^{level} cache:\s+(.*)$"))
        kib = float(m.group(1)) * (1024 if m.group(2) == "MiB" else 1) / int(m.group(3))
        return f"{kib:.0f}\\,KiB" if kib < 1024 else f"{kib / 1024:.2f}\\,MiB"
    m = re.match(r"([\d.]+) MiB \((\d+) instances\)", grab(r"^L3 cache:\s+(.*)$"))
    return (f"L1d {per('L1d')}, L2 {per('L2')} per core; "
            f"L3 {float(m.group(1)) / int(m.group(2)):g}\\,MiB per socket")


MACRO = {"F64_LOCK": "\\Flock", "F64_CAS": "\\Fcas", "F32_CAS": "\\Fthirtytwo",
         "FIX64": "\\Fix", "BF16_CAS": "\\Fbf"}


def format_table():
    size = {}
    for r in rows("scaling.csv"):
        size[r["series"]] = r["bytes_per_node"]
    spec = [
        ("F64_LOCK", "\\texttt{double}", "spinlock", "$2^{-53}$ relative"),
        ("F64_CAS", "\\texttt{double}", "CAS loop", "$2^{-53}$ relative"),
        ("F32_CAS", "\\texttt{float}", "CAS loop", "$2^{-24}$ relative"),
        ("FIX64", "\\texttt{int64}, $2^{20}$", "\\texttt{fetch\\_add}", "$2^{-21}$ absolute"),
        ("BF16_CAS", "\\texttt{uint16} (bf16)", "16-bit CAS", "$2^{-8}$ relative"),
    ]
    with open(OUT / "tab_formats.tex", "w") as f:
        f.write("% Generated by scripts/make_tex.py (node size from results/summary/scaling.csv)\n")
        f.write("\\begin{tabular}{@{}llllr@{}}\n\\toprule\n"
                "Format & Reward sum & Update & Rounding & Node \\\\\n\\midrule\n")
        for s, a, b, c in spec:
            f.write(f"{MACRO[s]} & {a} & {b} & {c} & "
                    f"{size[s]}\\,B \\\\\n")
            if s == "F32_CAS" and (SUMMARY / "rerun_scaling.csv").exists():
                a32 = {r["series"]: r["bytes_per_node"] for r in rows("rerun_scaling.csv")}
                f.write(f"\\Fthirtytwo, aligned & \\texttt{{float}} & CAS loop & $2^{{-24}}$ relative & "
                        f"{a32['F32_CAS_A32']}\\,B \\\\\n")
        if (SUMMARY / "ext_scaling.csv").exists():
            pk = {r["series"]: r["bytes_per_node"] for r in rows("ext_scaling.csv")}["PACK64"]
            f.write("\\midrule\n\\Fpack & \\texttt{uint64}, fused & \\texttt{fetch\\_add} "
                    f"& exact & {pk}\\,B \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n")


def match_table():
    name = {"random": "Random", "call": "Always-call", "rule": "Rule-based"}
    data = {}
    for r in rows("match.csv"):
        a, n = r["agent"].split(":")
        data[a, n, r["opponent"]] = (float(r["mbb_per_hand"]), float(r["ci95"]))
    agents = [("ismcts", "10000"), ("ismcts", "100000"), ("pimc", "10000"), ("pimc", "100000")]
    with open(OUT / "tab_match.tex", "w") as f:
        f.write("% Generated by scripts/make_tex.py from results/summary/match.csv\n")
        f.write("\\begin{tabular}{@{}lrrrr@{}}\n\\toprule\n"
                " & \\multicolumn{2}{c}{ISMCTS} & \\multicolumn{2}{c}{PIMC} \\\\\n"
                "\\cmidrule(lr){2-3}\\cmidrule(l){4-5}\n"
                "Opponent & $10^4$ & $10^5$ & $10^4$ & $10^5$ \\\\\n\\midrule\n")
        for o in ("random", "call", "rule"):
            cells = [f"${data[a, n, o][0]:+.0f} \\pm {data[a, n, o][1]:.0f}$" for a, n in agents]
            f.write(f"{name[o]} & " + " & ".join(cells) + " \\\\\n")
        f.write("\\bottomrule\n\\end{tabular}\n")


if __name__ == "__main__":
    main()
