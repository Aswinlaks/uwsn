#!/usr/bin/env python3
"""FINAL VALIDATION evaluator for clear-channel median fusion (CCMF; method key s_IG_a5 in md.py), implementing
../VALIDATION_PLAN.md exactly. All scoring code is md.py (frozen with this file); thresholds, expectations and the Khalil
pair threshold come from clean E1 12-21 only and must equal ../VALIDATION_FROZEN.json.
Commands: freeze-values | dry <part> | evaluate"""
import collections as C, json, math, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md                                                               # noqa: E402

ATT, CLEAN = md.ATT, ("CL03", "CL06")
CCMF = "s_IG_a5"
P_REFS = (("P1", "R3"), ("P2", "CA-med"))                               # every attack condition
P3_REF, P3_CONDS = "g_CA_n2_k1", ("S30", "ENV")                         # coverage-matched comparator, hard conditions
SEC_REFS = ("R0", "BETA", "CA-max", "g_CA_n1_k1", "g_CA_n2_k1", "DONEGA", "DONEGA_n1", "KHALIL", "KHALIL_n5",
            "s_SC_a5", "s_R_a5", "s_IG_flat_a5")
DET_METHODS = (CCMF, "R3", "CA-med", "g_CA_n2_k1", "DONEGA_n1", "KHALIL_n5")
KEEP = set((CCMF, "R3", "CA-med") + SEC_REFS)
LIE_FAM = {"worst": ("worst_G", "worst_B"), "camo": ("camo_G", "camo_B")}
LIE_REFS = ("R3", "CA-med", "g_CA_n2_k1")
FROZEN_JSON = f"{ROOT}/VALIDATION_FROZEN.json"
ALPHA_FWER = 0.025                                                      # one-sided, Holm over all primary tests
SMALL = 0.02


def setup():
    Q = md.qarrays(); tau = md.tau_pair(); md.ALTQ.update(md.alt_q_tables()); md.WQ.update(md.window_q())
    TH0 = md.thresholds(Q, tau); md.TFTH["s_IG_a5"] = TH0["s_IG_a5"]; TH = md.thresholds(Q, tau)
    return Q, tau, TH


def frozen_values(Q, tau, TH):
    qf, qc, qcs = Q
    return {"thresholds": {m: TH[m] for m in sorted(KEEP)}, "tau_pair": {str(k): v for k, v in tau.items()},
            "q_frozen": qf.tolist(), "q_cell_state": qcs.tolist(), "q_cell_direct": qc.tolist()}


def freeze_values():
    assert not os.path.exists(FROZEN_JSON)
    Q, tau, TH = setup()
    json.dump(frozen_values(Q, tau, TH), open(FROZEN_JSON, "x"), indent=1)
    print("frozen values written")


def check_frozen_values(Q, tau, TH):
    F = json.load(open(FROZEN_JSON)); N = frozen_values(Q, tau, TH)
    assert json.dumps(F, sort_keys=True) == json.dumps(json.loads(json.dumps(N)), sort_keys=True), "frozen values changed"


def _score_sel(job):
    V, act, mal, uni = md._score(job)
    return {x: {m: s for m, s in v.items() if m in KEEP} for x, v in V.items()}, act, mal, uni


def scores(part, Q, tau):
    nets = md.load(part)
    jobs = [(net, lie) for net in nets for lie in (md.LIE5 if net["cfg"] in ATT else ("truthful",))]
    with Pool(6, initializer=md._sinit, initargs=(Q, tau, dict(md.ALTQ), dict(md.TFTH), dict(md.WQ))) as pool:
        out = pool.map(_score_sel, jobs, chunksize=1)
    S = C.defaultdict(dict)
    for (net, lie), r in zip(jobs, out):
        S[net["cfg"]][(net["seed"], lie)] = r
    return S


def arrays(S, cfg, lie, m):
    """per network: (positive scores, negative scores) with unjudged nodes at -inf (AUC_all populations)."""
    seeds = sorted({s for (s, l) in S[cfg]}); P, N = [], []
    for s in seeds:
        V, act, mal, uni = S[cfg][(s, lie)]
        g = lambda x: V.get(x, {}).get(m, -np.inf)                       # noqa: E731
        P.append(np.array([g(x) for x in sorted(act)], float)); N.append(np.array([g(x) for x in uni if x not in mal], float))
    return P, N


def pooled(PN, ix):
    P, N = PN
    return md.auc(np.concatenate([P[i] for i in ix]) if len(ix) else [], np.concatenate([N[i] for i in ix]) if len(ix) else [])


def run(part, B, B2, out_path):
    Q, tau, TH = setup()
    if part == "V":
        check_frozen_values(Q, tau, TH)
    S = scores(part, Q, tau)
    rng = np.random.Generator(np.random.PCG64(20261110)); rng2 = np.random.Generator(np.random.PCG64(20261111))
    res = {"banner": f"CCMF validation evaluator, part {part}", "B_primary": B, "B_secondary": B2, "thresholds": TH,
           "networks": {c: len({s for (s, l) in S[c]}) for c in S}}
    prim, sec, lies, det = {}, {}, {}, {}
    for cfg in [c for c in ATT if c in S]:
        nn = res["networks"][cfg]; draws = [rng.choice(nn, size=nn, replace=True) for _ in range(B)]
        A = {m: arrays(S, cfg, "truthful", m) for m in KEEP}
        full = range(nn); auc0 = {m: pooled(A[m], full) for m in KEEP}
        reps = {m: np.array([pooled(A[m], ix) for ix in draws]) for m in (CCMF, "R3", "CA-med", P3_REF)}
        tests = [(tag, ref) for tag, ref in P_REFS] + ([("P3", P3_REF)] if cfg in P3_CONDS else [])
        for tag, ref in tests:
            d = reps[CCMF] - reps[ref]
            prim[f"{tag}|{cfg}"] = {"ref": ref, "AUC_CCMF": auc0[CCMF], "AUC_ref": auc0[ref], "delta": auc0[CCMF] - auc0[ref],
                                   "p_one_sided": float((1 + (d <= 0).sum()) / (B + 1)),
                                   "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}
        draws2 = [rng2.choice(nn, size=nn, replace=True) for _ in range(B2)]
        r2 = {m: np.array([pooled(A[m], ix) for ix in draws2]) for m in KEEP}
        for ref in SEC_REFS:
            d = r2[CCMF] - r2[ref]; ci = [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]
            row = {"AUC_CCMF": auc0[CCMF], "AUC_ref": auc0[ref], "delta": auc0[CCMF] - auc0[ref], "ci95": ci}
            if ref == P3_REF:
                row["class"] = "difference" if (ci[0] > 0 or ci[1] < 0) else ("no meaningful difference" if (-SMALL < ci[0] and ci[1] < SMALL) else "inconclusive")
            sec[f"{cfg}|{ref}"] = row
        for fam, (lg, lb) in LIE_FAM.items():
            AG = {m: arrays(S, cfg, lg, m) for m in (CCMF,) + LIE_REFS}; AB = {m: arrays(S, cfg, lb, m) for m in (CCMF,) + LIE_REFS}
            a0 = {m: min(pooled(AG[m], full), pooled(AB[m], full)) for m in AG}
            rr = {m: np.array([min(pooled(AG[m], ix), pooled(AB[m], ix)) for ix in draws2]) for m in AG}
            for ref in LIE_REFS:
                d = rr[CCMF] - rr[ref]
                lies[f"{cfg}|{fam}|{ref}"] = {"AUC_CCMF": a0[CCMF], "AUC_ref": a0[ref], "delta": a0[CCMF] - a0[ref],
                                              "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}
        for m in DET_METHODS:
            P, N = A[m]; act = sum(len(p) for p in P)
            dd = sum(int((p[np.isfinite(p)] > TH[m]).sum()) for p in P)
            fa = [int((n_[np.isfinite(n_)] > TH[m]).sum()) for n_ in N]; hon = [int(np.isfinite(n_).sum()) for n_ in N]
            det[f"{cfg}|{m}"] = {"detected": dd, "active": act, "det_all": dd / act if act else None,
                                 "eligible_active": sum(int(np.isfinite(p).sum()) for p in P),
                                 "honest_FA": sum(fa), "honest_eligible": sum(hon), "FA": sum(fa) / sum(hon) if sum(hon) else None}
    # Holm over all primary tests (one-sided, FWER 0.025)
    order = sorted(prim, key=lambda k: prim[k]["p_one_sided"]); m_ = len(order); stop = False
    for i, k in enumerate(order):
        rej = (not stop) and prim[k]["p_one_sided"] <= ALPHA_FWER / (m_ - i)
        stop = stop or not rej
        prim[k]["holm_rejected"] = bool(rej)
    # clean false alarms (pooled over networks, bootstrap CI) and per-network spread
    clean = {}
    for cfg in [c for c in CLEAN if c in S]:
        nn = res["networks"][cfg]; draws3 = [rng2.choice(nn, size=nn, replace=True) for _ in range(B2)]
        for m in DET_METHODS:
            _, N = arrays(S, cfg, "truthful", m)
            k = np.array([int((n_[np.isfinite(n_)] > TH[m]).sum()) for n_ in N]); h = np.array([int(np.isfinite(n_).sum()) for n_ in N])
            rates = k[h > 0] / h[h > 0]
            bs = [k[ix].sum() / h[ix].sum() for ix in draws3 if h[ix].sum()]
            clean[f"{cfg}|{m}"] = {"FA": float(k.sum() / h.sum()), "honest_eligible": int(h.sum()),
                                   "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                                   "net_max": float(rates.max()), "net_share_gt_0.05": float((rates > 0.05).mean())}
    res.update({"primary": prim, "secondary_truthful": sec, "secondary_lying": lies, "detection": det, "clean_FA": clean})
    json.dump(res, open(out_path, "x"), indent=1, default=float)
    print("written", out_path)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "freeze-values":
        freeze_values()
    elif cmd == "dry":
        part = sys.argv[2]; assert part in ("A", "B")
        os.makedirs(f"{ROOT}/out/dry", exist_ok=True)
        run(part, 500, 200, f"{ROOT}/out/dry/dry_{part}.json")
    elif cmd == "evaluate":
        run("V", 10_000, 2_000, f"{ROOT}/val/out/val_results.json")
