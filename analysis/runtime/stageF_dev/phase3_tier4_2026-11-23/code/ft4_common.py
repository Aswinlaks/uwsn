#!/usr/bin/env python3
"""Tier 4 DEVELOPMENT helpers (CCMF v5 design; nothing here is a result). Loads the extracted rows of development
networks and scores them with the frozen v4 functions and the frozen comparators, plus v5 candidates."""
import collections as C, os, pickle, statistics as st, sys
import numpy as np
sys.dont_write_bytecode = True
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev"); MDR = f"{DEV}/method_dev_2026-10-28"; T2 = f"{DEV}/phase3_tier2_2026-11-22"
sys.path.insert(0, f"{MDR}/code"); sys.path.insert(0, f"{T2}/code")
import md, md2, md3, md4, md5, md6, fsens                               # noqa: E402,F401  (md5 installs the vouch model)

T2OUT = f"{T2}/out"


def load_t2d(cfg, n):
    net = pickle.load(open(f"{T2OUT}/ext/T2D_{cfg}_{n}.pkl", "rb"))
    net["dt"] = np.load(f"{T2OUT}/ext_dt/T2D_{cfg}_{n}.npy")
    assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
    z = np.load(f"{T2OUT}/ext_sp/T2D_{cfg}_{n}.npz")
    assert np.array_equal(z["o"], net["o"]) and np.array_equal(z["x"], net["x"])
    return net, z


def frozen_cfg():
    return {"Q": md.qarrays(), "lam": fsens.FROZEN["SHRINK_W"], "zref": fsens.FROZEN["ZREF"], "tau": fsens.FROZEN["cut"]}


def v4_nodes_x(net, z, bad, y, lie, Q, kmin=2, extra_excl=frozenset()):
    """fsens.v4_nodes with extra observers excluded from fusion and corroboration (development oracle / candidates)."""
    IG, CA = md4.pair_level_rows(net, bad, y, np.ones(len(y), bool), Q)
    ex2 = md5.set_aside(IG, CA) | set(extra_excl)
    liars = set(net["mal"]) if lie != "truthful" else set()
    y2, keep = md6.corroborate_m(z, y, bad, set(net["o"].tolist()) - ex2, liars, kmin)
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    return md3.nodes(IG2, CA2, ex2)[0]


def arrays(net, S):
    mal = set(net["mal"]); act = sorted(net["active"]); hon = [x for x in net["universe"] if x not in mal]
    P = np.array([[s.get(x, -np.inf) for x in act] for s in S], float).reshape(len(S), len(act))
    N = np.array([[s.get(x, -np.inf) for x in hon] for s in S], float).reshape(len(S), len(hon))
    return P, N


def pooled_auc(PN, m):
    P = np.concatenate([p[m] for p, n in PN]); N = np.concatenate([n[m] for p, n in PN])
    return md.auc(P, N)


def node_drops(rd):
    """per-node DROP counts from the simulator's [DECISION] log (ground truth; labels only)."""
    import gzip, re
    p = f"{rd}/stderr.log"; fh = open(p, errors="ignore") if os.path.exists(p) else gzip.open(p + ".gz", "rt", errors="ignore")
    rx = re.compile(r"\[DECISION\] node=(\d+) .*act=DROP"); c = C.Counter()
    for line in fh:
        if line.startswith("[DECISION]") and "act=DROP" in line:
            c[int(rx.match(line)[1])] += 1
    return c
