#!/usr/bin/env python3
"""CCMF v7 = CCMF v6 with two changes (../TIER6_PLAN.md): stratum-aware forwarding in the credibility model (m1s_model),
and a third fused component.
Everything up to the node rows is v6's exactly: the credibility step (ccmf_v6, frozen in Tier 5), the removal of the
discredited observers, the two-round consistency filter and majority corroboration (ccmf_v5.pair_evidence). The node
score is the mean of the robust z of three components, where available:
  - the median over x's observers of the clear-channel excess silence I(O, x)   (v4, reference md2.ZREF)
  - the median over x's observers of the adapted Signori pair score s(O, x)     (v4, reference md2.ZREF)
  - NEW: the pooled clear-channel excess silence of x over all its kept observers,
        P(x) = sum_i w_i (y_i - q_i) / (sum_i w_i + lambda)   over the kept GOOD rows about x,
    with v4's weights w_i = 1/q_i and v4's shrinkage lambda; its reference (median, 1.4826 x MAD) is set on the
    channel's clean commissioning networks, separately for the full and compact modes.
Known nodes without admissible evidence score the neutral 0 (v5's rule). Without the third component the scores are
v6's exactly (checked in every network: K8)."""
import collections as C, os, statistics as st, sys
import numpy as np
sys.dont_write_bytecode = True
T5C = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_tier5_2026-11-25/code"); sys.path.insert(0, T5C)
import ccmf_v6 as V6                                                              # noqa: E402  (frozen in Tier 5)
assert "phase3_tier5" in V6.M.__file__, V6.M.__file__
V5 = V6.V5
md2, md3, md4, md5, md6 = V5.md2, V5.md3, V5.md4, V5.md5, V5.md6
MAD_SCALE = 1.4826
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import m1s_model as MS                                                            # noqa: E402
assert MS.FIX0 and os.path.dirname(os.path.abspath(MS.__file__)) == HERE, MS.__file__


def evidence(net, z, bad, y, Q, disc, liars, mode="full", kmin=2):
    """ccmf_v5.pair_evidence with the harness's liar set given explicitly (as lies_robust.pair_evidence_liars), also
    returning the re-examined outcomes, the kept rows and the set-aside observers."""
    keep0 = ~np.isin(net["o"], list(disc)) if disc else np.ones(len(y), bool)
    IG, CA = md4.pair_level_rows(net, bad, y, keep0, Q)
    ex2 = md5.set_aside(IG, CA) | set(disc)
    src = set(net["o"].tolist()) - ex2
    if mode == "full":
        y2, keep = md6.corroborate_m(z, y, bad, src, set(liars), kmin)
    else:                                                        # compact: corroboration on audited packets only
        au = V5.audited(z["s"], z["p"], V5.AUDIT)
        ev = z["ev"]; zz = {k: z[k] for k in ("o", "x", "s", "p", "u")}
        zz["ev"] = ev[V5.audited(ev[:, 2], ev[:, 3], V5.AUDIT)] if len(ev) else ev
        y2a, keepa = md6.corroborate_m(zz, np.where(au, y, False), bad, src, set(liars), kmin)
        y2 = np.where(au, y2a, y); keep = np.where(au, keepa, True)
    keep = keep & keep0
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    return ({k: v for k, v in IG2.items() if k[0] not in ex2}, {k: v for k, v in CA2.items() if k[0] not in ex2}, y2, keep, ex2)


def pooled(net, bad, y2, keep, ex2, Q):
    """P(x) over the kept GOOD rows of the observers not set aside (v4's weights and shrinkage)."""
    k = keep & ~bad
    if ex2:
        k = k & ~np.isin(net["o"], list(ex2))
    x = net["x"][k].astype(np.int64); c = net["c"][k].astype(int); yy = y2[k].astype(float)
    q = Q[2][c, 0]; w = 1.0 / np.clip(q, 1e-3, 1 - 1e-3)
    ux, inv = np.unique(x, return_inverse=True)
    num = np.bincount(inv, weights=(yy - q) * w, minlength=len(ux)); den = np.bincount(inv, weights=w, minlength=len(ux))
    return {int(a): float(n / (d + md2.SHRINK_W)) for a, n, d in zip(ux.tolist(), num.tolist(), den.tolist())}


def _medz(P, m):
    by = C.defaultdict(list)
    for (o, x), s in P.items():
        by[x].append(s)
    return {x: (st.median(v) - md2.ZREF[m][0]) / md2.ZREF[m][1] for x, v in by.items()}


def _mean(parts, known):
    out = {}
    for x in set().union(*[p.keys() for p in parts]):
        v = [p[x] for p in parts if x in p]; out[x] = sum(v) / len(v)
    for x in known:
        out.setdefault(int(x), 0.0)
    return out


def nodes(net, z, bad, y, Q, disc, liars, ref, mode="full"):
    """(v7 scores, v6 scores rebuilt from the same rows, raw pooled values). ref = (median, scale) of the pooled
    component for this channel and mode; v4's values must be set (fsens.set_config)."""
    IG2, CA2, y2, keep, ex2 = evidence(net, z, bad, y, Q, disc, liars, mode)
    zi, zc = _medz(IG2, "IGwf_a5"), _medz(CA2, "g_CA_n2_k1")
    pl = pooled(net, bad, y2, keep, ex2, Q)
    zp = {x: (v - ref[0]) / ref[1] for x, v in pl.items()}
    known = np.unique(net["x"]).tolist()
    return _mean([zi, zc, zp], known), _mean([zi, zc], known), pl


def _fit_s(net, z, y, dt, cal, frac):
    """the stratum-aware M1 fit, from the same starts as v6 (including v5's own labels)."""
    fwd = MS.fwd_rates(cal["v4"]["Q"], cal["cred"]["miss"])
    D = MS.build(z, y, dt, frac, V5.W_CON, V6.audited, net["c"], fwd)
    if D["E"] == 0:
        return D, None
    extra = [np.isin(D["nodes"], list(L)).astype(float) for L in V6.v5_label_starts(z, y, dt, cal["cred"], frac)]
    return D, MS.fit_best_hard(D, cal["cred"]["miss"], extra_starts=extra)


def credibility_detail(net, z, y, dt, cal, mode="full"):
    """as ccmf_v6.credibility_detail, with the stratum-aware model and its own gates (cal["m1s"])."""
    D, f = _fit_s(net, z, y, dt, cal, V6.FRAC[mode])
    if f is None:
        return set(), False, 0.0, float("inf")
    obs = set(np.unique(net["o"]).tolist())
    labf = lambda g: {int(D["nodes"][i]) for i in np.flatnonzero((g["z"] == 1) & (g["obs_llr"] > V6.LLR_MIN))} & obs   # noqa: E731
    lab = labf(f)
    alt = [g["score"] for g in f["fits"] if V6._jaccard(labf(g), lab) < V6.AMBIG_JACCARD]
    margin = f["score"] - max(alt) if alt else float("inf")
    return lab, f["gain_lie"] > cal["m1s"][f"gate_{mode}"], float(f["gain_lie"]), float(margin)


def credibility(net, z, y, dt, cal, mode="full", v6_decision=None):
    """v7's discredited observers: the stratum-aware fit's labelled set when its gate is passed and it is confident
    (margin >= v6's AMBIG); otherwise v6's own decision (v6's model when confident, else v5's), so that v7 then equals
    v6's credibility exactly."""
    lab, ok, gain, margin = credibility_detail(net, z, y, dt, cal, mode)
    if ok and margin >= V6.AMBIG[mode]:
        return lab, {"gain": gain, "labelled": len(lab), "margin": margin, "fallback": False}
    d6 = V6.credibility(net, z, y, dt, cal, mode)[0] if v6_decision is None else v6_decision   # v6's own decision
    return d6, {"gain": gain, "labelled": len(lab), "margin": margin, "fallback": True}


def calibrate_m1s(clean, cal):
    """gates of the stratum-aware model from the channel's clean networks: 2 x the largest gain, per mode (as v6)."""
    g = {m: [] for m in V6.FRAC}
    for net, z in clean:
        for m in V6.FRAC:
            D, f = _fit_s(net, z, net["y"], net["dt"], cal, V6.FRAC[m])
            g[m].append(0.0 if f is None else float(f["gain_lie"]))
    return {**{f"gate_{m}": V6.GATE_FACTOR * max(max(v), 1.0) for m, v in g.items()},
            **{f"clean_gain_max_{m}": max(v) for m, v in g.items()}, "n_clean": len(clean)}


def v7_nodes(net, z, bad, y, dt, lie, Q, cal, mode="full", disc=None):
    """node scores of CCMF v7 (v4 values must already be set). Returns (scores, discredited, v6 scores from the same rows)."""
    if disc is None:
        disc, _ = credibility(net, z, y, dt, cal, mode)
    liars = set(net["mal"]) if lie != "truthful" else set()      # harness: liars' unlied transmission records unused
    s7, s6, _ = nodes(net, z, bad, y, Q, disc, liars, cal["pooled_ref"][mode], mode)
    return s7, disc, s6


def calibrate_pooled(clean, cal):
    """reference of the pooled component per mode: median and 1.4826 x MAD over every node of the channel's clean
    (commissioning) networks [(net, z)], each scored exactly as in use (v7's credibility, truthful); needs cal["m1s"]."""
    ref = {}
    for mode in ("full", "compact"):
        vals = []
        for net, z in clean:
            bad, y, dt = net["bad"], net["y"], net["dt"]
            d, _ = credibility(net, z, y, dt, cal, mode)
            vals += list(nodes(net, z, bad, y, cal["v4"]["Q"], d, set(), (0.0, 1.0), mode)[2].values())
        v = np.array(vals); med = float(np.median(v)); mad = float(np.median(np.abs(v - med))) * MAD_SCALE
        ref[mode] = (med, mad if mad > 0 else (float(np.std(v)) or 1.0))
    return ref
