#!/usr/bin/env python3
"""Method development (DEVELOPMENT-ONLY; see ../DEV_NOTE.md, written before computing).
Passive multi-observer attribution candidates vs the existing rules (frozen Study B code) and adapted published methods
(Signori CA from the Study C code; Donega weighted-mean aggregation; Khalil guard quorum), on O1 opportunity tables plus
the observer's own [PHYOBS] records ([PHYEVAL] is never read). Ground truth (meta + [DECISION] DROP lines) is used only
for labels, after scoring.
Commands: emulate <cfg> <seed> | extract | check | calibrate | evaluate | selftest"""
import bisect, collections as C, json, math, os, pickle, statistics as st, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev")
PV = f"{DEV}/prospective_validation_2026-10-23"; CAC = f"{DEV}/ca_comparison_2026-10-23"
sys.path.insert(0, f"{PV}/frozen"); sys.path.insert(0, f"{CAC}/code")
import gen, cv                                                          # noqa: E402  unchanged Study B / Study C code
S, A2, diag = gen.S, gen.A2, gen.diag
TF = cv.TF                                                              # frozen E1 thresholds (R0, R3, BETA, full7)
CATH = json.load(open(f"{CAC}/frozen/CA_THRESHOLDS.json"))["CA"]
COND7 = ("CL03", "CL06", "S75", "S30", "ENV", "V06", "AF30"); ATT = ("S75", "S30", "ENV", "V06", "AF30")
LIES = ("truthful", "lying_worst", "lying_camo")
WINDOW, NMIN = 8.0, 14
CELLS = [(a, b, c) for a in (0, 1) for b in (0, 1, 2) for c in (0, 1, 2)]; CID = {c: i for i, c in enumerate(CELLS)}
EXT = f"{ROOT}/out/ext"
PLLR = (0.3, 0.5, 0.75)


def jobs(part):
    if part == "E1":
        return [("E1", n, f"{CAC}/validation/E1/run_{n}", f"{CAC}/validation/opps/O1_E1_run_{n}.csv", part) for n in range(12, 22)]
    if part == "A":
        return [(c, n, f"{CAC}/sims/{c}/run_{n}", f"{CAC}/opps/O1_{c}_run_{n}.csv", part)
                for c in ("CL03", "S75", "S30", "ENV") for n in range(241, 281)]
    if part == "B":
        return [(c, n, f"{ROOT}/sims/{c}/run_{n}", f"{ROOT}/opps/O1_{c}_run_{n}.csv", part) for c in COND7 for n in range(281, 301)]
    if part == "V":                                                     # final validation (fresh seeds, frozen plan)
        return [(c, n, f"{ROOT}/val/sims/{c}/run_{n}", f"{ROOT}/val/opps/O1_{c}_run_{n}.csv", part) for c in COND7 for n in range(301, 351)]
    raise ValueError(part)


# ------------------------------------------------------------------ emulation (frozen O1 emulator, as in Study C)
def emulate(cfg, seed):
    sys.path.insert(0, f"{DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    assert cfg in COND7 and (281 <= seed <= 300 or 301 <= seed <= 350)
    base = ROOT if seed <= 300 else f"{ROOT}/val"
    path = f"{base}/opps/O1_{cfg}_run_{seed}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(f"{base}/sims/{cfg}/run_{seed}", seed, "O1", path); check_frozen()
    assert "truth" not in sys.modules
    print("emulated", cfg, seed)


# ------------------------------------------------------------------ extraction: row arrays + frozen-code scores
QF = None


def _init():
    global QF
    QF = diag.solve_q("O1")[0]


def frozen_rules(sc):
    """R0 / R3 / BETA exactly as the frozen code defines them (diag.fuse, gen.node_scores BETA line)."""
    nd = diag.fuse(sc); out = {}
    for x, s in nd.items():
        v = {"R0": s["R0_max"], "R3": s["R3_median3"], "BETA": None}
        if len(s["obs"]) >= 3:
            v["BETA"] = st.median([(p["K"] + 1) / (p["n"] + 2) for _, p in s["obs"]])
        out[x] = v
    return out


def extract_one(job):
    cfg, n, rd, tab, part = job
    path = f"{EXT}/{part}_{cfg}_{n}.pkl"
    if os.path.exists(path):
        return path
    mal, act, drops = S.truth(rd, n)
    T = cv.undec_times(f"{rd}/stderr.log")
    o_, x_, c_, b_, y_, universe = [], [], [], [], [], set()
    for r in diag.read_rows(tab):
        x = int(r["x"]); universe.add(x)
        if r["out"] == "OTHER-UP":
            continue
        o, t0 = int(r["o"]), float(r["t0"])
        L = T.get(o, []); i = bisect.bisect_right(L, t0); bad = i < len(L) and L[i] <= t0 + WINDOW
        o_.append(o); x_.append(x); c_.append(CID[(int(r["k1"]), int(r["k2"]), int(r["k3"]))]); b_.append(bad)
        y_.append(r["out"] == "SILENT")
    universe |= set(act)
    rec = {"part": part, "cfg": cfg, "seed": n, "mal": sorted(mal), "active": sorted(act), "drops": drops,
           "universe": sorted(universe), "o": np.array(o_, np.int32), "x": np.array(x_, np.int32), "c": np.array(c_, np.int8),
           "bad": np.array(b_, bool), "y": np.array(y_, bool), "frozen": {}, "ca": {}, "pairs_frozen": {}, "pairs_ca": {}}
    sc = diag.pairs("O1", tab, QF)
    cnt = {"CA": cv.state_counts(tab, T, False), "CAb": cv.state_counts(tab, T, True)}
    for lie in LIES:
        if lie != "truthful" and not mal:
            continue
        s_ = sc if lie == "truthful" else (diag.lie(sc, mal) if lie == "lying_worst" else A2.lie_camo(sc, mal))
        rec["frozen"][lie] = frozen_rules(s_)
        rec["pairs_frozen"][lie] = {k: p["r"] for k, p in s_.items() if p["judged"]}
        for kind in ("CA", "CAb"):
            cc = cnt[kind] if lie == "truthful" else cv.lie_counts(cnt[kind], mal, lie)
            N = cv.ca_nodes(cc, cv.BASE)
            rec["ca"][f"{lie}|{kind}"] = {x: (v["max"], v["med"]) for x, v in N.items()}
            if kind == "CA":
                rec["pairs_ca"][lie] = {k: cv.ca_pair_score(*v, **cv.BASE) for k, v in cc.items() if sum(v) >= NMIN}
    os.makedirs(EXT, exist_ok=True)
    with open(path, "xb") as fh:
        pickle.dump(rec, fh)
    return path


def extract_dt_one(job):
    cfg, n, rd, tab, part = job
    path = f"{ROOT}/out/ext_dt/{part}_{cfg}_{n}.npy"
    if os.path.exists(path):
        return path
    T = cv.undec_times(f"{rd}/stderr.log"); dts = []
    for r in diag.read_rows(tab):
        if r["out"] == "OTHER-UP":
            continue
        o, t0 = int(r["o"]), float(r["t0"])
        L = T.get(o, []); i = bisect.bisect_right(L, t0)
        dts.append(L[i] - t0 if i < len(L) else np.inf)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    np.save(path, np.array(dts, float))
    return path


def extract_dt():
    J = jobs("E1") + jobs("A") + jobs("B")
    with Pool(6) as pool:
        done = pool.map(extract_dt_one, J, chunksize=1)
    print("dt extracted", len(done))


def extract():
    J = jobs("E1") + jobs("A") + [j for j in jobs("B") if os.path.exists(j[3])]
    with Pool(6, initializer=_init) as pool:
        done = pool.map(extract_one, J, chunksize=1)
    print("extracted", len(done))


def load(part):
    out = []
    for j in jobs(part):
        p = f"{EXT}/{part}_{j[0]}_{j[1]}.pkl"
        if os.path.exists(p):
            net = pickle.load(open(p, "rb"))
            q = f"{ROOT}/out/ext_dt/{part}_{j[0]}_{j[1]}.npy"
            if os.path.exists(q):
                net["dt"] = np.load(q)
                assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= WINDOW, net["bad"]), p
            out.append(net)
    return out


# ------------------------------------------------------------------ calibration of expectations (clean E1 12-21 only)
def calibrate():
    path = f"{ROOT}/out/calib.json"; assert not os.path.exists(path)
    nets = load("E1"); assert len(nets) == 10
    c = np.concatenate([r["c"] for r in nets]).astype(int); b = np.concatenate([r["bad"] for r in nets]).astype(int)
    y = np.concatenate([r["y"] for r in nets]).astype(float)
    qc = [float(y[c == i].mean()) if (c == i).any() else None for i in range(len(CELLS))]
    qcs = [[float(y[(c == i) & (b == s)].mean()) if ((c == i) & (b == s)).any() else None for s in (0, 1)] for i in range(len(CELLS))]
    ncs = [[int(((c == i) & (b == s)).sum()) for s in (0, 1)] for i in range(len(CELLS))]
    qf = [QF_global().get(cl) for cl in CELLS]
    json.dump({"banner": "silence-rate expectations from clean instrumented E1 12-21 (development)", "cells": CELLS,
               "q_cell_direct": qc, "q_cell_state": qcs, "n_cell_state": ncs, "q_frozen": qf,
               "share_BAD": float(b.mean()), "rows": int(len(y))}, open(path, "x"), indent=1)
    print("calibrated; share BAD", round(float(b.mean()), 4), "rows", len(y))


def QF_global():
    global QF
    if QF is None:
        _init()
    return QF


def alt_q_tables():
    """GOOD-state expectations under coarser strata, from clean E1 rows only: flat, rank (k2), own+rank (k1,k2)."""
    nets = load("E1")
    c = np.concatenate([r["c"] for r in nets]).astype(int); g = ~np.concatenate([r["bad"] for r in nets])
    y = np.concatenate([r["y"] for r in nets]).astype(float)
    k1 = np.array([CELLS[i][0] for i in c]); k2 = np.array([CELLS[i][1] for i in c])
    flat = float(y[g].mean())
    rank = {b: float(y[g & (k2 == b)].mean()) for b in (0, 1, 2)}
    ownrank = {(a, b): float(y[g & (k1 == a) & (k2 == b)].mean()) for a in (0, 1) for b in (0, 1, 2)}
    return {"flat": np.full(len(CELLS), flat), "rank": np.array([rank[cl[1]] for cl in CELLS]),
            "ownrank": np.array([ownrank[(cl[0], cl[1])] for cl in CELLS])}


def qarrays():
    J = json.load(open(f"{ROOT}/out/calib.json"))
    qf = np.array([v if v is not None else np.nan for v in J["q_frozen"]], float)
    qcs = np.array([[v if v is not None else np.nan for v in row] for row in J["q_cell_state"]], float)
    qc = np.array([v if v is not None else np.nan for v in J["q_cell_direct"]], float)
    for i in range(len(CELLS)):                                         # empty state cell -> fall back to the cell rate
        for s in (0, 1):
            if np.isnan(qcs[i, s]):
                qcs[i, s] = qc[i]
    return qf, qc, qcs


# ------------------------------------------------------------------ row-level lying (state-aware; stricter than Study C)
LIE5 = ("truthful", "worst_G", "worst_B", "camo_G", "camo_B")
FROZEN_LIE = {"truthful": "truthful", "worst_G": "lying_worst", "worst_B": "lying_worst", "camo_G": "lying_camo",
              "camo_B": "lying_camo", "lying_worst": "lying_worst", "lying_camo": "lying_camo"}


def lie_rows(net, mode, with_dt=False):
    """liars = all insiders as observers. About honest nodes they report SILENT in GOOD state; about insiders MATCH in
    the state named by the mode suffix (_G GOOD, _B BAD; the old names lying_worst / lying_camo mean _B). The worse of the
    two placements is used for every method, so each method faces the lie that hurts it most."""
    o, x, bad, y = net["o"], net["x"], net["bad"].copy(), net["y"].copy()
    dt = net["dt"].copy() if "dt" in net else None
    mal = set(net["mal"])
    if mode == "truthful" or not mal:
        return (bad, y, dt) if with_dt else (bad, y)
    ins_bad = not mode.endswith("_G")
    liar = np.isin(o, list(mal)); ins = np.isin(x, list(mal))
    if mode.startswith("worst") or mode == "lying_worst":
        m1 = liar & ~ins; y[m1] = True; bad[m1] = False
        m2 = liar & ins; y[m2] = False; bad[m2] = ins_bad
        if dt is not None:
            dt[m1] = np.inf; dt[m2] = 0.0 if ins_bad else np.inf
        return (bad, y, dt) if with_dt else (bad, y)
    groups = C.defaultdict(list)
    for i in np.nonzero(liar)[0]:
        groups[(int(o[i]), int(x[i]))].append(int(i))
    for (oo, xx), L in groups.items():
        k = round(0.25 * len(L))
        if xx not in mal:
            sel = [i for i in L if not y[i]][:k]; y[sel] = True; bad[sel] = False
            if dt is not None:
                dt[sel] = np.inf
        else:
            sel = [i for i in L if y[i]][:k]; y[sel] = False; bad[sel] = ins_bad
            if dt is not None:
                dt[sel] = 0.0 if ins_bad else np.inf
    return (bad, y, dt) if with_dt else (bad, y)


# ------------------------------------------------------------------ pair statistics and candidate methods
def pair_stats(net, lie, Q, rows=None):
    qf, qc, qcs = Q
    bad, y = rows if rows is not None else lie_rows(net, lie)
    o, x, c = net["o"].astype(np.int64), net["x"].astype(np.int64), net["c"].astype(int)
    key = o * 4096 + x
    uk, inv = np.unique(key, return_inverse=True)
    sm = lambda w: np.bincount(inv, weights=np.asarray(w, float), minlength=len(uk))   # noqa: E731
    yf = y.astype(float); G = (~bad).astype(float); bi = bad.astype(int)
    q0 = qf[c]; q2 = qcs[c, bi]; q2c = np.clip(q2, 1e-3, 1 - 1e-3)
    P = {"o": uk // 4096, "x": uk % 4096, "n": sm(np.ones(len(y))), "K": sm(yf), "E0": sm(q0), "V0": sm(q0 * (1 - q0)),
         "E2": sm(q2), "V2": sm(q2 * (1 - q2)), "nG": sm(G), "KG": sm(yf * G), "EG": sm(q2 * G), "VG": sm(q2 * (1 - q2) * G)}
    for p in PLLR:
        ll = np.where(y, np.log((q2c + p * (1 - q2c)) / q2c), np.log(1 - p))
        P[f"L{p}"] = sm(ll)
    B_ = bad.astype(float)
    P["nB"] = sm(B_); P["KB"] = sm(yf * B_); P["EB"] = sm(q2 * B_)
    for nm_, tab_ in ALTQ.items():
        P[f"EG_{nm_}"] = sm(tab_[c] * G)
    return P


def fuse(px, s, judged, kmin, agg):
    by = C.defaultdict(list)
    for xi, si, ji in zip(px.tolist(), s.tolist(), judged.tolist()):
        if ji:
            by[xi].append(si)
    out = {}
    for xi, L in by.items():
        if len(L) >= kmin:
            out[xi] = agg(L)
    return out


def wfuse(px, s, w, judged):
    """weighted median over judged observers (weights = scored opportunities), >= 1 observer."""
    by = C.defaultdict(list)
    for xi, si, wi, ji in zip(px.tolist(), s.tolist(), w.tolist(), judged.tolist()):
        if ji:
            by[xi].append((si, wi))
    out = {}
    for xi, L in by.items():
        L.sort(); tot = sum(w for _, w in L); acc = 0.0
        for si, wi in L:
            acc += wi
            if acc >= tot / 2:
                out[xi] = si; break
    return out


def tmean(L):
    L = sorted(L); k = int(len(L) * 0.2)
    L = L[k:len(L) - k] if len(L) - 2 * k >= 1 else L
    return sum(L) / len(L)


def centred(P, s, judged):
    """observer-centred pair scores: subtract each observer's median score over its judged targets (>= 3 targets)."""
    by = C.defaultdict(list)
    for oi, si, ji in zip(P["o"].tolist(), s.tolist(), judged.tolist()):
        if ji:
            by[oi].append(si)
    med = {oi: st.median(L) for oi, L in by.items() if len(L) >= 3}
    return np.array([si - med.get(oi, 0.0) for oi, si in zip(P["o"].tolist(), s.tolist())])


def new_methods(net, lie, Q, rows=None):
    P = pair_stats(net, lie, Q, rows)
    n, K, nG = P["n"], P["K"], P["nG"]
    J, JG, JG8 = n >= NMIN, nG >= NMIN, nG >= 8
    with np.errstate(divide="ignore", invalid="ignore"):
        r0 = (K - P["E0"]) / n                                          # frozen R3 pair score (array re-implementation)
        sc = (K - P["E2"]) / n
        scz = (K - P["E2"]) / np.sqrt(P["V2"])
        z0 = (K - P["E0"]) / np.sqrt(P["V0"])
        ig = (P["KG"] - P["EG"]) / nG
        igz = (P["KG"] - P["EG"]) / np.sqrt(P["VG"])
    px, med, mx = P["x"], st.median, max
    M = {"R3x": fuse(px, r0, J, 3, med), "R0x": fuse(px, r0, J, 1, mx),
         "Z0": fuse(px, z0, J, 3, med),
         "SC": fuse(px, sc, J, 3, med), "SCz": fuse(px, scz, J, 3, med),
         "SC2": fuse(px, sc, J, 2, med), "SC1": fuse(px, sc, J, 1, med), "SCz1": fuse(px, scz, J, 1, med),
         "SCtm": fuse(px, sc, J, 3, tmean), "SCmean": fuse(px, sc, J, 3, lambda L: sum(L) / len(L)),
         "IG": fuse(px, ig, JG, 3, med), "IGz": fuse(px, igz, JG, 3, med), "IG8": fuse(px, ig, JG8, 3, med),
         "IGz8": fuse(px, igz, JG8, 3, med)}
    M["SCoc"] = fuse(px, centred(P, sc, J), J, 3, med)
    M["SCzoc"] = fuse(px, centred(P, scz, J), J, 3, med)
    for p in PLLR:
        M[f"LLR{p}"] = fuse(px, P[f"L{p}"] / n, J, 3, med)              # mean log-likelihood ratio per opportunity
        M[f"LLRs{p}"] = fuse(px, P[f"L{p}"], J, 3, med)                 # total evidence
    with np.errstate(divide="ignore", invalid="ignore"):
        pooled = {}
        agg = C.defaultdict(lambda: [0.0, 0.0, 0.0, 0])
        for xi, ki, ei, vi, ji in zip(px.tolist(), K.tolist(), P["E2"].tolist(), P["V2"].tolist(), J.tolist()):
            if ji:
                a = agg[xi]; a[0] += ki; a[1] += ei; a[2] += vi; a[3] += 1
        for xi, a in agg.items():
            pooled[xi] = (a[0] - a[1]) / math.sqrt(a[2]) if a[2] > 0 else None
    M["SCpool"] = {k: v for k, v in pooled.items() if v is not None}
    # round 2 grid: expectation (SC all rows / IG GOOD rows) x pair minimum n x observer minimum k (median fusion)
    # round 3: lower pair minimums, shrinkage instead of a hard minimum, reliability-weighted median (k = 1)
    for nm in (1, 2, 3):
        M[f"g_SC_n{nm}_k1"] = fuse(px, sc, n >= nm, 1, med)
        M[f"g_IG_n{nm}_k1"] = fuse(px, ig, nG >= nm, 1, med)
        M[f"g_R_n{nm}_k1"] = fuse(px, r0, n >= nm, 1, med)
        with np.errstate(divide="ignore", invalid="ignore"):
            M[f"g_BETA_n{nm}_k1"] = fuse(px, (K + 1) / (n + 2), n >= nm, 1, med)
    for a in (2, 5, 10, 20):
        M[f"s_IG_a{a}"] = fuse(px, (P["KG"] - P["EG"]) / (nG + a), nG >= 1, 1, med)
        M[f"s_SC_a{a}"] = fuse(px, (K - P["E2"]) / (n + a), n >= 1, 1, med)
        M[f"s_R_a{a}"] = fuse(px, (K - P["E0"]) / (n + a), n >= 1, 1, med)
        M[f"s_IGw_a{a}"] = wfuse(px, (P["KG"] - P["EG"]) / (nG + a), nG, nG >= 1)
    a = 5
    for nm_ in ALTQ:                                                     # ablation of the HH-VBF strata
        M[f"s_IG_{nm_}_a{a}"] = fuse(px, (P["KG"] - P[f"EG_{nm_}"]) / (nG + a), nG >= 1, 1, med)
    for w in (0.1, 0.25, 0.5):                                            # partial weight on busy-receiver rows
        num = (P["KG"] - P["EG"]) + w * (P["KB"] - P["EB"])
        M[f"s_HYB_w{w}_a{a}"] = fuse(px, num / (nG + w * P["nB"] + a), (nG + P["nB"]) >= 1, 1, med)
    # trust-filtered fusion (Donega-style discard of untrusted recommenders), two passes, label-free
    sig = (P["KG"] - P["EG"]) / (nG + a); jg = nG >= 1
    first = fuse(px, sig, jg, 1, med)
    for tag, cut in (("tf95", TFTH.get("s_IG_a5")), ("tf20", None)):
        if tag == "tf20":
            v = sorted(first.values()); cut = v[int(0.8 * len(v))] if v else None
        if cut is None:
            continue
        untr = {xi for xi, sv in first.items() if sv > cut}
        keep = np.array([oi not in untr for oi in P["o"].tolist()])
        M[f"s_IG_a5_{tag}"] = fuse(px, sig, jg & keep, 1, med)
    for nm in (5, 8, 10, 14):
        for km in (1, 2, 3):
            M[f"g_SC_n{nm}_k{km}"] = fuse(px, sc, n >= nm, km, med)
            M[f"g_IG_n{nm}_k{km}"] = fuse(px, ig, nG >= nm, km, med)
            M[f"g_R_n{nm}_k{km}"] = fuse(px, r0, n >= nm, km, med)       # frozen expectation, same coverage options
            with np.errstate(divide="ignore", invalid="ignore"):
                M[f"g_BETA_n{nm}_k{km}"] = fuse(px, (K + 1) / (n + 2), n >= nm, km, med)
    return M


def donega(pairs_s):
    """Donega et al. 2026 Eq. (3), adapted: binary Signori opinions (untrusted iff s >= 0) from judged pairs; each recommender
    weighted by its own reputation (share of its judges that trust it; 1 if no judge), recommenders deemed untrusted
    (reputation < 0.5) discarded. Node score = weighted share of untrusted opinions (higher = more suspicious)."""
    m = {k: (1.0 if s >= 0 else 0.0) for k, s in pairs_s.items()}
    judges = C.defaultdict(list)
    for (o, x), v in m.items():
        judges[x].append(v)
    rep = {j: 1.0 - sum(L) / len(L) for j, L in judges.items()}
    by = C.defaultdict(list)
    for (o, x), v in m.items():
        by[x].append((o, v))
    out = {}
    for x, L in by.items():
        num = den = 0.0
        for o, v in L:
            w = rep.get(o, 1.0)
            if w < 0.5:
                continue
            num += w * v; den += w
        if den > 0:
            out[x] = num / den
    return out


def khalil(pairs_r, tau):
    """Khalil et al. guard quorum, adapted: a guard accuses when its pair score exceeds tau (clean pair-level 95th
    percentile); node score = number of accusing guards (>= 1 judged guard)."""
    acc = C.defaultdict(int); seen = set()
    for (o, x), r in pairs_r.items():
        seen.add(x); acc[x] += int(r > tau)
    return {x: acc[x] for x in seen}


def ca_pairs_all(net, rows, blind=False):
    """Signori pair scores (counts as cv.state_counts) from the given (possibly lied) rows, every pair with >= 1 row."""
    bad, y = rows
    cnt = C.defaultdict(lambda: [0, 0, 0, 0])
    idx = y.astype(int) * 2 + (0 if blind else bad.astype(int))
    for oi, xi, k in zip(net["o"].tolist(), net["x"].tolist(), np.broadcast_to(idx, y.shape).tolist()):
        cnt[(oi, xi)][k] += 1
    return {k: (cv.ca_pair_score(*v, **cv.BASE), sum(v)) for k, v in cnt.items()}


def all_scores(net, lie, Q, tau):
    """node -> {method: score} for every method under one lie condition (all methods see the same lied rows)."""
    V = C.defaultdict(dict); fl = FROZEN_LIE[lie]
    for x, v in net["frozen"][fl].items():                               # frozen code (state-free; lie identical)
        for m in ("R0", "R3", "BETA"):
            if v[m] is not None:
                V[x][m] = v[m]
    rows = lie_rows(net, lie)
    CAP = ca_pairs_all(net, rows); CAPb = ca_pairs_all(net, rows, blind=True)
    if lie == "truthful":
        for k, v in net["pairs_ca"]["truthful"].items():                  # same Signori pair scores as the extraction
            assert abs(CAP[k][0] - v) < 1e-12
    for kind, PP in (("CA", CAP), ("CAb", CAPb)):
        by = C.defaultdict(list)
        for (o, x), (sv, nv) in PP.items():
            if nv >= NMIN:
                by[x].append(sv)
        for x, L in by.items():
            V[x][f"{kind}-max"] = max(L)
            if len(L) >= 3:
                V[x][f"{kind}-med"] = st.median(L)
    for nm in (1, 5):
        ps = {k: sv for k, (sv, nv) in CAP.items() if nv >= max(nm, 1)}
        for x, s_ in donega(ps).items():
            V[x][f"DONEGA_n{nm}"] = s_
    for x, s_ in donega({k: sv for k, (sv, nv) in CAP.items() if nv >= NMIN}).items():
        V[x]["DONEGA"] = s_
    for x, s_ in khalil(net["pairs_frozen"][fl], tau[14]).items():
        V[x]["KHALIL"] = s_
    for nm in (1, 2, 3, 5, 8, 10, 14):
        for km in ((1, 2, 3) if nm >= 5 else (1,)):
            by = C.defaultdict(list)
            for (o, x), (sv, nv) in CAP.items():
                if nv >= nm:
                    by[x].append(sv)
            for x, L in by.items():
                if len(L) >= km:
                    V[x][f"g_CA_n{nm}_k{km}"] = st.median(L)
    if "dt" in net and WQ:
        bad3, y3, dt3 = lie_rows(net, lie, with_dt=True)
        assert np.array_equal(dt3 <= WINDOW, bad3)
        o_, x_, c_ = net["o"].astype(np.int64), net["x"].astype(np.int64), net["c"].astype(int)
        uk, inv = np.unique(o_ * 4096 + x_, return_inverse=True); px_ = uk % 4096; po_ = uk // 4096
        sm = lambda w: np.bincount(inv, weights=np.asarray(w, float), minlength=len(uk))   # noqa: E731
        for W, qg in WQ.items():
            G = dt3 > W
            nG_, KG_, EG_ = sm(G), sm(y3 & G), sm(qg[c_] * G)
            for a in (2, 5, 10):
                for xi, sv in fuse(px_, (KG_ - EG_) / (nG_ + a), nG_ >= 1, 1, st.median).items():
                    V[xi][f"s_IG_W{W}_a{a}"] = sv
    M = new_methods(net, lie, Q, rows)
    for m, d in M.items():
        for x, s_ in d.items():
            V[x][m] = s_
    P = pair_stats(net, lie, Q, rows)                                    # Khalil with relaxed guard minimum
    with np.errstate(divide="ignore", invalid="ignore"):
        r0 = (P["K"] - P["E0"]) / P["n"]
    for nm in (5,):
        acc = C.defaultdict(int); seen = set()
        for xi, ri, ni in zip(P["x"].tolist(), r0.tolist(), P["n"].tolist()):
            if ni >= nm:
                seen.add(xi); acc[xi] += int(ri > tau[nm])
        for xi in seen:
            V[xi][f"KHALIL_n{nm}"] = acc[xi]
    return V


# ------------------------------------------------------------------ evaluation helpers
def auc(pos, neg):
    return cv.auc(pos, neg)


def nr95(v):
    v = sorted(v); return v[math.ceil(0.95 * len(v)) - 1]


def check():
    """Reproduction checks: frozen R0/R3/BETA and CA from our extraction vs Study C saved per-network values (part A),
    and the array re-implementation R3x / R0x vs the frozen code (all parts, all lie conditions)."""
    ref = {(r["cfg"], r["seed"]): r for r in json.load(open(f"{CAC}/out/per_network.json"))}
    Q = qarrays(); worst = C.defaultdict(float); cnt = C.Counter()
    for part in ("A", "B", "E1"):
        for net in load(part):
            for lie in LIES:
                if lie not in net["frozen"]:
                    continue
                if part == "A":
                    R = ref[(net["cfg"], net["seed"])]["conds"][lie]
                    for x, v in net["frozen"][lie].items():
                        for m in ("R0", "R3", "BETA"):
                            a, b = v[m], R.get(str(x), {}).get(m)
                            if a is None or b is None:
                                worst[f"A|{m}|none_mismatch"] += float((a is None) != (b is None)); continue
                            worst[f"A|{m}"] = max(worst[f"A|{m}"], abs(a - b)); cnt[f"A|{m}"] += 1
                    for kind in ("CA", "CAb"):
                        for x, (mx, md) in net["ca"][f"{lie}|{kind}"].items():
                            b1, b2 = R[str(x)].get(f"{kind}-max"), R[str(x)].get(f"{kind}-med")
                            worst[f"A|{kind}-max"] = max(worst[f"A|{kind}-max"], abs(mx - b1)); cnt[f"A|{kind}-max"] += 1
                            if (md is None) != (b2 is None):
                                worst[f"A|{kind}-med_none_mismatch"] += 1.0
                            elif md is not None:
                                worst[f"A|{kind}-med"] = max(worst[f"A|{kind}-med"], abs(md - b2)); cnt[f"A|{kind}-med"] += 1
                    worst["A|universe_mismatch"] += float(sorted(ref[(net["cfg"], net["seed"])]["universe"]) != net["universe"])
                    worst["A|active_mismatch"] += float(sorted(ref[(net["cfg"], net["seed"])]["active"]) != net["active"])
                M = new_methods(net, lie, Q)
                for m, mm in (("R3x", "R3"), ("R0x", "R0")):
                    F = {x: v[mm] for x, v in net["frozen"][lie].items() if v[mm] is not None}
                    worst[f"{part}|{m}_keys_mismatch"] += float(set(F) != set(M[m]))
                    for x in F:
                        if x in M[m]:
                            worst[f"{part}|{m}"] = max(worst[f"{part}|{m}"], abs(F[x] - M[m][x])); cnt[f"{part}|{m}"] += 1
    print(json.dumps({"max_abs_diff_or_mismatch_count": worst, "compared": cnt}, indent=1))
    ok = all(v < 1e-9 for k, v in worst.items())
    print("CHECK", "PASS" if ok else "FAIL")


def thresholds(Q, tau):
    nets = load("E1"); T = C.defaultdict(list)
    for net in nets:
        for x, v in all_scores(net, "truthful", Q, tau).items():
            for m, s in v.items():
                T[m].append(s)
    return {m: nr95(v) for m, v in T.items()}


def tau_pair():
    out = {14: nr95([r for net in load("E1") for r in net["pairs_frozen"]["truthful"].values()])}
    Q = qarrays(); v = []
    for net in load("E1"):
        P = pair_stats(net, "truthful", Q)
        with np.errstate(divide="ignore", invalid="ignore"):
            r0 = (P["K"] - P["E0"]) / P["n"]
        v += [ri for ri, ni in zip(r0.tolist(), P["n"].tolist()) if ni >= 5]
    out[5] = nr95(v)
    return out


SHORT = ("s_IG_flat_a5", "s_IG_rank_a5", "s_HYB_w0.25_a5", "s_IG_a5_tf95", "s_IG_a5_tf20", "R3", "R0", "BETA", "CA-med", "CA-max", "g_CA_n1_k1", "g_CA_n2_k1", "g_CA_n5_k1", "DONEGA", "DONEGA_n1", "DONEGA_n5",
         "KHALIL", "KHALIL_n5", "g_R_n2_k1", "s_R_a5", "s_SC_a5", "s_IG_a2", "s_IG_a5", "s_IG_a10", "g_IG_n2_k1", "s_IGw_a5")
_SQ = None
ALTQ, TFTH, WQ = {}, {}, {}
WINS = (0.5, 1.0, 1.5, 2.0, 3.0, 4.0, 6.0, 8.0)


def window_q():
    nets = load("E1")
    c = np.concatenate([r["c"] for r in nets]).astype(int); dt = np.concatenate([r["dt"] for r in nets])
    y = np.concatenate([r["y"] for r in nets]).astype(float); out = {}
    for W in WINS:
        G = dt > W
        out[W] = np.array([y[G & (c == i)].mean() if (G & (c == i)).any() else y[c == i].mean() for i in range(len(CELLS))])
    return out


def _sinit(Q, tau, altq=None, tfth=None, wq=None):
    global _SQ, ALTQ, TFTH, WQ
    _SQ = (Q, tau)
    if altq is not None:
        ALTQ.update(altq)
    if tfth is not None:
        TFTH.update(tfth)
    if wq is not None:
        WQ.update(wq)


def _score(job):
    net, lie = job
    V = all_scores(net, lie, *_SQ)
    return (dict(V), set(net["active"]), set(net["mal"]), net["universe"])


def evaluate():
    Q = qarrays(); tau = tau_pair(); ALTQ.update(alt_q_tables()); WQ.update(window_q())
    TH0 = thresholds(Q, tau); TFTH["s_IG_a5"] = TH0["s_IG_a5"]                # first pass: E1 threshold for the filter
    TH = thresholds(Q, tau)
    for m in ("R0", "R3", "BETA"):                                      # frozen thresholds must reproduce
        assert abs(TH[m] - (0.6944899353472257 if m == "R0" else TF[m])) < 1e-12, (m, TH[m])
    for m in ("CA-max", "CA-med", "CAb-max", "CAb-med"):
        assert abs(TH[m] - CATH[m]) < 1e-12, (m, TH[m], CATH[m])
    res = {"banner": "method development (DEVELOPMENT-ONLY)", "tau_pair_khalil": {str(k): v for k, v in tau.items()}, "thresholds": TH, "parts": {}}
    rng = np.random.Generator(np.random.PCG64(20261028))
    for part in ("A", "B"):
        nets = load(part); by = C.defaultdict(list)
        for net in nets:
            by[net["cfg"]].append(net)
        PR = {}
        for cfg, rs in sorted(by.items()):
            rs.sort(key=lambda r: r["seed"])
            for lie in (LIE5 if cfg in ATT else ("truthful",)):
                with Pool(6, initializer=_sinit, initargs=(Q, tau, dict(ALTQ), dict(TFTH), dict(WQ))) as pool:     # per network: node scores, labels
                    per = pool.map(_score, [(net, lie) for net in rs], chunksize=1)
                methods = sorted({m for V, *_ in per for v in V.values() for m in v})
                for m in methods:
                    P_, N_, Pe, Ne, det, act_n, fa, hon = [], [], [], [], 0, 0, 0, 0
                    perP, perN = [], []
                    for V, act, mal, uni in per:
                        g = lambda x: V.get(x, {}).get(m, -np.inf)       # noqa: E731
                        pp = [g(x) for x in act]; nn = [g(x) for x in uni if x not in mal]
                        perP.append(pp); perN.append(nn); P_ += pp; N_ += nn
                        Pe += [v for v in pp if v != -np.inf]; Ne += [v for v in nn if v != -np.inf]
                        det += sum(v > TH[m] for v in pp if v != -np.inf); act_n += len(act)
                        fa += sum(v > TH[m] for v in nn if v != -np.inf); hon += sum(v != -np.inf for v in nn)
                    row = {"AUC_all": auc(P_, N_) if (cfg in ATT and P_) else None,
                           "AUC_elig": auc(Pe, Ne) if (cfg in ATT and Pe) else None,
                           "elig_active": len(Pe), "active": act_n, "det_all": det / act_n if act_n else None,
                           "FA": fa / hon if hon else None, "honest_elig": hon}
                    PR[f"{cfg}|{lie}|{m}"] = row
                    PR.setdefault("_per", {})[f"{cfg}|{lie}|{m}"] = (perP, perN)
        # bootstrap of truthful AUC_all differences vs R3 and vs CA-med (network clusters, B = 500)
        boot = {}
        for cfg in sorted(c for c in by if c in ATT):
            nn = len(by[cfg]); draws = [rng.choice(nn, size=nn, replace=True) for _ in range(500)]
            methods = [m for m in SHORT if f"{cfg}|truthful|{m}" in PR["_per"]]
            for ref in ("R3", "CA-med", "g_CA_n2_k1"):
                a = PR["_per"][f"{cfg}|truthful|{ref}"]
                for m in methods:
                    b = PR["_per"][f"{cfg}|truthful|{m}"]
                    pool = lambda per, ix: auc([v for i in ix for v in per[0][i]], [v for i in ix for v in per[1][i]])   # noqa: E731
                    reps = [pool(b, ix) - pool(a, ix) for ix in draws]
                    boot[f"{cfg}|{m}-{ref}"] = [float(np.percentile(reps, 2.5)), float(np.percentile(reps, 97.5))]
        PR.pop("_per")
        res["parts"][part] = {"rows": PR, "boot_ci95_truthful_dAUC_all": boot}
    path = f"{ROOT}/out/dev_results.json"
    json.dump(res, open(path, "w"), indent=1, default=float)
    print("written", path)


def selftest():
    ok = []
    ok.append(donega({(1, 5): 0.2, (2, 5): -0.3, (3, 5): -0.1}) == {5: 1 / 3})
    # recommender 9 judged untrusted by both its judges -> discarded
    d = donega({(1, 9): 0.5, (2, 9): 0.1, (9, 5): 0.4, (1, 5): -0.2})
    ok.append(abs(d[5] - 0.0) < 1e-12 and d[9] == 1.0)
    ok.append(khalil({(1, 5): 0.9, (2, 5): 0.1, (3, 5): 0.8}, 0.5) == {5: 2})
    ok.append(tmean([1, 2, 3, 4, 100]) == 3.0)
    net = {"o": np.array([7, 7, 7, 7, 1]), "x": np.array([2, 2, 2, 2, 7]), "bad": np.array([1, 0, 1, 0, 0], bool),
           "y": np.array([0, 1, 0, 0, 0], bool), "mal": [7]}
    b, y = lie_rows(net, "lying_worst"); ok.append(y[:4].all() and not b[:4].any() and y[4] == 0)
    b, y = lie_rows(net, "lying_camo"); ok.append(int(y[:4].sum()) == 2 and not y[4])     # round(0.25*4) = 1 flip
    print("selftest", ok, "ALL PASS" if all(ok) else "FAIL")


if __name__ == "__main__":
    cmd = sys.argv[1]
    {"selftest": selftest, "extract": extract, "extract_dt": extract_dt, "check": check, "calibrate": calibrate, "evaluate": evaluate,
     "emulate": lambda: emulate(sys.argv[2], int(sys.argv[3]))}[cmd]()
