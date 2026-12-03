#!/usr/bin/env python3
"""VALIDATION 3 runner and evaluator for CCMF v3 (v2 + two-round observer consistency filtering), implementing
../VALIDATION3_PLAN.md exactly. Commands: commands | emulate <cfg> <seed> | extract | freeze-values | dry | evaluate"""
import collections as C, json, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, md3, fv2                                                # noqa: E402

V3DIR = f"{ROOT}/val3"
ATT = md.ATT
SEEDS = {c: (range(531, 631) if c in ATT else range(531, 581)) for c in md.COND7}
V3M, V2M, V1M = "v3", "E_IGwf_CA2", "s_IG_a5"
COMP = ("g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1")
KEEP = (V3M, V2M, V1M) + COMP + ("R3", "CA-med")
CUT_FROZEN = 1.158972805242053
FROZEN_JSON = f"{ROOT}/VALIDATION3_FROZEN.json"
LFAM = {"worst": ("worst_G", "worst_B"), "camo": ("camo_G", "camo_B")}
CUT = {}


def jobs():
    return [(c, n, f"{V3DIR}/sims/{c}/run_{n}", f"{V3DIR}/opps/O1_{c}_run_{n}.csv", "V3") for c in md.COND7 for n in SEEDS[c]]


def commands():
    os.makedirs(V3DIR, exist_ok=False)
    with open(f"{V3DIR}/commands.txt", "x") as f:
        for c in md.COND7:
            for n in SEEDS[c]:
                f.write(f"{ROOT}/code/runargs_md.sh {V3DIR}/sims/{c}/run_{n} --run={n} --routing=trustq --priorityScale=0{fv2.CMDS[c]}\n")
    print("commands", sum(len(SEEDS[c]) for c in md.COND7))


def emulate(cfg, seed):
    sys.path.insert(0, f"{md.DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert cfg in md.COND7 and seed in SEEDS[cfg]
    path = f"{V3DIR}/opps/O1_{cfg}_run_{seed}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(f"{V3DIR}/sims/{cfg}/run_{seed}", seed, "O1", path); check_frozen()
    print("emulated", cfg, seed)


def extract():
    J = jobs(); assert all(os.path.exists(j[3]) for j in J)
    with Pool(6, initializer=md._init) as pool:
        a = pool.map(md.extract_one, J, chunksize=1)
    with Pool(6) as pool:
        b = pool.map(md.extract_dt_one, J, chunksize=1)
    print("extracted", len(a), "dt", len(b), "loaded", len(load_v3()))


def load_v3():
    out = []
    for c, n, rd, tab, part in jobs():
        net = md.pickle.load(open(f"{md.EXT}/V3_{c}_{n}.pkl", "rb"))
        net["dt"] = np.load(f"{ROOT}/out/ext_dt/V3_{c}_{n}.npy")
        assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
        out.append(net)
    return out


def v3_nodes(IG, CA, cut):
    D = md3.deviation(IG, CA)
    ex1 = {o for o, d in D.items() if d > cut}
    D2 = md3.deviation({k: v for k, v in IG.items() if k[0] not in ex1}, {k: v for k, v in CA.items() if k[0] not in ex1})
    ex2 = ex1 | {o for o, d in D2.items() if d > cut}
    return md3.nodes(IG, CA, ex2)[0], len(ex2), len({k[0] for k in IG} | {k[0] for k in CA})


def job(args):
    net, lie, Q, tau = args
    R = md2.ensemble(md2.scores_job((net, lie, Q, tau)))
    IG, CA = md3.pair_level(net, lie, Q)
    v2n = md3.nodes(IG, CA)[0]
    gap = max([abs(v2n[x] - R[x]["E_IGwf_CA2"]) for x in v2n if "E_IGwf_CA2" in R.get(x, {})] or [0.0])
    v3n, nex, nobs = v3_nodes(IG, CA, CUT["cut"])
    out = {x: {m: v[m] for m in KEEP if m in v} for x, v in R.items()}
    for x, s in v3n.items():
        out.setdefault(x, {})[V3M] = s
    return out, gap, nex, nobs, md3.deviation(IG, CA)


def _init(altq, tfth, wq, zref, cut):
    md.ALTQ.update(altq); md.TFTH.update(tfth); md.WQ.update(wq); md2.ZREF.update(zref); CUT.update(cut)


def setup():
    Q, tau, TH = fv2.setup()
    init = (dict(md.ALTQ), dict(md.TFTH), dict(md.WQ), dict(md2.ZREF))
    e1 = md.load("E1")
    with Pool(6, initializer=_init, initargs=init + ({"cut": CUT_FROZEN},)) as pool:
        E = pool.map(job, [(n, "truthful", Q, tau) for n in e1], chunksize=1)
    Dall = np.array([d for r in E for d in r[4].values()])
    cut = float(np.percentile(Dall, 90))
    assert cut == CUT_FROZEN, (cut, CUT_FROZEN)                          # the development cut-off reproduces exactly
    THv = dict(TH); THv[V3M] = md.nr95([v[V3M] for r in E for v in r[0].values() if V3M in v])
    return Q, tau, THv, init


def frozen_values(TH):
    return {"SHRINK_W": md2.SHRINK_W, "ZREF": {m: list(md2.ZREF[m]) for m in ("IGwf_a5", "g_CA_n2_k1")},
            "cut": CUT_FROZEN, "thresholds": {m: TH[m] for m in KEEP}}


def freeze_values():
    assert not os.path.exists(FROZEN_JSON)
    Q, tau, TH, _ = setup()
    json.dump(frozen_values(TH), open(FROZEN_JSON, "x"), indent=1)
    print(json.dumps(frozen_values(TH), indent=1))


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
    Q, tau, TH, init = setup()
    if check:
        F = json.load(open(FROZEN_JSON)); Nw = json.loads(json.dumps(frozen_values(TH)))
        assert json.dumps(F, sort_keys=True) == json.dumps(Nw, sort_keys=True), "frozen values changed"
    J = [(n, lie, Q, tau) for n in nets for lie in (md.LIE5 if n["cfg"] in ATT else ("truthful",))]
    with Pool(6, initializer=_init, initargs=init + ({"cut": CUT_FROZEN},)) as pool:
        out = pool.map(job, J, chunksize=1)
    S = C.defaultdict(dict); gap = 0.0; setaside = C.defaultdict(lambda: [0, 0])
    for (n, lie, _, _), (R, g, nex, nobs, _) in zip(J, out):
        gap = max(gap, g); S[n["cfg"]][(n["seed"], lie)] = (R, set(n["active"]), set(n["mal"]), n["universe"])
        setaside[f"{n['cfg']}|{lie}"][0] += nex; setaside[f"{n['cfg']}|{lie}"][1] += nobs
    rng = np.random.Generator(np.random.PCG64(20261228)); rng2 = np.random.Generator(np.random.PCG64(20261229))
    res = {"banner": "CCMF v3 validation evaluator", "B": B, "B2": B2, "thresholds": {m: TH[m] for m in KEEP},
           "max_v2_reproduction_gap": gap, "set_aside_share": {k: v[0] / v[1] for k, v in setaside.items() if v[1]},
           "networks": {c: len({s for (s, l) in S[c]}) for c in S}}
    prim, sec, det = {}, {}, {}
    for cfg in [c for c in ATT if c in S]:
        nn = res["networks"][cfg]; full = np.arange(nn)
        draws = [rng.choice(nn, size=nn, replace=True) for _ in range(B)]
        for fam, (lg, lb) in LFAM.items():
            ML = (V3M,) + COMP
            AG = {m: arrays(S, cfg, lg, m) for m in ML}; AB = {m: arrays(S, cfg, lb, m) for m in ML}
            l0 = {m: min(pooled(AG[m], full), pooled(AB[m], full)) for m in ML}
            lr = {m: np.array([min(pooled(AG[m], ix), pooled(AB[m], ix)) for ix in draws]) for m in ML}
            best = np.max(np.vstack([lr[m] for m in COMP]), axis=0); d = lr[V3M] - best; b0 = max(l0[m] for m in COMP)
            tag = ("W" if fam == "worst" else "K") + f"|{cfg}"
            margin = 0.01 if (fam == "camo" and cfg == "AF30") else 0.0
            prim[tag] = {"family": fam, "AUC_v3": l0[V3M], "AUC_best_comp": b0, "best_comp": max(COMP, key=lambda m: l0[m]),
                         "AUCs": l0, "delta": l0[V3M] - b0, "margin": margin,
                         "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
                         "p_one_sided": float((1 + ((d + margin) <= 0).sum()) / (B + 1))}
            if margin:
                sec[f"{cfg}|camo|superiority"] = {"delta": l0[V3M] - b0, "p_one_sided_unadjusted": float((1 + (d <= 0).sum()) / (B + 1))}
            v2g, v2b = arrays(S, cfg, lg, V2M), arrays(S, cfg, lb, V2M)
            v20 = min(pooled(v2g, full), pooled(v2b, full))
            sec[f"{cfg}|{fam}|v3_vs_v2"] = {"AUC_v3": l0[V3M], "AUC_v2": v20, "delta": l0[V3M] - v20}
        A = {m: arrays(S, cfg, "truthful", m) for m in KEEP}; a0 = {m: pooled(A[m], full) for m in KEEP}
        rt = {m: np.array([pooled(A[m], ix) for ix in draws]) for m in (V3M, V2M) + COMP}
        d = rt[V3M] - rt[V2M]
        prim[f"T|{cfg}"] = {"family": "truthful_vs_v2", "AUC_v3": a0[V3M], "AUC_v2": a0[V2M], "delta": a0[V3M] - a0[V2M], "margin": 0.005,
                            "ci95": [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))],
                            "p_one_sided": float((1 + ((d + 0.005) <= 0).sum()) / (B + 1))}
        best = np.max(np.vstack([rt[m] for m in COMP]), axis=0); ds = rt[V3M] - best
        sec[f"{cfg}|truthful|superiority_vs_best"] = {"AUC_v3": a0[V3M], "AUC_best": max(a0[m] for m in COMP), "AUCs": a0,
                                                      "delta": a0[V3M] - max(a0[m] for m in COMP),
                                                      "ci95": [float(np.percentile(ds, 2.5)), float(np.percentile(ds, 97.5))],
                                                      "p_one_sided_unadjusted": float((1 + (ds <= 0).sum()) / (B + 1))}
        for m in KEEP:
            P, N = A[m]; act = sum(len(p) for p in P)
            dd = sum(int((p[np.isfinite(p)] > TH[m]).sum()) for p in P)
            fa = sum(int((n_[np.isfinite(n_)] > TH[m]).sum()) for n_ in N); hon = sum(int(np.isfinite(n_).sum()) for n_ in N)
            det[f"{cfg}|{m}"] = {"detected": dd, "active": act, "det_all": dd / act, "honest_FA": fa, "honest": hon, "FA": fa / hon if hon else None}
    for cfg in [c for c in ("CL03", "CL06") if c in S]:
        for m in KEEP:
            _, N = arrays(S, cfg, "truthful", m)
            k = sum(int((n_[np.isfinite(n_)] > TH[m]).sum()) for n_ in N); h = sum(int(np.isfinite(n_).sum()) for n_ in N)
            det[f"{cfg}|{m}"] = {"honest_FA": k, "honest": h, "FA": k / h}
    order = sorted(prim, key=lambda k: prim[k]["p_one_sided"]); stop = False
    for i, k in enumerate(order):
        rej = (not stop) and prim[k]["p_one_sided"] <= 0.025 / (len(order) - i)
        stop = stop or not rej; prim[k]["holm_rejected"] = bool(rej)
    res.update({"primary": prim, "secondary": sec, "detection_FA": det})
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
    elif cmd == "dry":                                                  # code test on development part V2 (B small)
        os.makedirs(f"{ROOT}/out/dry", exist_ok=True)
        run(fv2.load_v2(), 200, 100, f"{ROOT}/out/dry/dry3_V2.json", check=False)
    elif cmd == "evaluate":
        os.makedirs(f"{V3DIR}/out", exist_ok=True)
        run(load_v3(), 10_000, 2_000, f"{V3DIR}/out/val3_results.json", check=True)
