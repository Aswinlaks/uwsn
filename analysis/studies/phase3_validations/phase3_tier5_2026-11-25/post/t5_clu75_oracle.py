#!/usr/bin/env python3
"""Tier 5, after the evaluation (descriptive only; no test): V CLU75 against the oracle.
TIER5_PLAN.md says "V CLU75 is reported against the oracle whatever the result", but the frozen evaluation
(code/ft5_val.py) computes the oracle only in the robustness cases. This script adds it for the vouching cell of CLU75.
- Oracle = v5's scoring with every insider observer discredited, as in development (phase3_m1_dev_2026-11-25/code/
  m1_ceiling.py, "v5_orc").
- Each method faces the worse of the two placements (vouch_G, vouch_B), as in the evaluation.
- Bootstrap: the evaluation's own draws for CLU75 (seed 20261126, conditions in the same order, B = 10,000).
- Consistency: the v6, v5 and best-comparator AUCs recomputed here must equal tier5_results.json exactly.
Reads the frozen code and val/ only; writes post/clu75_oracle.json (refuses to overwrite)."""
import json, os, pickle, sys
import numpy as np
sys.dont_write_bytecode = True
T5 = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, f"{T5}/code")
import ft5_val as F5                                                             # noqa: E402  (frozen; read only)
OUT = f"{T5}/post/clu75_oracle.json"
COND = "CLU75"


def worse(Ps, Ns, Cn):
    """worse placement of the full-sample AUC and, replicate by replicate, of the bootstrap AUCs."""
    f_, d_ = None, None
    for lie in F5.FAM["V"]:
        af, ad, _ = F5.auc_full_and_draws(Ps[lie], Ns[lie], Cn)
        f_ = af if f_ is None else min(f_, af); d_ = ad if d_ is None else np.minimum(d_, ad)
    return f_, d_


def main():
    assert os.path.exists(F5.RES) and not os.path.exists(OUT)
    R = json.load(open(F5.RES)); D = pickle.load(open(f"{F5.OUTD}/tier5_scores.pkl", "rb"))
    rng = np.random.Generator(np.random.PCG64(F5.BOOT_SEED))                     # the evaluation's draws, in its order
    for c in F5.VALC:
        L = sorted(n for (cc, n) in D if cc == c); nn = len(L)
        Cn = np.array([np.bincount(rng.choice(nn, size=nn, replace=True), minlength=nn) for _ in range(F5.B)], float)
        if c == COND:
            break
    lies = F5.FAM["V"]
    cfg = F5.frozen_cfg(); F5.fsens.set_config(cfg); Q = cfg["Q"]                # CLU75 is on the standard channel
    Po, No = {l: [] for l in lies}, {l: [] for l in lies}; n_orc = []
    for n in L:
        net, z = F5.load(COND, n)
        orc = set(np.unique(net["o"]).tolist()) & set(net["mal"]); n_orc.append(len(orc))
        for lie in lies:
            bad, y, dt = F5.md.lie_rows(net, lie, with_dt=True)
            s, _ = F5.V5.v5_nodes(net, z, bad, y, dt, lie, Q, None, "full", orc)
            P, N = F5.arrays(net, [s]); Po[lie].append(P[0]); No[lie].append(N[0])
    of, od = worse(Po, No, Cn)
    full, draws = {}, {}
    for m, name in enumerate(F5.METHODS):
        full[name], draws[name] = worse({l: [D[(COND, n)][l][0][m] for n in L] for l in lies},
                                        {l: [D[(COND, n)][l][1][m] for n in L] for l in lies}, Cn)
    cell = R["cells"][f"V|{COND}"]
    for name in F5.METHODS:
        assert full[name] == cell["AUC"][name], ("consistency", name, full[name], cell["AUC"][name])
    best = np.max(np.vstack([draws[m] for m in F5.METHODS[:F5.NCOMP]]), axis=0); b0 = max(full[m] for m in F5.METHODS[:F5.NCOMP])
    res = {"banner": "Tier 5, V CLU75 against the oracle (descriptive; computed after the evaluation)", "networks": len(L),
           "AUC": {"oracle": of, "CCMF_v6": full["CCMF_v6"], "CCMF_v5": full["CCMF_v5"], "best_adapted": b0,
                   "best_adapted_method": cell["best_comp"]},
           "v6_minus_oracle": full["CCMF_v6"] - of, "v6_minus_oracle_ci95": F5.ci(draws["CCMF_v6"] - od),
           "oracle_minus_best": of - b0, "oracle_minus_best_ci95": F5.ci(od - best),
           "v5_minus_oracle": full["CCMF_v5"] - of, "v5_minus_oracle_ci95": F5.ci(draws["CCMF_v5"] - od),
           "insider_observers_per_network": float(np.mean(n_orc)),
           "consistency": "v6, v5, v4 and the six adapted methods' AUCs equal tier5_results.json exactly"}
    json.dump(res, open(OUT, "x"), indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
