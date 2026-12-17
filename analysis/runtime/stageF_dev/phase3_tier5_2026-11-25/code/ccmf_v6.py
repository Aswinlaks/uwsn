#!/usr/bin/env python3
"""CCMF v6 = CCMF v5 with its credibility step replaced by M1 (../TIER5_PLAN.md).
M1: one latent class (honest / insider) per node for both of its roles; an insider observer's claims follow a
confusion matrix that depends on whether the node it reports on forwarded AND on that node's class (m1_model.py).
Fitted by exact single-flip local search with the events' truth summed out, from several starts including v5's own
labels; observers labelled insider whose own claims favour the insider model are discredited, only when the fit gains
more than the channel's gate over the no-lying model. Scoring = v5's (v4 with the discredited observers removed).
Full mode reads every event; compact mode the 10% audit."""
import os, sys
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
T4C = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_tier4_2026-11-23/code"); sys.path.insert(0, T4C)
import ccmf_v5 as V5                                                              # noqa: E402  (frozen in Tier 4)
from ft4_cred import audited, pair_counts, fit_hard, event_claims, fit_dir        # noqa: E402
import m1_model as M                                                              # noqa: E402

LLR_MIN, GATE_FACTOR = 3.0, 2.0
AMBIG = {"full": 20.0, "compact": 5.0}      # fixed from development (m1_amb_dev): log-likelihood margin needed to override v5
AMBIG_JACCARD = 0.5
FRAC = {"full": 1.0, "compact": V5.AUDIT}


def v5_label_starts(z, y, dt, cred, frac):
    """v5's credibility labels before its gate (directional model -> exact symmetric search) and the directional labels."""
    N, K = pair_counts(z, y, dt, frac, V5.W_CON)
    qd, _ = fit_dir(*event_claims(z, y, dt, frac, V5.W_CON), cred["miss"])
    q, _ = fit_hard(N, K, cred["eps"], pmax=V5.PMAX, starts=[qd])
    return {a for a, v in q.items() if v > 0.5}, {a for a, v in qd.items() if v > 0.5}


def fit(net, z, y, dt, cred, frac):
    D = M.build(z, y, dt, frac, V5.W_CON, audited)
    if D["E"] == 0:
        return D, None
    extra = [np.isin(D["nodes"], list(L)).astype(float) for L in v5_label_starts(z, y, dt, cred, frac)]
    return D, M.fit_best_hard(D, cred["miss"], extra_starts=extra)


def _jaccard(a, b):
    return 1.0 if not a and not b else len(a & b) / len(a | b)


def credibility_detail(net, z, y, dt, cal, mode="full"):
    """M1's decision before the ambiguity rule: (labelled set, gate passed, gain, margin to the best fit from a
    different basin, i.e. whose labelled set has Jaccard similarity < AMBIG_JACCARD with the best one)."""
    D, f = fit(net, z, y, dt, cal["cred"], FRAC[mode])
    if f is None:
        return set(), False, 0.0, float("inf")
    obs = set(np.unique(net["o"]).tolist())
    labf = lambda g: {int(D["nodes"][i]) for i in np.flatnonzero((g["z"] == 1) & (g["obs_llr"] > LLR_MIN))} & obs   # noqa: E731
    lab = labf(f)
    alt = [g["score"] for g in f["fits"] if _jaccard(labf(g), lab) < AMBIG_JACCARD]
    margin = f["score"] - max(alt) if alt else float("inf")
    return lab, f["gain_lie"] > cal["m1"][f"gate_{mode}"], float(f["gain_lie"]), float(margin)


def credibility(net, z, y, dt, cal, mode="full"):
    """(discredited observers, info). cal: {"cred": v5's channel values, "m1": {"gate_full", "gate_compact"}}.
    M1 overrides v5's decision only when it is confident: its gate is passed AND no substantially different labelling
    explains the claims almost as well (margin >= AMBIG). Otherwise v6 keeps v5's own decision (then v6 = v5)."""
    lab, ok, gain, margin = credibility_detail(net, z, y, dt, cal, mode)
    if ok and margin >= AMBIG[mode]:
        return lab, {"gain": gain, "labelled": len(lab), "margin": margin, "fallback": False}
    d5, _ = V5.credibility(z, y, dt, cal["cred"])                          # not confident: v5's own decision
    return d5, {"gain": gain, "labelled": len(lab), "margin": margin, "fallback": True}


def calibrate_m1(clean, cred):
    """gates from the channel's clean (commissioning) networks [(net, z)]: GATE_FACTOR x the largest gain, per mode."""
    g = {m: [] for m in FRAC}
    for net, z in clean:
        for m in FRAC:
            D, f = fit(net, z, net["y"], net["dt"], cred, FRAC[m])
            g[m].append(0.0 if f is None else float(f["gain_lie"]))
    return {**{f"gate_{m}": GATE_FACTOR * max(max(v), 1.0) for m, v in g.items()},
            **{f"clean_gain_max_{m}": max(v) for m, v in g.items()}, "n_clean": len(clean)}


def v6_nodes(net, z, bad, y, dt, lie, Q, cal, mode="full", disc=None):
    """node scores of CCMF v6 (v4 values must already be set with fsens.set_config). Returns (scores, discredited)."""
    if disc is None:
        disc, _ = credibility(net, z, y, dt, cal, mode)
    s, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], mode, disc)
    return s, disc
