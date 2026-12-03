#!/usr/bin/env python3
"""Sensitivity analysis of CCMF v4 to its frozen values, implementing ../SENSITIVITY_PLAN.md exactly. One setting is
varied at a time; the values that the frozen procedure derives from the clean E1 networks are re-derived by the same
rules; the networks of validations 4 and 5 are re-scored. The validated functions are used unchanged
(md4.pair_level_rows, md5.set_aside, md6.corroborate_m, md3.nodes, md.ca_pairs_all, md.donega); per configuration only
their constants (md2.SHRINK_W, md2.ZREF, md5.CUT) and inputs (q table, channel state, corroboration minimum) are set.
Commands: test | evaluate | report"""
import collections as C, hashlib, json, os, pickle, statistics as st, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, md3, md4, md5, md6, fv4, fv5                            # noqa: E402  (md5 installs the vouch model)

SDIR = f"{ROOT}/sens"; OUT = f"{SDIR}/out/sens_results.json"; MANIFEST = f"{ROOT}/MANIFEST_SENSITIVITY_FREEZE.md5"
FROZEN = json.load(open(fv4.FROZEN_JSON))
BOOT_SEED, B, TOL, PROCS = 20261101, 10_000, 1e-12, 7
BASE = {"a": 5.0, "p": 90.0, "W": 8.0, "strata": "18", "k": 2}
GRID = {"a": (1.25, 2.5, 10.0, 20.0), "p": (80.0, 85.0, 95.0, 97.5, 99.0), "W": (2.0, 4.0, 6.0, 12.0, 16.0),
        "strata": ("6", "3", "1"), "k": (1, 3)}
CONFIGS = [("frozen", dict(BASE))] + [(f"{s}={v}" if s == "strata" else f"{s}={v:g}", {**BASE, s: v})
                                      for s in GRID for v in GRID[s]]
GROUP = {"18": lambda k: k, "6": lambda k: k[:2], "3": lambda k: k[1:2], "1": lambda k: ()}   # k = (own, rank, age)
COMP = fv4.COMP; NM = len(COMP)
ATT, NATT = md.ATT, fv4.NATT
CONDS = ATT + NATT
FAMS = {"T": ("truthful", "truthful"), "W": ("worst_G", "worst_B"), "K": ("camo_G", "camo_B"), "V": ("vouch_G", "vouch_B")}
CELLS22 = [(f, c) for f in FAMS for c in (CONDS if f == "T" else ATT)]
CAL = []


# ------------------------------------------------------------------ inputs
def jobs():
    return [(p, c, n) for c, n, rd, tab, p in fv4.jobs()] + [(p, c, n) for c, n, rd, tab, p in fv5.jobs()]


def load_net(part, cfg, seed):
    net = pickle.load(open(f"{md.EXT}/{part}_{cfg}_{seed}.pkl", "rb"))
    net["dt"] = np.load(f"{ROOT}/out/ext_dt/{part}_{cfg}_{seed}.npy")
    assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
    assert net["cfg"] == cfg and net["seed"] == seed
    return net


# ------------------------------------------------------------------ scoring (validated functions, configured constants)
def set_config(c):
    md2.SHRINK_W = c["lam"]; md2.ZREF.update({m: tuple(v) for m, v in c["zref"].items()}); md5.CUT = c["tau"]


def v4_nodes(net, z, bad, y, lie, Q, kmin):
    """fv4.job's v4 path: pair evidence, two-round consistency filter, majority corroboration, fusion."""
    IG, CA = md4.pair_level_rows(net, bad, y, np.ones(len(y), bool), Q)
    ex2 = md5.set_aside(IG, CA)
    liars = set(net["mal"]) if lie != "truthful" else set()
    y2, keep = md6.corroborate_m(z, y, bad, set(net["o"].tolist()) - ex2, liars, kmin)
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    return md3.nodes(IG2, CA2, ex2)[0]


def comp_nodes(net, bad, y):
    """the three adapted comparators exactly as md.all_scores computes them (order of fv4.COMP)."""
    CAP = md.ca_pairs_all(net, (bad, y)); out = []
    for nm in (1, 2):
        by = C.defaultdict(list)
        for (o, x), (sv, nv) in CAP.items():
            if nv >= nm:
                by[x].append(sv)
        out.append({x: st.median(L) for x, L in by.items()})
    out.append(md.donega({k: sv for k, (sv, nv) in CAP.items() if nv >= 1}))
    return out


# ------------------------------------------------------------------ calibration on the clean E1 networks
def q_table(e1, W, strata):
    c = np.concatenate([n["c"] for n in e1]).astype(int); good = np.concatenate([n["dt"] for n in e1]) > W
    y = np.concatenate([n["y"] for n in e1]).astype(float); g = GROUP[strata]
    qcs = np.full((len(md.CELLS), 2), np.nan)                            # only the GOOD column is read by v4
    for i, cl in enumerate(md.CELLS):
        mem = np.isin(c, [j for j, cj in enumerate(md.CELLS) if g(cj) == g(cl)])
        qcs[i, 0] = float(y[mem & good].mean()) if (mem & good).any() else float(y[mem].mean())
    return (None, None, qcs)


def robust(v):
    v = np.array(v, float); med = float(np.median(v)); mad = float(np.median(np.abs(v - med))) * 1.4826
    return [med, mad if mad > 0 else float(np.std(v)) or 1.0]


def node_medians(P):
    by = C.defaultdict(list)
    for (o, x), s in P.items():
        by[x].append(s)
    return [st.median(L) for L in by.values()]


def calibrate():
    e1 = md.load("E1"); assert len(e1) == 10 and all("dt" in n for n in e1)
    Z = {n["seed"]: md4.load_sp(n, "E1") for n in e1}; cal = []
    for name, cf in CONFIGS:
        Q = q_table(e1, cf["W"], cf["strata"])
        lam = cf["a"] / float(np.mean(np.concatenate([Q[2][n["c"].astype(int), 0] for n in e1])))
        md2.SHRINK_W = lam
        rows = []
        for n in e1:
            bad, y, dt = md.lie_rows(n, "truthful", with_dt=True); bad = dt <= cf["W"]
            rows.append((n, bad, y, md4.pair_level_rows(n, bad, y, np.ones(len(y), bool), Q)))
        zref = {"IGwf_a5": robust([v for r in rows for v in node_medians(r[3][0])]),
                "g_CA_n2_k1": robust([v for r in rows for v in node_medians(r[3][1])])}
        md2.ZREF.update({m: tuple(v) for m, v in zref.items()})
        tau = float(np.percentile(np.array([d for r in rows for d in md3.deviation(*r[3]).values()]), cf["p"]))
        md5.CUT = tau
        v4 = [s for n, bad, y, _ in rows for s in v4_nodes(n, Z[n["seed"]], bad, y, "truthful", Q, cf["k"]).values()]
        cal.append({"name": name, "cf": cf, "Q": Q, "lam": lam, "zref": zref, "tau": tau, "thr": md.nr95(v4)})
    set_config(cal[0])
    return cal


def check_c1(cal):
    c = cal[0]; assert c["name"] == "frozen"
    d = {"q_GOOD": float(np.max(np.abs(c["Q"][2][:, 0] - md.qarrays()[2][:, 0]))), "lambda": abs(c["lam"] - FROZEN["SHRINK_W"]),
         "zref": max(abs(c["zref"][m][i] - FROZEN["ZREF"][m][i]) for m in FROZEN["ZREF"] for i in (0, 1)),
         "tau": abs(c["tau"] - FROZEN["cut"]), "threshold_v4": abs(c["thr"] - FROZEN["thresholds"]["v4"])}
    assert all(v <= TOL for v in d.values()), ("C1 failed", d)
    return d


# ------------------------------------------------------------------ per-network scoring (worker)
def _init(cal):
    CAL[:] = cal


def net_job(job):
    """node scores of the comparators and of v4 under every configuration; arrays (methods x nodes) of the active
    droppers (sorted) and of the honest nodes (universe order), unscored nodes -inf, as fv4.arrays."""
    part, cfg, seed = job
    net = load_net(part, cfg, seed); z = md4.load_sp(net, part)
    mal = set(net["mal"]); act = sorted(net["active"]); hon = [x for x in net["universe"] if x not in mal]
    out = {}
    for lie in (md5.LIES if cfg in ATT else ("truthful",)):
        bad8, y, dt = md.lie_rows(net, lie, with_dt=True)
        assert np.array_equal(dt <= md.WINDOW, bad8), ("C3 failed", job, lie)
        S = comp_nodes(net, bad8, y)
        for c in CAL:
            set_config(c)
            S.append(v4_nodes(net, z, dt <= c["cf"]["W"], y, lie, c["Q"], c["cf"]["k"]))
        P = np.array([[s.get(x, -np.inf) for x in act] for s in S], float).reshape(len(S), len(act))
        N = np.array([[s.get(x, -np.inf) for x in hon] for s in S], float).reshape(len(S), len(hon))
        assert not (np.isnan(P).any() or np.isnan(N).any()), ("NaN score", job, lie)
        out[lie] = (P, N)
    return part, cfg, seed, out


# ------------------------------------------------------------------ pooled AUC for network-cluster bootstrap
def gmat(Ps, Ns):
    """G[i, j] = sum over p in P_i and q in N_j of [p > q] + [p = q] / 2, so that the pooled AUC of a resample with
    network counts c is c'Gc / ((c'nP)(c'nN)) (the rank AUC of md.auc, ties counted one half)."""
    n = len(Ps); own = np.concatenate([np.full(len(p), i) for i, p in enumerate(Ps)]).astype(int)
    pall = np.concatenate(Ps); G = np.zeros((n, n))
    for j, q in enumerate(Ns):
        qs = np.sort(q); lt = np.searchsorted(qs, pall, "left"); le = np.searchsorted(qs, pall, "right")
        G[:, j] = np.bincount(own, weights=lt + 0.5 * (le - lt), minlength=n)
    return G


def ci(d):
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


# ------------------------------------------------------------------ evaluation
def check_manifest():
    bad = []
    for line in open(MANIFEST):
        h, p = line.rstrip("\n").split("  ", 1)
        if hashlib.md5(open(p, "rb").read()).hexdigest() != h:
            bad.append(p)
    assert not bad, ("manifest mismatch", bad[:5])


def check_c2(D, thc0):
    R4 = json.load(open(f"{fv4.V4DIR}/out/val4_results.json")); R5 = json.load(open(f"{fv5.V5DIR}/out/val5_results.json"))
    worst, n = 0.0, 0
    for part, R, conds in (("V4", R4, CONDS), ("V5", R5, ("S75", "AF30"))):
        for fam, c in [(f, c) for f, c in CELLS22 if c in conds]:
            ref = R["primary"].get(f"{fam}|{c}") or R["secondary"][f"{fam}|{c}"]
            seeds = sorted(s for (p, cc, s) in D if p == part and cc == c)
            for mname, m in [("v4", NM)] + [(COMP[i], i) for i in range(NM)]:
                a = min(md.auc(np.concatenate([D[(part, c, s)][lie][0][m] for s in seeds]),
                               np.concatenate([D[(part, c, s)][lie][1][m] for s in seeds])) for lie in set(FAMS[fam]))
                worst = max(worst, abs(a - ref["AUCs"][mname])); n += 1
    dthc = abs(thc0 - R4["thresholds_commissioning"]["v4"])
    out = {"max_abs_AUC_difference": worst, "AUCs_compared": n, "commissioning_threshold_difference": dthc}
    assert worst <= TOL and n == 120 and dthc <= TOL, ("C2 failed", out)
    return out


def evaluate():
    assert not os.path.exists(OUT)
    check_manifest(); t0 = time.time()
    cal = calibrate(); c1 = check_c1(cal); J = jobs(); assert len(J) == 1670
    with Pool(PROCS, initializer=_init, initargs=(cal,)) as pool:
        D = {(p, c, n): o for p, c, n, o in pool.map(net_job, J, chunksize=2)}
    t1 = time.time()
    k0 = NM                                                              # column of the frozen configuration
    thc = []                                                             # noisy channel: commissioning thresholds
    for k in range(len(CONFIGS)):
        v = np.concatenate([D[("V4", "NOISE_CL03", n)]["truthful"][1][NM + k] for n in fv4.COMM])
        thc.append(md.nr95(v[np.isfinite(v)].tolist()))
    c2 = check_c2(D, thc[0])
    nets = {c: sorted((p, n) for (p, cc, n) in D if cc == c) for c in CONDS}
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); cells = {}; c4 = 0.0
    for c in CONDS:
        L = nets[c]; nn = len(L)
        Cn = np.array([np.bincount(rng.choice(nn, size=nn, replace=True), minlength=nn) for _ in range(B)], float)
        for fam, c_ in [(f, cc) for f, cc in CELLS22 if cc == c]:
            full, draws = [], []
            for m in range(NM + len(CONFIGS)):
                f_, d_ = None, None
                for lie in sorted(set(FAMS[fam])):
                    Ps = [D[(p, c, n)][lie][0][m] for p, n in L]; Ns = [D[(p, c, n)][lie][1][m] for p, n in L]
                    G = gmat(Ps, Ns); nP = np.array([len(x) for x in Ps], float); nN = np.array([len(x) for x in Ns], float)
                    af = G.sum() / (nP.sum() * nN.sum()); c4 = max(c4, abs(af - md.auc(np.concatenate(Ps), np.concatenate(Ns))))
                    den = (Cn @ nP) * (Cn @ nN); assert (den > 0).all()
                    ad = ((Cn @ G) * Cn).sum(1) / den
                    f_ = af if f_ is None else min(f_, af); d_ = ad if d_ is None else np.minimum(d_, ad)
                full.append(f_); draws.append(d_)
            best = np.max(np.vstack(draws[:NM]), axis=0); b0 = max(full[:NM])
            e = {"family": fam, "cond": c, "networks": nn, "AUC_comps": dict(zip(COMP, full[:NM])),
                 "best_comp": COMP[int(np.argmax(full[:NM]))], "AUC_best_comp": b0, "configs": {}}
            for k, (name, cf) in enumerate(CONFIGS):
                fk, dk = full[NM + k], draws[NM + k]; d = dk - best
                e["configs"][name] = {"AUC_v4": fk, "delta": fk - b0, "ci95": ci(d),
                                      "p_one_sided": float((1 + (d <= 0).sum()) / (B + 1)),
                                      "change_vs_frozen": fk - full[k0], "change_ci95": ci(dk - draws[k0])}
            cells[f"{fam}|{c}"] = e
    assert c4 <= TOL, ("C4 failed", c4)
    det = {}
    for k, (name, cf) in enumerate(CONFIGS):                             # secondary: detection and false alarms
        m, e = NM + k, {}
        for c, seeds in [(c, None) for c in CONDS] + [("CL03", None), ("CL06", None), ("NOISE_CL03", range(731, 781))]:
            th = thc[k] if c.startswith("NOISE") else cal[k]["thr"]
            L = [(p, n) for (p, cc, n) in sorted(D) if cc == c and (seeds is None or n in seeds)]
            P = np.concatenate([D[(p, c, n)]["truthful"][0][m] for p, n in L]); N = np.concatenate([D[(p, c, n)]["truthful"][1][m] for p, n in L])
            Pf, Nf = P[np.isfinite(P)], N[np.isfinite(N)]
            e[c] = {"networks": len(L), "honest": int(Nf.size), "honest_FA": int((Nf > th).sum()), "FA": float((Nf > th).mean())}
            if P.size:
                e[c].update({"active": int(P.size), "detected": int((Pf > th).sum()), "det_all": float((Pf > th).sum() / P.size)})
        det[name] = e
    per = {}
    for name, cf in CONFIGS:
        E = {f"{f}|{c}": cells[f"{f}|{c}"]["configs"][name] for f, c in CELLS22}
        dl = {k: v["delta"] for k, v in E.items()}; ch = {k: v["change_vs_frozen"] for k, v in E.items()}
        per[name] = {"cells_ahead": sum(v > 0 for v in dl.values()), "cells_ci_above_zero": sum(v["ci95"][0] > 0 for v in E.values()),
                     "min_delta": min(dl.values()), "min_delta_cell": min(dl, key=dl.get),
                     "min_change": min(ch.values()), "min_change_cell": min(ch, key=ch.get), "mean_change": float(np.mean(list(ch.values())))}
    summ = {}
    for s in GRID:
        names = [n for n, cf in CONFIGS if cf[s] != BASE[s]]
        worst = min(names, key=lambda n: per[n]["min_change"])
        summ[s] = {"frozen": BASE[s], "values": list(GRID[s]), "configs": names,
                   "min_cells_ahead": min(per[n]["cells_ahead"] for n in names),
                   "min_cells_ci_above_zero": min(per[n]["cells_ci_above_zero"] for n in names),
                   "largest_fall": -per[worst]["min_change"], "largest_fall_at": [worst, per[worst]["min_change_cell"]],
                   "mean_change_range": [min(per[n]["mean_change"] for n in names), max(per[n]["mean_change"] for n in names)],
                   "min_delta": min(per[n]["min_delta"] for n in names),
                   "ahead_in_all_22_at_every_value": all(per[n]["cells_ahead"] == 22 for n in names)}
    res = {"banner": "CCMF v4 sensitivity analysis (SENSITIVITY_PLAN.md)", "B": B, "bootstrap_seed": BOOT_SEED,
           "networks": {c: len(nets[c]) for c in CONDS},
           "configs": [{"name": c["name"], **c["cf"], "lambda": c["lam"], "tau": c["tau"], "threshold_E1": c["thr"],
                        "threshold_commissioning": thc[k], "zref": c["zref"]} for k, c in enumerate(cal)],
           "checks": {"C1": c1, "C2": c2, "C3": "asserted in every row of every network and lying model", "C4": {"max_abs_difference": c4}},
           "timing_s": {"scoring": t1 - t0, "total": time.time() - t0},
           "cells": cells, "per_config": per, "summary": summ, "detection_FA": det}
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    json.dump(res, open(OUT, "x"), indent=1, default=float)
    print("written", OUT, f"({time.time() - t0:.0f} s)")


# ------------------------------------------------------------------ report (formatting only)
def report():
    R = json.load(open(OUT)); P, S = R["per_config"], R["summary"]
    L = [R["banner"], f"networks per condition: {R['networks']}", f"checks: {json.dumps(R['checks'])}", "",
         "Per configuration (22 cells; delta = AUC(v4) - AUC(best comparator); change = AUC(v4) - AUC(v4, frozen))",
         f"{'configuration':<14}{'lambda':>8}{'tau':>8}{'thr':>8}{'ahead':>7}{'CI>0':>6}{'min delta':>11}  {'cell':<11}"
         f"{'mean chg':>9}{'min chg':>9}  cell"]
    for c in R["configs"]:
        p = P[c["name"]]
        L.append(f"{c['name']:<14}{c['lambda']:>8.2f}{c['tau']:>8.3f}{c['threshold_E1']:>8.3f}{p['cells_ahead']:>7}"
                 f"{p['cells_ci_above_zero']:>6}{p['min_delta']:>+11.4f}  {p['min_delta_cell']:<11}{p['mean_change']:>+9.4f}"
                 f"{p['min_change']:>+9.4f}  {p['min_change_cell']}")
    L += ["", "Per setting (over its alternative values)"]
    for s, v in S.items():
        L.append(f"{s:<7} frozen {v['frozen']}, values {v['values']}: fewest cells ahead {v['min_cells_ahead']}/22, fewest with "
                 f"CI>0 {v['min_cells_ci_above_zero']}/22, largest fall {v['largest_fall']:+.4f} at {v['largest_fall_at']}, mean "
                 f"change {v['mean_change_range'][0]:+.4f}..{v['mean_change_range'][1]:+.4f}, smallest delta {v['min_delta']:+.4f}, "
                 f"ahead in all 22 at every value: {v['ahead_in_all_22_at_every_value']}")
    L += ["", "delta per cell (rows) and configuration (columns)", "cell        best comp   " + " ".join(f"{c['name']:>9}" for c in R["configs"])]
    for k, e in R["cells"].items():
        L.append(f"{k:<12}{e['AUC_best_comp']:>9.4f}   " + " ".join(f"{e['configs'][c['name']]['delta']:>+9.4f}" for c in R["configs"]))
    L += ["", "Detection (truthful) and false alarms at each configuration's own thresholds"]
    conds = list(R["detection_FA"]["frozen"])
    L.append(f"{'configuration':<14}" + "".join(f"{c:>12}" for c in conds))
    for c in R["configs"]:
        e = R["detection_FA"][c["name"]]
        L.append(f"{c['name']:<14}" + "".join(f"{(e[k]['det_all'] if 'det_all' in e[k] else e[k]['FA']):>12.3f}" for k in conds))
    L.append("(attack conditions: share of active droppers detected; clean conditions: honest false-alarm rate)")
    path = f"{SDIR}/sens_report.txt"
    open(path, "w").write("\n".join(L) + "\n"); print("\n".join(L)); print("written", path)


# ------------------------------------------------------------------ code test (development data only; checks and timing)
def test():
    t = time.time(); Q, tau, TH, init = fv4.setup(); fv4._init(*init); print(f"fv4.setup {time.time() - t:.0f} s")
    t = time.time(); cal = calibrate(); print("C1", check_c1(cal), f"calibration of {len(cal)} configurations {time.time() - t:.0f} s")
    worst, n = 0.0, 0
    for c in md.COND7:
        for seed in (351, 352):
            net = load_net("V2", c, seed); z = md4.load_sp(net, "V2")
            for lie in (md5.LIES if c in ATT else ("truthful",)):
                R, _ = fv4.job((net, "V2", lie, Q, tau))
                bad8, y, dt = md.lie_rows(net, lie, with_dt=True); assert np.array_equal(dt <= md.WINDOW, bad8), "C3"
                mine = comp_nodes(net, bad8, y) + [v4_nodes(net, z, bad8, y, lie, cal[0]["Q"], BASE["k"])]
                for m, s in zip(COMP + (fv4.V4M,), mine):
                    ref = {x: v[m] for x, v in R.items() if m in v}
                    assert set(ref) == set(s), (c, seed, lie, m)
                    worst = max([worst] + [abs(ref[x] - s[x]) for x in s]); n += 1
    print(f"per-node scores vs fv4.job: {n} (network, lie, method) compared, max |difference| {worst:.3g}")
    assert worst <= TOL
    _init(cal); t = time.time(); r = net_job(("V2", "S75", 353)); dt_ = time.time() - t
    print(f"one attack network, 7 lying models x {len(cal)} configurations: {dt_:.1f} s; arrays", {k: v[0].shape for k, v in r[3].items()})
    print(f"estimated scoring time with {PROCS} processes: about {dt_ * 1400 / PROCS / 60:.0f} min (1,300 attack + 370 clean networks)")


if __name__ == "__main__":
    {"test": test, "evaluate": evaluate, "report": report}[sys.argv[1]]()
