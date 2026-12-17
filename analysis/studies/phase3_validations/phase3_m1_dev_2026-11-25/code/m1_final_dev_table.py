#!/usr/bin/env python3
"""DEVELOPMENT ONLY: final v6 development table (AMBIG full 20 / compact 5) from m1_amb_dev.pkl, with the six adapted
methods from ft4_dev's dev_results.pkl (Tier 4 development sets) and dev_onoff_scores.pkl (Tier 5 on-off networks)."""
import os, pickle, sys
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code"))
import ft4_dev as D4
from ft4_common import md
A = {(p, c, n): o for p, c, n, o in pickle.load(open("../out/m1_amb_dev.pkl", "rb"))["R"]}
S = {(p, c, n): o for p, c, n, o in pickle.load(open(D4.OUTF, "rb"))["R"]}
OO = pickle.load(open(os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier5_2026-11-25/dev/dev_onoff_scores.pkl"), "rb"))
for (c, n), o in OO.items():
    S[("T5D", c, n)] = {l: (o[l][0], o[l][1]) for l in o if l not in ("bytes", "info", "robust")}
AMB = {"full": 20.0, "compact": 5.0}
FAMS = {"T": ("truthful",), "W": ("worst_G", "worst_B"), "K": ("camo_G", "camo_B"), "V": ("vouch_G", "vouch_B")}


def v6(o, l, mode):
    (P, N), i = o[l][0], o[l][1]
    ok, m, k_m1, k_v5 = (i["ok_f"], i["m_f"], 2, 0) if mode == "full" else (i["ok_c"], i["m_c"], 3, 1)
    k = k_m1 if (ok and m >= AMB[mode]) else k_v5
    return P[k], N[k]


conds = []
for p, c, n in A:
    if (p, c) not in conds:
        conds.append((p, c))
print(f"{'cell':22s} {'best':>6s} {'v5':>6s} {'v6':>6s} {'v6c':>6s} | v6-best v6-v5 v6c-best")
summ = {}
for p, c in conds:
    keys = [k for k in A if k[:2] == (p, c)]
    for f, lies in FAMS.items():
        if not all(l in A[keys[0]] for l in lies):
            continue
        auc = lambda get: min(md.auc(np.concatenate([get(k, l)[0] for k in keys]), np.concatenate([get(k, l)[1] for k in keys])) for l in lies)   # noqa: E731
        best = max(auc(lambda k, l, m=m: (S[k][l][0][0][m], S[k][l][0][1][m]) if p != "T5D" else (S[k][l][0][m], S[k][l][1][m])) for m in range(6))
        a5 = auc(lambda k, l: (A[k][l][0][0][0], A[k][l][0][1][0])); a6 = auc(lambda k, l: v6(A[k], l, "full")); a6c = auc(lambda k, l: v6(A[k], l, "compact"))
        summ[(f, c)] = (a6 - best, a6 - a5, a6c - best)
        print(f"{f}|{p}_{c:15s} {best:6.3f} {a5:6.3f} {a6:6.3f} {a6c:6.3f} | {a6 - best:+.3f} {a6 - a5:+.3f} {a6c - best:+.3f}")
d = np.array(list(summ.values()))
print(f"\ncells {len(d)}: v6 > best in {(d[:, 0] > 0).sum()}, v6 >= v5 in {(d[:, 1] >= -1e-12).sum()} (min {d[:, 1].min():+.3f}), compact v6 > best in {(d[:, 2] > 0).sum()}")
pickle.dump(summ, open("../out/m1_final_dev_table.pkl", "wb"))
