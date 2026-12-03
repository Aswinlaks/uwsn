#!/usr/bin/env python3
"""Adapted interference-state comparator (CA) vs fusion - scoring and evaluation, implementing ../PLAN_FINAL.md
(md5 aa861eec) exactly. Frozen R0 / R3 / BETA / full7 code is imported unchanged from the prospective study (frozen/).
CA reads only O1 tables and the observer's own [PHYOBS] records ([PHYEVAL] is never parsed here).
Commands: selftest | calibrate | emulate <CONFIG> <seed> | extract | evaluate"""
import bisect, collections as C, csv, json, math, os, re, statistics as st, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev"); PV = f"{DEV}/prospective_validation_2026-10-23"
sys.path.insert(0, f"{PV}/frozen")
import gen                                                              # noqa: E402  frozen (prospective study)
H, S, A2, A3, diag = gen.H, gen.S, gen.A2, gen.A3, gen.diag
TM = json.load(open(f"{PV}/out/TRAINING_MODELS.json")); TF = TM["thresholds_E1_nearest_rank_95"]
WINDOW = 8.0; BETA_ = 0.7
BASE = {"alpha": 0.5, "wc": 1.0, "wmg": 1.0, "wmb": 0.5}
SENS = {"wmb0": {**BASE, "wmb": 0.0}, "wmb025": {**BASE, "wmb": 0.25}, "wmb075": {**BASE, "wmb": 0.75},
        "alpha0": {**BASE, "alpha": 0.0}, "alpha1": {**BASE, "alpha": 1.0}}
FROZEN = ("R0", "R3", "BETA", "full7"); CAM = ("CA-max", "CA-med", "CAb-max", "CAb-med")
CONDS = ("truthful", "lying_worst", "lying_camo"); ATTACK = ("S75", "S30", "ENV"); CONFIGS = ("CL03",) + ATTACK
SEEDS = range(241, 281); B = 10_000
UNDEC = re.compile(r"^\[PHYOBS\] node=(\d+) t=(\S+) dur=\S+ res=UNDEC$")


# ------------------------------------------------------------------ CA model (Signori eq. 4-7, 14-15; plan section "Scoring")
def ca_pair_score(cg, cb, mg, mb, alpha=0.5, wc=1.0, wmg=1.0, wmb=0.5, beta=BETA_):
    b, d, u = ca_bdu(cg, cb, mg, mb, alpha, wc, wmg, wmb)
    return d - b + (1 - 2 * beta) * u


def ca_bdu(cg, cb, mg, mb, alpha, wc, wmg, wmb):
    n = cg + cb + mg + mb; Ng, Nb = cg + mg, cb + mb
    if Ng > 0 and Nb > 0:
        pmg, pmb = mg / Ng, mb / Nb
        wvar = 2 * pmg / (pmg + pmb) if pmg < pmb else 1.0
    elif Nb == 0:
        pmg = mg / Ng
        wvar = 2 * pmg / (pmg + 0.5) if pmg < 0.5 else 1.0
    else:
        pmb = mb / Nb
        wvar = 2 * 0.5 / (0.5 + pmb) if 0.5 < pmb else 1.0
    w_c = alpha * wc + (1 - alpha) * (1 - wvar)
    w_mg = alpha * wmg + (1 - alpha) * wvar
    w_mb = alpha * wmb + (1 - alpha) * wvar
    b = w_c * (cg + cb) / n; d = (w_mg * mg + w_mb * mb) / n; u = 1 - b - d
    return b, d, u


def lie_counts(cnt, liars, mode):
    """cnt: (o, x) -> [cg, cb, mg, mb]; returns lied copy (liars = insiders as observers)."""
    out = {}
    for (o, x), v in cnt.items():
        cg, cb, mg, mb = v; n = cg + cb + mg + mb
        if o in liars and n > 0:
            if mode == "lying_worst":
                v = [0, 0, n, 0] if x not in liars else [n, 0, 0, 0]
            else:
                k = round(0.25 * n)
                if x not in liars:
                    kk = min(k, cg + cb); tg = min(kk, cg); tb = kk - tg
                    v = [cg - tg, cb - tb, mg + kk, mb]
                else:
                    kk = min(k, mg + mb); tg = min(kk, mg); tb = kk - tg
                    v = [cg + kk, cb, mg - tg, mb - tb]
        out[(o, x)] = list(v)
    return out


def undec_times(stderr):
    T = C.defaultdict(list)
    for l in open(stderr, errors="replace"):
        if l.startswith("[PHYOBS]"):
            m = UNDEC.match(l.rstrip("\n"))
            if m:
                T[int(m[1])].append(float(m[2]))
    for k in T:
        T[k].sort()
    return T


def state_counts(tab, T, blind):
    """(o, x) -> [cg, cb, mg, mb] over scored O1 rows; BAD iff an UNDEC arrival start lies in (t0, t0 + 8]."""
    cnt = C.defaultdict(lambda: [0, 0, 0, 0])
    for r in diag.read_rows(tab):
        if r["out"] == "OTHER-UP":
            continue
        o, x, t0 = int(r["o"]), int(r["x"]), float(r["t0"])
        bad = False
        if not blind:
            L = T.get(o, []); i = bisect.bisect_right(L, t0); bad = i < len(L) and L[i] <= t0 + WINDOW
        sil = r["out"] == "SILENT"
        cnt[(o, x)][(2 if sil else 0) + (1 if bad else 0)] += 1
    return dict(cnt)


def ca_nodes(cnt, params):
    """node -> {"max": s or None, "med": s or None}; pairs judged iff n >= 14."""
    J = C.defaultdict(list)
    for (o, x), v in cnt.items():
        if sum(v) >= 14:
            J[x].append(ca_pair_score(*v, **params))
    return {x: {"max": max(L), "med": st.median(L) if len(L) >= 3 else None} for x, L in J.items()}


# ------------------------------------------------------------------ statistics (as in the prospective evaluator)
def auc(pos, neg):
    pos, neg = np.asarray(pos, float), np.asarray(neg, float)
    if len(pos) == 0 or len(neg) == 0:
        return None
    v = np.concatenate([pos, neg]); o = np.argsort(v, kind="mergesort"); sv = v[o]
    _, start, cnt = np.unique(sv, return_index=True, return_counts=True)
    r = np.empty(len(v)); r[o] = np.repeat(start + (cnt - 1) / 2.0 + 1, cnt)
    return float((r[:len(pos)].sum() - len(pos) * (len(pos) + 1) / 2) / (len(pos) * len(neg)))


def holm(pvals, alpha):
    order = sorted(pvals, key=lambda k: pvals[k]); m = len(order); out = {k: False for k in pvals}
    for i, k in enumerate(order):
        if pvals[k] <= alpha / (m - i):
            out[k] = True
        else:
            break
    return out


def p_two(reps):
    reps = np.asarray(reps, float); reps = reps[~np.isnan(reps)]; Bv = len(reps)
    lo, hi = (1 + (reps <= 0).sum()) / (Bv + 1), (1 + (reps >= 0).sum()) / (Bv + 1)
    return float(min(1.0, 2 * min(lo, hi))), [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))], int(Bv)


def nr95(v):
    v = sorted(v); return v[math.ceil(0.95 * len(v)) - 1]


# ------------------------------------------------------------------ per-network scores
QQ = None


def _init():
    global QQ
    QQ = diag.solve_q("O1")[0]


def network(job):
    cfg, n, rd, tab = job
    mal, act, drops = S.truth(rd, n)
    q = QQ if QQ is not None else diag.solve_q("O1")[0]
    sc = diag.pairs("O1", tab, q)
    T = undec_times(f"{rd}/stderr.log")
    universe = {int(r["x"]) for r in diag.read_rows(tab)} | set(act)
    cnt = {"CA": state_counts(tab, T, False), "CAb": state_counts(tab, T, True)}
    out = {"cfg": cfg, "seed": n, "mal": sorted(mal), "active": sorted(act), "drop_decisions": drops, "universe": sorted(universe),
           "scored": sorted({x for (o, x) in sc}), "conds": {}, "sens": {}, "share_BAD_opps": None}
    tot = sum(sum(v) for v in cnt["CA"].values()); badn = sum(v[1] + v[3] for v in cnt["CA"].values())
    out["share_BAD_opps"] = badn / tot if tot else None
    for c in CONDS:
        if c != "truthful" and not mal:
            continue
        s_ = sc if c == "truthful" else (diag.lie(sc, mal) if c == "lying_worst" else A2.lie_camo(sc, mal))
        V = gen.node_scores(tab, s_, TM)
        rec = {str(x): {m: V[x].get(m) for m in FROZEN} for x in V}
        for kind in ("CA", "CAb"):
            cc = cnt[kind] if c == "truthful" else lie_counts(cnt[kind], mal, c)
            N = ca_nodes(cc, BASE)
            for x, v in N.items():
                rec.setdefault(str(x), {m: None for m in FROZEN})
                rec[str(x)][f"{kind}-max"] = v["max"]; rec[str(x)][f"{kind}-med"] = v["med"]
        out["conds"][c] = rec
    for name, prm in SENS.items():                                      # truthful only
        for kind in ("CA", "CAb"):
            N = ca_nodes(cnt[kind], prm)
            out["sens"][f"{name}|{kind}"] = {str(x): [v["max"], v["med"]] for x, v in N.items()}
    return out


def jobs_test():
    return [(c, n, f"{ROOT}/sims/{c}/run_{n}", f"{ROOT}/opps/O1_{c}_run_{n}.csv") for c in CONFIGS for n in SEEDS]


def jobs_e1():
    return [("E1", n, f"{ROOT}/validation/E1/run_{n}", f"{ROOT}/validation/opps/O1_E1_run_{n}.csv") for n in range(12, 22)]


def calibrate():
    path = f"{ROOT}/frozen/CA_THRESHOLDS.json"; assert not os.path.exists(path)
    with Pool(5, initializer=_init) as pool:
        nets = pool.map(network, jobs_e1())
    T = {}
    for m in CAM:
        T[m] = nr95([v[m] for r in nets for v in r["conds"]["truthful"].values() if v.get(m) is not None])
    for m in FROZEN:                                                    # cross-check: frozen thresholds reproduce
        ref = 0.6944899353472257 if m == "R0" else TF[m]                # AMENDMENT_1: same-implementation R0 value
        assert nr95([v[m] for r in nets for v in r["conds"]["truthful"].values() if v.get(m) is not None]) == ref, m
    sens = {}
    for key in nets[0]["sens"]:
        for i, agg in enumerate(("max", "med")):
            sens[f"{key}|{agg}"] = nr95([v[i] for r in nets for v in r["sens"][key].values() if v[i] is not None])
    json.dump({"banner": "CA thresholds, nearest-rank 95th percentile of honest eligible node scores, instrumented E1 12-21 (truthful)",
               "CA": T, "sensitivity": sens, "frozen_reproduced": {m: TF[m] for m in FROZEN},
               "E1_share_BAD_opps": [r["share_BAD_opps"] for r in nets]}, open(path, "x"), indent=1)
    print(json.dumps(T, indent=1))


def emulate(cfg, seed):
    sys.path.insert(0, f"{DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert cfg in CONFIGS and seed in SEEDS
    path = f"{ROOT}/opps/O1_{cfg}_run_{seed}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(f"{ROOT}/sims/{cfg}/run_{seed}", seed, "O1", path); check_frozen()
    assert "truth" not in sys.modules
    print("emulated", cfg, seed)


def extract():
    path = f"{ROOT}/out/per_network.json"; assert not os.path.exists(path)
    with Pool(6, initializer=_init) as pool:
        nets = pool.map(network, jobs_test(), chunksize=1)
    json.dump(nets, open(path, "x"))
    print("networks", len(nets))


def evaluate():
    TH = json.load(open(f"{ROOT}/frozen/CA_THRESHOLDS.json")); thr = {**TF, **TH["CA"]}
    nets = json.load(open(f"{ROOT}/out/per_network.json")); by = C.defaultdict(list)
    for r in nets:
        by[r["cfg"]].append(r)
    for c in by:
        by[c].sort(key=lambda r: r["seed"])
    rng = np.random.Generator(np.random.PCG64(20261113)); rngO = np.random.Generator(np.random.PCG64(20261114))
    res = {"banner": "CA comparison - evaluation (frozen plan aa861eec)", "thresholds": thr, "B": B}

    def allnode(r, c, m):
        act = set(r["active"]); mal = set(r["mal"]); V = r["conds"][c]
        g = lambda x: (V[str(x)][m] if str(x) in V and V[str(x)].get(m) is not None else -np.inf)   # noqa: E731
        return [g(x) for x in act], [g(x) for x in r["universe"] if x not in mal]

    def elig(r, c, m):
        act = set(r["active"]); mal = set(r["mal"]); V = r["conds"][c]
        e = {int(x): v[m] for x, v in V.items() if v.get(m) is not None}
        return [e[x] for x in act if x in e], [e[x] for x in e if x not in mal]

    def pooled(per, idx):
        P = [v for i in idx for v in per[i][0]]; N = [v for i in idx for v in per[i][1]]
        return auc(P, N) if P and N else np.nan

    CONTRASTS = {"C1": ("CA-med", "CAb-med"), "C2": ("CA-med", "CA-max"), "C3": ("R3", "CA-max")}
    SECOND = {"S_CAmax-CAbmax": ("CA-max", "CAb-max"), "S_CAmed-R3": ("CA-med", "R3"), "S_CAmed-BETA": ("CA-med", "BETA"),
              "S_R3-R0": ("R3", "R0")}
    prim, sec = {}, {}
    for cfg in ATTACK:
        rs = by[cfg]; draws = [rng.choice(len(rs), size=len(rs), replace=True) for _ in range(B)]
        for c in CONDS:
            per = {m: [allnode(r, c, m) for r in rs] for m in FROZEN + CAM}
            for name, (a, b) in {**CONTRASTS, **SECOND}.items():
                d = pooled(per[a], range(len(rs))) - pooled(per[b], range(len(rs)))
                p, ci, nb = p_two([pooled(per[a], ix) - pooled(per[b], ix) for ix in draws])
                row = {"AUC_a": pooled(per[a], range(len(rs))), "AUC_b": pooled(per[b], range(len(rs))), "delta": d, "p_two_sided": p,
                       "ci95": ci, "valid_replicates": nb}
                (prim if (name in CONTRASTS and c == "truthful") else sec)[f"{cfg}|{c}|{name}"] = row
    rej = holm({k: v["p_two_sided"] for k, v in prim.items()}, 0.05)
    for k, v in prim.items():
        v["holm_rejected_FWER_0.05"] = rej[k]
        v["interpretation"] = ("difference" if rej[k] else ("no meaningful difference" if (-0.02 < v["ci95"][0] and v["ci95"][1] < 0.02) else "inconclusive"))
    res["primary"] = prim; res["secondary_contrasts"] = sec
    # sensitivity (truthful, all-node AUC, descriptive)
    sens = {}
    for cfg in ATTACK:
        rs = by[cfg]
        for key in rs[0]["sens"]:
            for i, agg in enumerate(("max", "med")):
                P, N = [], []
                for r in rs:
                    Vs = r["sens"][key]; mal = set(r["mal"])
                    g = lambda x: (Vs[str(x)][i] if str(x) in Vs and Vs[str(x)][i] is not None else -np.inf)   # noqa: E731
                    P += [g(x) for x in r["active"]]; N += [g(x) for x in r["universe"] if x not in mal]
                sens[f"{cfg}|{key}|{agg}"] = auc(P, N)
    res["sensitivity_allnode_auc"] = sens
    # descriptive tables
    desc = {}
    for cfg in CONFIGS:
        rs = by[cfg]; D = {"networks": len(rs), "active": sum(len(r["active"]) for r in rs), "insiders": sum(len(r["mal"]) for r in rs),
                           "drop_decisions": sum(r["drop_decisions"] for r in rs), "share_BAD_opps_mean": float(np.mean([r["share_BAD_opps"] for r in rs]))}
        cov = C.Counter()
        for r in rs:
            V = r["conds"]["truthful"]; act = set(r["active"])
            cov["with_scored_row"] += len(act & set(r["scored"])); cov["ge1_judged"] += sum(1 for x in act if str(x) in V and V[str(x)].get("R0") is not None)
            cov["ge3_judged"] += sum(1 for x in act if str(x) in V and V[str(x)].get("R3") is not None)
        D["coverage"] = dict(cov)
        for c in (CONDS if cfg in ATTACK else ("truthful",)):
            for m in FROZEN + CAM:
                pos = [v for r in rs for v in elig(r, c, m)[0]]; ks, ns = [], []
                for r in rs:
                    neg = elig(r, c, m)[1]; ks.append(sum(v > thr[m] for v in neg)); ns.append(len(neg))
                ks, ns = np.array(ks), np.array(ns); rates = ks[ns > 0] / ns[ns > 0]
                bsr = [ks[ix].sum() / ns[ix].sum() for ix in (rngO.choice(len(rs), size=len(rs), replace=True) for _ in range(2000)) if ns[ix].sum()]
                det = sum(v > thr[m] for v in pos)
                row = {"AUC_eligible": auc(pos, [v for r in rs for v in elig(r, c, m)[1]]) if pos else None, "detected": int(det),
                       "eligible_active": len(pos), "det_all": det / D["active"] if D["active"] else None, "honest_FA": int(ks.sum()),
                       "honest": int(ns.sum()), "FA": float(ks.sum() / ns.sum()) if ns.sum() else None,
                       "FA_boot95": [float(np.percentile(bsr, 2.5)), float(np.percentile(bsr, 97.5))],
                       "net_FA_median": float(np.median(rates)), "net_FA_max": float(rates.max()),
                       "net_share_gt_0.05": float((rates > 0.05).mean()), "net_share_gt_0.10": float((rates > 0.10).mean())}
                if m in CAM and m.startswith("CA-"):                       # native published rule s >= 0
                    nd = sum(v >= 0 for v in pos); nf = sum(sum(v >= 0 for v in elig(r, c, m)[1]) for r in rs)
                    row["native_rule"] = {"detected": int(nd), "honest_FA": int(nf), "FA": nf / ns.sum() if ns.sum() else None}
                D[f"{c}|{m}"] = row
        desc[cfg] = D
    res["descriptive"] = desc
    with open(f"{ROOT}/out/results.json", "x") as fh:
        json.dump(res, fh, indent=1, default=float)
    print("written")


def selftest():
    ok = []
    s1 = ca_pair_score(10, 4, 2, 4); ok.append(abs(s1 - (-0.47)) < 1e-12)              # hand-computed (plan equations)
    s2 = ca_pair_score(10, 0, 10, 0); ok.append(abs(s2 - 0.15) < 1e-12)                 # N_b = 0 branch (eq. 15)
    s3 = ca_pair_score(0, 6, 0, 14); ok.append(abs(s3 - (0.4666666666666667 - 0.175 - 0.4 * (1 - 0.175 - 0.4666666666666667))) < 1e-12)
    # published rule equivalence: trusted iff b + beta u > d + (1 - beta) u  <=>  s < 0
    rng = np.random.default_rng(1); eqv = True; ubound = True
    for _ in range(5000):
        v = [int(a) for a in rng.integers(0, 30, 4)]
        if sum(v) == 0:
            continue
        for prm in [BASE] + list(SENS.values()):
            b, d, u = ca_bdu(*v, prm["alpha"], prm["wc"], prm["wmg"], prm["wmb"])
            s = ca_pair_score(*v, **prm)
            eqv &= ((b + BETA_ * u > d + (1 - BETA_) * u) == (s < 0)) or abs(s) < 1e-12
            ubound &= -1e-12 <= u <= 1 + 1e-12 and b >= -1e-12 and d >= -1e-12
    ok.append(bool(eqv)); ok.append(bool(ubound))
    lw = lie_counts({(1, 2): [5, 3, 4, 2], (1, 9): [5, 3, 4, 2]}, {1, 9}, "lying_worst")
    ok.append(lw[(1, 2)] == [0, 0, 14, 0] and lw[(1, 9)] == [14, 0, 0, 0])
    lc = lie_counts({(1, 2): [2, 3, 4, 3], (1, 9): [5, 3, 1, 3]}, {1, 9}, "lying_camo")              # n = 12 -> k = 3
    ok.append(lc[(1, 2)] == [0, 2, 7, 3] and lc[(1, 9)] == [8, 3, 0, 1])
    ok.append(abs(auc([-np.inf, 3], [-np.inf, 1]) - 0.625) < 1e-12)
    ok.append(holm({"a": 0.001, "b": 0.02, "c": 0.013}, 0.025) == {"a": True, "b": False, "c": False})
    p, ci, nb = p_two([0.1, 0.2, -0.1, 0.3]); ok.append(abs(p - min(1, 2 * min(2 / 5, 4 / 5))) < 1e-12)
    print("selftest", ok, "ALL PASS" if all(ok) else "FAIL")


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"selftest": selftest, "calibrate": calibrate, "extract": extract, "evaluate": evaluate,
     "emulate": lambda: emulate(sys.argv[2], int(sys.argv[3]))}[cmd]()
