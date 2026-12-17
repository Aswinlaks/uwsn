#!/usr/bin/env python3
"""Tier 5 DEVELOPMENT ONLY: all methods on the on-off development networks (T5D OO75 3742-3771), with Tier 4's
development calibrations (ft4_dev) and M1's development gates (m1_dev run 2)."""
import os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import ft5_val as V
import ft4_dev as D4
from ft4_val import F2V, md
cal = pickle.load(open(D4.OUTF, "rb"))["cal"]
m1 = pickle.load(open(os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_m1_dev_2026-11-25/out/m1_dev.pkl"), "rb"))["cal"]
for ch in cal:
    cal[ch]["m1"] = {"gate_full": m1[ch]["m1"]["gate_f"], "gate_compact": m1[ch]["m1"]["gate_a"]}
T5D = f"{V.T5}/dev/ext"


def ld(c, n, extd=None, part=None):
    return F2V.load(c, n, T5D, "T5D")


def init(c):
    V.CAL.update(c); V.load = ld; V.ROB_CONDS = ()


if __name__ == "__main__":
    t0 = time.time(); seeds = [n for n in range(3742, 3772) if os.path.exists(f"{T5D}/ext/T5D_OO75_{n}.pkl")]
    with Pool(6, initializer=init, initargs=(cal,)) as pool:
        R = pool.map(V.score_net, [("OO75", n, None, None, "STD") for n in seeds], chunksize=1)
    D = {(c, n): o for c, n, o in R}
    pickle.dump(D, open(f"{V.T5}/dev/dev_onoff_scores.pkl", "wb"))
    for fam, lies in V.FAM.items():
        a = [min(md.auc(np.concatenate([D[("OO75", n)][l][0][m] for n in seeds]), np.concatenate([D[("OO75", n)][l][1][m] for n in seeds])) for l in lies)
             for m in range(len(V.METHODS))]
        best = max(a[:V.NCOMP]); bi = int(np.argmax(a[:V.NCOMP]))
        cr = lambda v, k: np.mean([D[("OO75", n)][l][2][v][k] for n in seeds for l in lies])   # noqa: E731
        print(f"{fam}|OO75 ({len(seeds)} nets) " + " ".join(f"{m[:9]} {x:.3f}" for m, x in zip(V.METHODS, a)) +
              f" | best {V.METHODS[bi]} | v6-best {a[V.I6] - best:+.3f} v6-v5 {a[V.I6] - a[V.I5]:+.3f} v6c-best {a[V.I6C] - best:+.3f}"
              f" | disc liars v5 {cr('v5', 'liars'):.1f}/{cr('v5', 'disc'):.1f} v6 {cr('v6', 'liars'):.1f}/{cr('v6', 'disc'):.1f}")
    print(f"{time.time() - t0:.0f} s")
