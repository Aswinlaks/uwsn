#!/usr/bin/env python3
"""Tier 1 Part A (../TIER1_PLAN.md): ablation of CCMF v4 on the networks of validations 4 and 5. One step is changed at a
time; every value the frozen procedure derives from the clean E1 networks is re-derived for the variant by the same rule.
The validated functions are used unchanged (md4.pair_level_rows, md5.set_aside, md6.corroborate_m, md3.nodes,
md.ca_pairs_all, md.donega); only the variants' own replacements (w = 1, mean fusion) are new code.
Commands: test | evaluate | report"""
import collections as C, json, os, statistics as st, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ft1_common import (md, md2, md3, md4, md5, md6, fsens, ROOT, OUT, BOOT_SEED, B, TOL, PROCS, COMP, NM, ATT, CONDS,  # noqa: E402
                        FAMS, CELLS22, FROZEN, jobs_full, jobs_e1, jobs_dev, check_manifest, boot_counts,
                        auc_full_and_draws, ci)

RES = f"{OUT}/ablation_results.json"
A_FROZEN = 5.0                                                           # lambda = a / mean q, a = 5 (frozen)
KMIN = 2
BASE = {"cs": True, "comps": "both", "fusion": "median", "weight": True, "lam": "rule", "filt": True, "corrob": True}
VARIANTS = [(n, {**BASE, **d}) for n, d in (
    ("A0_v4", {}),
    ("A1_no_channel_state", {"cs": False}),
    ("A2_no_clear_channel_component", {"comps": "CA"}),
    ("A3_no_signori_component", {"comps": "IG"}),
    ("A4_mean_fusion", {"fusion": "mean"}),
    ("A5_no_information_weighting", {"weight": False, "lam": 5.0}),
    ("A6_no_shrinkage", {"lam": 0.0}),
    ("A7_no_consistency_filter", {"filt": False}),
    ("A8_no_corroboration", {"corrob": False}))]
NV = len(VARIANTS)
CAL = []


# ------------------------------------------------------------------ the variants' building blocks
def pair_rows(net, bad, y, keep, Q, sw):
    """pair evidence; with weight=False the clear-channel component uses w = 1 (otherwise md4.pair_level_rows)."""
    if sw["weight"]:
        return md4.pair_level_rows(net, bad, y, keep, Q)
    qcs = Q[2]
    o, x, c = net["o"][keep].astype(np.int64), net["x"][keep].astype(np.int64), net["c"][keep].astype(int)
    b, yy = bad[keep], y[keep]
    uk, inv = np.unique(o * 4096 + x, return_inverse=True)
    sm = lambda w: np.bincount(inv, weights=np.asarray(w, float), minlength=len(uk))   # noqa: E731
    G = ~b; yf = yy.astype(float); q = qcs[c, 0]
    nG = sm(G); sc = sm((yf - q) * G) / (sm(G.astype(float)) + md2.SHRINK_W)
    IG = {(int(k // 4096), int(k % 4096)): float(v) for k, v, n in zip(uk.tolist(), sc.tolist(), nG.tolist()) if n >= 1}
    sub = {"o": net["o"][keep], "x": net["x"][keep]}
    CA = {k: sv for k, (sv, nv) in md.ca_pairs_all(sub, (b, yy)).items() if nv >= 2}
    return IG, CA


def comps(ev, sw):
    IG, CA = ev
    return (IG if sw["comps"] in ("both", "IG") else {}), (CA if sw["comps"] in ("both", "CA") else {})


def node_vals(P, fusion):
    by = C.defaultdict(list)
    for (o, x), s in P.items():
        by[x].append(s)
    return {x: (st.median(L) if fusion == "median" else sum(L) / len(L)) for x, L in by.items()}


def nodes_mean(IG, CA, excl=frozenset()):
    out = {}
    for name, P in (("IGwf_a5", IG), ("g_CA_n2_k1", CA)):
        for x, v in node_vals({k: s for k, s in P.items() if k[0] not in excl}, "mean").items():
            out.setdefault(x, []).append(md3.zs(name, v))
    return {x: sum(v) / len(v) for x, v in out.items()}


def deviation_mean(IG, CA):
    """md3.deviation with the node value of each component taken as the mean over the node's observers."""
    cn = {name: {x: md3.zs(name, v) for x, v in node_vals(P, "mean").items()} for name, P in (("IGwf_a5", IG), ("g_CA_n2_k1", CA))}
    per = C.defaultdict(lambda: C.defaultdict(list))
    for name, P in (("IGwf_a5", IG), ("g_CA_n2_k1", CA)):
        for (o, x), s in P.items():
            per[o][x].append(abs(md3.zs(name, s) - cn[name][x]))
    return {o: st.median([sum(v) / len(v) for v in T.values()]) for o, T in per.items() if len(T) >= 2}


def set_aside_mean(IG, CA):
    D = deviation_mean(IG, CA); ex1 = {o for o, d in D.items() if d > md5.CUT}
    D2 = deviation_mean({k: v for k, v in IG.items() if k[0] not in ex1}, {k: v for k, v in CA.items() if k[0] not in ex1})
    return ex1 | {o for o, d in D2.items() if d > md5.CUT}


def variant_nodes(net, z, bad, y, lie, Q, sw):
    """fsens.v4_nodes (= fv4.job's v4 path) with the variant's one change."""
    b = bad if sw["cs"] else np.zeros(len(y), bool)
    IG, CA = comps(pair_rows(net, b, y, np.ones(len(y), bool), Q, sw), sw)
    if not sw["filt"]:
        ex2 = set()
    else:
        ex2 = md5.set_aside(IG, CA) if sw["fusion"] == "median" else set_aside_mean(IG, CA)
    if sw["corrob"]:
        liars = set(net["mal"]) if lie != "truthful" else set()
        y2, keep = md6.corroborate_m(z, y, b, set(net["o"].tolist()) - ex2, liars, KMIN)
        IG, CA = comps(pair_rows(net, b, y2, keep, Q, sw), sw)
    return md3.nodes(IG, CA, ex2)[0] if sw["fusion"] == "median" else nodes_mean(IG, CA, ex2)


def set_config(c):
    md2.SHRINK_W = c["lam"]; md2.ZREF.update({m: tuple(v) for m, v in c["zref"].items()}); md5.CUT = c["tau"]


# ------------------------------------------------------------------ calibration on the clean E1 networks
def calibrate():
    e1 = md.load("E1"); assert len(e1) == 10 and all("dt" in n for n in e1)
    Z = {n["seed"]: md4.load_sp(n, "E1") for n in e1}; cal = []
    for name, sw in VARIANTS:
        Q = fsens.q_table(e1, 8.0 if sw["cs"] else -1.0, "18")           # W = -1: every row counts as GOOD
        lam = (A_FROZEN / float(np.mean(np.concatenate([Q[2][n["c"].astype(int), 0] for n in e1]))) if sw["lam"] == "rule"
               else float(sw["lam"]))
        md2.SHRINK_W = lam
        rows = []
        for n in e1:
            bad, y = md.lie_rows(n, "truthful")
            b = bad if sw["cs"] else np.zeros(len(y), bool)
            rows.append((n, bad, y, comps(pair_rows(n, b, y, np.ones(len(y), bool), Q, sw), sw)))
        zref = {}
        for i, m in enumerate(("IGwf_a5", "g_CA_n2_k1")):
            v = [s for r in rows for s in node_vals(r[3][i], sw["fusion"]).values()]
            zref[m] = fsens.robust(v) if v else list(FROZEN["ZREF"][m])  # an absent component's reference is never read
        md2.ZREF.update({m: tuple(v) for m, v in zref.items()})
        dev = md3.deviation if sw["fusion"] == "median" else deviation_mean
        tau = float(np.percentile(np.array([d for r in rows for d in dev(*r[3]).values()]), 90.0))
        md5.CUT = tau
        sc = [s for n, bad, y, _ in rows for s in variant_nodes(n, Z[n["seed"]], bad, y, "truthful", Q, sw).values()]
        cal.append({"name": name, "sw": sw, "Q": Q, "lam": lam, "zref": zref, "tau": tau, "thr": md.nr95(sc)})
    set_config(cal[0])
    return cal


def check_c1(cal):
    c = cal[0]; assert c["name"] == "A0_v4"
    d = {"q_GOOD": float(np.max(np.abs(c["Q"][2][:, 0] - md.qarrays()[2][:, 0]))), "lambda": abs(c["lam"] - FROZEN["SHRINK_W"]),
         "zref": max(abs(c["zref"][m][i] - FROZEN["ZREF"][m][i]) for m in FROZEN["ZREF"] for i in (0, 1)),
         "tau": abs(c["tau"] - FROZEN["cut"]), "threshold_v4": abs(c["thr"] - FROZEN["thresholds"]["v4"])}
    assert all(v <= TOL for v in d.values()), ("C1 failed", d)
    return d


# ------------------------------------------------------------------ per-network scoring (worker)
def _init(cal):
    CAL[:] = cal


def net_job(job):
    part, cfg, seed = job[:3]
    net = fsens.load_net(part, cfg, seed); z = md4.load_sp(net, part)
    mal = set(net["mal"]); act = sorted(net["active"]); hon = [x for x in net["universe"] if x not in mal]
    out = {}
    for lie in (md5.LIES if cfg in ATT else ("truthful",)):
        bad8, y, dt = md.lie_rows(net, lie, with_dt=True)
        assert np.array_equal(dt <= md.WINDOW, bad8), ("C3 failed", job[:3], lie)
        S = fsens.comp_nodes(net, bad8, y)
        for c in CAL:
            set_config(c)
            S.append(variant_nodes(net, z, bad8, y, lie, c["Q"], c["sw"]))
        P = np.array([[s.get(x, -np.inf) for x in act] for s in S], float).reshape(len(S), len(act))
        N = np.array([[s.get(x, -np.inf) for x in hon] for s in S], float).reshape(len(S), len(hon))
        assert not (np.isnan(P).any() or np.isnan(N).any()), ("NaN score", job[:3], lie)
        out[lie] = (P, N)
    return part, cfg, seed, out


# ------------------------------------------------------------------ evaluation
def evaluate():
    assert not os.path.exists(RES)
    nman = check_manifest(); t0 = time.time()
    cal = calibrate(); c1 = check_c1(cal); J = [(p, c, n) for p, c, n, _, _ in jobs_full()]
    with Pool(PROCS, initializer=_init, initargs=(cal,)) as pool:
        D = {(p, c, n): o for p, c, n, o in pool.map(net_job, J, chunksize=2)}
    t1 = time.time()
    thc = []                                                             # noisy channel: commissioning thresholds
    for k in range(NV):
        v = np.concatenate([D[("V4", "NOISE_CL03", n)]["truthful"][1][NM + k] for n in range(781, 801)])
        thc.append(md.nr95(v[np.isfinite(v)].tolist()))
    c2 = fsens.check_c2(D, thc[0])
    nets = {c: sorted((p, n) for (p, cc, n) in D if cc == c) for c in CONDS}
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); cells = {}; c4 = 0.0
    for c in CONDS:
        L = nets[c]; nn = len(L); Cn = boot_counts(nn, rng)
        for fam in [f for f, cc in CELLS22 if cc == c]:
            full, draws = [], []
            for m in range(NM + NV):
                f_, d_ = None, None
                for lie in sorted(set(FAMS[fam])):
                    af, ad, e4 = auc_full_and_draws([D[(p, c, n)][lie][0][m] for p, n in L], [D[(p, c, n)][lie][1][m] for p, n in L], Cn)
                    c4 = max(c4, e4); f_ = af if f_ is None else min(f_, af); d_ = ad if d_ is None else np.minimum(d_, ad)
                full.append(f_); draws.append(d_)
            best = np.max(np.vstack(draws[:NM]), axis=0); b0 = max(full[:NM]); a0, d0 = full[NM], draws[NM]
            e = {"family": fam, "cond": c, "networks": nn, "AUC_comps": dict(zip(COMP, full[:NM])),
                 "best_comp": COMP[int(np.argmax(full[:NM]))], "AUC_best_comp": b0, "variants": {}}
            for k, (name, sw) in enumerate(VARIANTS):
                fk, dk = full[NM + k], draws[NM + k]
                e["variants"][name] = {"AUC": fk, "Delta_vs_v4": fk - a0, "Delta_ci95": ci(dk - d0),
                                       "delta_vs_best": fk - b0, "delta_ci95": ci(dk - best)}
            cells[f"{fam}|{c}"] = e
    assert c4 <= TOL, ("C4 failed", c4)
    det = {}
    for k, (name, sw) in enumerate(VARIANTS):                            # secondary: detection and false alarms
        m, e = NM + k, {}
        for c, seeds in [(c, None) for c in CONDS] + [("CL03", None), ("CL06", None), ("NOISE_CL03", range(731, 781))]:
            th = thc[k] if c.startswith("NOISE") else cal[k]["thr"]
            L = [(p, n) for (p, cc, n) in sorted(D) if cc == c and (seeds is None or n in seeds)]
            P = np.concatenate([D[(p, c, n)]["truthful"][0][m] for p, n in L]); N = np.concatenate([D[(p, c, n)]["truthful"][1][m] for p, n in L])
            Nf = N[np.isfinite(N)]
            e[c] = {"networks": len(L), "honest": int(Nf.size), "honest_FA": int((Nf > th).sum()), "FA": float((Nf > th).mean())}
            if P.size:
                e[c].update({"active": int(P.size), "detected": int((P > th).sum()), "det_all": float((P > th).sum() / P.size)})
        det[name] = e
    per = {}
    for name, sw in VARIANTS:
        E = {f"{f}|{c}": cells[f"{f}|{c}"]["variants"][name] for f, c in CELLS22}
        D_ = {k: v["Delta_vs_v4"] for k, v in E.items()}
        per[name] = {"cells_v4_above": sum(v < 0 for v in D_.values()),
                     "cells_ci_below_zero": sum(v["Delta_ci95"][1] < 0 for v in E.values()),
                     "cells_ci_above_zero": sum(v["Delta_ci95"][0] > 0 for v in E.values()),
                     "mean_Delta": float(np.mean(list(D_.values()))), "largest_loss": min(D_.values()),
                     "largest_loss_cell": min(D_, key=D_.get), "largest_gain": max(D_.values()),
                     "max_abs_Delta": max(abs(v) for v in D_.values()),
                     "cells_above_best_comparator": sum(v["delta_vs_best"] > 0 for v in E.values()),
                     "contributed_little": max(abs(v) for v in D_.values()) <= 0.005}
    res = {"banner": "Tier 1 Part A: ablation of CCMF v4 (TIER1_PLAN.md)", "B": B, "bootstrap_seed": BOOT_SEED,
           "manifest_files_verified": nman, "networks": {c: len(nets[c]) for c in CONDS},
           "variants": [{"name": c["name"], **{k: v for k, v in c["sw"].items()}, "lambda": c["lam"], "tau": c["tau"],
                         "threshold_E1": c["thr"], "threshold_commissioning": thc[k], "zref": c["zref"]} for k, c in enumerate(cal)],
           "checks": {"C1": c1, "C2": c2, "C3": "asserted in every row of every network and lying model", "C4": {"max_abs_difference": c4}},
           "timing_s": {"scoring": t1 - t0, "total": time.time() - t0},
           "cells": cells, "per_variant": per, "detection_FA": det}
    os.makedirs(OUT, exist_ok=True)
    json.dump(res, open(RES, "x"), indent=1, default=float)
    print("written", RES, f"({time.time() - t0:.0f} s)")


# ------------------------------------------------------------------ report (formatting only)
def report():
    R = json.load(open(RES)); L = []
    L.append("TIER 1 PART A: ABLATION OF CCMF v4 (descriptive; networks of validations 4 and 5)")
    L.append(f"checks: C1 {max(R['checks']['C1'].values()):.1e}  C2 max |dAUC| {R['checks']['C2']['max_abs_AUC_difference']:.1e} "
             f"({R['checks']['C2']['AUCs_compared']} AUCs)  C4 {R['checks']['C4']['max_abs_difference']:.1e}")
    L.append("")
    L.append(f"{'variant':32s} {'v4 above':>8s} {'CI<0':>5s} {'CI>0':>5s} {'mean D':>8s} {'largest loss (cell)':>28s} {'>best':>6s}")
    for name, p in R["per_variant"].items():
        L.append(f"{name:32s} {p['cells_v4_above']:>8d} {p['cells_ci_below_zero']:>5d} {p['cells_ci_above_zero']:>5d} "
                 f"{p['mean_Delta']:>+8.4f} {p['largest_loss']:>+9.4f} ({p['largest_loss_cell']:>14s}) {p['cells_above_best_comparator']:>6d}"
                 + ("  [contributed little]" if p["contributed_little"] and name != "A0_v4" else ""))
    L.append("")
    names = [v["name"] for v in R["variants"]]
    L.append("AUC_all by cell (best comparator last):")
    L.append(f"{'cell':12s} " + " ".join(f"{n.split('_')[0]:>6s}" for n in names) + f" {'best':>6s}")
    for cell, e in R["cells"].items():
        L.append(f"{cell:12s} " + " ".join(f"{e['variants'][n]['AUC']:6.3f}" for n in names) + f" {e['AUC_best_comp']:6.3f}")
    L.append("")
    L.append("truthful detection (honest false alarms) at each variant's thresholds, S75:")
    for n in names:
        d = R["detection_FA"][n]["S75"]
        L.append(f"  {n:32s} {d['det_all'] * 100:5.1f}%  ({d['FA'] * 100:4.1f}%)   clean CL03 FA {R['detection_FA'][n]['CL03']['FA'] * 100:4.1f}%")
    txt = "\n".join(L) + "\n"
    open(f"{ROOT}/tier1_report_ablation.txt", "x").write(txt); print(txt)


# ------------------------------------------------------------------ code test (E1 and development networks only)
def test():
    t0 = time.time(); cal = calibrate(); c1 = check_c1(cal); t1 = time.time()
    print("C1 (frozen calibration reproduced):", {k: f"{v:.1e}" for k, v in c1.items()}, f"calibration of {NV} variants {t1 - t0:.1f} s")
    print("re-derived per variant:", [(c["name"], round(c["lam"], 3), round(c["tau"], 4), round(c["thr"], 4)) for c in cal])
    _init(cal); J = jobs_dev(per_cond=1); t2 = time.time(); n = 0
    for p, c, s, _, _ in J:
        try:
            net = fsens.load_net(p, c, s)
        except FileNotFoundError:
            continue
        _, _, _, out = net_job((p, c, s)); n += 1
        assert all(P.shape[0] == NM + NV for P, N in out.values())
    print(f"scored {n} development networks with every variant and lying model (C3 asserted): {time.time() - t2:.1f} s")
    e1 = md.load("E1"); Z = {x["seed"]: md4.load_sp(x, "E1") for x in e1}; set_config(cal[0]); worst = 0.0
    for x in e1:                                                         # A0 equals fsens.v4_nodes, the validated v4 path
        bad, y = md.lie_rows(x, "truthful")
        a = variant_nodes(x, Z[x["seed"]], bad, y, "truthful", cal[0]["Q"], cal[0]["sw"])
        b = fsens.v4_nodes(x, Z[x["seed"]], bad, y, "truthful", cal[0]["Q"], KMIN)
        assert a.keys() == b.keys(); worst = max([worst] + [abs(a[k] - b[k]) for k in a])
    print(f"A0 node scores equal the validated v4 path on E1: max |difference| {worst:.1e}")
    assert worst <= TOL


if __name__ == "__main__":
    {"test": test, "evaluate": evaluate, "report": report}[sys.argv[1]]()
