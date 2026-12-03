#!/usr/bin/env python3
"""VALIDATION 4 runner and evaluator for CCMF v4 (v3 with majority-corroborated silences), implementing
../VALIDATION4_PLAN.md exactly. Commands: commands | emulate <cfg> <seed> | extract | freeze-values | dry | evaluate"""
import collections as C, json, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, md3, md4, md5, md6, fv2, fv3, scen                      # noqa: E402  (md5 installs the vouch model)

V4DIR = f"{ROOT}/val4"
ATT = md.ATT; NATT = ("NOISE_S75", "NOISE_S30")
SEEDS = {c: (range(631, 731) if c in ATT else range(631, 681)) for c in md.COND7}
SEEDS.update({"NOISE_S75": range(731, 831), "NOISE_S30": range(731, 831), "NOISE_CL03": range(731, 801)})
COMM = range(781, 801)                                                   # commissioning networks (NOISE_CL03)
NOPT = " --ns3::AquaSimPhyCmn::NoiseMissProb=0.07 --ns3::AquaSimPhyCmn::NoiseCrcProb=0.07"
NAOPT = {"NOISE_CL03": "", "NOISE_S75": " --attackerFraction=0.2 --dropProbability=0.75",
         "NOISE_S30": " --attackerFraction=0.2 --dropProbability=0.3"}
V4M, V3M, V2M = "v4", "v3", "E_IGwf_CA2"
COMP = ("g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1")
KEEP = (V4M, V3M, V2M) + COMP + ("R3", "CA-med")
ML = (V4M, V3M, V2M) + COMP
LFAM = {"W": ("worst_G", "worst_B"), "K": ("camo_G", "camo_B"), "V": ("vouch_G", "vouch_B")}
NONINF = {("T", "AF30"), ("V", "AF30")}                                  # development margin below 0.01
KMIN = 2
CUT = fv3.CUT_FROZEN
BOOT_SEED = 20261230
FROZEN_JSON = f"{ROOT}/VALIDATION4_FROZEN.json"


def jobs():
    return [(c, n, f"{V4DIR}/sims/{c}/run_{n}", f"{V4DIR}/opps/O1_{c}_run_{n}.csv", "V4") for c in SEEDS for n in SEEDS[c]]


def commands():
    import fsc
    assert NOPT == fsc.SOPT["NOISE"] and all(NAOPT[f"NOISE_{a}"] == fsc.AOPT[a] for a in ("CL03", "S75", "S30"))
    os.makedirs(V4DIR, exist_ok=False)
    with open(f"{V4DIR}/commands.txt", "x") as f:
        for c, n, rd, tab, part in jobs():
            if c.startswith("NOISE"):
                f.write(f"{ROOT}/code/runargs_sc2.sh {rd} --run={n} --routing=trustq --priorityScale=0{NAOPT[c]}{NOPT}\n")
            else:
                f.write(f"{ROOT}/code/runargs_md.sh {rd} --run={n} --routing=trustq --priorityScale=0{fv2.CMDS[c]}\n")
    print("commands", len(jobs()))


def emulate(cfg, seed):
    sys.path.insert(0, f"{md.DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert cfg in SEEDS and seed in SEEDS[cfg]
    path = f"{V4DIR}/opps/O1_{cfg}_run_{seed}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(f"{V4DIR}/sims/{cfg}/run_{seed}", seed, "O1", path); check_frozen()
    print("emulated", cfg, seed)


def extract():
    J = jobs(); assert all(os.path.exists(j[3]) for j in J)
    with Pool(6, initializer=md._init) as pool:
        a = pool.map(md.extract_one, J, chunksize=1)
    with Pool(6) as pool:
        b = pool.map(md.extract_dt_one, J, chunksize=1)
    with Pool(6) as pool:
        c = pool.map(md4.extract_sp_one, J, chunksize=4)
    print("extracted", len(a), "dt", len(b), "sp", len(c), "loaded", len(load_v4()))


def load_v4():
    out = []
    for c, n, rd, tab, part in jobs():
        net = md.pickle.load(open(f"{md.EXT}/V4_{c}_{n}.pkl", "rb"))
        net["dt"] = np.load(f"{ROOT}/out/ext_dt/V4_{c}_{n}.npy")
        assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
        assert net["cfg"] == c and net["seed"] == n
        out.append((net, "V4"))
    return out


def _init(altq, tfth, wq, zref):
    md.ALTQ.update(altq); md.TFTH.update(tfth); md.WQ.update(wq); md2.ZREF.update(zref)


def job(args):
    net, part, lie, Q, tau = args
    R = md2.ensemble(md2.scores_job((net, lie, Q, tau)))
    bad, y = md.lie_rows(net, lie)
    IG, CA = md3.pair_level(net, lie, Q)                                  # v3's evidence, exactly as validated
    IGr, CAr = md4.pair_level_rows(net, bad, y, np.ones(len(y), bool), Q)
    assert IG.keys() == IGr.keys() and CA.keys() == CAr.keys()
    assert max([abs(IG[k] - IGr[k]) for k in IG] + [abs(CA[k] - CAr[k]) for k in CA] + [0.0]) < 1e-12
    v3n, nex, nobs = fv3.v3_nodes(IG, CA, CUT)
    ex2 = md5.set_aside(IG, CA)
    assert md3.nodes(IG, CA, ex2)[0] == v3n and len(ex2) == nex
    out = {x: {m: v[m] for m in KEEP if m in v} for x, v in R.items()}
    if lie.startswith("vouch"):                                          # frozen-code baseline cannot face this model
        for v in out.values():
            v.pop("R3", None)
    for x, s in v3n.items():
        out.setdefault(x, {})[V3M] = s
    z = md4.load_sp(net, part)
    mal = set(net["mal"]); liars = mal if lie != "truthful" else set()
    y2, keep = md6.corroborate_m(z, y, bad, set(net["o"].tolist()) - ex2, liars, KMIN)
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    for x, s in md3.nodes(IG2, CA2, ex2)[0].items():
        out.setdefault(x, {})[V4M] = s
    ins = np.isin(net["x"], list(mal)) if mal else np.zeros(len(y), bool)
    hob = ~np.isin(net["o"], list(mal)) if mal else np.ones(len(y), bool)
    rel = y & ~y2
    st_ = {"silent": int(y.sum()), "relabelled": int(rel.sum()), "not_scored": int((~keep).sum()),
           "honest_obs_silent_about_insiders": int((y & ins & hob).sum()),
           "honest_obs_silent_about_insiders_relabelled": int((rel & ins & hob).sum()), "set_aside": nex, "observers": nobs}
    return out, st_


def setup():
    with Pool(6) as pool:                                                # corroboration data of the clean E1 networks (made once)
        pool.map(md4.extract_sp_one, md.jobs("E1"), chunksize=1)
    Q, tau, TH, init = fv3.setup()                                       # frozen E1 values; asserts the v3 cut-off
    with Pool(6, initializer=_init, initargs=init) as pool:
        E = pool.map(job, [(n, "E1", "truthful", Q, tau) for n in md.load("E1")], chunksize=1)
    TH = dict(TH); TH[V4M] = md.nr95([v[V4M] for r, _ in E for v in r.values() if V4M in v])
    return Q, tau, TH, init


def frozen_values(TH):
    return {"SHRINK_W": md2.SHRINK_W, "ZREF": {m: list(md2.ZREF[m]) for m in ("IGwf_a5", "g_CA_n2_k1")}, "cut": CUT,
            "kmin": KMIN, "bootstrap_seed": BOOT_SEED, "noninferiority_cells": sorted(f"{a}|{b}" for a, b in NONINF),
            "thresholds": {m: TH[m] for m in KEEP}}


def freeze_values():
    assert not os.path.exists(FROZEN_JSON)
    Q, tau, TH, _ = setup()
    F3 = json.load(open(fv3.FROZEN_JSON))["thresholds"]
    assert all(TH[m] == F3[m] for m in F3), "validation-3 thresholds not reproduced"
    json.dump(frozen_values(TH), open(FROZEN_JSON, "x"), indent=1)
    print(json.dumps(frozen_values(TH), indent=1))


def arrays(S, cfg, lie, m, seeds):
    P, N = [], []
    for s in seeds:
        V, act, mal, uni = S[cfg][(s, lie)]
        g = lambda x: V.get(x, {}).get(m, -np.inf)                       # noqa: E731
        P.append(np.array([g(x) for x in sorted(act)], float)); N.append(np.array([g(x) for x in uni if x not in mal], float))
    return P, N


def pooled(PN, ix):
    P, N = PN
    return md.auc(np.concatenate([P[i] for i in ix]), np.concatenate([N[i] for i in ix]))


def ci(d):
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def run(nets, comm, B, out_path, check):
    Q, tau, TH, init = setup()
    if check:
        F = json.load(open(FROZEN_JSON)); Nw = json.loads(json.dumps(frozen_values(TH)))
        assert json.dumps(F, sort_keys=True) == json.dumps(Nw, sort_keys=True), "frozen values changed"
    J = [(n, p, lie, Q, tau) for n, p in nets for lie in (md5.LIES if n["cfg"] in ATT else ("truthful",))]
    with Pool(6, initializer=_init, initargs=init) as pool:
        out = pool.map(job, J, chunksize=1)
    S = C.defaultdict(dict); ST = C.defaultdict(C.Counter)
    for (n, p, lie, _, _), (R, st_) in zip(J, out):
        S[n["cfg"]][(n["seed"], lie)] = (R, set(n["active"]), set(n["mal"]), n["universe"])
        ST[f"{n['cfg']}|{lie}"].update(st_)
    THc = {}                                                             # noisy channel: commissioning thresholds
    SN = S.get("NOISE_CL03", {})
    for m in KEEP:
        v = [s for sd in comm if (sd, "truthful") in SN
             for s in [vv.get(m) for vv in SN[(sd, "truthful")][0].values()] if s is not None]
        THc[m] = md.nr95(v) if v else None
    res = {"banner": "CCMF v4 validation evaluator", "B": B, "thresholds_E1": {m: TH[m] for m in KEEP},
           "thresholds_commissioning": THc, "networks": {c: len({s for (s, l) in S[c]}) for c in S},
           "corroboration": {k: dict(v) for k, v in ST.items()}}
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED))
    prim, sec, det = {}, {}, {}
    for cfg in [c for c in ATT + NATT if c in S]:
        seeds = sorted({s for (s, l) in S[cfg]}); nn = len(seeds); full = np.arange(nn)
        draws = [rng.choice(nn, size=nn, replace=True) for _ in range(B)]
        fams = [("T", ("truthful", "truthful"))] + ([(t, LFAM[t]) for t in ("W", "K", "V")] if cfg in ATT else [])
        for tag, (lg, lb) in fams:
            AG = {m: arrays(S, cfg, lg, m, seeds) for m in ML}
            AB = AG if lb == lg else {m: arrays(S, cfg, lb, m, seeds) for m in ML}
            if lb == lg:
                l0 = {m: pooled(AG[m], full) for m in ML}
                lr = {m: np.array([pooled(AG[m], ix) for ix in draws]) for m in ML}
            else:
                l0 = {m: min(pooled(AG[m], full), pooled(AB[m], full)) for m in ML}
                lr = {m: np.array([min(pooled(AG[m], ix), pooled(AB[m], ix)) for ix in draws]) for m in ML}
            best = np.max(np.vstack([lr[m] for m in COMP]), axis=0); d = lr[V4M] - best; b0 = max(l0[m] for m in COMP)
            margin = 0.01 if (tag, cfg) in NONINF else 0.0
            key = f"{tag}|{cfg}"
            prim[key] = {"family": tag, "AUC_v4": l0[V4M], "AUC_best_comp": b0, "best_comp": max(COMP, key=lambda m: l0[m]),
                         "AUCs": l0, "delta": l0[V4M] - b0, "margin": margin, "ci95": ci(d),
                         "p_one_sided": float((1 + ((d + margin) <= 0).sum()) / (B + 1))}
            if margin:
                sec[f"{key}|superiority"] = {"delta": l0[V4M] - b0, "ci95": ci(d), "p_one_sided_unadjusted": float((1 + (d <= 0).sum()) / (B + 1))}
            for ref in (V3M, V2M):
                dr = lr[V4M] - lr[ref]
                sec[f"{key}|v4_vs_{ref}"] = {"AUC_v4": l0[V4M], "AUC_ref": l0[ref], "delta": l0[V4M] - l0[ref], "ci95": ci(dr)}
    for cfg in [c for c in ATT + NATT if c in S]:                       # detection at the thresholds (truthful)
        th = THc if cfg in NATT else TH
        seeds = sorted({s for (s, l) in S[cfg]})
        for m in KEEP:
            if th.get(m) is None:
                continue
            P, N = arrays(S, cfg, "truthful", m, seeds); act = sum(len(p) for p in P)
            dd = sum(int((p[np.isfinite(p)] > th[m]).sum()) for p in P)
            fa = sum(int((n_[np.isfinite(n_)] > th[m]).sum()) for n_ in N); hon = sum(int(np.isfinite(n_).sum()) for n_ in N)
            det[f"{cfg}|{m}"] = {"detected": dd, "active": act, "det_all": dd / act, "honest_FA": fa, "honest": hon, "FA": fa / hon if hon else None}
    for cfg, th, seeds in [(c, TH, None) for c in ("CL03", "CL06")] + [("NOISE_CL03", THc, sorted({s for (s, l) in SN} - set(comm)))]:
        if cfg not in S:
            continue
        seeds = seeds if seeds is not None else sorted({s for (s, l) in S[cfg]})
        for m in KEEP:
            if th.get(m) is None:
                continue
            _, N = arrays(S, cfg, "truthful", m, seeds)
            k = sum(int((n_[np.isfinite(n_)] > th[m]).sum()) for n_ in N); h = sum(int(np.isfinite(n_).sum()) for n_ in N)
            det[f"{cfg}|{m}"] = {"honest_FA": k, "honest": h, "FA": k / h if h else None}
    order = sorted(prim, key=lambda k: prim[k]["p_one_sided"]); stop = False
    for i, k in enumerate(order):
        rej = (not stop) and prim[k]["p_one_sided"] <= 0.025 / (len(order) - i)
        stop = stop or not rej; prim[k]["holm_rejected"] = bool(rej)
    noise_ok = all(prim.get(f"T|{c}", {}).get("holm_rejected", False) for c in NATT)
    std = [sec[f"{t}|{c}|v4_vs_v3"]["delta"] for t in ("T", "W", "K", "V") for c in ATT if f"{t}|{c}|v4_vs_v3" in sec]
    res["decision"] = {"noise_T_supported": noise_ok, "min_v4_minus_v3_standard": min(std) if std else None,
                       "v4_replaces_v3": bool(noise_ok and std and min(std) >= -0.01)}
    res.update({"primary": prim, "secondary": sec, "detection_FA": det})
    json.dump(res, open(out_path, "x"), indent=1, default=float)
    print("written", out_path)


def dry_nets():
    nets = [(n, "V2") for n in fv2.load_v2()]
    for n in scen.load("scen_test"):
        if n["scen"] == "NOISE":
            n["cfg"] = f"NOISE_{n['att']}"; nets.append((n, "SCEN_TEST"))
    return nets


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
    elif cmd == "dry":                                                  # code test on development data (V2 + scenario-test NOISE), B small
        os.makedirs(f"{ROOT}/out/dry", exist_ok=True)
        run(dry_nets(), range(511, 531), 200, f"{ROOT}/out/dry/dry4_V2_NOISE.json", check=False)
    elif cmd == "evaluate":
        os.makedirs(f"{V4DIR}/out", exist_ok=True)
        run(load_v4(), COMM, 10_000, f"{V4DIR}/out/val4_results.json", check=True)
