#!/usr/bin/env python3
"""VALIDATION 5 runner and evaluator: targeted confirmatory replication for CCMF v4 (v4 exactly as frozen for
validation 4: fv4.job, fv4.setup, VALIDATION4_FROZEN.json), implementing ../VALIDATION5_PLAN.md exactly.
Commands: commands | emulate <cfg> <seed> | extract | dry | evaluate"""
import collections as C, json, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md4, md5, fv2, fv4                                            # noqa: E402  (md5 installs the vouch model)

V5DIR = f"{ROOT}/val5"
SEEDS = {"S75": range(831, 1231), "AF30": range(831, 1231)}
V4M, V3M, COMP = fv4.V4M, fv4.V3M, fv4.COMP
ML = (V4M, V3M) + COMP
FAMS = {"T": ("truthful", "truthful"), "W": ("worst_G", "worst_B"), "K": ("camo_G", "camo_B"), "V": ("vouch_G", "vouch_B")}
CELLS = {("K", "S75"): "superiority", ("K", "AF30"): "superiority", ("V", "S75"): "superiority",
         ("T", "S75"): "non-inferiority", ("T", "AF30"): "non-inferiority", ("V", "AF30"): "non-inferiority"}
MARGIN = 0.01
BOOT_SEED = 20261231


def jobs():
    return [(c, n, f"{V5DIR}/sims/{c}/run_{n}", f"{V5DIR}/opps/O1_{c}_run_{n}.csv", "V5") for c in SEEDS for n in SEEDS[c]]


def commands():
    os.makedirs(V5DIR, exist_ok=False)
    with open(f"{V5DIR}/commands.txt", "x") as f:
        for c, n, rd, tab, part in jobs():
            f.write(f"{ROOT}/code/runargs_md.sh {rd} --run={n} --routing=trustq --priorityScale=0{fv2.CMDS[c]}\n")
    print("commands", len(jobs()))


def emulate(cfg, seed):
    sys.path.insert(0, f"{md.DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert cfg in SEEDS and seed in SEEDS[cfg]
    path = f"{V5DIR}/opps/O1_{cfg}_run_{seed}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(f"{V5DIR}/sims/{cfg}/run_{seed}", seed, "O1", path); check_frozen()
    print("emulated", cfg, seed)


def extract():
    J = jobs(); assert all(os.path.exists(j[3]) for j in J)
    with Pool(6, initializer=md._init) as pool:
        a = pool.map(md.extract_one, J, chunksize=1)
    with Pool(6) as pool:
        b = pool.map(md.extract_dt_one, J, chunksize=1)
    with Pool(6) as pool:
        c = pool.map(md4.extract_sp_one, J, chunksize=4)
    print("extracted", len(a), "dt", len(b), "sp", len(c), "loaded", len(load_v5()))


def load_v5():
    out = []
    for c, n, rd, tab, part in jobs():
        net = md.pickle.load(open(f"{md.EXT}/V5_{c}_{n}.pkl", "rb"))
        net["dt"] = np.load(f"{ROOT}/out/ext_dt/V5_{c}_{n}.npy")
        assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
        assert net["cfg"] == c and net["seed"] == n
        out.append((net, "V5"))
    return out


def run(nets, B, out_path, check):
    Q, tau, TH, init = fv4.setup()
    if check:
        F = json.load(open(fv4.FROZEN_JSON)); Nw = json.loads(json.dumps(fv4.frozen_values(TH)))
        assert json.dumps(F, sort_keys=True) == json.dumps(Nw, sort_keys=True), "frozen values changed"
    J = [(n, p, lie, Q, tau) for n, p in nets for lie in md5.LIES]
    with Pool(6, initializer=fv4._init, initargs=init) as pool:
        out = pool.map(fv4.job, J, chunksize=1)
    S = C.defaultdict(dict); ST = C.defaultdict(C.Counter)
    for (n, p, lie, _, _), (R, st_) in zip(J, out):
        S[n["cfg"]][(n["seed"], lie)] = (R, set(n["active"]), set(n["mal"]), n["universe"])
        ST[f"{n['cfg']}|{lie}"].update(st_)
    res = {"banner": "CCMF v4 confirmatory replication (validation 5)", "B": B, "thresholds_E1": {m: TH[m] for m in fv4.KEEP},
           "networks": {c: len({s for (s, l) in S[c]}) for c in S}, "corroboration": {k: dict(v) for k, v in ST.items()}}
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED))
    prim, sec, det, ceil = {}, {}, {}, {}
    for cfg in [c for c in SEEDS if c in S]:
        seeds = sorted({s for (s, l) in S[cfg]}); nn = len(seeds); full = np.arange(nn)
        draws = [rng.choice(nn, size=nn, replace=True) for _ in range(B)]
        for fam, (lg, lb) in FAMS.items():
            AG = {m: fv4.arrays(S, cfg, lg, m, seeds) for m in ML}
            AB = AG if lb == lg else {m: fv4.arrays(S, cfg, lb, m, seeds) for m in ML}
            if lb == lg:
                l0 = {m: fv4.pooled(AG[m], full) for m in ML}
                lr = {m: np.array([fv4.pooled(AG[m], ix) for ix in draws]) for m in ML}
            else:
                l0 = {m: min(fv4.pooled(AG[m], full), fv4.pooled(AB[m], full)) for m in ML}
                lr = {m: np.array([min(fv4.pooled(AG[m], ix), fv4.pooled(AB[m], ix)) for ix in draws]) for m in ML}
            best = np.max(np.vstack([lr[m] for m in COMP]), axis=0); d = lr[V4M] - best; b0 = max(l0[m] for m in COMP)
            e = {"family": fam, "AUC_v4": l0[V4M], "AUC_best_comp": b0, "best_comp": max(COMP, key=lambda m: l0[m]), "AUCs": l0,
                 "delta": l0[V4M] - b0, "ci95": fv4.ci(d), "p_superiority": float((1 + (d <= 0).sum()) / (B + 1)),
                 "p_noninferiority": float((1 + ((d + MARGIN) <= 0).sum()) / (B + 1))}
            kind = CELLS.get((fam, cfg))
            if kind:
                e["kind"] = kind; e["p_primary"] = e["p_superiority"] if kind == "superiority" else e["p_noninferiority"]
                prim[f"{fam}|{cfg}"] = e
            else:
                sec[f"{fam}|{cfg}"] = e
            dr = lr[V4M] - lr[V3M]
            sec[f"{fam}|{cfg}|v4_vs_v3"] = {"AUC_v4": l0[V4M], "AUC_ref": l0[V3M], "delta": l0[V4M] - l0[V3M], "ci95": fv4.ci(dr)}
        for m in fv4.KEEP:                                               # detection at the frozen E1 thresholds (truthful)
            P, N = fv4.arrays(S, cfg, "truthful", m, seeds); act = sum(len(p) for p in P)
            dd = sum(int((p[np.isfinite(p)] > TH[m]).sum()) for p in P)
            fa = sum(int((n_[np.isfinite(n_)] > TH[m]).sum()) for n_ in N); hon = sum(int(np.isfinite(n_).sum()) for n_ in N)
            det[f"{cfg}|{m}"] = {"detected": dd, "active": act, "det_all": dd / act, "honest_FA": fa, "honest": hon, "FA": fa / hon if hon else None}
        for m in ML:                                                     # coverage ceiling (descriptive, truthful)
            P, N = fv4.arrays(S, cfg, "truthful", m, seeds); P, N = np.concatenate(P), np.concatenate(N)
            pj, hj = float(np.isfinite(P).mean()), float(np.isfinite(N).mean()); a = md.auc(P, N); cl = pj + 0.5 * (1 - pj) * (1 - hj)
            ceil[f"{cfg}|{m}"] = {"AUC": a, "judged_droppers": pj, "judged_honest": hj, "ceiling": cl, "gap": cl - a}
    order = sorted(prim, key=lambda k: prim[k]["p_primary"]); stop = False
    for i, k in enumerate(order):
        lvl = 0.025 / (len(order) - i)
        rej = (not stop) and prim[k]["p_primary"] <= lvl
        stop = stop or not rej
        prim[k]["holm_level"] = lvl; prim[k]["holm_rejected"] = bool(rej)
        if prim[k]["kind"] == "non-inferiority":                         # fixed sequence: superiority at the same level
            prim[k]["superiority_rejected"] = bool(rej and prim[k]["p_superiority"] <= lvl)
    res.update({"primary": prim, "secondary": sec, "detection_FA": det, "ceiling": ceil})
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
    elif cmd == "dry":                                                  # code test on development part V2 (S75, AF30), B small
        os.makedirs(f"{ROOT}/out/dry", exist_ok=True)
        run([(n, "V2") for n in fv2.load_v2() if n["cfg"] in SEEDS], 200, f"{ROOT}/out/dry/dry5_V2.json", check=False)
    elif cmd == "evaluate":
        os.makedirs(f"{V5DIR}/out", exist_ok=True)
        run(load_v5(), 10_000, f"{V5DIR}/out/val5_results.json", check=True)
