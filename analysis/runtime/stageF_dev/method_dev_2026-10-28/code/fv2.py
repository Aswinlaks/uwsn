#!/usr/bin/env python3
"""VALIDATION 2 runner and evaluator for CCMF v2 (E_IGwf_CA2 in md2.py), implementing ../VALIDATION2_PLAN.md exactly.
Commands: commands | emulate <cfg> <seed> | extract | freeze-values | dry | evaluate"""
import collections as C, json, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2                                                          # noqa: E402

V2DIR = f"{ROOT}/val2"
ATT, CLEAN = md.ATT, ("CL03", "CL06")
SEEDS = {c: (range(351, 451) if c in ATT else range(351, 401)) for c in md.COND7}
V2M, V1M = "E_IGwf_CA2", "s_IG_a5"
COMP = ("g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1")
REFS = ("R3", "CA-med", "IGwf_a5")
KEEP = (V2M, V1M) + COMP + REFS
H1C, EASY, MARGIN = ("S30", "ENV"), ("S75", "V06", "AF30"), 0.01
FROZEN_JSON = f"{ROOT}/VALIDATION2_FROZEN.json"
CMDS = {"CL03": "", "CL06": " --ns3::McmMobilityModel::VelocityScale=0.6",
        "S75": " --attackerFraction=0.2 --dropProbability=0.75", "S30": " --attackerFraction=0.2 --dropProbability=0.3",
        "ENV": " --attackerFraction=0.2 --dropProbability=0.75 --ns3::AquaSimTrustQVBF::AttackMode=1",
        "V06": " --attackerFraction=0.2 --dropProbability=0.75 --ns3::McmMobilityModel::VelocityScale=0.6",
        "AF30": " --attackerFraction=0.3 --dropProbability=0.75"}


def jobs():
    return [(c, n, f"{V2DIR}/sims/{c}/run_{n}", f"{V2DIR}/opps/O1_{c}_run_{n}.csv", "V2") for c in md.COND7 for n in SEEDS[c]]


def commands():
    os.makedirs(V2DIR, exist_ok=False)
    with open(f"{V2DIR}/commands.txt", "x") as f:
        for c in md.COND7:
            for n in SEEDS[c]:
                f.write(f"{ROOT}/code/runargs_md.sh {V2DIR}/sims/{c}/run_{n} --run={n} --routing=trustq --priorityScale=0{CMDS[c]}\n")
    print("commands", sum(len(SEEDS[c]) for c in md.COND7))


def emulate(cfg, seed):
    sys.path.insert(0, f"{md.DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert cfg in md.COND7 and seed in SEEDS[cfg]
    path = f"{V2DIR}/opps/O1_{cfg}_run_{seed}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(f"{V2DIR}/sims/{cfg}/run_{seed}", seed, "O1", path); check_frozen()
    print("emulated", cfg, seed)


def extract():
    J = jobs(); assert all(os.path.exists(j[3]) for j in J)
    with Pool(6, initializer=md._init) as pool:
        a = pool.map(md.extract_one, J, chunksize=1)
    with Pool(6) as pool:
        b = pool.map(md.extract_dt_one, J, chunksize=1)
    print("extracted", len(a), "dt", len(b), "loaded", len(load_v2()))


def load_v2():
    out = []
    for c, n, rd, tab, part in jobs():
        net = md.pickle.load(open(f"{md.EXT}/V2_{c}_{n}.pkl", "rb"))
        net["dt"] = np.load(f"{ROOT}/out/ext_dt/V2_{c}_{n}.npy")
        assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
        out.append(net)
    return out


def _init(altq, tfth, wq):
    md.ALTQ.update(altq); md.TFTH.update(tfth); md.WQ.update(wq)


def setup():
    """E1-derived values exactly as in md2.evaluate (no trust filter): q tables, Khalil tau, robust-z references,
    ensemble, thresholds."""
    Q = md.qarrays(); tau = md.tau_pair(); md.ALTQ.update(md.alt_q_tables()); md.WQ.update(md.window_q())
    TH0 = md.thresholds(Q, tau); md.TFTH["s_IG_a5"] = TH0["s_IG_a5"]
    assert not md2.TF_ENS
    with Pool(6, initializer=_init, initargs=(dict(md.ALTQ), dict(md.TFTH), dict(md.WQ))) as pool:
        E = pool.map(md2.scores_job, [(n, "truthful", Q, tau) for n in md.load("E1")], chunksize=1)
    for m in sorted({m for R in E for v in R.values() for m in v}):
        v = np.array([r[m] for R in E for r in R.values() if m in r])
        med = float(np.median(v)); mad = float(np.median(np.abs(v - med))) * 1.4826
        md2.ZREF[m] = (med, mad if mad > 0 else float(np.std(v)) or 1.0)
    E = [md2.ensemble(R) for R in E]
    TH = {m: md.nr95([r[m] for R in E for r in R.values() if m in r]) for m in KEEP}
    return Q, tau, TH


def frozen_values(TH):
    return {"SHRINK_W": md2.SHRINK_W, "ZREF": {m: list(md2.ZREF[m]) for m in ("IGwf_a5", "g_CA_n2_k1")},
            "thresholds": {m: TH[m] for m in KEEP}}


def freeze_values():
    assert not os.path.exists(FROZEN_JSON)
    Q, tau, TH = setup()
    json.dump(frozen_values(TH), open(FROZEN_JSON, "x"), indent=1)
    print(json.dumps(frozen_values(TH), indent=1))


def score_all(nets, Q, tau):
    jobs_ = [(n, lie, Q, tau) for n in nets for lie in (md.LIE5 if n["cfg"] in ATT else ("truthful",))]
    with Pool(6, initializer=_init, initargs=(dict(md.ALTQ), dict(md.TFTH), dict(md.WQ))) as pool:
        out = pool.map(md2.scores_job, jobs_, chunksize=1)
    S = C.defaultdict(dict)
    for (n, lie, _, _), R in zip(jobs_, out):
        R = md2.ensemble(R)
        S[n["cfg"]][(n["seed"], lie)] = ({x: {m: s for m, s in v.items() if m in KEEP} for x, v in R.items()},
                                         set(n["active"]), set(n["mal"]), n["universe"])
    return S


def arrays(S, cfg, lie, m):
    seeds = sorted({s for (s, l) in S[cfg]}); P, N = [], []
    for s in seeds:
        V, act, mal, uni = S[cfg][(s, lie)]
        g = lambda x: V.get(x, {}).get(m, -np.inf)                       # noqa: E731
        P.append(np.array([g(x) for x in sorted(act)], float)); N.append(np.array([g(x) for x in uni if x not in mal], float))
    return P, N


def pooled(PN, ix):
    P, N = PN
    return md.auc(np.concatenate([P[i] for i in ix]), np.concatenate([N[i] for i in ix]))


def run(nets, B, B2, out_path, check):
    Q, tau, TH = setup()
    if check:
        F = json.load(open(FROZEN_JSON)); Nw = json.loads(json.dumps(frozen_values(TH)))
        assert json.dumps(F, sort_keys=True) == json.dumps(Nw, sort_keys=True), "frozen values changed"
    S = score_all(nets, Q, tau)
    rng = np.random.Generator(np.random.PCG64(20261128)); rng2 = np.random.Generator(np.random.PCG64(20261129))
    res = {"banner": "CCMF v2 validation evaluator", "B": B, "B2": B2, "thresholds": TH,
           "networks": {c: len({s for (s, l) in S[c]}) for c in S}}
    prim, sec, lies, det, clean = {}, {}, {}, {}, {}
    for cfg in [c for c in ATT if c in S]:
        nn = res["networks"][cfg]; full = np.arange(nn)
        A = {m: arrays(S, cfg, "truthful", m) for m in KEEP}
        a0 = {m: pooled(A[m], full) for m in KEEP}
        draws = [rng.choice(nn, size=nn, replace=True) for _ in range(B)]
        rp = {m: np.array([pooled(A[m], ix) for ix in draws]) for m in (V2M, V1M) + COMP}
        best0 = max(a0[m] for m in COMP); bestr = np.max(np.vstack([rp[m] for m in COMP]), axis=0)
        row = {"AUC_v2": a0[V2M], "AUC_v1": a0[V1M], "AUC_best_comp": best0, "best_comp": max(COMP, key=lambda m: a0[m]),
               "comp_AUCs": {m: a0[m] for m in COMP}}
        if cfg in H1C:
            d = rp[V2M] - bestr
            prim[f"H1|{cfg}"] = {**row, "delta": a0[V2M] - best0, "p_one_sided": float((1 + (d <= 0).sum()) / (B + 1)),
                                 "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}
        else:
            d = rp[V2M] - bestr + MARGIN
            prim[f"H2|{cfg}"] = {**row, "delta": a0[V2M] - best0, "margin": MARGIN,
                                 "p_one_sided": float((1 + (d <= 0).sum()) / (B + 1)),
                                 "ci95_delta": [float(np.percentile(d - MARGIN, 2.5)), float(np.percentile(d - MARGIN, 97.5))]}
            d3 = rp[V2M] - rp[V1M]
            prim[f"H3|{cfg}"] = {**row, "delta": a0[V2M] - a0[V1M], "p_one_sided": float((1 + (d3 <= 0).sum()) / (B + 1)),
                                 "ci95": [float(np.percentile(d3, 2.5)), float(np.percentile(d3, 97.5))]}
            ds = rp[V2M] - bestr
            sec[f"{cfg}|superiority_vs_best"] = {"delta": a0[V2M] - best0, "p_one_sided_unadjusted": float((1 + (ds <= 0).sum()) / (B + 1)),
                                                 "ci95": [float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))]}
        draws2 = [rng2.choice(nn, size=nn, replace=True) for _ in range(B2)]
        r2 = {m: np.array([pooled(A[m], ix) for ix in draws2]) for m in KEEP}
        for m in KEEP:
            if m != V2M:
                d = r2[V2M] - r2[m]
                sec[f"{cfg}|vs|{m}"] = {"AUC_v2": a0[V2M], "AUC_ref": a0[m], "delta": a0[V2M] - a0[m],
                                        "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]}
        for fam, (lg, lb) in {"worst": ("worst_G", "worst_B"), "camo": ("camo_G", "camo_B")}.items():
            ML = (V2M, V1M) + COMP
            AG = {m: arrays(S, cfg, lg, m) for m in ML}; AB = {m: arrays(S, cfg, lb, m) for m in ML}
            l0 = {m: min(pooled(AG[m], full), pooled(AB[m], full)) for m in ML}
            lr = {m: np.array([min(pooled(AG[m], ix), pooled(AB[m], ix)) for ix in draws2]) for m in ML}
            bl = np.max(np.vstack([lr[m] for m in COMP]), axis=0)
            for ref, dref, a_ref in (("best_comp", lr[V2M] - bl, max(l0[m] for m in COMP)), ("v1", lr[V2M] - lr[V1M], l0[V1M])):
                lies[f"{cfg}|{fam}|vs_{ref}"] = {"AUC_v2": l0[V2M], "AUC_ref": a_ref, "delta": l0[V2M] - a_ref,
                                                 "ci95": [float(np.percentile(dref, 2.5)), float(np.percentile(dref, 97.5))],
                                                 "per_method": l0}
        for m in KEEP:
            P, N = A[m]; act = sum(len(p) for p in P)
            dd = sum(int((p[np.isfinite(p)] > TH[m]).sum()) for p in P)
            fa = sum(int((n_[np.isfinite(n_)] > TH[m]).sum()) for n_ in N); hon = sum(int(np.isfinite(n_).sum()) for n_ in N)
            det[f"{cfg}|{m}"] = {"detected": dd, "active": act, "det_all": dd / act, "eligible_active": sum(int(np.isfinite(p).sum()) for p in P),
                                 "honest_FA": fa, "honest_eligible": hon, "FA": fa / hon if hon else None}
    order = sorted(prim, key=lambda k: prim[k]["p_one_sided"]); stop = False
    for i, k in enumerate(order):
        rej = (not stop) and prim[k]["p_one_sided"] <= 0.025 / (len(order) - i)
        stop = stop or not rej; prim[k]["holm_rejected"] = bool(rej)
    for cfg in [c for c in CLEAN if c in S]:
        nn = res["networks"][cfg]; dr = [rng2.choice(nn, size=nn, replace=True) for _ in range(B2)]
        for m in KEEP:
            _, N = arrays(S, cfg, "truthful", m)
            k = np.array([int((n_[np.isfinite(n_)] > TH[m]).sum()) for n_ in N]); h = np.array([int(np.isfinite(n_).sum()) for n_ in N])
            rates = k[h > 0] / h[h > 0]; bs = [k[ix].sum() / h[ix].sum() for ix in dr if h[ix].sum()]
            clean[f"{cfg}|{m}"] = {"FA": float(k.sum() / h.sum()), "honest_eligible": int(h.sum()),
                                   "ci95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                                   "net_max": float(rates.max()), "net_share_gt_0.05": float((rates > 0.05).mean())}
    res.update({"primary": prim, "secondary": sec, "lying": lies, "detection": det, "clean_FA": clean})
    json.dump(res, open(out_path, "x"), indent=1, default=float)
    print("written", out_path)


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "commands":
        commands()
    elif cmd == "emulate":
        emulate(sys.argv[2], int(sys.argv[3]))
    elif cmd == "extract":
        extract()
    elif cmd == "freeze-values":
        freeze_values()
    elif cmd == "dry":                                                  # code test on development part V (B small)
        os.makedirs(f"{ROOT}/out/dry", exist_ok=True)
        run(md.load("V"), 300, 100, f"{ROOT}/out/dry/dry2_V.json", check=False)
    elif cmd == "evaluate":
        os.makedirs(f"{V2DIR}/out", exist_ok=True)
        run(load_v2(), 10_000, 2_000, f"{V2DIR}/out/val2_results.json", check=True)
