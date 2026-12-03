#!/usr/bin/env python3
"""Scenario test evaluator (implements ../SCENARIO_PLAN.md exactly). Reuses fv2.setup (frozen E1 values) and md2 scoring.
Commands: commands | dry | evaluate"""
import collections as C, json, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, fv2, scen                                               # noqa: E402

SCEN = ("NOISE", "DENSE", "SPARSE")
SOPT = {"NOISE": " --ns3::AquaSimPhyCmn::NoiseMissProb=0.07 --ns3::AquaSimPhyCmn::NoiseCrcProb=0.07",
        "DENSE": " --numNodes=140", "SPARSE": " --numNodes=70"}
AOPT = {"CL03": "", "S75": " --attackerFraction=0.2 --dropProbability=0.75", "S30": " --attackerFraction=0.2 --dropProbability=0.3"}
TEST, COMM = range(461, 511), range(511, 531)
V2M, V1M = "E_IGwf_CA2", "s_IG_a5"
COMP = ("g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1")
KEEP = (V2M, V1M, "IGwf_a5") + COMP + ("R3", "CA-med")
DIR = "scen_test"


def commands():
    os.makedirs(f"{ROOT}/{DIR}", exist_ok=False)
    with open(f"{ROOT}/{DIR}/commands.txt", "x") as f:
        for s in SCEN:
            for a in AOPT:
                for n in (list(TEST) + (list(COMM) if a == "CL03" else [])):
                    f.write(f"{ROOT}/code/runargs_sc2.sh {ROOT}/{DIR}/sims/{s}_{a}/run_{n} --run={n} --routing=trustq "
                            f"--priorityScale=0{AOPT[a]}{SOPT[s]}\n")
    print("commands written")


def score(nets, Q, tau):
    J = [(n, lie, Q, tau) for n in nets for lie in (md.LIE5 if n["att"] != "CL03" else ("truthful",))]
    with Pool(6, initializer=fv2._init, initargs=(dict(md.ALTQ), dict(md.TFTH), dict(md.WQ))) as pool:
        out = pool.map(md2.scores_job, J, chunksize=1)
    S = C.defaultdict(dict)
    for (n, lie, _, _), R in zip(J, out):
        R = md2.ensemble(R)
        S[(n["scen"], n["att"])][(n["seed"], lie)] = ({x: {m: s for m, s in v.items() if m in KEEP} for x, v in R.items()},
                                                     set(n["active"]), set(n["mal"]), n["universe"])
    return S


def arrays(S, key, lie, m, seeds):
    P, N = [], []
    for s in seeds:
        V, act, mal, uni = S[key][(s, lie)]
        g = lambda x: V.get(x, {}).get(m, -np.inf)                       # noqa: E731
        P.append(np.array([g(x) for x in sorted(act)], float)); N.append(np.array([g(x) for x in uni if x not in mal], float))
    return P, N


def pooled(PN, ix):
    P, N = PN
    return md.auc(np.concatenate([P[i] for i in ix]), np.concatenate([N[i] for i in ix]))


def run(d, test, comm, B, B2, out_path):
    Q, tau, TH = fv2.setup()
    F = json.load(open(fv2.FROZEN_JSON)); Nw = json.loads(json.dumps(fv2.frozen_values(TH)))
    assert json.dumps(F, sort_keys=True) == json.dumps(Nw, sort_keys=True), "frozen values changed"
    S = score(scen.load(d), Q, tau)
    rng = np.random.Generator(np.random.PCG64(20261210)); rng2 = np.random.Generator(np.random.PCG64(20261211))
    res = {"banner": "scenario test evaluator", "B": B, "B2": B2, "thresholds_E1": {m: TH[m] for m in KEEP}}
    prim, sec, lies, det = {}, {}, {}, {}
    # commissioning thresholds (secondary): nearest-rank 95th percentile of honest node scores on commissioning networks
    THc = {}
    for s in SCEN:
        for m in KEEP:
            v = [x for sd in comm if (sd, "truthful") in S[(s, "CL03")]
                 for x in [vv.get(m) for xx, vv in S[(s, "CL03")][(sd, "truthful")][0].items()] if x is not None]
            THc[f"{s}|{m}"] = md.nr95(v) if v else None
    res["thresholds_commissioning"] = THc
    for s in SCEN:
        for att in ("S30", "S75"):
            key = (s, att); seeds = [sd for sd in test if (sd, "truthful") in S[key]]; nn = len(seeds); full = np.arange(nn)
            A = {m: arrays(S, key, "truthful", m, seeds) for m in KEEP}; a0 = {m: pooled(A[m], full) for m in KEEP}
            draws = [rng.choice(nn, size=nn, replace=True) for _ in range(B)]
            rp = {m: np.array([pooled(A[m], ix) for ix in draws]) for m in (V2M,) + COMP}
            bestr = np.max(np.vstack([rp[m] for m in COMP]), axis=0); best0 = max(a0[m] for m in COMP)
            d_ = rp[V2M] - bestr
            row = {"networks": nn, "AUC_v2": a0[V2M], "AUC_best_comp": best0, "best_comp": max(COMP, key=lambda m: a0[m]),
                   "AUCs": a0, "delta": a0[V2M] - best0, "ci95": [float(np.percentile(d_, 2.5)), float(np.percentile(d_, 97.5))]}
            if att == "S30":
                prim[f"G1|{s}"] = {**row, "p_one_sided": float((1 + (d_ <= 0).sum()) / (B + 1))}
            else:
                prim[f"G2|{s}"] = {**row, "margin": 0.01, "p_one_sided": float((1 + ((d_ + 0.01) <= 0).sum()) / (B + 1))}
                sec[f"{s}|S75|superiority"] = {"delta": a0[V2M] - best0, "p_one_sided_unadjusted": float((1 + (d_ <= 0).sum()) / (B + 1))}
            draws2 = [rng2.choice(nn, size=nn, replace=True) for _ in range(B2)]
            r2 = {m: np.array([pooled(A[m], ix) for ix in draws2]) for m in KEEP}
            for m in KEEP:
                if m != V2M:
                    dd = r2[V2M] - r2[m]
                    sec[f"{s}|{att}|vs|{m}"] = {"delta": a0[V2M] - a0[m], "ci95": [float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))]}
            for fam, (lg, lb) in {"worst": ("worst_G", "worst_B"), "camo": ("camo_G", "camo_B")}.items():
                ML = (V2M, V1M) + COMP
                AG = {m: arrays(S, key, lg, m, seeds) for m in ML}; AB = {m: arrays(S, key, lb, m, seeds) for m in ML}
                l0 = {m: min(pooled(AG[m], full), pooled(AB[m], full)) for m in ML}
                lr = {m: np.array([min(pooled(AG[m], ix), pooled(AB[m], ix)) for ix in draws2]) for m in ML}
                bl = np.max(np.vstack([lr[m] for m in COMP]), axis=0); dd = lr[V2M] - bl
                lies[f"{s}|{att}|{fam}"] = {"AUC_v2": l0[V2M], "AUC_best_comp": max(l0[m] for m in COMP), "per_method": l0,
                                            "delta": l0[V2M] - max(l0[m] for m in COMP),
                                            "ci95": [float(np.percentile(dd, 2.5)), float(np.percentile(dd, 97.5))]}
            for m in KEEP:
                P, N = A[m]; act = sum(len(p) for p in P)
                for tag, th in (("E1", TH[m]), ("comm", THc[f"{s}|{m}"])):
                    dd_ = sum(int((p[np.isfinite(p)] > th).sum()) for p in P)
                    fa = sum(int((n_[np.isfinite(n_)] > th).sum()) for n_ in N); hon = sum(int(np.isfinite(n_).sum()) for n_ in N)
                    det[f"{s}|{att}|{m}|{tag}"] = {"det_all": dd_ / act, "detected": dd_, "active": act, "FA": fa / hon, "honest_FA": fa, "honest": hon}
        key = (s, "CL03"); seeds = [sd for sd in test if (sd, "truthful") in S[key]]
        for m in KEEP:
            _, N = arrays(S, key, "truthful", m, seeds)
            for tag, th in (("E1", TH[m]), ("comm", THc[f"{s}|{m}"])):
                k = sum(int((n_[np.isfinite(n_)] > th).sum()) for n_ in N); h = sum(int(np.isfinite(n_).sum()) for n_ in N)
                det[f"{s}|CL03|{m}|{tag}"] = {"FA": k / h, "honest_FA": k, "honest": h, "networks": len(seeds)}
    order = sorted(prim, key=lambda k: prim[k]["p_one_sided"]); stop = False
    for i, k in enumerate(order):
        rej = (not stop) and prim[k]["p_one_sided"] <= 0.025 / (len(order) - i)
        stop = stop or not rej; prim[k]["holm_rejected"] = bool(rej)
    res.update({"primary": prim, "secondary": sec, "lying": lies, "detection_FA": det})
    json.dump(res, open(out_path, "x"), indent=1, default=float)
    print("written", out_path)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "commands":
        commands()
    elif cmd == "dry":                                                  # code test on scen_dev (10 networks; no commissioning set)
        os.makedirs(f"{ROOT}/out/dry", exist_ok=True)
        run("scen_dev", range(451, 456), range(456, 461), 200, 100, f"{ROOT}/out/dry/dry_scen.json")
    elif cmd == "evaluate":
        os.makedirs(f"{ROOT}/{DIR}/out", exist_ok=True)
        run(DIR, TEST, COMM, 10_000, 2_000, f"{ROOT}/{DIR}/out/scen_results.json")
