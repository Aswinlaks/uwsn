#!/usr/bin/env python3
"""v2 development (DEVELOPMENT-ONLY; see ../DEV_NOTE_V2.md). Reuses the sealed md.py unchanged; adds candidate scorers.
Development data: parts A, B, V. Commands: evaluate"""
import collections as C, json, math, os, statistics as st, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md                                                               # noqa: E402

BASE = ("s_IG_a5", "s_SC_a5", "g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1", "R3", "CA-med", "s_HYB_w0.1_a5", "s_HYB_w0.25_a5",
        "s_IG_a5_tf95", "s_IG_a2", "s_IG_a10")
ENS = {"E_IG_SC": ("s_IG_a5", "s_SC_a5"), "E_IG_CA2": ("s_IG_a5", "g_CA_n2_k1"), "E_IG_CA1": ("s_IG_a5", "g_CA_n1_k1"),
       "E_IG_SC_CA2": ("s_IG_a5", "s_SC_a5", "g_CA_n2_k1"), "E_IG_DON": ("s_IG_a5", "DONEGA_n1"),
       "E_IGw_CA2": ("IGw_a5", "g_CA_n2_k1"), "E_IGwf_CA2": ("IGwf_a5", "g_CA_n2_k1"), "E_IGw_CA1": ("IGw_a5", "g_CA_n1_k1"), "E_IGw_DON": ("IGw_a5", "DONEGA_n1"),
       "E_IGw_SC": ("IGw_a5", "s_SC_a5"), "E_LLR_CA2": ("IGLLR0.3_a5", "g_CA_n2_k1"),
       "E_IGw2_CA2": ("IGw_a5", "IGw_a5", "g_CA_n2_k1"), "E_IGw_CA2_DON": ("IGw_a5", "g_CA_n2_k1", "DONEGA_n1"),
       "E_IGw2_CA2_DON": ("IGw_a5", "IGw_a5", "g_CA_n2_k1", "DONEGA_n1")}
ZREF = {}                                                               # method -> (median, scale) of E1 honest scores


def _shrink_w():
    """fixed shrinkage for IGwf: 5 opportunities of mean weight, mean expected clear-channel silence over clean E1 rows."""
    nets = md.load("E1"); Q = md.qarrays()
    q = np.concatenate([Q[2][n["c"].astype(int), 0] for n in nets])
    return 5.0 / float(np.mean(q))


SHRINK_W = _shrink_w()


def extra(net, lie, Q):
    """new pair-level candidates from the same (possibly lied) rows."""
    bad, y, _ = md.lie_rows(net, lie, with_dt=True) if "dt" in net else (*md.lie_rows(net, lie), None)
    qf, qc, qcs = Q
    o, x, c = net["o"].astype(np.int64), net["x"].astype(np.int64), net["c"].astype(int)
    uk, inv = np.unique(o * 4096 + x, return_inverse=True); px = uk % 4096
    sm = lambda w: np.bincount(inv, weights=np.asarray(w, float), minlength=len(uk))   # noqa: E731
    G = ~bad; yf = y.astype(float); q = qcs[c, 0]; qcl = np.clip(q, 1e-3, 1 - 1e-3)
    nG, KG, EG = sm(G), sm(yf * G), sm(q * G)
    out = {}
    for p in (0.3, 0.5):
        ll = np.where(y, np.log((qcl + p * (1 - qcl)) / qcl), np.log(1 - p)) * G
        out[f"IGLLR{p}_a5"] = md.fuse(px, sm(ll) / (nG + 5), nG >= 1, 1, st.median)
    sig = (KG - EG) / (nG + 5)
    out["IG_n2"] = md.fuse(px, sig, nG >= 2, 1, st.median)
    out["IG_n3"] = md.fuse(px, sig, nG >= 3, 1, st.median)
    out["IG_cap5"] = md.wfuse(px, sig, np.minimum(nG, 5), nG >= 1)
    out["IG_cap10"] = md.wfuse(px, sig, np.minimum(nG, 10), nG >= 1)
    w = 1.0 / qcl                                                        # information weighting of clear-channel rows
    out["IGw_a5"] = md.fuse(px, sm((yf - q) * w * G) / (sm(w * G) + 5 / max(float(np.mean(q)), 1e-3)), nG >= 1, 1, st.median)
    out["IGwf_a5"] = md.fuse(px, sm((yf - q) * w * G) / (sm(w * G) + SHRINK_W), nG >= 1, 1, st.median)   # fixed constant
    return out


TF_ENS = {}                                                             # E1 threshold of E_IGwf_CA2 (set before use)


def filtered(net, lie, Q, untrusted):
    """IGwf and coverage-matched CA recomputed without the pairs reported by untrusted observers; robust-z ensemble."""
    bad, y = md.lie_rows(net, lie)
    qf, qc, qcs = Q
    o, x, c = net["o"].astype(np.int64), net["x"].astype(np.int64), net["c"].astype(int)
    uk, inv = np.unique(o * 4096 + x, return_inverse=True); px, po = uk % 4096, uk // 4096
    sm = lambda w: np.bincount(inv, weights=np.asarray(w, float), minlength=len(uk))   # noqa: E731
    G = ~bad; yf = y.astype(float); q = qcs[c, 0]; w = 1.0 / np.clip(q, 1e-3, 1 - 1e-3)
    keep = np.array([oi not in untrusted for oi in po.tolist()])
    ig = md.fuse(px, sm((yf - q) * w * G) / (sm(w * G) + SHRINK_W), (sm(G) >= 1) & keep, 1, st.median)
    by = C.defaultdict(list)
    for (oi, xi), (sv, nv) in md.ca_pairs_all(net, (bad, y)).items():
        if nv >= 2 and oi not in untrusted:
            by[xi].append(sv)
    ca = {xi: st.median(L) for xi, L in by.items()}
    out = {}
    for xi in set(ig) | set(ca):
        zs = []
        if xi in ig:
            zs.append((ig[xi] - ZREF["IGwf_a5"][0]) / ZREF["IGwf_a5"][1])
        if xi in ca:
            zs.append((ca[xi] - ZREF["g_CA_n2_k1"][0]) / ZREF["g_CA_n2_k1"][1])
        out[xi] = sum(zs) / len(zs)
    return out


def scores_job(job):
    net, lie, Q, tau = job
    V = md.all_scores(net, lie, Q, tau)
    R = C.defaultdict(dict)
    for xi, v in V.items():
        for m in BASE:
            if m in v:
                R[xi][m] = v[m]
    for m, d in extra(net, lie, Q).items():
        for xi, s in d.items():
            R[xi][m] = s
    if TF_ENS:                                                           # two-pass trust filtering of observers
        R = ensemble(R)
        untr = {xi for xi, v in R.items() if v.get("E_IGwf_CA2", -np.inf) > TF_ENS["thr"]}
        for xi, s in filtered(net, lie, Q, untr).items():
            R[xi]["E_IGwf_CA2_tf"] = s
        untr20 = set()
        vals = sorted(v["E_IGwf_CA2"] for v in R.values() if "E_IGwf_CA2" in v)
        if vals:
            cut = vals[int(0.8 * len(vals))]
            untr20 = {xi for xi, v in R.items() if v.get("E_IGwf_CA2", -np.inf) > cut}
        for xi, s in filtered(net, lie, Q, untr20).items():
            R[xi]["E_IGwf_CA2_tf20"] = s
    return dict(R)


def _init(altq, tfth, wq):
    md.ALTQ.update(altq); md.TFTH.update(tfth); md.WQ.update(wq)


def ensemble(R):
    for name, comps in ENS.items():
        for xi, v in R.items():
            zs = [(v[m] - ZREF[m][0]) / ZREF[m][1] for m in comps if m in v]
            if zs:
                v[name] = sum(zs) / len(zs)
    return R


def evaluate():
    Q = md.qarrays(); tau = md.tau_pair(); md.ALTQ.update(md.alt_q_tables()); md.WQ.update(md.window_q())
    TH0 = md.thresholds(Q, tau); md.TFTH["s_IG_a5"] = TH0["s_IG_a5"]
    e1 = md.load("E1")
    with Pool(6, initializer=_init, initargs=(dict(md.ALTQ), dict(md.TFTH), dict(md.WQ))) as pool:
        E = pool.map(scores_job, [(n, "truthful", Q, tau) for n in e1], chunksize=1)
    allm = sorted({m for R in E for v in R.values() for m in v})
    for m in allm:                                                       # robust z reference from clean E1 honest nodes
        v = np.array([r[m] for R in E for r in R.values() if m in r])
        med = float(np.median(v)); mad = float(np.median(np.abs(v - med))) * 1.4826
        ZREF[m] = (med, mad if mad > 0 else float(np.std(v)) or 1.0)
    E = [ensemble(R) for R in E]
    TF_ENS["thr"] = md.nr95([r["E_IGwf_CA2"] for R in E for r in R.values() if "E_IGwf_CA2" in r])
    with Pool(6, initializer=_init, initargs=(dict(md.ALTQ), dict(md.TFTH), dict(md.WQ))) as pool:     # E1 with the filter
        E = pool.map(scores_job, [(n, "truthful", Q, tau) for n in e1], chunksize=1)
    E = [ensemble(R) for R in E]
    TH = {m: md.nr95([r[m] for R in E for r in R.values() if m in r]) for m in sorted({m for R in E for v in R.values() for m in v})}
    res = {"thresholds": TH, "rows": {}}
    for part in ("A", "B", "V"):
        nets = [n for n in md.load(part) if n["cfg"] in md.ATT]
        jobs = [(n, lie, Q, tau) for n in nets for lie in md.LIE5]
        with Pool(6, initializer=_init, initargs=(dict(md.ALTQ), dict(md.TFTH), dict(md.WQ))) as pool:
            out = pool.map(scores_job, jobs, chunksize=1)
        for (net, lie, _, _), R in zip(jobs, out):
            R = ensemble(R)
            key = (part, net["cfg"], lie)
            act, mal, uni = set(net["active"]), set(net["mal"]), net["universe"]
            for m in TH:
                pp = [R.get(xi, {}).get(m, -np.inf) for xi in act]; nn = [R.get(xi, {}).get(m, -np.inf) for xi in uni if xi not in mal]
                d = res["rows"].setdefault(f"{part}|{net['cfg']}|{lie}|{m}", {"P": [], "N": []})
                d["P"] += pp; d["N"] += nn
    summ = {}
    for k, d in res["rows"].items():
        summ[k] = md.auc(d["P"], d["N"])
    pooled = C.defaultdict(lambda: {"P": [], "N": []})                  # pooled over parts per condition
    for k, d in res["rows"].items():
        part, cfg, lie, m = k.split("|")
        pooled[f"ALL|{cfg}|{lie}|{m}"]["P"] += d["P"]; pooled[f"ALL|{cfg}|{lie}|{m}"]["N"] += d["N"]
    for k, d in pooled.items():
        summ[k] = md.auc(d["P"], d["N"])
    json.dump({"thresholds": TH, "auc": summ}, open(f"{ROOT}/out/dev2_results.json", "w"), indent=1, default=float)
    print("written dev2_results.json")


if __name__ == "__main__":
    {"evaluate": evaluate}[sys.argv[1]]()
