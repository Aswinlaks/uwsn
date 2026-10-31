#!/usr/bin/env python3
"""Exploratory (development data only; no hypothesis test): how close each method's AUC_all is to the best AUC_all
reachable with its own coverage. A node a method cannot judge is scored -inf, so with mid-ranks an unjudged active
dropper loses to every judged honest node and ties with unjudged ones; even a perfect ranking of the judged nodes then
reaches at most  ceiling = p + 0.5 (1 - p)(1 - h),  p = share of active droppers judged, h = share of honest nodes
judged (pooled over networks). Usage: ceiling.py  ->  ../out/ceiling.json"""
import collections as C, json, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, fv2, fv3, fv4                                                 # noqa: E402

METHODS = ("v4", "v3", "g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1")


def main():
    Q, tau, TH, init = fv3.setup()
    nets = [(n, p) for p in ("A", "B", "V") for n in md.load(p) if n["cfg"] in md.ATT] + \
           [(n, "V2") for n in fv2.load_v2() if n["cfg"] in md.ATT]
    with Pool(4, initializer=fv4._init, initargs=init) as pool:
        out = pool.map(fv4.job, [(n, p, "truthful", Q, tau) for n, p in nets], chunksize=1)
    acc = C.defaultdict(lambda: {"P": [], "N": []})
    for (n, p), (R, _) in zip(nets, out):
        act, mal = set(n["active"]), set(n["mal"])
        for m in METHODS:
            acc[(n["cfg"], m)]["P"] += [R.get(x, {}).get(m, -np.inf) for x in act]
            acc[(n["cfg"], m)]["N"] += [R.get(x, {}).get(m, -np.inf) for x in n["universe"] if x not in mal]
    res = {}
    for (c, m), v in acc.items():
        P, N = np.array(v["P"]), np.array(v["N"]); p, h = np.isfinite(P).mean(), np.isfinite(N).mean()
        a = md.auc(P, N); ceil = p + 0.5 * (1 - p) * (1 - h)
        res[f"{c}|{m}"] = {"AUC": a, "judged_droppers": p, "judged_honest": h, "ceiling": ceil, "gap": ceil - a,
                           "AUC_on_judged_droppers": md.auc(P[np.isfinite(P)], N)}
    json.dump(res, open(f"{ROOT}/out/ceiling.json", "w"), indent=1)
    for c in md.ATT:
        print(c, " | ".join(f"{m} AUC {res[f'{c}|{m}']['AUC']:.3f} ceil {res[f'{c}|{m}']['ceiling']:.3f} (judged droppers "
                             f"{res[f'{c}|{m}']['judged_droppers']:.3f}, honest {res[f'{c}|{m}']['judged_honest']:.3f})" for m in METHODS))


if __name__ == "__main__":
    main()
