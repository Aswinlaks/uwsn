#!/usr/bin/env python3
"""Stage A3 (DEVELOPMENT-ONLY, EXPLORATORY): is honest R3 variation predictable from observer-side node features?
See ../STAGE_A3_NOTE.md (written first). Features use only observers' opportunity rows; labels only for evaluation."""
import collections as C, json, math, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_a as S                                                     # noqa: E402
diag = S.diag
FEATS = ("depth", "dist_sink", "n_judged_obs", "log_opps", "share_rank1", "mean_age", "share_own")


def node_features(path, sc):
    agg = C.defaultdict(lambda: [0, 0.0, 0.0, 0, 0.0, 0])            # rows, sum z, sum dist, rank1, sum age, own
    for r in diag.read_rows(path):
        x = int(r["x"]); a = agg[x]; px, py, pz = (float(v) for v in r["xpos"].split(":"))
        a[0] += 1; a[1] += pz; a[2] += math.dist((px, py, pz), (1500.0, 1500.0, 0.0))
        a[3] += r["rank"] == "1"; a[4] += float(r["age"]); a[5] += r["own"] == "1"
    nd = diag.fuse(sc)
    out = {}
    for x, s in nd.items():
        if s["R3_median3"] is None or x not in agg:
            continue
        a = agg[x]; nopp = sum(p["n"] for (o, xx), p in sc.items() if xx == x)
        out[x] = {"R3": s["R3_median3"], "depth": a[1] / a[0], "dist_sink": a[2] / a[0], "n_judged_obs": len(s["obs"]),
                  "log_opps": math.log(max(nopp, 1)), "share_rank1": a[3] / a[0], "mean_age": a[4] / a[0], "share_own": a[5] / a[0]}
    return out


def main():
    q = diag.solve_q("O1")[0]
    clean = []
    for g, (seeds, tab) in S.CLEAN.items():
        for n in seeds:
            for x, f in node_features(tab(n), diag.pairs("O1", tab(n), q)).items():
                clean.append((g, n, x, f))
    X = np.array([[f[k] for k in FEATS] for *_, f in clean]); y = np.array([f["R3"] for *_, f in clean])
    mu, sd = X.mean(0), X.std(0)
    Xs = np.column_stack([np.ones(len(X)), (X - mu) / sd])
    beta, *_ = np.linalg.lstsq(Xs, y, rcond=None)
    r2_in = 1 - ((y - Xs @ beta) ** 2).sum() / ((y - y.mean()) ** 2).sum()
    groups = np.array([g for g, *_ in clean]); ss_res = ss_tot = 0.0; per = {}
    for g in S.CLEAN:
        tr, te = groups != g, groups == g
        b, *_ = np.linalg.lstsq(Xs[tr], y[tr], rcond=None)
        res_g = ((y[te] - Xs[te] @ b) ** 2).sum(); tot_g = ((y[te] - y[tr].mean()) ** 2).sum()
        ss_res += res_g; ss_tot += tot_g; per[g] = 1 - res_g / tot_g
    out = {"banner": "DEVELOPMENT-ONLY / EXPLORATORY Stage A3", "clean_honest_nodes": len(y),
           "R2_in_sample": float(r2_in), "R2_leave_group_out_pooled": float(1 - ss_res / ss_tot),
           "R2_leave_group_out_per_group": {k: float(v) for k, v in per.items()},
           "standardised_coefficients": dict(zip(("intercept",) + FEATS, map(float, beta))),
           "single_feature_R2": {k: float(np.corrcoef(X[:, i], y)[0, 1] ** 2) for i, k in enumerate(FEATS)}}
    # attack-dependence: standardised mean difference droppers vs honest (38 attack networks, truthful)
    dro, hon = [], []
    for g, (seeds, tab, rd) in S.ATTACK.items():
        for n in seeds:
            mal, act, _ = S.truth(rd(n), n)
            for x, f in node_features(tab(n), diag.pairs("O1", tab(n), q)).items():
                (dro if x in act else hon if x not in mal else []).append([f[k] for k in FEATS])
    dro, hon = np.array(dro), np.array(hon)
    out["dropper_minus_honest_SMD"] = {k: float((dro[:, i].mean() - hon[:, i].mean()) / hon[:, i].std()) for i, k in enumerate(FEATS)}
    out["proceed_to_step3"] = out["R2_leave_group_out_pooled"] >= 0.10
    with open(os.path.join(S.ROOT, "out", "stage_a3_results.json"), "x") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
