#!/usr/bin/env python3
"""Held-out validation of observability-adjusted fusion (DEVELOPMENT-ONLY). See ../PREANALYSIS_NOTE.md (written first).
Uses ONLY out/FROZEN_MODEL.json (fitted on clean seeds 71-110; thresholds from E1 12-21) - nothing is refitted.
Commands: emulate <A0|A1> <seed> | evaluate"""
import collections as C, json, os, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import stage_a as S, stage_a2_if as A2, stage_a3 as A3                    # noqa: E401,E402  (frozen copies)
diag = S.diag
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev")
SEEDS = list(range(111, 131))
METHODS = ("R3", "full7", "geometry2")
CONDS = ("truthful", "lying_worst", "lying_camo")
M = json.load(open(f"{ROOT}/out/FROZEN_MODEL.json")); T = M["thresholds_E1_nearest_rank_95"]
B, RNG = 2000, 20261027


def score(m, f):
    if m == "R3":
        return f["R3"]
    mm = M[m]; z = [(f[k] - mu) / sd for k, mu, sd in zip(mm["features"], mm["mean"], mm["sd"])]
    c = mm["coef_intercept_first"]
    return f["R3"] - (c[0] + sum(a * v for a, v in zip(c[1:], z)))


def emulate(arm, seed):
    sys.path.insert(0, f"{DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert arm in ("A0", "A1") and seed in SEEDS
    os.makedirs(f"{ROOT}/out/opps", exist_ok=True)
    path = f"{ROOT}/out/opps/O1_{arm}_run_{seed}.csv"; assert not os.path.exists(path)
    check_frozen(); E.write(f"{ROOT}/sims/{arm}/run_{seed}", seed, "O1", path); check_frozen()
    assert "truth" not in sys.modules
    print("emulated", arm, seed)


def evaluate():
    q = diag.solve_q("O1")[0]
    per = {}                                         # seed -> cond -> method -> (pos list, neg list); plus clean
    clean = {}
    act_n = {}
    for s in SEEDS:
        tab1, tab0 = f"{ROOT}/out/opps/O1_A1_run_{s}.csv", f"{ROOT}/out/opps/O1_A0_run_{s}.csv"
        mal, act, _ = S.truth(f"{ROOT}/sims/A1/run_{s}", s)
        mal0, _, _ = S.truth(f"{ROOT}/sims/A0/run_{s}", s); assert not mal0
        act_n[s] = len(act)
        sc = diag.pairs("O1", tab1, q)
        per[s] = {}
        for c, x in (("truthful", sc), ("lying_worst", diag.lie(sc, mal)), ("lying_camo", A2.lie_camo(sc, mal))):
            F = A3.node_features(tab1, x)
            per[s][c] = {m: ([score(m, F[v]) for v in act if v in F], [score(m, F[v]) for v in F if v not in mal]) for m in METHODS}
        F0 = A3.node_features(tab0, diag.pairs("O1", tab0, q))
        clean[s] = {m: [score(m, f) for f in F0.values()] for m in METHODS}
    rng = np.random.Generator(np.random.PCG64(RNG))
    draws = [rng.choice(len(SEEDS), size=len(SEEDS), replace=True) for _ in range(B)]
    out = {"banner": "DEVELOPMENT-ONLY held-out validation - not confirmatory", "thresholds": T, "active_droppers": sum(act_n.values()),
           "per_seed_active": act_n, "results": {}, "clean": {}}

    def pool(ss, c, m, i):
        return [v for s in ss for v in per[s][c][m][i]]
    for c in CONDS:
        R = out["results"][c] = {}
        for m in METHODS:
            pos, neg = pool(SEEDS, c, m, 0), pool(SEEDS, c, m, 1)
            det = sum(v > T[m] for v in pos); fa = sum(v > T[m] for v in neg)
            fab, deb = [], []
            for d in draws:
                ss = [SEEDS[i] for i in d]; p_, n_ = pool(ss, c, m, 0), pool(ss, c, m, 1)
                fab.append(sum(v > T[m] for v in n_) / len(n_)); deb.append(sum(v > T[m] for v in p_) / len(p_) if p_ else np.nan)
            R[m] = {"node_auc": A2.auc(pos, neg), "detected": int(det), "eligible_active": len(pos), "active": sum(act_n.values()),
                    "det_elig": det / len(pos), "det_all": det / sum(act_n.values()), "honest_FA": int(fa), "honest": len(neg),
                    "FA": fa / len(neg), "FA_p97_5": float(np.percentile(fab, 97.5)), "det_p2_5": float(np.nanpercentile(deb, 2.5))}
        for m in ("full7", "geometry2"):
            d_ = []
            for d in draws:
                ss = [SEEDS[i] for i in d]
                d_.append(A2.auc(pool(ss, c, m, 0), pool(ss, c, m, 1)) - A2.auc(pool(ss, c, "R3", 0), pool(ss, c, "R3", 1)))
            R[m]["dAUC_vs_R3"] = R[m]["node_auc"] - R["R3"]["node_auc"]
            R[m]["dAUC_vs_R3_seed_boot95"] = [float(np.percentile(d_, 2.5)), float(np.percentile(d_, 97.5))]
    for m in METHODS:
        rates = np.array([np.mean([v > T[m] for v in clean[s][m]]) for s in SEEDS])
        kk = sum(sum(v > T[m] for v in clean[s][m]) for s in SEEDS); nn = sum(len(clean[s][m]) for s in SEEDS)
        bs = []
        for d in draws:
            ss = [SEEDS[i] for i in d]; bs.append(sum(sum(v > T[m] for v in clean[s][m]) for s in ss) / sum(len(clean[s][m]) for s in ss))
        out["clean"][m] = {"pooled": f"{kk}/{nn}", "FA": kk / nn, "FA_boot95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                           "share_networks_gt_0.05": float((rates > 0.05).mean()), "share_gt_0.10": float((rates > 0.10).mean()), "max": float(rates.max())}
    r = out["results"]; cl = out["clean"]
    out["PRIMARY"] = {"C1_dAUC_truthful_lower_bound_gt_0": r["truthful"]["full7"]["dAUC_vs_R3_seed_boot95"][0] > 0,
                      "C2_clean_FA_full7_le_0.05_and_le_R3": cl["full7"]["FA"] <= 0.05 and cl["full7"]["FA"] <= cl["R3"]["FA"],
                      "C3_truthful_det_full7_ge_R3": r["truthful"]["full7"]["det_elig"] >= r["truthful"]["R3"]["det_elig"]}
    out["PRIMARY"]["SUPPORTED"] = all(out["PRIMARY"].values())
    out["SECONDARY_fusion_gates_full7"] = {"FA_le_0.05_clean_truthful_worst_camo": [cl["full7"]["FA"] <= .05] + [r[c]["full7"]["FA"] <= .05 for c in CONDS],
                                           "DET_p2.5_gt_FA_p97.5": {c: r[c]["full7"]["det_p2_5"] > r[c]["full7"]["FA_p97_5"] for c in CONDS}}
    with open(f"{ROOT}/out/validation_results.json", "x") as fh:
        json.dump(out, fh, indent=1, default=float)
    print("written")


if __name__ == "__main__":
    {"emulate": lambda: emulate(sys.argv[2], int(sys.argv[3])), "evaluate": evaluate}[sys.argv[1]]()
