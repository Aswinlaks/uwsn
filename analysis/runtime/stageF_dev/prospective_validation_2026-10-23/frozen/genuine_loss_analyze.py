#!/usr/bin/env python3
"""Genuine-opportunity reception-loss diagnosis - analysis (DEVELOPMENT-ONLY). See ../PLAN.md. Descriptive only:
E1-only expected-silence rates per opportunity set (frozen cells + merge rule); no model fitting, no thresholds."""
import collections as C, json, math, os, statistics as st, sys
import numpy as np
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev")
sys.path.insert(0, f"{DEV}/opp_rule_feasibility_2026-10-23/code"); sys.dont_write_bytecode = True
from analyze import rankdata, spear, merge_map, CELLS                    # noqa: E402  (helpers; frozen merge rule)
OUTD = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
CLEAN = ("E1", "F0d", "K2A0", "D4A0", "FTA0", "CS", "VA0", "V0")
MODES = {"orig": (0, 1), "G": (2, 3), "G_noloss": (2, 4)}


def sign_p(k, n):
    from math import comb
    return min(1.0, 2 * sum(comb(n, i) for i in range(0, min(k, n - k) + 1)) / 2 ** n)


def cellk(k):
    return (int(k[0]), int(k[1]), int(k[2]))


def qmode(runs, ni, si):
    cnt, sil = C.Counter(), C.Counter()
    for r in runs:
        if r["pop"] == "E1":
            for o, x, cc in r["pairs"]:
                for k, v in cc.items():
                    cnt[cellk(k)] += v[ni]; sil[cellk(k)] += v[si]
    lab, left = merge_map(cnt); tot, s_ = C.Counter(), C.Counter()
    for c in CELLS:
        tot[lab[c]] += cnt[c]; s_[lab[c]] += sil[c]
    return {c: s_[lab[c]] / tot[lab[c]] for c in CELLS}, left


def scores(r, q, ni, si):
    J = C.defaultdict(list)
    for o, x, cc in r["pairs"]:
        n = sum(v[ni] for v in cc.values())
        if n >= 14:
            K = sum(v[si] for v in cc.values()); E = sum(v[ni] * q[cellk(k)] for k, v in cc.items()); J[x].append((n, K, E))
    return {x: {"R3": st.median([(K - E) / n for n, K, E in L]), "BETA": st.median([(K + 1) / (n + 2) for n, K, E in L]),
                "pool": sum(K - E for n, K, E in L) / sum(n for n, K, E in L), "nj": len(L)} for x, L in J.items() if len(L) >= 3}


def hist_auc(h):
    """h: list of [dec, lost] per ordered bin -> P(lost value > dec value) + 0.5 ties, and per-bin loss rates."""
    L = sum(b[1] for b in h); Dn = sum(b[0] for b in h); below = 0.0; a = 0.0
    for d, l in h:
        a += l * (below + 0.5 * d); below += d
    return (a / (L * Dn) if L and Dn else None), [(b[1] / (b[0] + b[1]) if b[0] + b[1] else None, b[0] + b[1]) for b in h]


def main():
    runs = json.load(open(f"{OUTD}/extract.json"))
    Q = {m: qmode(runs, *ix) for m, ix in MODES.items()}
    res = {"banner": "DEVELOPMENT-ONLY evaluator-side diagnosis (reused populations; not validation)", "networks": len(runs),
           "q_undersized": {m: v[1] for m, v in Q.items()}, "q_by_mode": {m: {str(c): v[0][c] for c in CELLS} for m, v in Q.items()}, "populations": {}}
    by = C.defaultdict(list)
    for r in runs:
        by[r["pop"]].append(r)
    allnet = C.defaultdict(list)
    for pop in CLEAN + ("ALL",):
        rs = runs if pop == "ALL" else by[pop]; P = {}
        co = C.Counter()
        for r in rs:
            for a, bb, v in r["cat_out"]:
                co[(a, bb)] += v
        cats = C.Counter()
        for (a, bb), v in co.items():
            cats[a] += v
        den = cats["DEC"] + cats["DEC_LATE"] + cats["LOST"]
        P["genuine_opportunities"] = {"total": sum(cats.values()), **dict(cats), "loss_rate": cats["LOST"] / den if den else None,
                                      "loss_denominator": den, "outcome_check": {f"{a}|{bb}": v for (a, bb), v in sorted(co.items())}}
        # node-level rates vs coverage (orig judged observers), per network
        rel = C.defaultdict(list)
        grad = {f"{m}_{s}": [] for m in MODES for s in ("R3", "BETA", "pool")}
        for r in rs:
            sc = {m: scores(r, Q[m][0], *MODES[m]) for m in MODES}
            base = sc["orig"]
            nodes = [x for x in base if all(x in sc[m] for m in MODES)]
            if len(nodes) < 4:
                continue
            cov = [base[x]["nj"] for x in nodes]
            for m in MODES:
                for s in ("R3", "BETA", "pool"):
                    v = spear([sc[m][x][s] for x in nodes], cov)
                    if v is not None:
                        grad[f"{m}_{s}"].append(v)
            nd = r["node"]
            for name, fn in (("loss_rate", lambda c: c.get("LOST", 0) / max(1, c.get("DEC", 0) + c.get("DEC_LATE", 0) + c.get("LOST", 0))),
                             ("nofwd_rate", lambda c: (c.get("SUP", 0) + c.get("NOTELIG", 0) + c.get("OTHERACT", 0)) / max(1, c.get("GEN", 0))),
                             ("sup_rate", lambda c: c.get("SUP", 0) / max(1, c.get("GEN", 0))),
                             ("notelig_rate", lambda c: c.get("NOTELIG", 0) / max(1, c.get("GEN", 0))),
                             ("genuine_share", None)):
                if fn is None:
                    continue
                xs = [x for x in nodes if str(x) in nd]
                v = spear([fn(nd[str(x)]) for x in xs], [base[x]["nj"] for x in xs])
                if v is not None:
                    rel[name].append(v)
        summ = lambda L: {"median": float(np.median(L)), "positive": sum(v > 0 for v in L), "networks": len(L), "sign_p": sign_p(sum(v > 0 for v in L), len(L))}  # noqa: E731
        P["coverage_gradient_scores"] = {k: summ(v) for k, v in grad.items() if v}
        P["coverage_vs_node_rates"] = {k: summ(v) for k, v in rel.items() if v}
        if pop != "ALL":
            # additive decomposition of genuine excess silence (pooled over judged genuine pairs) - loss vs rest, per population
            cellL, cellR, celln = C.Counter(), C.Counter(), C.Counter()
            for r in rs:
                for o, x, cc in r["pairs"]:
                    for k, v in cc.items():
                        celln[cellk(k)] += v[2]; cellL[cellk(k)] += v[3] - v[4]; cellR[cellk(k)] += v[4]
            dl, dr = [], []
            for r in rs:
                acc = C.defaultdict(lambda: [0, 0.0, 0.0])
                for o, x, cc in r["pairs"]:
                    n = sum(v[2] for v in cc.values())
                    if n < 14:
                        continue
                    a = acc[x]; a[0] += n
                    for k, v in cc.items():
                        c_ = cellk(k)
                        if celln[c_]:
                            a[1] += (v[3] - v[4]) - v[2] * cellL[c_] / celln[c_]; a[2] += v[4] - v[2] * cellR[c_] / celln[c_]
                base = scores(r, Q["orig"][0], 0, 1)
                xs = [x for x in acc if x in base and acc[x][0]]
                if len(xs) >= 4:
                    cov = [base[x]["nj"] for x in xs]
                    for lst, i in ((dl, 1), (dr, 2)):
                        v = spear([acc[x][i] / acc[x][0] for x in xs], cov)
                        if v is not None:
                            lst.append(v)
            P["decomposition_vs_coverage"] = {"loss_component": summ(dl), "nonloss_component": summ(dr)}
        # observer-visible variables vs loss (event level)
        H = {}
        for v in rs[0]["hist"]:
            h = [[sum(r["hist"][v][i][0] for r in rs), sum(r["hist"][v][i][1] for r in rs)] for i in range(len(rs[0]["hist"][v]))]
            a, rates = hist_auc(h)
            H[v] = {"AUC_lost_higher": a, "loss_rate_by_bin": [[round(x, 4) if x is not None else None, nn] for x, nn in rates]}
        P["loss_vs_variables"] = H
        res["populations"][pop] = P
    with open(f"{OUTD}/results.json", "x") as fh:
        json.dump(res, fh, indent=1, default=float)
    print("written")


if __name__ == "__main__":
    main()
