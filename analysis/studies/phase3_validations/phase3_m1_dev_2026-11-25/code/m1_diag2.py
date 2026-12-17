import os, pickle, sys
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code"))
import ft4_dev as D4, ccmf_v5 as V5
from ft4_cred import audited
from ft4_common import md
import m1_model as M
cal = pickle.load(open("../out/m1_dev.pkl", "rb"))["cal"]
for part, cfg, seed, ch, lie in [("B", "AF30", 291, "STD", "worst_G"), ("B", "V06", 297, "STD", "worst_G"), ("T2D", "CLU75", 1406, "STD", "worst_G"), ("B", "AF30", 289, "STD", "worst_G")]:
    net, z = D4.load(part, cfg, seed); mal = set(net["mal"]); miss = cal[ch]["cred"]["miss"]
    bad, y, dt = md.lie_rows(net, lie, with_dt=True)
    D = M.build(z, y, dt, 0.1, V5.W_CON, audited); nodes = D["nodes"]; isM = np.isin(nodes, list(mal))
    d5, _ = V5.credibility(z, y, dt, cal[ch]["cred"])
    st = M.starts_hard(D) + [isM.astype(float), np.isin(nodes, list(d5)).astype(float)]
    names = ["zero", "silence", "pairwise", "contested", "cand|match", "cand-sil", "silent_side", "ORACLE", "V5DISC"]
    print(f"== {cfg} {seed} {lie}: N {D['N']} insiders {int(isM.sum())}")
    for nm, s in zip(names, st):
        f = M.fit_hard_joint(D, miss, 1e-4, s, True)
        zl = f["z"]
        print(f"  {nm:11s} score {f['score']:9.1f} | z=1 ins {int(zl[isM].sum())} hon {int(zl[~isM].sum())} | r {np.round(f['r'],2)} th {np.round(f['th'],2).tolist()}")
