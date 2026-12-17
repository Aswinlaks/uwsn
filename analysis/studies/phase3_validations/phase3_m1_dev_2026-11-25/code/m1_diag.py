import os, pickle, sys
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code"))
import ft4_dev as D4, ccmf_v5 as V5
from ft4_cred import audited
from ft4_common import md
import m1_model as M
cal = pickle.load(open(D4.OUTF, "rb"))["cal"]
part, cfg, seed, ch, lie = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4], sys.argv[5]
net, z = D4.load(part, cfg, seed); mal = set(net["mal"]); miss = cal[ch]["cred"]["miss"]
bad, y, dt = md.lie_rows(net, lie, with_dt=True)
for frac in (0.1, 1.0):
    D = M.build(z, y, dt, frac, V5.W_CON, audited); nodes = D["nodes"]; isM = np.isin(nodes, list(mal))
    obs = np.isin(nodes, np.unique(net["o"]))
    starts = {"flat": None, "silence": M.start_silence(D), "pairwise": M.start_pairwise(D), "contested": M.start_contested(D),
              "oracle": np.where(isM, 0.9, 0.05)}
    for name, q0 in starts.items():
        f = M.fit(D, miss, 1e-4, q0); q = f["q"]
        print(f"frac {frac} {name:9s} elbo {f['elbo']:10.1f} pi {f['pi']:.3f} r {np.round(f['r'],3)} th {np.round(f['th'],2).tolist()}"
              f" | q>.5 ins {int((q[isM]>.5).sum())}/{int(isM.sum())} hon {int((q[~isM]>.5).sum())} | start ins {int((q0[isM]>.5).sum()) if q0 is not None else '-'} hon {int((q0[~isM]>.5).sum()) if q0 is not None else '-'}")
