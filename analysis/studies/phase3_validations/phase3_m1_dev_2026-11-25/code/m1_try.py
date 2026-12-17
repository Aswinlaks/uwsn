import os, pickle, sys, time
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code"))
import ft4_dev as D4, ccmf_v5 as V5
from ft4_cred import audited
from ft4_common import md
import m1_model as M
cal = pickle.load(open(D4.OUTF, "rb"))["cal"]
part, cfg, seed, ch = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
net, z = D4.load(part, cfg, seed); mal = set(net["mal"]); miss = cal[ch]["cred"]["miss"]
print("miss", round(miss, 4), "eps", round(cal[ch]["cred"]["eps"], 5), "insiders", len(mal), "observers", len(np.unique(net["o"])))
for lie in sys.argv[5].split(","):
    bad, y, dt = md.lie_rows(net, lie, with_dt=True)
    for frac in (0.1, 1.0):
        t0 = time.time(); D = M.build(z, y, dt, frac, V5.W_CON, audited)
        f = M.fit_best_hard(D, miss) if os.environ.get("M1_HARD") else M.fit_best(D, miss)
        nodes = D["nodes"]; q = f["q"]; isM = np.isin(nodes, list(mal)); obs = np.isin(nodes, np.unique(net["o"]))
        llr = f["obs_llr"]
        det = (q > 0.5) & obs & (llr > 3)
        print(f"{lie:9s} frac {frac}: E {D['E']} claims {len(D['kc'])} | pi {f['pi']:.3f} r {np.round(f['r'],3)} th {np.round(f['th'],3).tolist()} gain_lie {f['gain_lie']:.1f}"
              f" | q>0.5: insiders {int((q[isM]>0.5).sum())}/{int(isM.sum())} honest {int((q[~isM]>0.5).sum())}/{int((~isM).sum())}"
              f" | disc(q>.5,llr>3): liars {int((det & isM).sum())}/{int((obs & isM).sum())} honest {int((det & ~isM).sum())} | {time.time()-t0:.1f}s")
