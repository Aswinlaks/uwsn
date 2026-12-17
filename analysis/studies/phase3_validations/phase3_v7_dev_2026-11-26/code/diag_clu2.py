#!/usr/bin/env python3
"""v7 development (DEVELOPMENT ONLY): stratum-aware M1 (m1s_model) as the credibility step, clustered vouching first.
Credibility exactly as ccmf_v6 (starts incl. v5's labels, gate = 2 x the largest clean gain, labelled set LLR > 3,
confidence margin >= AMBIG with Jaccard 0.5, otherwise v5's decision), with m1s_model's fit. Gates from the channel's
commissioning networks of the same part. Reports AUC_all (worse placement) with v5's scoring of: v6 (frozen), the new
credibility, its labelled set without the confidence rule, and the oracle.
Usage: diag_clu2.py PART COND FAMILY [fix0|free]"""
import os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
import devlib as DL                                                               # noqa: E402
import m1s_model as MS                                                            # noqa: E402
F5 = DL.F5; V6 = F5.V6; V5 = F5.V5
PART = sys.argv[1] if len(sys.argv) > 1 else "T5V"
COND = sys.argv[2] if len(sys.argv) > 2 else "CLU75"
FAMILY = sys.argv[3] if len(sys.argv) > 3 else "vouch"
MS.FIX0 = (sys.argv[4] if len(sys.argv) > 4 else "fix0") == "fix0"
TAG = f"{PART}_{COND}_{FAMILY}_{'fix0' if MS.FIX0 else 'free'}"
NAMES = ("v6", "new", "new_lab3", "orc")
CAL = {}


def fit(net, z, y, dt, cred, frac, fwd):
    D = MS.build(z, y, dt, frac, V5.W_CON, V6.audited, net["c"], fwd)
    if D["E"] == 0:
        return D, None
    extra = [np.isin(D["nodes"], list(L)).astype(float) for L in V6.v5_label_starts(z, y, dt, cred, frac)]
    return D, MS.fit_best_hard(D, cred["miss"], extra_starts=extra)


def cred_detail(net, z, y, dt, cal, fwd, mode="full"):
    D, f = fit(net, z, y, dt, cal["cred"], V6.FRAC[mode], fwd)
    if f is None:
        return set(), False, 0.0, float("inf")
    obs = set(np.unique(net["o"]).tolist())
    labf = lambda g: {int(D["nodes"][i]) for i in np.flatnonzero((g["z"] == 1) & (g["obs_llr"] > V6.LLR_MIN))} & obs   # noqa: E731
    lab = labf(f)
    alt = [g["score"] for g in f["fits"] if V6._jaccard(labf(g), lab) < V6.AMBIG_JACCARD]
    margin = f["score"] - max(alt) if alt else float("inf")
    return lab, f["gain_lie"] > cal["gate_new"][mode], float(f["gain_lie"]), float(margin)


def gate_job(a):
    ch, n = a
    cl = F5.COMM[ch]; net, z = DL.load(PART, cl, n); cal = CAL[ch]; F5.fsens.set_config(cal["v4"])
    fwd = MS.fwd_rates(cal["v4"]["Q"], cal["cred"]["miss"])
    D, f = fit(net, z, net["y"], net["dt"], cal["cred"], 1.0, fwd)
    return ch, 0.0 if f is None else float(f["gain_lie"])


def job(n):
    ch = F5.CHANNEL[COND]; net, z = DL.load(PART, COND, n); cal = CAL[ch]; F5.fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]
    fwd = MS.fwd_rates(Q, cal["cred"]["miss"])
    mal = set(net["mal"]); obs = set(np.unique(net["o"]).tolist())
    lies = [l for l in F5.LIES[COND] if l.split("_")[0] == FAMILY]
    bad, y, dt = F5.md.lie_rows(net, lies[0], with_dt=True)
    d6, i6 = V6.credibility(net, z, y, dt, cal, "full")
    lab, ok, gain, margin = cred_detail(net, z, y, dt, cal, fwd, "full")
    if ok and margin >= V6.AMBIG["full"]:
        dn, fb = lab, False
    else:
        dn, fb = V5.credibility(z, y, dt, cal["cred"])[0], True
    sets = dict(zip(NAMES, (d6, dn, lab, obs & mal)))
    out = {}
    for lie in lies:
        bad, y, dt = F5.md.lie_rows(net, lie, with_dt=True)
        out[lie] = F5.arrays(net, [V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full", sets[k])[0] for k in NAMES])
    liar = FAMILY != "truthful"
    info = {"fallback": fb, "margin": margin, "gain": gain, "ok": ok,
            **{f"{k}_L": (len(v & mal) if liar else 0) for k, v in sets.items()}, **{f"{k}_H": (len(v - mal) if liar else len(v)) for k, v in sets.items()}}
    return n, out, info


def pooled(R, k):
    lies = list(R[0][1].keys())
    return min(F5.md.auc(np.concatenate([o[l][0][k] for _, o, _ in R]), np.concatenate([o[l][1][k] for _, o, _ in R])) for l in lies)


def main():
    t0 = time.time(); cal = DL.calibrations(PART)
    gf = f"{DL.OUT}/gates_new_{PART}_{'fix0' if MS.FIX0 else 'free'}.pkl"
    if os.path.exists(gf):
        gates = pickle.load(open(gf, "rb"))
    else:
        with Pool(7, initializer=CAL.update, initargs=(cal,)) as pool:
            G = pool.map(gate_job, [(ch, n) for ch in F5.COMM for n in DL.SETS[PART]["comm"]], chunksize=1)
        gates = {ch: 2.0 * max(max([g for c, g in G if c == ch]), 1.0) for ch in F5.COMM}
        pickle.dump(gates, open(gf, "wb"))
    print("new gates (full mode):", {k: round(v, 1) for k, v in gates.items()}, "| v6 gates:", {k: round(v["m1"]["gate_full"], 1) for k, v in cal.items()}, flush=True)
    for ch in cal:
        cal[ch]["gate_new"] = {"full": gates[ch]}
    with Pool(7, initializer=CAL.update, initargs=(cal,)) as pool:
        R = pool.map(job, list(DL.SETS[PART]["val"]), chunksize=1)
    pickle.dump(R, open(f"{DL.OUT}/diag_clu2_{TAG}.pkl", "wb"))
    print(f"{TAG}: {len(R)} networks, {time.time() - t0:.0f} s")
    for k, name in enumerate(NAMES):
        print(f"  AUC {name:9s} {pooled(R, k):.4f}   discredited liars/honest per net {np.mean([i[name + '_L'] for _, _, i in R]):5.2f} / {np.mean([i[name + '_H'] for _, _, i in R]):4.2f}")
    print(f"  new: gate passed {np.mean([i['ok'] for _, _, i in R]):.2f}, fallback {np.mean([i['fallback'] for _, _, i in R]):.2f}")
    wrong = [(round(i["margin"], 1), i["new_lab3_L"], i["new_lab3_H"]) for _, _, i in R if i["new_lab3_H"] > i["new_lab3_L"]]
    print("  networks where the new labelled set is mostly honest (margin, liars, honest):", len(wrong), wrong[:12])


if __name__ == "__main__":
    main()
