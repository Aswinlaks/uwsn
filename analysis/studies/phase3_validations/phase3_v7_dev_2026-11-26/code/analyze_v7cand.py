#!/usr/bin/env python3
"""v7 development (DEVELOPMENT ONLY): the final v7 candidates from saved arrays (validation 8 networks, 50 per cell).
  credC  chained credibility: stratum-aware model when confident, else v6's decision; v6's two-median scoring
  poolA  credC + the pooled component always
  poolZ  credC + the pooled component only when nobody is discredited (else v6's two medians)
v6 arrays from tier5_scores.pkl, H3 (pooled with v6's set) from diag_fusion_T5V_<family>.pkl, the new set's arrays from
diag_cred_all_<family>_50.pkl."""
import os, pickle, sys
import numpy as np
sys.dont_write_bytecode = True
import devlib as DL                                                               # noqa: E402
F5 = DL.F5
V8 = pickle.load(open(os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier5_2026-11-25/val/out/tier5_scores.pkl"), "rb"))
for fam in ("truthful", "worst", "camo", "vouch"):
    f = f"{DL.OUT}/diag_cred_all_{fam}_50.pkl"
    if not os.path.exists(f):
        print(fam, "missing"); continue
    R = pickle.load(open(f, "rb")); HF = {(c, n): o for c, n, o in pickle.load(open(f"{DL.OUT}/diag_fusion_T5V_{fam}.pkl", "rb"))}
    print(f"{fam}: (differences from v6)          credC    poolA    poolZ | share pooled (Z)")
    for c in DL.SETS["T5V"]["conds"]:
        rs = [(n, o) for cc, n, o in R if cc == c]
        if not rs:
            continue
        lies = list(rs[0][1][0].keys())

        def size(n, o, l):
            return o[1]["L"] + o[1]["H"] if o[1]["conf"] else V8[(c, n)][l][2]["v6"]["disc"]

        def arr(n, o, l, pooled):
            if o[1]["conf"]:
                k = 1 if pooled else 0
                return o[0][l][0][k], o[0][l][1][k]
            return (HF[(c, n)][l][0][2], HF[(c, n)][l][1][2]) if pooled else (V8[(c, n)][l][0][8], V8[(c, n)][l][1][8])
        A = lambda get: min(F5.md.auc(np.concatenate([get(n, o, l)[0] for n, o in rs]), np.concatenate([get(n, o, l)[1] for n, o in rs])) for l in lies)   # noqa: E731
        v6 = A(lambda n, o, l: (V8[(c, n)][l][0][8], V8[(c, n)][l][1][8]))
        cC = A(lambda n, o, l: arr(n, o, l, False))
        pA = A(lambda n, o, l: arr(n, o, l, True))
        pZ = A(lambda n, o, l: arr(n, o, l, size(n, o, l) == 0))
        share = np.mean([size(n, o, l) == 0 for n, o in rs for l in lies])
        print(f"  {fam[0].upper()}|{c:12s} v6 {v6:.4f}   {cC - v6:+.4f}  {pA - v6:+.4f}  {pZ - v6:+.4f} | {share:.2f}")
