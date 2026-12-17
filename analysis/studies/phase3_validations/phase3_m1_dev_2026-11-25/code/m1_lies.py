#!/usr/bin/env python3
"""M1 development: lying models that break the joint-class assumption (DEVELOPMENT ONLY).
  <fam>_half_<G|B>  only half of the insiders lie (every second insider in sorted order); the rest are truthful
  <fam>_out_<G|B>   the liars are NOT insiders: a fixed 15% of the honest observers (hash of node id and seed) lie,
                    and every insider observer is truthful. They still lie in the insiders' favour (vouch: MATCH about
                    insiders; worst: also SILENT about honest nodes).
fam in {worst, vouch}. Rows are changed exactly as md.lie_rows / md5.lie_rows_ext do, with a different liar set.
Also v5's scoring step (ccmf_v5.pair_evidence) with the harness's liar set passed explicitly."""
import numpy as np
from ft4_common import md, md3, md4, md5, md6                                  # noqa: F401
import ccmf_v5 as V5
from ft4_cred import audited


def liar_set(net, mode, seed):
    mal = sorted(set(net["mal"]))
    if "_half" in mode:
        return set(mal[::2])
    if "_out" in mode:
        obs = sorted(set(np.unique(net["o"]).tolist()) - set(mal))
        return {a for a in obs if ((a * 2654435761 + seed * 40503) % 1000) < 150}
    return set(mal)


def lie_rows_set(net, mode, seed, with_dt=True):
    o, x, bad, y = net["o"], net["x"], net["bad"].copy(), net["y"].copy()
    dt = net["dt"].copy()
    mal = set(net["mal"]); L = liar_set(net, mode, seed)
    ins_bad = not mode.endswith("_G")
    liar = np.isin(o, list(L)); ins = np.isin(x, list(mal))
    if mode.startswith("worst"):
        m1 = liar & ~ins; y[m1] = True; bad[m1] = False; dt[m1] = np.inf
    m2 = liar & ins; y[m2] = False; bad[m2] = ins_bad; dt[m2] = 0.0 if ins_bad else np.inf
    return bad, y, dt, L


def pair_evidence_liars(net, z, bad, y, Q, disc, liars, mode="full", kmin=2):
    """ccmf_v5.pair_evidence with the harness's liar set given (the liars' unlied transmission records unused)."""
    keep0 = ~np.isin(net["o"], list(disc)) if disc else np.ones(len(y), bool)
    IG, CA = md4.pair_level_rows(net, bad, y, keep0, Q)
    ex2 = md5.set_aside(IG, CA) | set(disc)
    src = set(net["o"].tolist()) - ex2
    if mode == "full":
        y2, keep = md6.corroborate_m(z, y, bad, src, set(liars), kmin)
    else:
        au = audited(z["s"], z["p"], V5.AUDIT)
        ev = z["ev"]; zz = {k: z[k] for k in ("o", "x", "s", "p", "u")}
        zz["ev"] = ev[audited(ev[:, 2], ev[:, 3], V5.AUDIT)] if len(ev) else ev
        y2a, keepa = md6.corroborate_m(zz, np.where(au, y, False), bad, src, set(liars), kmin)
        y2 = np.where(au, y2a, y); keep = np.where(au, keepa, True)
    keep = keep & keep0
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    return ({k: v for k, v in IG2.items() if k[0] not in ex2}, {k: v for k, v in CA2.items() if k[0] not in ex2})


def nodes_liars(net, z, bad, y, Q, disc, liars, mode="full"):
    IG, CA = pair_evidence_liars(net, z, bad, y, Q, disc, liars, mode)
    s = md3.nodes(IG, CA, set())[0]
    for xx in np.unique(net["x"]).tolist():
        s.setdefault(int(xx), 0.0)
    return s
