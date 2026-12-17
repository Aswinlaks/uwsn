#!/usr/bin/env python3
"""Tier 4 DEVELOPMENT: CCMF v5 candidate scoring (nothing here is a result). Built on the frozen v4 functions."""
import collections as C, statistics as st
import numpy as np
from ft4_common import md, md2, md3, md4, md5, md6, fsens
from ft4_cred import pair_counts, fit, audited


def credibility(z, y, dt, frac, eps, gain_thr, w_con=8.0):
    N, K = pair_counts(z, y, dt, frac, w_con)
    q, info = fit(N, K, eps)
    disc = {a for a, v in q.items() if v > 0.5} if info["gain"] > gain_thr else set()
    return disc, q, info


def v5_nodes(net, z, bad, y, dt, lie, Q, cred=None, corr="full", frac=0.1, neutral=True, kmin=2):
    """v4 with discredited observers removed from every step (evidence, filter, corroboration, fusion).
    corr: 'full' (v4 corroboration on every event), 'audit' (only audited events), 'none'."""
    disc = set(cred or ())
    keep0 = ~np.isin(net["o"], list(disc)) if disc else np.ones(len(y), bool)
    IG, CA = md4.pair_level_rows(net, bad, y, keep0, Q)
    ex2 = md5.set_aside(IG, CA) | disc
    liars = set(net["mal"]) if lie != "truthful" else set()
    src = set(net["o"].tolist()) - ex2
    if corr == "none":
        y2, keep = y, keep0
    else:
        if corr == "audit":
            au = audited(z["s"], z["p"], frac)
            zz = {k: z[k] for k in ("o", "x", "s", "p", "u")}
            ev = z["ev"]; zz["ev"] = ev[audited(ev[:, 2], ev[:, 3], frac)] if len(ev) else ev
            yy = y.copy(); y2a, keepa = md6.corroborate_m(zz, np.where(au, y, False), bad, src, liars, kmin)
            y2 = np.where(au, y2a, y); keep = np.where(au, keepa, True) & keep0
        else:
            y2, keep = md6.corroborate_m(z, y, bad, src, liars, kmin); keep = keep & keep0
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    out = md3.nodes(IG2, CA2, ex2)[0]
    if neutral:
        for x in net["universe"]:
            out.setdefault(x, 0.0)
    return out


def v5_peel(net, z, bad, y, dt, lie, Q, disc0, thr, rounds=5, corr="full", frac=0.1, neutral=True):
    """iterative peeling: nodes scored above thr are discredited as observers, then everything is rescored."""
    disc = set(disc0); s = None
    for _ in range(rounds):
        s = v5_nodes(net, z, bad, y, dt, lie, Q, disc, corr, frac, neutral)
        new = disc0 | {x for x, v in s.items() if v > thr}
        if new == disc:
            break
        disc = new
    return s


FUSE = {"med": lambda v: float(np.median(v)), "mean": lambda v: float(np.mean(v)),
        "trim20": lambda v: float(np.mean(np.sort(v)[int(0.2 * len(v)):len(v) - int(0.2 * len(v))] if len(v) >= 5 else np.median(v))),
        "q75": lambda v: float(np.percentile(v, 75)), "hl": lambda v: float(np.median([(a + b) / 2 for i, a in enumerate(v) for b in v[i:]]))}


def pair_evidence(net, z, bad, y, lie, Q, disc, corr="full", frac=0.1, kmin=2):
    """v4 pair evidence (IG, CA) after the consistency filter and corroboration, discredited observers removed."""
    keep0 = ~np.isin(net["o"], list(disc)) if disc else np.ones(len(y), bool)
    IG, CA = md4.pair_level_rows(net, bad, y, keep0, Q)
    ex2 = md5.set_aside(IG, CA) | set(disc)
    liars = set(net["mal"]) if lie != "truthful" else set()
    src = set(net["o"].tolist()) - ex2
    if corr == "none":
        y2, keep = y, keep0
    else:
        y2, keep = md6.corroborate_m(z, y, bad, src, liars, kmin); keep = keep & keep0
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    return ({k: v for k, v in IG2.items() if k[0] not in ex2}, {k: v for k, v in CA2.items() if k[0] not in ex2})


def fuse_nodes(IG, CA, fuse, zref, universe=None):
    """node score = mean over the components of the robust-z of the fused pair evidence (zref per fusion rule)."""
    out = {}
    for name, P in (("IG", IG), ("CA", CA)):
        by = C.defaultdict(list)
        for (o, x), s in P.items():
            by[x].append(s)
        for x, L in by.items():
            v = FUSE[fuse](np.array(L, float))
            out.setdefault(x, []).append((v - zref[fuse][name][0]) / zref[fuse][name][1])
    out = {x: sum(v) / len(v) for x, v in out.items()}
    if universe is not None:
        for x in universe:
            out.setdefault(x, 0.0)
    return out


def calib_zref(e1_nets, e1_sp, Q, fuses=tuple(FUSE)):
    """robust (median, scale) of node-level fused values on the clean E1 networks, per fusion rule and component."""
    vals = {f: {"IG": [], "CA": []} for f in fuses}
    for net in e1_nets:
        z = e1_sp[net["seed"]]; bad, y = net["bad"], net["y"]
        IG, CA = pair_evidence(net, z, bad, y, "truthful", Q, set())
        for name, P in (("IG", IG), ("CA", CA)):
            by = C.defaultdict(list)
            for (o, x), s in P.items():
                by[x].append(s)
            for f in fuses:
                vals[f][name] += [FUSE[f](np.array(L, float)) for L in by.values()]
    zr = {}
    for f in fuses:
        zr[f] = {}
        for name in ("IG", "CA"):
            v = np.array(vals[f][name]); med = float(np.median(v)); mad = float(np.median(np.abs(v - med))) * 1.4826
            zr[f][name] = (med, mad if mad > 0 else float(np.std(v)) or 1.0)
    return zr


def known_nodes(net):
    """nodes the method knows: those that appear as a candidate in at least one observer row."""
    return set(np.unique(net["x"]).tolist())


def busy_pairs(net, bad, y, keep, qbad, lam):
    """busy-channel information-weighted excess silence per pair (rows whose observer had an undecodable arrival within
    8 s), baseline qbad per stratum from clean networks; same form as v4's clear-channel component."""
    o, x, c = net["o"][keep].astype(np.int64), net["x"][keep].astype(np.int64), net["c"][keep].astype(int)
    b, yy = bad[keep], y[keep]
    uk, inv = np.unique(o * 4096 + x, return_inverse=True)
    sm = lambda w: np.bincount(inv, weights=np.asarray(w, float), minlength=len(uk))   # noqa: E731
    q = qbad[c]; w = 1.0 / np.clip(q, 1e-3, 1 - 1e-3); B = b.astype(float)
    nB = sm(B); sc = sm((yy.astype(float) - q) * w * B) / (sm(w * B) + lam)
    return {(int(k // 4096), int(k % 4096)): float(v) for k, v, n in zip(uk.tolist(), sc.tolist(), nB.tolist()) if n >= 1}
