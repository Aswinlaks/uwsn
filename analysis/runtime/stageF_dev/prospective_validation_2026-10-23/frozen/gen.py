#!/usr/bin/env python3
"""Generalisation test of observability-adjusted fusion (DEVELOPMENT-ONLY). See ../PREANALYSIS_NOTE.md (written first).
Frozen method imported unchanged from heldout.py (FROZEN_MODEL.json: fitted on clean 71-110, thresholds from E1 12-21).
`fit` builds the ablation variants (clean 71-110) and all thresholds (E1 12-21) from training data only, before any
new simulation exists, and writes out/TRAINING_MODELS.json. BETA = count-based baseline on the same observer data.
Commands: fit | emulate <V0|V1|AF30|ENV> <seed> | evaluate"""
import collections as C, json, math, os, statistics as st, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import heldout as H                                                    # noqa: E402  frozen score(), M, T
S, A2, A3, diag = H.S, H.A2, H.A3, H.diag
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev")
ARMS = {"V0": range(151, 171), "V1": range(151, 171), "AF30": range(171, 191), "ENV": range(191, 211)}
ATTACK_ARMS = ("V1", "AF30", "ENV")
CONDS = ("truthful", "lying_worst", "lying_camo")
VARIANTS = {"no_geometry5": ("n_judged_obs", "log_opps", "share_rank1", "mean_age", "share_own"),
            "no_coverage5": ("depth", "dist_sink", "share_rank1", "mean_age", "share_own"),
            "no_timing4": ("depth", "dist_sink", "n_judged_obs", "log_opps"),
            "coverage2": ("n_judged_obs", "log_opps"),
            "timing3": ("share_rank1", "mean_age", "share_own")}
ADJ = ("full7", "geometry2") + tuple(VARIANTS)
NODE_METHODS = ("R3", "BETA") + ADJ                                     # all on the same >= 3-judged node set
METHODS = ("R0",) + NODE_METHODS
PAIRS = (("full7", "R3"), ("full7", "BETA"), ("R3", "BETA"), ("geometry2", "R3"))
B, RNG = 2000, 20261029
TM_PATH = f"{ROOT}/out/TRAINING_MODELS.json"


def nr95(v):
    v = sorted(v); return v[math.ceil(0.95 * len(v)) - 1]


def ols(rows, F):
    X = np.array([[f[k] for k in F] for f in rows]); y = np.array([f["R3"] for f in rows])
    mu, sd = X.mean(0), X.std(0); Xs = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    b, *_ = np.linalg.lstsq(Xs, y, rcond=None)
    return {"features": list(F), "mean": mu.tolist(), "sd": sd.tolist(), "coef_intercept_first": b.tolist()}


def pred(mm, f):
    z = [(f[k] - mu) / sd for k, mu, sd in zip(mm["features"], mm["mean"], mm["sd"])]
    c = mm["coef_intercept_first"]
    return c[0] + sum(a * v for a, v in zip(c[1:], z))


def node_scores(tab, sc, TM):
    """node -> {method: score}; R0 with >= 1 judged observer; all other methods on the R3-eligible (>= 3) node set."""
    F = A3.node_features(tab, sc)
    nd = diag.fuse(sc)
    out = {}
    for x, s in nd.items():
        v = {"R0": s["R0_max"], "n_obs": len(s["obs"])}
        if x in F:
            f = F[x]
            v["R3"] = H.score("R3", f)
            v["full7"] = H.score("full7", f); v["geometry2"] = H.score("geometry2", f)      # frozen, unchanged
            for m in VARIANTS:
                v[m] = f["R3"] - pred(TM["models"][m], f)
            v["BETA"] = st.median([(p["K"] + 1) / (p["n"] + 2) for _, p in s["obs"]])   # beta failure mean, median fusion
            v["feat"] = f
        out[x] = v
    return out


def fit():
    assert not os.path.exists(TM_PATH)
    for a in ARMS:
        assert not os.path.exists(f"{ROOT}/sims/{a}"), "fit must run before any new simulation"
    q = diag.solve_q("O1")[0]
    seeds, tab = S.CLEAN["CS"]
    rows = [f for n in seeds for f in A3.node_features(tab(n), diag.pairs("O1", tab(n), q)).values()]
    for m in ("full7", "geometry2"):                                   # training pipeline reproduces the frozen model
        r = ols(rows, H.M[m]["features"])
        for k in ("mean", "sd", "coef_intercept_first"):
            assert np.allclose(r[k], H.M[m][k], rtol=0, atol=1e-9), (m, k)
    TM = {"banner": "DEVELOPMENT-ONLY training artefacts (fit on clean 71-110; thresholds E1 12-21)",
          "train_networks": len(seeds), "train_nodes": len(rows), "train_y_mean": float(np.mean([f["R3"] for f in rows])),
          "models": {m: ols(rows, F) for m, F in VARIANTS.items()}}
    e1s, e1t = S.CLEAN["E1"]
    E1 = [v for n in e1s for v in node_scores(e1t(n), diag.pairs("O1", e1t(n), q), TM).values() if "feat" in v]
    T = {m: nr95([v[m] for v in E1]) for m in NODE_METHODS}
    for m in ("R3", "full7", "geometry2"):
        assert abs(T[m] - H.T[m]) < 1e-12, (m, T[m], H.T[m])
    T["R0"] = 0.6944899353472238                                       # existing frozen O1 node threshold (max rule)
    TM["thresholds_E1_nearest_rank_95"] = T; TM["E1_eligible_nodes"] = len(E1)
    with open(TM_PATH, "x") as fh:
        json.dump(TM, fh, indent=1)
    print(json.dumps(TM, indent=1))


def emulate(arm, seed):
    sys.path.insert(0, f"{DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert arm in ARMS and seed in ARMS[arm]
    os.makedirs(f"{ROOT}/out/opps", exist_ok=True)
    path = f"{ROOT}/out/opps/O1_{arm}_run_{seed}.csv"; assert not os.path.exists(path)
    check_frozen(); E.write(f"{ROOT}/sims/{arm}/run_{seed}", seed, "O1", path); check_frozen()
    assert "truth" not in sys.modules
    print("emulated", arm, seed)


def overdispersion(ks, ns, rng):
    ks, ns = np.array(ks), np.array(ns); rates = ks / ns; p = ks.sum() / ns.sum()
    sims = [np.var(rng.binomial(ns, p) / ns, ddof=1) for _ in range(2000)]
    return float(np.var(rates, ddof=1) / np.mean(sims)) if np.mean(sims) > 0 else None


def fa_block(per_net, thr, draws, rng):
    """per_net: list of honest score lists (one per network) -> pooled / per-network false-alarm summary."""
    ks = np.array([sum(v > thr for v in L) for L in per_net]); ns = np.array([len(L) for L in per_net])
    bs = [ks[d].sum() / ns[d].sum() for d in draws if ns[d].sum() > 0]
    ks, ns = ks[ns > 0], ns[ns > 0]; rates = ks / ns
    return {"honest_FA": int(ks.sum()), "honest": int(ns.sum()), "FA": ks.sum() / ns.sum(), "networks_with_nodes": len(ns),
            "FA_boot95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
            "net_FA_max": float(rates.max()), "net_FA_sd": float(rates.std(ddof=1)),
            "net_FA_share_gt_0.05": float((rates > 0.05).mean()), "net_FA_share_gt_0.10": float((rates > 0.10).mean()),
            "overdispersion_ratio": overdispersion(ks, ns, rng)}


def boot_dauc(clusters, a, b, draws):
    """clusters: list of {method: (pos, neg)}; seed-cluster bootstrap 95 % interval of AUC(a) - AUC(b)."""
    def pooled(idx, m, i):
        return [v for j in idx for v in clusters[j][m][i]]
    d_ = []
    for d in draws:
        pa, na, pb, nb = pooled(d, a, 0), pooled(d, a, 1), pooled(d, b, 0), pooled(d, b, 1)
        if pa and na:
            d_.append(A2.auc(pa, na) - A2.auc(pb, nb))
    allx = range(len(clusters))
    est = A2.auc(pooled(allx, a, 0), pooled(allx, a, 1)) - A2.auc(pooled(allx, b, 0), pooled(allx, b, 1))
    return {"dAUC": est, "seed_boot95": [float(np.percentile(d_, 2.5)), float(np.percentile(d_, 97.5))], "draws_used": len(d_)}


def r2(pairs_, ybar):
    y = np.array([p[0] for p in pairs_]); yh = np.array([p[1] for p in pairs_])
    return float(1 - ((y - yh) ** 2).sum() / ((y - ybar) ** 2).sum())


def evaluate():
    TM = json.load(open(TM_PATH)); T = TM["thresholds_E1_nearest_rank_95"]
    q = diag.solve_q("O1")[0]
    rng = np.random.Generator(np.random.PCG64(RNG)); rng_od = np.random.Generator(np.random.PCG64(RNG + 1))
    res = {"banner": "DEVELOPMENT-ONLY generalisation test - not confirmatory", "thresholds": T, "arms": {}}
    ab_clusters = []                                                   # truthful clusters over the three attack arms
    r2_hon_attack = C.defaultdict(list)
    for arm in ATTACK_ARMS:
        seeds = list(ARMS[arm])
        draws = [rng.choice(len(seeds), size=len(seeds), replace=True) for _ in range(B)]
        per = {}; cov = C.Counter(); smd = {"dro": C.defaultdict(list), "hon": C.defaultdict(list)}; shift = {"dro": [], "hon": []}
        for s in seeds:
            tab = f"{ROOT}/out/opps/O1_{arm}_run_{s}.csv"
            mal, act, drops = S.truth(f"{ROOT}/sims/{arm}/run_{s}", s)
            sc = diag.pairs("O1", tab, q)
            scored = {x for (o, x) in sc}
            per[s] = {}
            for c, x_ in (("truthful", sc), ("lying_worst", diag.lie(sc, mal)), ("lying_camo", A2.lie_camo(sc, mal))):
                V = node_scores(tab, x_, TM)
                per[s][c] = {}
                for m in METHODS:
                    elig = {x: v[m] for x, v in V.items() if m in v and v[m] is not None}
                    per[s][c][m] = ([elig[x] for x in act if x in elig], [elig[x] for x in elig if x not in mal])
                if c == "truthful":
                    cov["networks"] += 1; cov["insiders"] += len(mal); cov["active"] += len(act); cov["drop_decisions"] += drops
                    cov["networks_with_0_active"] += not act
                    cov["active_with_scored_row"] += len(act & scored)
                    cov["active_ge1_judged"] += sum(1 for x in act if x in V)
                    cov["active_ge3_judged"] += sum(1 for x in act if x in V and "feat" in V[x])
                    cov["honest_ge3_judged"] += sum(1 for x in V if x not in mal and "feat" in V[x])
                    for x, v in V.items():
                        if "feat" not in v or (x in mal and x not in act):
                            continue
                        g = "dro" if x in act else "hon"
                        for k in ("n_judged_obs", "log_opps", "mean_age"):
                            smd[g][k].append(v["feat"][k])
                        shift[g].append(v["R3"] - v["full7"])
                        if g == "hon":
                            for m in ADJ:
                                r2_hon_attack[m].append((v["R3"], v["R3"] - v[m]))
            ab_clusters.append({m: per[s]["truthful"][m] for m in NODE_METHODS})
        R = {"coverage": dict(cov), "conditions": {}}
        hon_sd = {k: np.std(smd["hon"][k]) for k in smd["hon"]}
        R["side_effect"] = {"SMD_dropper_minus_honest": {k: float((np.mean(smd["dro"][k]) - np.mean(smd["hon"][k])) / hon_sd[k]) for k in hon_sd},
                            "adjustment_raises_droppers_by": float(-(np.mean(shift["dro"]) - np.mean(shift["hon"])))}
        for c in CONDS:
            Rc = R["conditions"][c] = {}
            for m in METHODS:
                pos = [v for s in seeds for v in per[s][c][m][0]]; neg = [v for s in seeds for v in per[s][c][m][1]]
                det = sum(v > T[m] for v in pos)
                Rc[m] = {"node_auc": A2.auc(pos, neg) if pos and neg else None, "detected": int(det), "eligible_active": len(pos),
                         "active": cov["active"], "det_elig": det / len(pos) if pos else None, "det_all": det / cov["active"],
                         **fa_block([per[s][c][m][1] for s in seeds], T[m], draws, rng_od)}
            cl = [{m: per[s][c][m] for m in NODE_METHODS} for s in seeds]
            Rc["dAUC"] = {f"{a}-{b}": boot_dauc(cl, a, b, draws) for a, b in PAIRS}
        t = R["conditions"]["truthful"]
        R["PRIMARY"] = {"P1_truthful_dAUC_full7_R3_lower_gt_0": t["dAUC"]["full7-R3"]["seed_boot95"][0] > 0,
                        "P3_truthful_det_full7_ge_R3": t["full7"]["det_elig"] >= t["R3"]["det_elig"]}
        if arm != "V1":
            R["PRIMARY"]["P2_attack_run_honest_FA_full7_le_0.05_and_le_R3"] = t["full7"]["FA"] <= 0.05 and t["full7"]["FA"] <= t["R3"]["FA"]
        res["arms"][arm] = R
    # V0: clean networks of the shifted (faster-current) population
    seeds = list(ARMS["V0"]); draws = [rng.choice(len(seeds), size=len(seeds), replace=True) for _ in range(B)]
    clean = {}; r2_clean = C.defaultdict(list)
    for s in seeds:
        tab = f"{ROOT}/out/opps/O1_V0_run_{s}.csv"
        mal, _, _ = S.truth(f"{ROOT}/sims/V0/run_{s}", s); assert not mal
        V = node_scores(tab, diag.pairs("O1", tab, q), TM)
        clean[s] = {m: [v[m] for v in V.values() if m in v and v[m] is not None] for m in METHODS}
        for v in V.values():
            if "feat" in v:
                for m in ADJ:
                    r2_clean[m].append((v["R3"], v["R3"] - v[m]))
    res["V0_clean"] = {m: fa_block([clean[s][m] for s in seeds], T[m], draws, rng_od) for m in METHODS}
    res["V0_clean"]["eligible_nodes_ge3"] = sum(len(clean[s]["R3"]) for s in seeds)
    v0, v1 = res["V0_clean"], res["arms"]["V1"]
    v1["PRIMARY"]["P2_clean_V0_FA_full7_le_0.05_and_le_R3"] = v0["full7"]["FA"] <= 0.05 and v0["full7"]["FA"] <= v0["R3"]["FA"]
    for arm in ATTACK_ARMS:
        res["arms"][arm]["PRIMARY"]["ADVANTAGE_HOLDS"] = all(res["arms"][arm]["PRIMARY"].values())
    met = sum(res["arms"][a]["PRIMARY"]["ADVANTAGE_HOLDS"] for a in ATTACK_ARMS)
    res["OVERALL"] = {"arms_meeting_primary": met, "verdict": {3: "GENERALISES (all tested conditions)", 0: "DOES NOT GENERALISE"}.get(met, "PARTIAL")}
    # baseline (key secondary) and ablation (secondary), pooled truthful clusters over the three attack arms
    draws60 = [rng.choice(len(ab_clusters), size=len(ab_clusters), replace=True) for _ in range(B)]
    res["pooled_truthful_3arms"] = {
        "auc": {m: A2.auc([v for c in ab_clusters for v in c[m][0]], [v for c in ab_clusters for v in c[m][1]]) for m in NODE_METHODS},
        "baseline": {f"{a}-{b}": boot_dauc(ab_clusters, a, b, draws60) for a, b in (("full7", "BETA"), ("R3", "BETA"))},
        "ablation": {**{f"full7-{m}": boot_dauc(ab_clusters, "full7", m, draws60) for m in ("geometry2",) + tuple(VARIANTS)},
                     **{f"{m}-R3": boot_dauc(ab_clusters, m, "R3", draws60) for m in ("geometry2",) + tuple(VARIANTS)}}}
    ybar = TM["train_y_mean"]
    res["honest_R3_prediction_R2_vs_training_mean"] = {"V0_clean": {m: r2(r2_clean[m], ybar) for m in ADJ},
                                                       "attack_arms_honest_truthful": {m: r2(r2_hon_attack[m], ybar) for m in ADJ}}
    v = json.load(open(f"{DEV}/adjusted_fusion_validation_2026-10-23/out/validation_results.json"))
    res["reference_validation_111_130"] = {"clean": v["clean"], "truthful": {m: {k: v["results"]["truthful"][m][k] for k in ("node_auc", "detected", "eligible_active", "FA")} for m in ("R3", "full7")}}
    with open(f"{ROOT}/out/generalization_results.json", "x") as fh:
        json.dump(res, fh, indent=1, default=float)
    print("written")


if __name__ == "__main__":
    {"fit": fit, "emulate": lambda: emulate(sys.argv[2], int(sys.argv[3])), "evaluate": evaluate}[sys.argv[1]]()
