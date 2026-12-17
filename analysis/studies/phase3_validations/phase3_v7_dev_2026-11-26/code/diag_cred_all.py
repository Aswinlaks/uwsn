#!/usr/bin/env python3
"""v7 development (DEVELOPMENT ONLY): stratum-aware credibility (m1s_model, as in diag_clu2) in every cell.
Per cell (condition x lying family), the first NNET networks of validation 8 (spent): the new credibility decision
(gate, confidence rule, otherwise v5's decision) and two scorings with it: v5's (credibility effect alone, compare with
v6) and v7's three-component fusion (compare with H3 = pooled component on v6's set). v6 and H3 arrays are read from
tier5_scores.pkl and diag_fusion_T5V_<family>.pkl. Usage: diag_cred_all.py FAMILY [NNET]"""
import os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier6_2026-11-26/code"))   # Tier 6 copy of m1s_model
import devlib as DL                                                               # noqa: E402
import m1s_model as MS                                                            # noqa: E402
import diag_clu2 as DC                                                            # noqa: E402  (fit / cred_detail)
T6C = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier6_2026-11-26/code"); sys.path.insert(0, T6C)
import ccmf_v7 as V7                                                              # noqa: E402
F5 = DL.F5; V6 = F5.V6; V5 = F5.V5
FAMILY = sys.argv[1]; NNET = int(sys.argv[2]) if len(sys.argv) > 2 else 50; PART = "T5V"
MS.FIX0 = True
CAL = {}


def job(a):
    c, n = a
    ch = F5.CHANNEL[c]; net, z = DL.load(PART, c, n); cal = CAL[ch]; F5.fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]
    fwd = MS.fwd_rates(Q, cal["cred"]["miss"]); mal = set(net["mal"])
    lies = [l for l in F5.LIES[c] if l.split("_")[0] == FAMILY]
    if not lies:
        return c, n, None
    bad, y, dt = F5.md.lie_rows(net, lies[0], with_dt=True)
    lab, ok, gain, margin = DC.cred_detail(net, z, y, dt, cal, fwd, "full")
    dn = lab if (ok and margin >= V6.AMBIG["full"]) else V5.credibility(z, y, dt, cal["cred"])[0]
    out = {}
    for lie in lies:
        bad, y, dt = F5.md.lie_rows(net, lie, with_dt=True)
        s5n = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full", dn)[0]
        liars = set(net["mal"]) if lie != "truthful" else set()
        s7n = V7.nodes(net, z, bad, y, Q, dn, liars, CAL["_ref"][ch], "full")[0]
        out[lie] = F5.arrays(net, [s5n, s7n])
    liar = FAMILY != "truthful"
    return c, n, (out, {"conf": bool(ok and margin >= V6.AMBIG["full"]), "L": len(dn & mal) if liar else 0, "H": len(dn - mal) if liar else len(dn)})


def main():
    t0 = time.time(); cal = DL.calibrations(PART)
    gates = pickle.load(open(f"{DL.OUT}/gates_new_{PART}_fix0.pkl", "rb"))
    ref = pickle.load(open(f"{DL.OUT}/pooled_ref_{PART}.pkl", "rb"))
    for ch in cal:
        cal[ch]["gate_new"] = {"full": gates[ch]}
    cal["_ref"] = ref
    J = [(c, n) for c in DL.SETS[PART]["conds"] for n in list(DL.SETS[PART]["val"])[:NNET]]
    with Pool(7, initializer=CAL.update, initargs=(cal,)) as pool:
        R = [r for r in pool.map(job, J, chunksize=2) if r[2] is not None]
    pickle.dump(R, open(f"{DL.OUT}/diag_cred_all_{FAMILY}_{NNET}.pkl", "wb"))
    V8 = pickle.load(open(os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier5_2026-11-25/val/out/tier5_scores.pkl"), "rb"))
    HF = {(c, n): o for c, n, o in pickle.load(open(f"{DL.OUT}/diag_fusion_T5V_{FAMILY}.pkl", "rb"))}
    print(f"{FAMILY}: {len(R)} networks ({NNET} per condition), {time.time() - t0:.0f} s")
    print(f"{'cell':14s}    v6  credNew  d_cred |     H3  v7cand  d_v7-H3  d_v7-v6 | confident  liars/honest disc")
    for c in DL.SETS[PART]["conds"]:
        rs = [(n, o) for cc, n, o in R if cc == c]
        if not rs:
            continue
        lies = list(rs[0][1][0].keys())
        def A(get):
            return min(F5.md.auc(np.concatenate([get(n, o, l)[0] for n, o in rs]), np.concatenate([get(n, o, l)[1] for n, o in rs])) for l in lies)
        v6 = A(lambda n, o, l: (V8[(c, n)][l][0][8], V8[(c, n)][l][1][8]))
        cn = A(lambda n, o, l: (o[0][l][0][0], o[0][l][1][0]))
        h3 = A(lambda n, o, l: (HF[(c, n)][l][0][2], HF[(c, n)][l][1][2]))
        v7 = A(lambda n, o, l: (o[0][l][0][1], o[0][l][1][1]))
        conf = np.mean([o[1]["conf"] for n, o in rs]); L = np.mean([o[1]["L"] for n, o in rs]); H = np.mean([o[1]["H"] for n, o in rs])
        print(f"{FAMILY[0].upper()}|{c:12s} {v6:.4f} {cn:.4f} {cn - v6:+.4f} | {h3:.4f} {v7:.4f} {v7 - h3:+.4f} {v7 - v6:+.4f} | {conf:.2f}  {L:4.1f}/{H:3.1f}")


if __name__ == "__main__":
    main()
