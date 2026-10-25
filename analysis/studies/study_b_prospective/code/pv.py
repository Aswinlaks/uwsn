#!/usr/bin/env python3
"""Prospective validation study - evaluator (written after PLAN_FINAL.md, md5 14b3f0c4). Frozen scoring code is imported
unchanged from ../frozen (gen / heldout / diag / stage_a* and the genuine-loss extract / analyze), loaded by path.
Commands: selftest | emulate <CONFIG> <seed> | extract <mode> | evaluate <mode>    (mode = dev | study)"""
import ast, collections as C, csv, importlib.util, json, math, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
FROZ = f"{ROOT}/frozen"; DEV = os.path.expanduser("~/uwsn-runs/stageF_dev")
sys.path.insert(0, FROZ)
import gen                                                              # noqa: E402  frozen (imports heldout, diag, stage_a*)
H, S, A2, A3, diag = gen.H, gen.S, gen.A2, gen.A3, gen.diag


def _load(name, path):
    sp = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(sp); sp.loader.exec_module(m); return m


GLX = _load("gl_extract", f"{FROZ}/genuine_loss_extract.py")             # registers opp_rule POPS / load_inputs
GLA = _load("gl_analyze", f"{FROZ}/genuine_loss_analyze.py")
TM = json.load(open(f"{ROOT}/out/TRAINING_MODELS.json")); T = TM["thresholds_E1_nearest_rank_95"]
QM = {m: {ast.literal_eval(k): v for k, v in d.items()} for m, d in json.load(open(f"{FROZ}/genuine_loss_results.json"))["q_by_mode"].items()}
METHODS = ("R0", "R3", "BETA", "full7"); CONDS = ("truthful", "lying_worst", "lying_camo")
ATTACK = ("S75", "S30", "ENV", "V06", "AF30"); CLEAN = ("CL03", "CL06")
SEEDS = range(211, 241); B = 10_000; RNG = 20261111
VA, ST, GE = f"{DEV}/adjusted_fusion_validation_2026-10-23", f"{DEV}/stealth_test_2026-10-23", f"{DEV}/generalization_test_2026-10-23"
DEVMAP = {"CL03": (range(111, 131), lambda n: f"{VA}/out/opps/O1_A0_run_{n}.csv", lambda n: f"{VA}/sims/A0/run_{n}"),
          "S75": (range(111, 131), lambda n: f"{VA}/out/opps/O1_A1_run_{n}.csv", lambda n: f"{VA}/sims/A1/run_{n}"),
          "S30": (range(131, 151), lambda n: f"{ST}/out/opps/O1_p030_run_{n}.csv", lambda n: f"{ST}/sims/p030/run_{n}"),
          "ENV": (range(191, 211), lambda n: f"{GE}/out/opps/O1_ENV_run_{n}.csv", lambda n: f"{GE}/sims/ENV/run_{n}"),
          "V06": (range(151, 171), lambda n: f"{GE}/out/opps/O1_V1_run_{n}.csv", lambda n: f"{GE}/sims/V1/run_{n}"),
          "AF30": (range(171, 191), lambda n: f"{GE}/out/opps/O1_AF30_run_{n}.csv", lambda n: f"{GE}/sims/AF30/run_{n}"),
          "CL06": (range(151, 171), lambda n: f"{GE}/out/opps/O1_V0_run_{n}.csv", lambda n: f"{GE}/sims/V0/run_{n}")}
STUDYMAP = {c: (SEEDS, (lambda c: lambda n: f"{ROOT}/opps/O1_{c}_run_{n}.csv")(c), (lambda c: lambda n: f"{ROOT}/sims/{c}/run_{n}")(c))
            for c in ATTACK + CLEAN}


# ------------------------------------------------------------------ statistics
def auc(pos, neg):
    """Mann-Whitney AUC with average ranks; -inf allowed (ties count 1/2)."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return None
    v = np.concatenate([pos, neg]); o = np.argsort(v, kind="mergesort"); sv = v[o]
    _, start, cnt = np.unique(sv, return_index=True, return_counts=True)
    r = np.empty(len(v)); avg = start + (cnt - 1) / 2.0 + 1
    r[o] = np.repeat(avg, cnt)
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def spear(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    if len(a) < 4 or a.std() == 0 or b.std() == 0:
        return None
    ra = np.empty(len(a)); rb = np.empty(len(b))
    for arr, rr in ((a, ra), (b, rb)):
        o = np.argsort(arr, kind="mergesort"); sv = arr[o]; _, st_, cn = np.unique(sv, return_index=True, return_counts=True)
        rr[o] = np.repeat(st_ + (cn - 1) / 2.0 + 1, cn)
    return float(np.corrcoef(ra, rb)[0, 1])


def holm(pvals, alpha):
    """pvals: dict name -> p; returns dict name -> rejected (step-down)."""
    order = sorted(pvals, key=lambda k: pvals[k]); m = len(order); out = {k: False for k in pvals}
    for i, k in enumerate(order):
        if pvals[k] <= alpha / (m - i):
            out[k] = True
        else:
            break
    return out


def boot_p(reps):
    reps = np.asarray(reps, float); reps = reps[~np.isnan(reps)]
    return float((1 + (reps <= 0).sum()) / (len(reps) + 1)), [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))], int(len(reps))


def overdisp(ks, ns, rng):
    ks, ns = np.array(ks), np.array(ns); ok = ns > 0; ks, ns = ks[ok], ns[ok]
    if len(ks) < 2 or ks.sum() == 0:
        return None
    p = ks.sum() / ns.sum(); sims = [np.var(rng.binomial(ns, p) / ns, ddof=1) for _ in range(2000)]
    return float(np.var(ks / ns, ddof=1) / np.mean(sims))


# ------------------------------------------------------------------ per-network extraction
Q = None


def _init():
    global Q
    Q = diag.solve_q("O1")[0]


def net(job):
    mode, cfg, n = job
    seeds, tabf, rdf = (DEVMAP if mode == "dev" else STUDYMAP)[cfg]
    tab, rd = tabf(n), rdf(n)
    mal, act, drops = S.truth(rd, n)
    sc = diag.pairs("O1", tab, q := Q)
    universe = {int(r["x"]) for r in diag.read_rows(tab)} | set(act)
    scored = {x for (o, x) in sc}
    out = {"cfg": cfg, "seed": n, "mal": sorted(mal), "active": sorted(act), "drop_decisions": drops, "conds": {}}
    for c, s in (("truthful", sc), ("lying_worst", diag.lie(sc, mal)), ("lying_camo", A2.lie_camo(sc, mal))):
        if c != "truthful" and not mal:
            continue
        V = gen.node_scores(tab, s, TM)
        out["conds"][c] = {str(x): {**{m: V[x].get(m) for m in METHODS}, "n_obs": V[x]["n_obs"]} for x in V}
    out["universe"] = sorted(universe); out["scored"] = sorted(scored)
    # genuine-loss extraction (frozen code); registered under a private population key
    key = f"PV_{mode}_{cfg}"
    GLX.POPS[key] = (not mal, [n], (lambda t: lambda _n: t)(tab), (lambda d: lambda _n: d)(rd))
    g = GLX.run((key, n))
    sc_m = {m: GLA.scores(g, QM[m], *GLA.MODES[m]) for m in GLA.MODES}
    out["gl_nodes"] = {str(x): {"nj": sc_m["orig"][x]["nj"], "R3_orig": sc_m["orig"][x]["R3"],
                                "G": sc_m["G"].get(x, {}).get("R3"), "G0": sc_m["G_noloss"].get(x, {}).get("R3")} for x in sc_m["orig"]}
    out["gl_G_all"] = {str(x): v["R3"] for x, v in sc_m["G"].items()}
    out["gl_cats"] = {str(x): v for x, v in g["node"].items()}
    return out


def extract(mode):
    M = DEVMAP if mode == "dev" else STUDYMAP
    jobs = [(mode, c, n) for c in M for n in M[c][0]]
    with Pool(6, initializer=_init) as pool:
        res = pool.map(net, jobs, chunksize=1)
    path = f"{ROOT}/{'dryrun' if mode == 'dev' else 'out'}/per_network.json"
    with open(path, "x") as fh:
        json.dump(res, fh)
    print("networks", len(res))


# ------------------------------------------------------------------ evaluation
def evaluate(mode):
    base = f"{ROOT}/{'dryrun' if mode == 'dev' else 'out'}"
    nets = json.load(open(f"{base}/per_network.json")); by = C.defaultdict(list)
    for r in nets:
        by[r["cfg"]].append(r)
    for c in by:
        by[c].sort(key=lambda r: r["seed"])
    res = {"banner": f"PROSPECTIVE VALIDATION evaluator, mode={mode}", "thresholds": T, "B": B, "configs": {}}
    rngA = np.random.Generator(np.random.PCG64(RNG)); rngB = np.random.Generator(np.random.PCG64(RNG + 1))
    rngS = np.random.Generator(np.random.PCG64(RNG + 2)); rngO = np.random.Generator(np.random.PCG64(RNG + 3))

    def allnode(r, c, m):
        act = set(r["active"]); mal = set(r["mal"]); V = r["conds"][c]
        g = lambda x: (V[str(x)][m] if str(x) in V and V[str(x)][m] is not None else -np.inf)   # noqa: E731
        return [g(x) for x in act], [g(x) for x in r["universe"] if x not in mal]

    def elig(r, c, m):
        act = set(r["active"]); mal = set(r["mal"]); V = r["conds"][c]
        e = {int(x): v[m] for x, v in V.items() if v[m] is not None}
        return [e[x] for x in act if x in e], [e[x] for x in e if x not in mal]

    def pooled_auc(per, idx):
        P = [v for i in idx for v in per[i][0]]; N = [v for i in idx for v in per[i][1]]
        return auc(P, N) if P and N else np.nan

    # ---------------- Family A: H1 per attack condition (truthful) + secondary S1 (lying)
    H1 = {}
    for cfg in ATTACK:
        rs = by[cfg]; draws = [rngA.choice(len(rs), size=len(rs), replace=True) for _ in range(B)]
        for c in CONDS:
            p0 = [allnode(r, c, "R0") for r in rs]; p3 = [allnode(r, c, "R3") for r in rs]
            full = range(len(rs)); d = pooled_auc(p3, full) - pooled_auc(p0, full)
            reps = [pooled_auc(p3, ix) - pooled_auc(p0, ix) for ix in draws]
            p, ci, nb = boot_p(reps)
            H1[(cfg, c)] = {"networks": len(rs), "active": sum(len(r["active"]) for r in rs), "AUCall_R0": pooled_auc(p0, full),
                            "AUCall_R3": pooled_auc(p3, full), "delta": d, "p_one_sided": p, "ci95": ci, "valid_replicates": nb}
    rej = holm({cfg: H1[(cfg, "truthful")]["p_one_sided"] for cfg in ATTACK}, 0.025)
    res["H1_primary_familyA"] = {cfg: {**H1[(cfg, "truthful")], "holm_rejected_at_0.025": rej[cfg]} for cfg in ATTACK}
    res["S1_H1_lying"] = {f"{cfg}|{c}": H1[(cfg, c)] for cfg in ATTACK for c in CONDS[1:]}
    # ---------------- Family B: H2 -> H3 on CL03 (and S6 on CL06)
    def h2h3(rs, rng):
        rho, d, excl2, excl3 = [], [], 0, 0
        for r in rs:
            V = r["conds"]["truthful"]
            L = [(v["R3"], v["n_obs"]) for x, v in V.items() if v["R3"] is not None and int(x) not in set(r["mal"])]
            s = spear([a for a, _ in L], [b for _, b in L]) if len(L) >= 4 else None
            (rho.append(s) if s is not None else None); excl2 += s is None
            G = [(v["G"], v["G0"], v["nj"]) for x, v in r["gl_nodes"].items() if v["G"] is not None and v["G0"] is not None and int(x) not in set(r["mal"])]
            if len(G) >= 4:
                a, b = spear([g[0] for g in G], [g[2] for g in G]), spear([g[1] for g in G], [g[2] for g in G])
                if a is not None and b is not None:
                    d.append(a - b); continue
            excl3 += 1
        out = {}
        for name, vals, ex in (("H2_mean_rho", rho, excl2), ("H3_mean_rho_drop", d, excl3)):
            vals = np.array(vals); reps = [vals[rng.choice(len(vals), size=len(vals), replace=True)].mean() for _ in range(B)]
            p, ci, nb = boot_p(reps)
            out[name] = {"networks_used": int(len(vals)), "networks_excluded": int(ex), "mean": float(vals.mean()), "sd": float(vals.std(ddof=1)),
                         "share_positive": float((vals > 0).mean()), "p_one_sided": p, "ci95": ci}
        return out
    fb = h2h3(by["CL03"], rngB)
    fb["H2_rejected_at_0.025"] = fb["H2_mean_rho"]["p_one_sided"] <= 0.025
    fb["H3_tested"] = fb["H2_rejected_at_0.025"]
    fb["H3_rejected_at_0.025"] = fb["H3_tested"] and fb["H3_mean_rho_drop"]["p_one_sided"] <= 0.025
    res["H2_H3_primary_familyB_CL03"] = fb
    res["S6_H2_H3_CL06_secondary"] = h2h3(by["CL06"], rngB)
    # ---------------- secondary S2-S4: eligible-set AUC differences
    sec = {}
    for cfg in ATTACK:
        rs = by[cfg]; draws = [rngS.choice(len(rs), size=len(rs), replace=True) for _ in range(B)]
        for c in CONDS:
            per = {m: [elig(r, c, m) for r in rs] for m in METHODS}
            for a, b in (("full7", "R3"), ("BETA", "R3"), ("full7", "BETA")):
                d = pooled_auc(per[a], range(len(rs))) - pooled_auc(per[b], range(len(rs)))
                p, ci, nb = boot_p([pooled_auc(per[a], ix) - pooled_auc(per[b], ix) for ix in draws])
                sec[f"{cfg}|{c}|{a}-{b}"] = {"delta": d, "p_one_sided": p, "ci95": ci}
        # S4 oracle gap: genuine-only score G vs R3 (truthful)
        pg = [([r["gl_G_all"][str(x)] for x in r["active"] if str(x) in r["gl_G_all"]],
               [v for x, v in r["gl_G_all"].items() if int(x) not in set(r["mal"])]) for r in rs]
        p3 = [elig(r, "truthful", "R3") for r in rs]
        d = pooled_auc(pg, range(len(rs))) - pooled_auc(p3, range(len(rs)))
        p, ci, nb = boot_p([pooled_auc(pg, ix) - pooled_auc(p3, ix) for ix in draws])
        sec[f"{cfg}|truthful|S4_oracleG-R3"] = {"delta": d, "AUC_G": pooled_auc(pg, range(len(rs))), "p_one_sided": p, "ci95": ci}
    sec["S2_S75_full7_replicated"] = sec["S75|truthful|full7-R3"]["p_one_sided"] <= 0.025
    res["secondary_auc_differences"] = sec
    # ---------------- descriptive tables at frozen thresholds
    desc = {}
    for cfg in ATTACK + CLEAN:
        rs = by[cfg]; D = {"networks": len(rs), "active": sum(len(r["active"]) for r in rs), "insiders": sum(len(r["mal"]) for r in rs),
                           "drop_decisions": sum(r["drop_decisions"] for r in rs), "networks_without_active": sum(1 for r in rs if not r["active"] and r["mal"])}
        cov = C.Counter()
        for r in rs:
            V = r["conds"]["truthful"]; act = set(r["active"])
            cov["with_scored_row"] += len(act & set(r["scored"])); cov["ge1_judged"] += sum(1 for x in act if str(x) in V)
            cov["ge3_judged"] += sum(1 for x in act if str(x) in V and V[str(x)]["R3"] is not None)
        D["coverage"] = dict(cov)
        for c in (CONDS if cfg in ATTACK else ("truthful",)):
            for m in METHODS:
                pos = [v for r in rs for v in elig(r, c, m)[0]]; ks, ns = [], []
                for r in rs:
                    neg = elig(r, c, m)[1]; ks.append(sum(v > T[m] for v in neg)); ns.append(len(neg))
                ks, ns = np.array(ks), np.array(ns); rates = ks[ns > 0] / ns[ns > 0]
                bsr = [ks[ix].sum() / ns[ix].sum() for ix in (rngO.choice(len(rs), size=len(rs), replace=True) for _ in range(2000)) if ns[ix].sum()]
                det = sum(v > T[m] for v in pos)
                D[f"{c}|{m}"] = {"AUC_eligible": auc(pos, [v for r in rs for v in elig(r, c, m)[1]]) if pos else None,
                                 "detected": int(det), "eligible_active": len(pos), "det_elig": det / len(pos) if pos else None,
                                 "det_all": det / D["active"] if D["active"] else None, "honest_FA": int(ks.sum()), "honest": int(ns.sum()),
                                 "FA": float(ks.sum() / ns.sum()) if ns.sum() else None, "FA_boot95": [float(np.percentile(bsr, 2.5)), float(np.percentile(bsr, 97.5))],
                                 "net_FA_median": float(np.median(rates)), "net_FA_max": float(rates.max()), "net_share_gt_0.05": float((rates > 0.05).mean()),
                                 "net_share_gt_0.10": float((rates > 0.10).mean()), "overdispersion": overdisp(ks, ns, rngO)}
        # S5 genuine-forward loss rate and its coverage correlation (honest nodes)
        lost = sum(v.get("LOST", 0) for r in rs for x, v in r["gl_cats"].items() if int(x) not in set(r["mal"]))
        dec = sum(v.get("DEC", 0) + v.get("DEC_LATE", 0) for r in rs for x, v in r["gl_cats"].items() if int(x) not in set(r["mal"]))
        rho = []
        for r in rs:
            L = [(v.get("LOST", 0) / max(1, v.get("DEC", 0) + v.get("DEC_LATE", 0) + v.get("LOST", 0)), r["gl_nodes"][x]["nj"])
                 for x, v in r["gl_cats"].items() if x in r["gl_nodes"] and int(x) not in set(r["mal"])]
            s = spear([a for a, _ in L], [b for _, b in L]) if len(L) >= 4 else None
            if s is not None:
                rho.append(s)
        D["S5_genuine_loss"] = {"lost": int(lost), "decoded": int(dec), "loss_rate": lost / (lost + dec) if lost + dec else None,
                                "per_network_spearman_loss_vs_coverage_mean": float(np.mean(rho)) if rho else None, "networks": len(rho),
                                "positive": int(sum(v > 0 for v in rho))}
        desc[cfg] = D
    res["descriptive"] = desc
    with open(f"{base}/results.json", "x") as fh:
        json.dump(res, fh, indent=1, default=float)
    print("written", f"{base}/results.json")


def emulate(cfg, seed):
    sys.path.insert(0, f"{DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert cfg in STUDYMAP and seed in SEEDS
    path = STUDYMAP[cfg][1](seed); os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(STUDYMAP[cfg][2](seed), seed, "O1", path); check_frozen()
    assert "truth" not in sys.modules
    print("emulated", cfg, seed)


def selftest():
    ok = []
    ok.append(abs(auc([1, 2], [0, 0]) - 1.0) < 1e-12); ok.append(abs(auc([-np.inf], [-np.inf]) - 0.5) < 1e-12)
    ok.append(abs(auc([-np.inf, 3], [-np.inf, 1]) - 0.625) < 1e-12)              # pairs: (-inf,-inf)=.5, (-inf,1)=0, (3,-inf)=1, (3,1)=1
    ok.append(holm({"a": 0.001, "b": 0.01, "c": 0.02}, 0.025) == {"a": True, "b": True, "c": True})      # 0.0083, 0.0125, 0.025
    ok.append(holm({"a": 0.001, "b": 0.02, "c": 0.003}, 0.025) == {"a": True, "b": False, "c": True})    # 0.001<=.0083, .003<=.0125, .02<=.025 -> all? see next
    ok[-1] = holm({"a": 0.001, "b": 0.02, "c": 0.003}, 0.025) == {"a": True, "b": True, "c": True}
    ok.append(holm({"a": 0.001, "b": 0.02, "c": 0.013}, 0.025) == {"a": True, "b": False, "c": False})   # .013 > .0125 -> stop
    ok.append(holm({"a": 0.009, "b": 0.001, "c": 0.002, "d": 0.003, "e": 0.004}, 0.025) ==
              {"a": True, "b": True, "c": True, "d": True, "e": True})                                     # 5 tests: .005,.00625,.0083,.0125,.025
    ok.append(holm({"a": 0.03, "b": 0.001, "c": 0.002, "d": 0.003, "e": 0.004}, 0.025) ==
              {"a": False, "b": True, "c": True, "d": True, "e": True})                                    # last step .03 > .025
    p, ci, nb = boot_p([0.1, 0.2, -0.1, 0.3]); ok.append(abs(p - 2 / 5) < 1e-12 and nb == 4)
    ok.append(spear([1, 2, 3, 4], [1, 2, 3, 4]) == 1.0 and spear([1, 1, 1, 1], [1, 2, 3, 4]) is None)
    print("selftest", ok, "ALL PASS" if all(ok) else "FAIL")
    return ok


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "selftest":
        selftest()
    elif cmd == "emulate":
        emulate(sys.argv[2], int(sys.argv[3]))
    elif cmd == "extract":
        extract(sys.argv[2])
    elif cmd == "evaluate":
        evaluate(sys.argv[2])
