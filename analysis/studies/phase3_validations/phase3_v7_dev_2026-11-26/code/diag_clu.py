#!/usr/bin/env python3
"""v7 development (DEVELOPMENT ONLY): where does v6 lose to the oracle under clustered vouching (CLU75)?
Spent networks only (default: validation 8 = T5V). Per network, with the vouching lies, v5's scoring (= v6's) is run
with different discredited sets: v5's, v6's, M1's labelled set (LLR > 3) ignoring the confidence rule, every observer
M1 labels insider (no LLR bar), and the oracle (every insider observer). Usage: diag_clu.py [T5V|T4V] [cond]"""
import collections as C, os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
import devlib as DL                                                               # noqa: E402
F5 = DL.F5; V6 = F5.V6; V5 = F5.V5
PART = sys.argv[1] if len(sys.argv) > 1 else "T5V"
COND = sys.argv[2] if len(sys.argv) > 2 else "CLU75"
NAMES = ("v5", "v6", "lab3", "lab0", "orc")
CAL = {}


def _init(cal):
    CAL.update(cal)


def job(n):
    net, z = DL.load(PART, COND, n); cal = CAL[F5.CHANNEL[COND]]; F5.fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]
    mal = set(net["mal"]); obs = set(np.unique(net["o"]).tolist())
    bad, y, dt = F5.md.lie_rows(net, "vouch_G", with_dt=True)            # M1 reads the same claims for _G and _B
    D, f = V6.fit(net, z, y, dt, cal["cred"], 1.0)
    if f is None:
        lab3 = lab0 = set()
    else:
        lab3 = {int(D["nodes"][i]) for i in np.flatnonzero((f["z"] == 1) & (f["obs_llr"] > V6.LLR_MIN))} & obs
        lab0 = {int(D["nodes"][i]) for i in np.flatnonzero(f["z"] == 1)} & obs
    d6, i6 = V6.credibility(net, z, y, dt, cal, "full")
    d5, _ = V5.credibility(z, y, dt, cal["cred"])
    sets = dict(zip(NAMES, (d5, d6, lab3, lab0, obs & mal)))
    out = {}
    for lie in ("vouch_G", "vouch_B"):
        bad, y, dt = F5.md.lie_rows(net, lie, with_dt=True)
        out[lie] = F5.arrays(net, [V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full", sets[k])[0] for k in NAMES])
    info = {"fallback": bool(i6["fallback"]), "margin": float(i6["margin"]), "gain": float(i6["gain"]),
            **{f"{k}_L": len(v & mal) for k, v in sets.items()}, **{f"{k}_H": len(v - mal) for k, v in sets.items()}}
    return n, out, info


def pooled(R, pick):
    """worse placement of the pooled AUC; pick(n, info) -> index into NAMES for that network."""
    return min(F5.md.auc(np.concatenate([o[l][0][pick(n, i)] for n, o, i in R]), np.concatenate([o[l][1][pick(n, i)] for n, o, i in R]))
               for l in ("vouch_G", "vouch_B"))


def main():
    t0 = time.time(); cal = DL.calibrations(PART)
    with Pool(7, initializer=_init, initargs=(cal,)) as pool:
        R = pool.map(job, list(DL.SETS[PART]["val"]), chunksize=1)
    pickle.dump(R, open(f"{DL.OUT}/diag_clu_{PART}_{COND}.pkl", "wb"))
    ix = {k: i for i, k in enumerate(NAMES)}
    print(f"{PART} {COND} vouching, {len(R)} networks, {time.time() - t0:.0f} s")
    for k in NAMES:
        print(f"  AUC {k:5s} {pooled(R, lambda n, i, k=k: ix[k]):.4f}   discredited liars/honest per net "
              f"{np.mean([i[k + '_L'] for _, _, i in R]):5.2f} / {np.mean([i[k + '_H'] for _, _, i in R]):4.2f}")
    fb = [i["fallback"] for _, _, i in R]
    print(f"  fallback share {np.mean(fb):.3f}")
    print(f"  v6, oracle where v6 fell back:      {pooled(R, lambda n, i: ix['orc'] if i['fallback'] else ix['v6']):.4f}")
    print(f"  v6, oracle where v6 overrode v5:    {pooled(R, lambda n, i: ix['v6'] if i['fallback'] else ix['orc']):.4f}")
    print(f"  M1 labelled set everywhere (lab3):  {pooled(R, lambda n, i: ix['lab3']):.4f}")
    m = sorted(i["margin"] for _, _, i in R if i["fallback"])
    print("  margins of fallback networks:", [round(x, 1) for x in m[:30]])
    wrong = [(round(i["margin"], 1), i["lab3_L"], i["lab3_H"]) for _, _, i in R if i["lab3_H"] > i["lab3_L"]]
    print("  networks where M1's labelled set is mostly honest (margin, liars, honest):", wrong[:20])


if __name__ == "__main__":
    main()
