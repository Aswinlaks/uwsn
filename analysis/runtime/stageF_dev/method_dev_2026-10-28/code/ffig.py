#!/usr/bin/env python3
"""Comparison-figure study (EAQTE-style graphs) for the frozen CCMF v4, implementing ../FIGSTUDY_PLAN.md exactly.
Commands: selftest | commands <batch> | emulate <cfg> <seed> | extract <batch> | freeze-values | dry | evaluate"""
import collections as C, json, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, md3, md4, md5, md6, fv3, fv4                             # noqa: E402  (md5 installs the vouch model)

FDIR = f"{ROOT}/figstudy"
SEEDS = range(1301, 1401)
STD = " --attackerFraction=0.2 --dropProbability=0.75"
CFG = {"F_BASE": ("md", STD),
       "F_AF10": ("md", " --attackerFraction=0.1 --dropProbability=0.75"),
       "F_AF30": ("md", " --attackerFraction=0.3 --dropProbability=0.75"),
       "F_AF40": ("md", " --attackerFraction=0.4 --dropProbability=0.75"),
       "F_P25": ("md", " --attackerFraction=0.2 --dropProbability=0.25"),
       "F_P50": ("md", " --attackerFraction=0.2 --dropProbability=0.5"),
       "F_P100": ("md", " --attackerFraction=0.2 --dropProbability=1.0"),
       "F_V015": ("md", STD + " --ns3::McmMobilityModel::VelocityScale=0.15"),
       "F_V06": ("md", STD + " --ns3::McmMobilityModel::VelocityScale=0.6"),
       "F_V12": ("md", STD + " --ns3::McmMobilityModel::VelocityScale=1.2"),
       "F_N70": ("sc2", STD + " --numNodes=70"),
       "F_N140": ("sc2", STD + " --numNodes=140")}
BATCH = {1: ("F_BASE", "F_AF10", "F_AF30", "F_AF40"), 2: ("F_P25", "F_P50", "F_P100", "F_V015"),
         3: ("F_V06", "F_V12", "F_N70", "F_N140")}
# configuration -> (attackerFraction, dropProbability, median speed, numNodes), for the integrity checks
EXPECT = {"F_BASE": (0.2, 0.75, 0.3, 100), "F_AF10": (0.1, 0.75, 0.3, 100), "F_AF30": (0.3, 0.75, 0.3, 100),
          "F_AF40": (0.4, 0.75, 0.3, 100), "F_P25": (0.2, 0.25, 0.3, 100), "F_P50": (0.2, 0.5, 0.3, 100),
          "F_P100": (0.2, 1.0, 0.3, 100), "F_V015": (0.2, 0.75, 0.15, 100), "F_V06": (0.2, 0.75, 0.6, 100),
          "F_V12": (0.2, 0.75, 1.2, 100), "F_N70": (0.2, 0.75, 0.3, 70), "F_N140": (0.2, 0.75, 0.3, 140)}
FIGS = {"F1": ("detection", "% malicious nodes", (("F_AF10", 10), ("F_BASE", 20), ("F_AF30", 30), ("F_AF40", 40))),
        "F2": ("false_alarm", "sensor speed (m/s)", (("F_V015", 0.15), ("F_BASE", 0.3), ("F_V06", 0.6), ("F_V12", 1.2))),
        "F3": ("false_alarm", "nodes", (("F_N70", 70), ("F_BASE", 100), ("F_N140", 140))),
        "F4": ("detection", "drop probability", (("F_P25", 0.25), ("F_P50", 0.5), ("F_BASE", 0.75), ("F_P100", 1.0)))}
SHARES = (0, 25, 50, 75, 100)                                            # F5: % of insiders that lie (F_BASE)
V4M = fv4.V4M
PUB = ("g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1", "EAQTE", "WATCHDOG")       # published-method variants
PLOT = (V4M, "g_CA_n2_k1", "DONEGA_n1", "EAQTE", "WATCHDOG")             # one line per method
METHODS = (V4M,) + PUB
B, BOOT_SEED, LIE_SEED = 5_000, 20261101, 20261102
FROZEN_JSON = f"{ROOT}/FIGSTUDY_FROZEN.json"
PART = "FIG"


# ------------------------------------------------------------------ lying-share model (F5)
def liars_of(net, mode):
    """liar subset for mode wf<share>_<G|B>; all insiders for the validated modes; none when truthful."""
    mal = sorted(net["mal"])
    if mode == "truthful" or not mal:
        return set()
    if not mode.startswith("wf"):
        return set(mal)
    share = int(mode[2:].split("_")[0])
    order = np.random.Generator(np.random.PCG64(LIE_SEED + int(net["seed"]))).permutation(mal)
    return {int(v) for v in order[:round(share / 100 * len(mal))]}


_LIE_ROWS = md.lie_rows                                                  # md5's extension (vouch) of the frozen model


def lie_rows_fig(net, mode, with_dt=False):
    """md.lie_rows plus wf<share>_<G|B>: the worst-case lie of validations 3-5, told only by a nested subset of insiders."""
    if not mode.startswith("wf"):
        return _LIE_ROWS(net, mode, with_dt)
    o, x, bad, y = net["o"], net["x"], net["bad"].copy(), net["y"].copy()
    dt = net["dt"].copy() if "dt" in net else None
    mal, L = set(net["mal"]), liars_of(net, mode)
    if L:
        ins_bad = not mode.endswith("_G")
        liar = np.isin(o, list(L)); ins = np.isin(x, list(mal))
        m1 = liar & ~ins; y[m1] = True; bad[m1] = False
        m2 = liar & ins; y[m2] = False; bad[m2] = ins_bad
        if dt is not None:
            dt[m1] = np.inf; dt[m2] = 0.0 if ins_bad else np.inf
    return (bad, y, dt) if with_dt else (bad, y)


md.lie_rows = lie_rows_fig
# frozen-code baselines (R0, R3, BETA, KHALIL) cannot face the new model; placeholder only, their values are not used
md.FROZEN_LIE.update({f"wf{s}_{p}": "lying_worst" for s in SHARES for p in "GB"})


# ------------------------------------------------------------------ the two new comparators
def watchdog(net, y):
    """Marti et al. 2000, adapted: failures / opportunities pooled over all observers (every silence is a failure)."""
    x = net["x"].astype(np.int64)
    if not len(x):
        return {}
    uk, inv = np.unique(x, return_inverse=True)
    f = np.bincount(inv, weights=y.astype(float), minlength=len(uk)); n = np.bincount(inv, minlength=len(uk))
    return {int(k): float(f[i] / n[i]) for i, k in enumerate(uk)}


def eaqte(net, y):
    """Khoshvaght et al. 2026, adapted (plan): DT = (s + 0.5) / (s + f + 1) per observer pair; recommenders k with
    DT_ik > 0.5 and DT_kj; T = DT/2 + mean_k(DT_ik DT_kj)/2; node score 1 - mean_i T_ij."""
    o, x = net["o"].astype(np.int64), net["x"].astype(np.int64)
    s = C.Counter(); f = C.Counter()
    for oi, xi, yi in zip(o.tolist(), x.tolist(), y.tolist()):
        (f if yi else s)[(oi, xi)] += 1
    DT = {k: (s[k] + 0.5) / (s[k] + f[k] + 1) for k in set(s) | set(f)}
    by_obs = C.defaultdict(dict); by_node = C.defaultdict(dict)
    for (i, j), v in DT.items():
        by_obs[i][j] = v; by_node[j][i] = v
    out = {}
    for j, obs in by_node.items():
        T = []
        for i, dij in obs.items():
            rec = [dik * by_node[j][k] for k, dik in by_obs[i].items() if k != j and k != i and dik > 0.5 and k in obs]
            T.append(dij / 2 + sum(rec) / len(rec) / 2 if rec else dij)
        out[j] = 1.0 - sum(T) / len(T)
    return out


# ------------------------------------------------------------------ scoring of one network under one lie condition
def job(args):
    """fv4.job with the liar set of the mode (identical to fv4.job for every validated mode), plus the new comparators."""
    net, part, lie, Q, tau = args
    R = md2.ensemble(md2.scores_job((net, lie, Q, tau)))
    bad, y = md.lie_rows(net, lie)
    IG, CA = md3.pair_level(net, lie, Q)
    IGr, CAr = md4.pair_level_rows(net, bad, y, np.ones(len(y), bool), Q)
    assert IG.keys() == IGr.keys() and CA.keys() == CAr.keys()
    assert max([abs(IG[k] - IGr[k]) for k in IG] + [abs(CA[k] - CAr[k]) for k in CA] + [0.0]) < 1e-12
    ex2 = md5.set_aside(IG, CA)
    out = {xx: {m: v[m] for m in METHODS if m in v} for xx, v in R.items()}
    z = md4.load_sp(net, part)
    y2, keep = md6.corroborate_m(z, y, bad, set(net["o"].tolist()) - ex2, liars_of(net, lie), fv4.KMIN)
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    for xx, sc in md3.nodes(IG2, CA2, ex2)[0].items():
        out.setdefault(xx, {})[V4M] = sc
    for name, d in (("EAQTE", eaqte(net, y)), ("WATCHDOG", watchdog(net, y))):
        for xx, sc in d.items():
            out.setdefault(xx, {})[name] = sc
    return out


# ------------------------------------------------------------------ runs
def jobs(cfgs=None):
    cfgs = cfgs or tuple(CFG)
    return [(c, n, f"{FDIR}/sims/{c}/run_{n}", f"{FDIR}/opps/O1_{c}_run_{n}.csv", PART) for c in cfgs for n in SEEDS]


def commands(batch):
    os.makedirs(FDIR, exist_ok=True)
    with open(f"{FDIR}/commands_b{batch}.txt", "x") as f:
        for c, n, rd, tab, part in jobs(BATCH[batch]):
            w, opt = CFG[c]
            f.write(f"{ROOT}/code/runargs_{w}.sh {rd} --run={n} --routing=trustq --priorityScale=0{opt}\n")
    with open(f"{FDIR}/emulate_jobs_b{batch}.txt", "x") as f:
        for c, n, *_ in jobs(BATCH[batch]):
            f.write(f"{c} {n}\n")
    print("batch", batch, "commands", len(jobs(BATCH[batch])))


def emulate(cfg, seed):
    sys.path.insert(0, f"{md.DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert cfg in CFG and seed in SEEDS
    path = f"{FDIR}/opps/O1_{cfg}_run_{seed}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(f"{FDIR}/sims/{cfg}/run_{seed}", seed, "O1", path); check_frozen()
    print("emulated", cfg, seed)


def extract(cfgs):
    J = jobs(cfgs); assert all(os.path.exists(j[3]) for j in J)
    with Pool(6, initializer=md._init) as pool:
        a = pool.map(md.extract_one, J, chunksize=1)
    with Pool(6) as pool:
        b = pool.map(md.extract_dt_one, J, chunksize=1)
    with Pool(6) as pool:
        c = pool.map(md4.extract_sp_one, J, chunksize=4)
    print("extracted", len(a), "dt", len(b), "sp", len(c), "loaded", len(load(cfgs)))


def load(cfgs=None, part=PART, seeds=SEEDS):
    out = []
    for c in (cfgs or tuple(CFG)):
        for n in seeds:
            net = md.pickle.load(open(f"{md.EXT}/{part}_{c}_{n}.pkl", "rb"))
            net["dt"] = np.load(f"{ROOT}/out/ext_dt/{part}_{c}_{n}.npy")
            assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
            assert net["cfg"] == c and net["seed"] == n
            out.append(net)
    return out


# ------------------------------------------------------------------ thresholds and tie weights (E1 only)
def tie_rule(v, t):
    v = np.asarray(v, float); above, eq = int((v > t).sum()), int((v == t).sum())
    pi = (0.05 * len(v) - above) / eq
    assert 0.0 <= pi <= 1.0 + 1e-12, (above, eq, len(v))
    return float(min(pi, 1.0))


def setup():
    Q, tau, TH, init = fv4.setup()                                       # frozen E1 values; asserts as in validation 4
    with Pool(6, initializer=fv4._init, initargs=init) as pool:
        E = pool.map(job, [(n, "E1", "truthful", Q, tau) for n in md.load("E1")], chunksize=1)
    TH = {m: TH[m] for m in METHODS if m in TH}
    for m in ("EAQTE", "WATCHDOG"):
        TH[m] = md.nr95([v[m] for r in E for v in r.values() if m in v])
    PI = {m: tie_rule([v[m] for r in E for v in r.values() if m in v], TH[m]) for m in METHODS}
    return Q, tau, TH, PI, init


def freeze_values():
    assert not os.path.exists(FROZEN_JSON)
    _, _, TH, PI, _ = setup()
    F4 = json.load(open(fv4.FROZEN_JSON))["thresholds"]
    assert all(TH[m] == F4[m] for m in METHODS if m in F4), "validation-4 thresholds not reproduced"
    v = {"thresholds": TH, "tie_weights": PI, "seeds": [SEEDS[0], SEEDS[-1]], "B": B, "bootstrap_seed": BOOT_SEED,
         "lie_seed": LIE_SEED, "configurations": CFG, "batches": BATCH}
    json.dump(v, open(FROZEN_JSON, "x"), indent=1)
    print(json.dumps(v, indent=1))


# ------------------------------------------------------------------ evaluation
def tpr_at(pos, neg, fpr=0.05):
    """detection rate at a matched false-alarm rate: the pooled ROC (ties as straight segments) read at fpr."""
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)            # ROC vertices in threshold order (deviation D1:
    s = np.concatenate([pos, neg]); lab = np.concatenate([np.ones(len(pos)), np.zeros(len(neg))])   # sorted, same values)
    o = np.argsort(-s, kind="mergesort"); s, lab = s[o], lab[o]
    last = np.nonzero(np.append(s[1:] != s[:-1], True))[0]               # last row of each distinct score
    tp = np.concatenate([[0.0], np.cumsum(lab)[last] / len(pos)]); fp = np.concatenate([[0.0], np.cumsum(1 - lab)[last] / len(neg)])
    i = int(np.nonzero(fp <= fpr + 1e-12)[0][-1])                         # last vertex within fpr: the highest detection
    if i == len(fp) - 1 or abs(fp[i] - fpr) < 1e-12:
        return float(tp[i])
    return float(tp[i] + (tp[i + 1] - tp[i]) * (fpr - fp[i]) / (fp[i + 1] - fp[i]))


def per_net(R, act, mal, uni, m, th, pi):
    g = lambda xx: R.get(xx, {}).get(m, -np.inf)                          # noqa: E731
    P = np.array([g(xx) for xx in sorted(act)], float); N = np.array([g(xx) for xx in uni if xx not in mal], float)
    fl = lambda a: float((a > th).sum() + pi * (a == th).sum())          # noqa: E731
    return P, N, fl(P), len(P), fl(N), len(N)


def stats(S, cfg, lies, TH, PI, draws, worse=True):
    """pooled AUC (worse of the placements in `lies`), detection and false alarms; point and bootstrap replicates."""
    seeds = sorted({s for (s, l) in S[cfg]}); out = {}
    for m in METHODS:
        A = {lie: [per_net(*S[cfg][(s, lie)], m, TH[m], PI[m]) for s in seeds] for lie in lies}
        def auc(ix, lie):
            return md.auc(np.concatenate([A[lie][i][0] for i in ix]), np.concatenate([A[lie][i][1] for i in ix]))
        def tpr(ix, lie):
            return tpr_at(np.concatenate([A[lie][i][0] for i in ix]), np.concatenate([A[lie][i][1] for i in ix]))
        def rate(ix, lie, a, b):
            return sum(A[lie][i][a] for i in ix) / max(sum(A[lie][i][b] for i in ix), 1)
        full = np.arange(len(seeds))
        out[m] = {"AUC": min(auc(full, l) for l in lies), "AUC_r": np.array([min(auc(ix, l) for l in lies) for ix in draws])}
        if lies == ("truthful",):
            out[m].update({"det": rate(full, "truthful", 2, 3), "det_r": np.array([rate(ix, "truthful", 2, 3) for ix in draws]),
                           "FA": rate(full, "truthful", 4, 5), "FA_r": np.array([rate(ix, "truthful", 4, 5) for ix in draws]),
                           "det_at_FA5": tpr(full, "truthful"), "det_at_FA5_r": np.array([tpr(ix, "truthful") for ix in draws]),
                           "active": int(sum(a[3] for a in A["truthful"])), "honest": int(sum(a[5] for a in A["truthful"]))})
    best = np.max(np.vstack([out[m]["AUC_r"] for m in PUB]), axis=0)
    res = {m: {k: (fv4.ci(v) if k.endswith("_r") else v) for k, v in d.items()} for m, d in out.items()}
    b0 = max(PUB, key=lambda m: out[m]["AUC"])
    res["delta_vs_best"] = {"best": b0, "delta": out[V4M]["AUC"] - out[b0]["AUC"], "ci95": fv4.ci(out[V4M]["AUC_r"] - best)}
    return res


def run(nets, part, out_path, check, Bn, base="F_BASE"):
    Q, tau, TH, PI, init = setup()
    if check:
        F = json.load(open(FROZEN_JSON))
        assert all(F["thresholds"][m] == TH[m] and F["tie_weights"][m] == PI[m] for m in METHODS), "frozen values changed"
    lies_base = tuple(f"wf{s}_{p}" for s in SHARES if s for p in "GB")
    J = [(n, part, lie, Q, tau) for n in nets for lie in (("truthful",) + (lies_base if n["cfg"] == base else ()))]
    with Pool(6, initializer=fv4._init, initargs=init) as pool:
        out = pool.map(job, J, chunksize=1)
    S = C.defaultdict(dict)
    for (n, p, lie, _, _), R in zip(J, out):
        S[n["cfg"]][(n["seed"], lie)] = (R, set(n["active"]), set(n["mal"]), n["universe"])
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); res = {"thresholds": TH, "tie_weights": PI, "B": Bn, "configs": {}}
    for cfg in [c for c in CFG if c in S] + [c for c in S if c not in CFG]:
        nn = len({s for (s, l) in S[cfg]}); draws = [rng.choice(nn, size=nn, replace=True) for _ in range(Bn)]
        res["configs"][cfg] = {"networks": nn, "truthful": stats(S, cfg, ("truthful",), TH, PI, draws)}
        if cfg == base:
            res["configs"][cfg]["lying_share"] = {
                str(s): stats(S, cfg, ("truthful",) if s == 0 else (f"wf{s}_G", f"wf{s}_B"), TH, PI, draws) for s in SHARES}
    json.dump(res, open(out_path, "x"), indent=1, default=float)
    print("written", out_path)


# ------------------------------------------------------------------ tests (development data only)
def selftest():
    ok = []
    ok.append(abs(tpr_at([3, 2, 1], [2.5] + [0] * 19) - 1.0) < 1e-12 and abs(tpr_at([3, 2, 1], [2.5, 1.5] + [0] * 18) - 2 / 3) < 1e-12)
    ok.append(abs(tpr_at([-np.inf, 5], [-np.inf] * 19 + [1]) - 0.5) < 1e-12)
    ok.append(abs(tpr_at([1, 1], [1] + [0] * 39) - 1.0) < 1e-12 and abs(tpr_at([1, 1], [1, 1] + [0] * 38) - 1.0) < 1e-12)
    ok.append(abs(tpr_at([1, 0], [1, 1, 1, 1] + [0] * 36) - 0.25) < 1e-12)
    toy = {"o": np.array([1, 1, 1, 2, 2, 3], np.int32), "x": np.array([5, 5, 2, 5, 5, 5], np.int32)}
    y = np.array([True, False, False, True, True, False])
    w = watchdog(toy, y); ok.append(abs(w[5] - 3 / 5) < 1e-12 and w[2] == 0.0)
    e = eaqte(toy, y)
    d15, d12, d25, d35 = 1.5 / 3, 1.5 / 2, 0.5 / 3, 1.5 / 2                # DT values of the toy pairs
    t15 = d15 / 2 + d12 * d25 / 2                                       # observer 1 has recommender 2 (DT_12 0.75 > 0.5)
    ok.append(abs(e[5] - (1 - (t15 + d25 + d35) / 3)) < 1e-12 and abs(e[2] - (1 - d12)) < 1e-12)
    nets = [n for n in md.load("B") if n["cfg"] in ("S75", "AF30")][:6]
    for n in nets:
        for p in "GB":
            a = md.lie_rows(n, f"wf100_{p}"); b = md.lie_rows(n, f"worst_{p}")
            ok.append(all(np.array_equal(u, v) for u, v in zip(a, b)))
        L = [liars_of(n, f"wf{s}_G") for s in SHARES]
        ok.append(all(L[i] <= L[i + 1] for i in range(len(L) - 1)) and L[0] == set() and L[-1] == set(n["mal"]))
        ok.append(len(L[2]) == round(0.5 * len(n["mal"])))
    print("SELFTEST", "PASS" if all(ok) else "FAIL", ok)
    return all(ok)


def dry():
    """full evaluation path on development networks (part B: S75 as the base, AF30), small B; also checks
    that job reproduces fv4.job for v4 and the validated comparators in the truthful and worst-case modes."""
    Q, tau, TH, init = fv4.setup()
    nets = [n for n in md.load("B") if n["cfg"] in ("S75", "AF30")]
    assert all("dt" in n for n in nets)
    fv4._init(*init)
    for n in nets[:3]:
        for lie in ("truthful", "worst_G", "worst_B"):
            a = job((n, "B", lie, Q, tau)); b, _ = fv4.job((n, "B", lie, Q, tau))
            for xx in b:
                for m in (V4M,) + fv4.COMP:
                    if m in b[xx]:
                        assert a[xx][m] == b[xx][m], (n["seed"], lie, xx, m)
            if lie == "worst_G":
                c = job((n, "B", "wf100_G", Q, tau))
                assert all(c[xx].get(m) == a[xx].get(m) for xx in a for m in METHODS), "wf100 != worst"
    print("job reproduces fv4.job and wf100 == worst: PASS")
    os.makedirs(f"{ROOT}/out/dry", exist_ok=True)
    p = f"{ROOT}/out/dry/dry_figstudy_B.json"
    if os.path.exists(p):
        os.remove(p)
    run(nets, "B", p, check=False, Bn=200, base="S75")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "selftest":
        sys.exit(0 if selftest() else 1)
    elif cmd == "commands":
        commands(int(sys.argv[2]))
    elif cmd == "emulate":
        emulate(sys.argv[2], int(sys.argv[3]))
    elif cmd == "extract":
        extract(BATCH[int(sys.argv[2])])
    elif cmd == "freeze-values":
        freeze_values()
    elif cmd == "dry":
        dry()
    elif cmd == "evaluate":
        os.makedirs(f"{FDIR}/out", exist_ok=True)
        run(load(), PART, f"{FDIR}/out/figstudy_results.json", check=True, Bn=B)
