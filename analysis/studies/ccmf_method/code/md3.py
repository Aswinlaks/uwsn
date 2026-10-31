#!/usr/bin/env python3
"""v3 development (DEVELOPMENT-ONLY; see ../DEV_NOTE_V3.md): observer consistency filtering on top of v2.
Reuses md, md2, fv2 unchanged. Development data: parts A, B, V, V2. Commands: evaluate"""
import collections as C, json, os, statistics as st, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, fv2                                                     # noqa: E402

COMPS = ("g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1")
CFG = {}                                                                # thresholds set before the worker pools start


def pair_level(net, lie, Q):
    """v2's two pair-level evidences from the same (possibly lied) rows: clear-channel information-weighted excess
    silence (pairs with >= 1 clear-channel opportunity) and Signori pair score (pairs with >= 2 opportunities)."""
    bad, y = md.lie_rows(net, lie)
    qcs = Q[2]
    o, x, c = net["o"].astype(np.int64), net["x"].astype(np.int64), net["c"].astype(int)
    uk, inv = np.unique(o * 4096 + x, return_inverse=True)
    sm = lambda w: np.bincount(inv, weights=np.asarray(w, float), minlength=len(uk))   # noqa: E731
    G = ~bad; yf = y.astype(float); q = qcs[c, 0]; w = 1.0 / np.clip(q, 1e-3, 1 - 1e-3)
    nG = sm(G); sc = sm((yf - q) * w * G) / (sm(w * G) + md2.SHRINK_W)
    IG = {(int(k // 4096), int(k % 4096)): float(s) for k, s, n in zip(uk.tolist(), sc.tolist(), nG.tolist()) if n >= 1}
    CA = {k: sv for k, (sv, nv) in md.ca_pairs_all(net, (bad, y)).items() if nv >= 2}
    return IG, CA


def zs(m, v):
    return (v - md2.ZREF[m][0]) / md2.ZREF[m][1]


def nodes(IG, CA, excl=frozenset(), wts=None):
    """v2 node scores (robust-z mean of the two component medians), optionally excluding or weighting observers."""
    out = {}
    for name, P in (("IGwf_a5", IG), ("g_CA_n2_k1", CA)):
        by = C.defaultdict(list)
        for (o, x), s in P.items():
            if o not in excl:
                by[x].append((s, 1.0 if wts is None else wts.get(o, 1.0)))
        for x, L in by.items():
            if wts is None:
                med = st.median([s for s, _ in L])
            else:
                L.sort(); tot = sum(wv for _, wv in L); acc = 0.0; med = L[-1][0]
                for s, wv in L:
                    acc += wv
                    if acc >= tot / 2:
                        med = s; break
            out.setdefault(x, []).append(zs(name, med))
    return {x: sum(v) / len(v) for x, v in out.items()}, None


def comp_nodes(IG, CA):
    res = {}
    for name, P in (("IGwf_a5", IG), ("g_CA_n2_k1", CA)):
        by = C.defaultdict(list)
        for (o, x), s in P.items():
            by[x].append(s)
        res[name] = {x: zs(name, st.median(L)) for x, L in by.items()}
    return res


def deviation(IG, CA):
    """per observer: median over its targets of the mean absolute robust-z gap between its pair evidence and the
    component's node-level value (>= 2 targets required)."""
    cn = comp_nodes(IG, CA); per = C.defaultdict(lambda: C.defaultdict(list))
    for name, P in (("IGwf_a5", IG), ("g_CA_n2_k1", CA)):
        for (o, x), s in P.items():
            per[o][x].append(abs(zs(name, s) - cn[name][x]))
    return {o: st.median([sum(v) / len(v) for v in T.values()]) for o, T in per.items() if len(T) >= 2}


def if_weights(IG, CA, iters=10):
    """iterative-filtering weights (de Kerchove and Van Dooren style) on the robust-z pair evidence."""
    w = None
    for _ in range(iters):
        nd = comp_nodes_w(IG, CA, w)
        err = C.defaultdict(list)
        for name, P in (("IGwf_a5", IG), ("g_CA_n2_k1", CA)):
            for (o, x), s in P.items():
                if x in nd[name]:
                    err[o].append((zs(name, s) - nd[name][x]) ** 2)
        e = {o: sum(v) / len(v) for o, v in err.items()}
        me = st.median(list(e.values())) if e else 1.0
        w = {o: 1.0 / (ev + me) for o, ev in e.items()}
    return w


def comp_nodes_w(IG, CA, w):
    if w is None:
        return comp_nodes(IG, CA)
    res = {}
    for name, P in (("IGwf_a5", IG), ("g_CA_n2_k1", CA)):
        by = C.defaultdict(list)
        for (o, x), s in P.items():
            by[x].append((s, w.get(o, 1.0)))
        r = {}
        for x, L in by.items():
            L.sort(); tot = sum(wv for _, wv in L); acc = 0.0; med = L[-1][0]
            for s, wv in L:
                acc += wv
                if acc >= tot / 2:
                    med = s; break
            r[x] = zs(name, med)
        res[name] = r
    return res


def job(args):
    net, lie, Q, tau = args
    R = md2.ensemble(md2.scores_job((net, lie, Q, tau)))
    IG, CA = pair_level(net, lie, Q)
    v2, _ = nodes(IG, CA)
    chk = max([abs(v2[x] - R[x]["E_IGwf_CA2"]) for x in v2 if "E_IGwf_CA2" in R.get(x, {})] or [0.0])
    out = {x: {m: R[x][m] for m in COMPS + ("E_IGwf_CA2",) if m in R[x]} for x in R}
    for x, s in v2.items():
        out.setdefault(x, {})["v2"] = s
    D = deviation(IG, CA)
    for tag in ("cf90", "cf95", "cf99", "cf975"):
        if tag in CFG:
            excl = {o for o, d in D.items() if d > CFG[tag]}
            for x, s in nodes(IG, CA, excl)[0].items():
                out.setdefault(x, {})[tag] = s
    for tag in ("cf95", "cf90"):                                          # two rounds: deviations recomputed without round-1 exclusions
        if tag in CFG:
            ex1 = {o for o, d in D.items() if d > CFG[tag]}
            IG2 = {k: v for k, v in IG.items() if k[0] not in ex1}; CA2 = {k: v for k, v in CA.items() if k[0] not in ex1}
            D2 = deviation(IG2, CA2)
            ex2 = ex1 | {o for o, d in D2.items() if d > CFG[tag]}
            for x, s in nodes(IG, CA, ex2)[0].items():
                out.setdefault(x, {})[tag + "x2"] = s
    for x, s in nodes(IG, CA, wts=if_weights(IG, CA))[0].items():
        out.setdefault(x, {})["if"] = s
    return out, chk, D


def _init(altq, tfth, wq, zref, cfg):
    md.ALTQ.update(altq); md.TFTH.update(tfth); md.WQ.update(wq); md2.ZREF.update(zref); CFG.update(cfg)


def evaluate():
    Q, tau, TH = fv2.setup()
    init = (dict(md.ALTQ), dict(md.TFTH), dict(md.WQ), dict(md2.ZREF))
    e1 = md.load("E1")
    with Pool(6, initializer=_init, initargs=init + ({},)) as pool:
        E = pool.map(job, [(n, "truthful", Q, tau) for n in e1], chunksize=1)
    Dall = np.array([d for _, _, D in E for d in D.values()])
    CFG.update({"cf90": float(np.percentile(Dall, 90)), "cf95": float(np.percentile(Dall, 95)), "cf975": float(np.percentile(Dall, 97.5)), "cf99": float(np.percentile(Dall, 99))})
    print("E1 deviation cut-offs", CFG, "observers", len(Dall), "max v2 reproduction gap (E1)", max(c for _, c, _ in E))
    nets = [n for p in ("A", "B", "V") for n in md.load(p) if n["cfg"] in md.ATT] + [n for n in fv2.load_v2() if n["cfg"] in md.ATT]
    J = [(n, lie, Q, tau) for n in nets for lie in md.LIE5]
    with Pool(6, initializer=_init, initargs=init + (dict(CFG),)) as pool:
        out = pool.map(job, J, chunksize=1)
    acc = C.defaultdict(lambda: {"P": [], "N": []}); gap = 0.0
    for (n, lie, _, _), (R, chk, _) in zip(J, out):
        gap = max(gap, chk); act, mal = set(n["active"]), set(n["mal"])
        part = "V2" if n["seed"] >= 351 else ("V" if n["seed"] >= 301 else ("B" if n["seed"] >= 281 else "A"))
        for m in ("v2", "cf90", "cf95", "cf975", "cf99", "if", "cf95x2", "cf90x2") + COMPS:
            for key in (f"{part}|{n['cfg']}|{lie}|{m}", f"ALL|{n['cfg']}|{lie}|{m}"):
                acc[key]["P"] += [R.get(x, {}).get(m, -np.inf) for x in act]
                acc[key]["N"] += [R.get(x, {}).get(m, -np.inf) for x in n["universe"] if x not in mal]
    res = {k: md.auc(v["P"], v["N"]) for k, v in acc.items()}
    json.dump({"cutoffs": CFG, "max_v2_reproduction_gap": gap, "auc": res}, open(f"{ROOT}/out/dev3_results.json", "w"), indent=1)
    print("max v2 reproduction gap (dev):", gap)
    conds = ("S75", "S30", "ENV", "V06", "AF30")
    g = lambda c, l, m: res[f"ALL|{c}|{l}|{m}"]                          # noqa: E731
    for m in ("v2", "cf90", "cf95", "cf975", "cf99", "if", "cf95x2", "cf90x2") + COMPS:
        t = [g(c, "truthful", m) for c in conds]
        w = [min(g(c, "worst_G", m), g(c, "worst_B", m)) for c in conds]
        cm = [min(g(c, "camo_G", m), g(c, "camo_B", m)) for c in conds]
        print(f"{m:12s} truth " + " ".join(f"{v:.3f}" for v in t) + " | worst " + " ".join(f"{v:.3f}" for v in w) +
              " | camo " + " ".join(f"{v:.3f}" for v in cm))


if __name__ == "__main__":
    {"evaluate": evaluate}[sys.argv[1]]()
