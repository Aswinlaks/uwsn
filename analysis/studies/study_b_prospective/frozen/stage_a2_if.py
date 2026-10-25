#!/usr/bin/env python3
"""Stage A2 (DEVELOPMENT-ONLY, EXPLORATORY): iterative-filtering fusion. See ../STAGE_A2_IF_NOTE.md (written first)."""
import collections as C, json, math, os, statistics as st, sys
import numpy as np
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import stage_a as S                                                     # noqa: E402  (data paths, truth, diag)
diag = S.diag
ITER = 20


def wmedian(vals, ws):
    """lower weighted median"""
    order = sorted(range(len(vals)), key=lambda i: vals[i]); tot = sum(ws); acc = 0.0
    for i in order:
        acc += ws[i]
        if acc >= tot / 2:
            return vals[i]


def if_scores(sc):
    J = [(o, x, p["r"]) for (o, x), p in sc.items() if p["judged"]]
    obs_t = C.defaultdict(list); tgt_o = C.defaultdict(list)
    for o, x, r in J:
        obs_t[o].append((x, r)); tgt_o[x].append((o, r))
    w = {o: 1.0 for o in obs_t}
    for _ in range(ITER):
        c = {x: wmedian([r for _, r in L], [w[o] for o, _ in L]) for x, L in tgt_o.items()}
        e = {o: sum((r - c[x]) ** 2 for x, r in L) / len(L) for o, L in obs_t.items()}
        me = st.median(e.values())
        w = {o: 1.0 / (e[o] + me) if me > 0 else 1.0 for o in e}
    c = {x: wmedian([r for _, r in L], [w[o] for o, _ in L]) for x, L in tgt_o.items()}
    return {x: c[x] for x, L in tgt_o.items() if len(L) >= 3}, w


def r3_scores(sc):
    return {x: s["R3_median3"] for x, s in diag.fuse(sc).items() if s["R3_median3"] is not None}


def lie_camo(sc, liars):
    out = {}
    for k, p in sc.items():
        p = dict(p)
        if k[0] in liars and p["n"] > 0:
            d = round(0.25 * p["n"])
            p["K"] = min(p["n"], p["K"] + d) if k[1] not in liars else max(0, p["K"] - d)
            p["r"] = (p["K"] - p["E"]) / p["n"]
        out[k] = p
    return out


def nr95(v):
    v = sorted(v); return v[math.ceil(0.95 * len(v)) - 1]


def auc(p, n):
    p, n = np.array(p), np.array(n)
    return float(((p[:, None] > n[None, :]).sum() + 0.5 * (p[:, None] == n[None, :]).sum()) / (len(p) * len(n)))


def main():
    q = diag.solve_q("O1")[0]
    res = {"banner": "DEVELOPMENT-ONLY / EXPLORATORY Stage A2 - existing data, previously used"}
    clean = {}
    for g, (seeds, tab) in S.CLEAN.items():
        for n in seeds:
            sc = diag.pairs("O1", tab(n), q)
            clean[(g, n)] = {"R3": r3_scores(sc), "IF": if_scores(sc)[0]}
    T = {m: nr95([v for k in clean if k[0] == "E1" for v in clean[k][m].values()]) for m in ("R3", "IF")}
    res["thresholds_E1_only"] = T
    test = [k for k in clean if k[0] != "E1"]
    res["clean_78"] = {}
    for m in ("R3", "IF"):
        rates = [np.mean([v > T[m] for v in clean[k][m].values()]) for k in test if clean[k][m]]
        k_ = sum(sum(v > T[m] for v in clean[k][m].values()) for k in test); n_ = sum(len(clean[k][m]) for k in test)
        res["clean_78"][m] = {"pooled": f"{k_}/{n_}", "rate": k_ / n_, "share_gt_0.05": float(np.mean(np.array(rates) > 0.05)),
                              "share_gt_0.10": float(np.mean(np.array(rates) > 0.10)), "max": float(max(rates))}
    acc = {c: {m: C.Counter() for m in ("R3", "IF")} for c in ("truthful", "lying_worst", "lying_camo")}
    pn = {c: {m: ([], []) for m in ("R3", "IF")} for c in acc}
    wts = {"lying_worst": ([], []), "lying_camo": ([], []), "truthful": ([], [])}
    for g, (seeds, tab, rd) in S.ATTACK.items():
        for n in seeds:
            mal, act, _ = S.truth(rd(n), n)
            sc = diag.pairs("O1", tab(n), q)
            for c, s in (("truthful", sc), ("lying_worst", diag.lie(sc, mal)), ("lying_camo", lie_camo(sc, mal))):
                ifs, w = if_scores(s)
                vals = {"R3": r3_scores(s), "IF": ifs}
                mw = st.median(w.values()) if w else 1.0
                wts[c][0].extend(w[o] / mw for o in w if o in mal); wts[c][1].extend(w[o] / mw for o in w if o not in mal)
                for m, V in vals.items():
                    a = acc[c][m]; hon = [x for x in V if x not in mal]
                    a["active"] += len(act); a["eligible_active"] += sum(1 for x in act if x in V)
                    a["detected"] += sum(1 for x in act if x in V and V[x] > T[m])
                    a["honest"] += len(hon); a["honest_FA"] += sum(1 for x in hon if V[x] > T[m])
                    pn[c][m][0].extend(V[x] for x in act if x in V); pn[c][m][1].extend(V[x] for x in hon)
    res["attack_38"] = {c: {m: {**dict(a), "det_elig": a["detected"] / a["eligible_active"], "det_all": a["detected"] / a["active"],
                                "FA": a["honest_FA"] / a["honest"], "node_auc": auc(*pn[c][m])} for m, a in d.items()} for c, d in acc.items()}
    res["observer_weight_relative_to_network_median"] = {c: {"liars_median": float(np.median(v[0])) if v[0] else None,
                                                             "honest_median": float(np.median(v[1]))} for c, v in wts.items()}
    with open(os.path.join(S.ROOT, "out", "stage_a2_if_results.json"), "x") as fh:
        json.dump(res, fh, indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
