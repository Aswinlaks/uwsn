#!/usr/bin/env python3
"""Tier 1 Part C (../TIER1_PLAN.md): detection over time. For T = 300, ..., 3000 s only the records decided by T
(t0 + 8 s <= T) are kept, and v4 and the three adapted comparators are scored on them with the frozen functions and
values (fsens.v4_nodes, fsens.comp_nodes). Record times come from the observer tables (check C5); with every record kept
the whole-run scores are reproduced (check C6). Commands: test | evaluate | report"""
import json, os, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ft1_common import (md, md4, fsens, ROOT, OUT, BOOT_SEED, B, TOL, PROCS, COMP, NM, ATT, CONDS, WIN, jobs_full,  # noqa: E402
                        jobs_e1, jobs_dev, check_manifest, record_times, boot_counts, auc_full_and_draws, ci, set_frozen, FROZEN)

RES = f"{OUT}/time_results.json"
TS = [300.0 * k for k in range(1, 11)]                                   # 300, 600, ..., 3000 s
T_ALL = 3000.0 + WIN                                                     # every record kept (check C6)
CELLS = [("T", c) for c in CONDS] + [("W", c) for c in ATT]
LIES = {"T": ("truthful",), "W": ("worst_G", "worst_B")}
METHODS = list(COMP) + ["v4"]
KMIN = 2


def cut(net, z, bad, y, tr, te, T):
    m = tr + WIN <= T; me = te + WIN <= T
    nT = {"o": net["o"][m], "x": net["x"][m], "c": net["c"][m], "mal": net["mal"]}
    zT = {"o": z["o"][m], "x": z["x"][m], "s": z["s"][m], "p": z["p"][m], "u": z["u"][m], "ev": z["ev"][me]}
    return nT, zT, bad[m], y[m]


def scores(net, z, bad, y, lie, Q):
    S = fsens.comp_nodes(net, bad, y)
    S.append(fsens.v4_nodes(net, z, bad, y, lie, Q, KMIN))
    return S


def net_job(job):
    """per lie and T: arrays (methods x nodes) of the active droppers (sorted) and the honest nodes (universe order);
    nodes not judged by T get -inf (the lowest score, as validated)."""
    part, cfg, seed, rd, tab = job
    set_frozen(); Q = md.qarrays()
    net = fsens.load_net(part, cfg, seed); z = md4.load_sp(net, part); tr, te = record_times(net, z, tab)
    mal = set(net["mal"]); act = sorted(net["active"]); hon = [x for x in net["universe"] if x not in mal]
    lies = ("truthful", "worst_G", "worst_B") if cfg in ATT else ("truthful",)
    out, c6 = {}, 0.0
    for lie in lies:
        bad, y = md.lie_rows(net, lie)
        full = scores(net, z, bad, y, lie, Q)
        Sa = scores(*cut(net, z, bad, y, tr, te, T_ALL), lie, Q)
        for a, b in zip(Sa, full):                                       # C6: every record kept = the whole run
            assert a.keys() == b.keys(), ("C6 failed: judged nodes", job[:3], lie)
            c6 = max([c6] + [abs(a[k] - b[k]) for k in a])
        R = []
        for T in TS:
            S = scores(*cut(net, z, bad, y, tr, te, T), lie, Q)
            P = np.array([[s.get(x, -np.inf) for x in act] for s in S], float).reshape(len(S), len(act))
            N = np.array([[s.get(x, -np.inf) for x in hon] for s in S], float).reshape(len(S), len(hon))
            assert not (np.isnan(P).any() or np.isnan(N).any()), ("NaN score", job[:3], lie, T)
            R.append((P, N))
        out[lie] = R
    return part, cfg, seed, out, c6, len(tr), len(te)


def e1_thresholds(e1jobs):
    """per-T thresholds of every method: nearest-rank 95th percentile of its node scores on E1 cut at T."""
    set_frozen(); Q = md.qarrays(); vals = {T: [[] for _ in METHODS] for T in TS}
    for part, cfg, seed, rd, tab in e1jobs:
        net = fsens.load_net(part, cfg, seed); z = md4.load_sp(net, part); tr, te = record_times(net, z, tab)
        bad, y = md.lie_rows(net, "truthful")
        for T in TS:
            for i, s in enumerate(scores(*cut(net, z, bad, y, tr, te, T), "truthful", Q)):
                vals[T][i].extend(s.values())
    return {T: [md.nr95(v) for v in vals[T]] for T in TS}


def evaluate():
    assert not os.path.exists(RES)
    nman = check_manifest(); t0 = time.time()
    thE = e1_thresholds(jobs_e1())
    with Pool(PROCS) as pool:
        res = pool.map(net_job, jobs_full(), chunksize=2)
    D = {(p, c, n): o for p, c, n, o, _, _, _ in res}
    c6 = max(r[4] for r in res); assert c6 <= TOL, ("C6 failed", c6)
    t1 = time.time()
    thC = {T: [] for T in TS}                                            # noisy channel: commissioning cut at T
    for k, T in enumerate(TS):
        for i in range(len(METHODS)):
            v = np.concatenate([D[("V4", "NOISE_CL03", n)]["truthful"][k][1][i] for n in range(781, 801)])
            thC[T].append(md.nr95(v[np.isfinite(v)].tolist()))
    frozen_thr = [FROZEN["thresholds"][m] for m in COMP] + [FROZEN["thresholds"]["v4"]]
    R4 = json.load(open(f"{fsens.fv4.V4DIR}/out/val4_results.json")); frozen_comm = [R4["thresholds_commissioning"][m] for m in METHODS]
    nets = {c: sorted((p, n) for (p, cc, n) in D if cc == c) for c in CONDS}
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); cells = {}; c4 = 0.0
    for c in CONDS:
        L = nets[c]; nn = len(L); Cn = boot_counts(nn, rng)
        for fam in [f for f, cc in CELLS if cc == c]:
            e = {"family": fam, "cond": c, "networks": nn, "T": TS, "AUC": {m: [] for m in METHODS}, "best_comp": [],
                 "AUC_best_comp": [], "v4_ci95": [], "delta": [], "delta_ci95": [], "detection": {}}
            for k, T in enumerate(TS):
                full, draws = [], []
                for i in range(len(METHODS)):
                    f_, d_ = None, None
                    for lie in LIES[fam]:
                        af, ad, e4 = auc_full_and_draws([D[(p, c, n)][lie][k][0][i] for p, n in L], [D[(p, c, n)][lie][k][1][i] for p, n in L], Cn)
                        c4 = max(c4, e4); f_ = af if f_ is None else min(f_, af); d_ = ad if d_ is None else np.minimum(d_, ad)
                    full.append(f_); draws.append(d_)
                for i, m in enumerate(METHODS):
                    e["AUC"][m].append(full[i])
                best = np.max(np.vstack(draws[:NM]), axis=0); b0 = max(full[:NM])
                e["best_comp"].append(COMP[int(np.argmax(full[:NM]))]); e["AUC_best_comp"].append(b0)
                e["v4_ci95"].append(ci(draws[NM])); e["delta"].append(full[NM] - b0); e["delta_ci95"].append(ci(draws[NM] - best))
            for kind in ("frozen", "per_T"):                             # detection / false alarms of v4 (worse placement for W)
                rows = []
                for k, T in enumerate(TS):
                    th = (frozen_comm[NM] if kind == "frozen" else thC[T][NM]) if c.startswith("NOISE") else (frozen_thr[NM] if kind == "frozen" else thE[T][NM])
                    best_det = None
                    for lie in LIES[fam]:
                        P = np.concatenate([D[(p, c, n)][lie][k][0][NM] for p, n in L]); N = np.concatenate([D[(p, c, n)][lie][k][1][NM] for p, n in L])
                        r = {"threshold": th, "det": float((P > th).mean()), "FA": float((N[np.isfinite(N)] > th).mean()) if np.isfinite(N).any() else 0.0}
                        best_det = r if best_det is None or r["det"] < best_det["det"] else best_det
                    rows.append(best_det)
                e["detection"][kind] = rows
            if fam == "T":                                               # first flag of every active dropper (per-T thresholds)
                first = []
                for p, n in L:
                    thr = [thC[T][NM] if c.startswith("NOISE") else thE[T][NM] for T in TS]
                    P = np.vstack([D[(p, c, n)]["truthful"][k][0][NM] for k in range(len(TS))]) if D[(p, c, n)]["truthful"][0][0].shape[1] else None
                    if P is None:
                        continue
                    for j in range(P.shape[1]):
                        ks = [k for k in range(len(TS)) if P[k, j] > thr[k]]
                        first.append(TS[ks[0]] if ks else None)
                tot = len(first); fl = [f for f in first if f is not None]
                e["first_flag"] = {"active": tot, "flagged_by_end": len(fl),
                                   "cumulative_share_flagged": [sum(1 for f in fl if f <= T) / tot if tot else 0.0 for T in TS],
                                   "median_first_flag_of_flagged": float(np.median(fl)) if fl else None}
            v = e["AUC"]["v4"]; e["v4_share_of_final_AUC"] = [a / v[-1] for a in v]
            cells[f"{fam}|{c}"] = e
    assert c4 <= TOL, ("C4 failed", c4)
    out = {"banner": "Tier 1 Part C: detection over time (TIER1_PLAN.md)", "B": B, "bootstrap_seed": BOOT_SEED, "T": TS,
           "manifest_files_verified": nman, "networks": {c: len(nets[c]) for c in CONDS},
           "thresholds": {"frozen": dict(zip(METHODS, frozen_thr)), "frozen_commissioning": dict(zip(METHODS, frozen_comm)),
                          "E1_per_T": {str(T): dict(zip(METHODS, thE[T])) for T in TS},
                          "commissioning_per_T": {str(T): dict(zip(METHODS, thC[T])) for T in TS}},
           "checks": {"C5": f"asserted in {len(res)} networks ({sum(r[5] for r in res)} rows, {sum(r[6] for r in res)} records)",
                      "C6": {"max_abs_difference": c6}, "C4": {"max_abs_difference": c4}},
           "timing_s": {"scoring": t1 - t0, "total": time.time() - t0}, "cells": cells}
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(RES, "x"), indent=1, default=float)
    print("written", RES, f"({time.time() - t0:.0f} s)")


def report():
    R = json.load(open(RES)); L = ["TIER 1 PART C: DETECTION OVER TIME (descriptive; networks of validations 4 and 5)",
                                  f"checks: C6 {R['checks']['C6']['max_abs_difference']:.1e}  C4 {R['checks']['C4']['max_abs_difference']:.1e}  C5 {R['checks']['C5']}", ""]
    L.append(f"{'cell':12s} {'T (s):':>8s} " + " ".join(f"{int(t):>6d}" for t in R["T"]))
    for cell, e in R["cells"].items():
        L.append(f"{cell:12s} {'v4 AUC':>8s} " + " ".join(f"{a:6.3f}" for a in e["AUC"]["v4"]))
        L.append(f"{'':12s} {'best':>8s} " + " ".join(f"{a:6.3f}" for a in e["AUC_best_comp"]))
        L.append(f"{'':12s} {'det/T':>8s} " + " ".join(f"{d['det'] * 100:5.1f}%" for d in e["detection"]["per_T"]))
        if "first_flag" in e:
            f = e["first_flag"]
            L.append(f"{'':12s} {'flagged':>8s} " + " ".join(f"{s * 100:5.1f}%" for s in f["cumulative_share_flagged"])
                     + f"   median first flag {f['median_first_flag_of_flagged']}")
    txt = "\n".join(L) + "\n"
    open(f"{ROOT}/tier1_report_time.txt", "x").write(txt); print(txt)


def test():
    """E1 and development networks only: C5, C6 and timing."""
    t0 = time.time(); thE = e1_thresholds(jobs_e1())
    print(f"E1 per-T thresholds of v4 ({time.time() - t0:.1f} s):", {int(T): round(v[NM], 3) for T, v in thE.items()})
    assert abs(thE[TS[-1]][NM] - FROZEN["thresholds"]["v4"]) <= TOL, "E1 at 3000 s does not reproduce the frozen v4 threshold"
    print("E1 cut at 3000 s reproduces the frozen v4 threshold")
    J = [j for j in jobs_dev(per_cond=2) if os.path.exists(j[4])]; t1 = time.time(); c6 = 0.0; n = 0
    for j in J:
        r = net_job(j); c6 = max(c6, r[4]); n += 1
    print(f"{n} development networks: C5 asserted, C6 max |difference| {c6:.1e}, {time.time() - t1:.1f} s")
    assert c6 <= TOL


if __name__ == "__main__":
    {"test": test, "evaluate": evaluate, "report": report}[sys.argv[1]]()
