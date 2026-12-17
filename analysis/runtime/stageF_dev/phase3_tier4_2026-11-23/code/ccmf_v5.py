#!/usr/bin/env python3
"""CCMF v5 = the validated CCMF v4 + observer credibility from contradictions on audited packets.

1. Audit. Every observer reports, for the packets of a fixed hash-selected share AUDIT of all packets (the same
   packets for every observer), its claim for each of its opportunities: MATCH (it heard the node forward the packet)
   or SILENT. A SILENT claim counts only when the observer's own channel was clear (no undecodable arrival within
   8 s after the upstream copy, v4's clear-channel rule).
2. Contradictions. Two observers contradict on an audited opportunity when one claims MATCH and the other a
   clear-channel SILENT. On a clean channel honest observers almost never contradict each other; their rate eps is
   measured on clean networks of the channel.
3. Credibility. A two-class model (honest / liar) is fitted to the pairwise counts of shared opportunities and
   contradictions: honest-honest pairs contradict at eps, honest-liar pairs at rho, liar-liar pairs at lam (rho, lam
   estimated), liar share at most PMAX. The labels are found by local search on the exact likelihood from several
   starts (excess contradictions, conflict ratio, and a directional truth model in which honest observers can miss a
   transmission but cannot hear one that did not happen). If the fit gains less than the channel's GATE over the
   all-honest model, nobody is discredited.
4. Scoring. v4 exactly as validated (clear-channel information-weighted excess silence + Signori pair score, two-
   round consistency filter, majority-corroborated silences, median fusion, robust z), with the discredited
   observers' reports removed from every step. A node that appears in at least one observer's rows but keeps no
   admissible evidence scores the neutral value 0 (a typical clean node).
Two reporting modes: 'full' (every opportunity reported, as v4; corroboration on all of them) and 'compact' (per-pair
counts plus the audit only; corroboration on audited packets only)."""
import collections as C, math, os, sys
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from ft4_common import md, md2, md3, md4, md5, md6, fsens                 # noqa: E402  (frozen v4 functions)
from ft4_cred import audited, pair_counts, fit_hard, event_claims, fit_dir   # noqa: E402

AUDIT, W_CON, PMAX, GATE_FACTOR = 0.1, 8.0, 0.4, 2.0


# ------------------------------------------------------------------ commissioning of the credibility values
def calibrate_cred(clean):
    """clean networks of one channel [(net, z)]: eps = honest disagreement rate (all opportunities), miss = honest
    miss rate, gate = GATE_FACTOR x the largest fit gain over the clean networks (audited packets, as in use)."""
    from ft4_cred import miss_rate
    Nt = Kt = 0; gains = []
    rows = []
    for net, z in clean:
        y, dt = net["y"], net["dt"]
        N, K = pair_counts(z, y, dt, 1.0, W_CON); Nt += sum(N.values()); Kt += sum(K.values()); rows.append((z, y, dt))
    eps = max(Kt / max(Nt, 1), 1e-4); miss = max(miss_rate(rows, 1.0, W_CON), 1e-4)
    for net, z in clean:
        disc, info = credibility(z, net["y"], net["dt"], {"eps": eps, "miss": miss, "gate": float("inf")})
        gains.append(info["gain"])
    return {"eps": eps, "miss": miss, "gate": GATE_FACTOR * max(max(gains), 1.0), "clean_gain_max": max(gains), "n_clean": len(clean)}


def credibility(z, y, dt, cal):
    N, K = pair_counts(z, y, dt, AUDIT, W_CON)
    qd, _ = fit_dir(*event_claims(z, y, dt, AUDIT, W_CON), cal["miss"])
    q, info = fit_hard(N, K, cal["eps"], pmax=PMAX, starts=[qd])
    disc = {a for a, v in q.items() if v > 0.5} if info["gain"] > cal["gate"] else set()
    return disc, info


# ------------------------------------------------------------------ v4 with discredited observers removed
def pair_evidence(net, z, bad, y, lie, Q, disc, mode="full", kmin=2):
    keep0 = ~np.isin(net["o"], list(disc)) if disc else np.ones(len(y), bool)
    IG, CA = md4.pair_level_rows(net, bad, y, keep0, Q)
    ex2 = md5.set_aside(IG, CA) | set(disc)
    liars = set(net["mal"]) if lie != "truthful" else set()      # harness: liars' unlied transmission records unused
    src = set(net["o"].tolist()) - ex2
    if mode == "full":
        y2, keep = md6.corroborate_m(z, y, bad, src, liars, kmin)
    else:                                                        # compact: corroboration on audited packets only
        au = audited(z["s"], z["p"], AUDIT)
        ev = z["ev"]; zz = {k: z[k] for k in ("o", "x", "s", "p", "u")}
        zz["ev"] = ev[audited(ev[:, 2], ev[:, 3], AUDIT)] if len(ev) else ev
        y2a, keepa = md6.corroborate_m(zz, np.where(au, y, False), bad, src, liars, kmin)
        y2 = np.where(au, y2a, y); keep = np.where(au, keepa, True)
    keep = keep & keep0
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    return ({k: v for k, v in IG2.items() if k[0] not in ex2}, {k: v for k, v in CA2.items() if k[0] not in ex2})


def v5_nodes(net, z, bad, y, dt, lie, Q, cal, mode="full", disc=None):
    """node scores of CCMF v5 (v4 values must already be set with fsens.set_config). Returns (scores, discredited)."""
    if disc is None:
        disc, _ = credibility(z, y, dt, cal)
    IG, CA = pair_evidence(net, z, bad, y, lie, Q, disc, mode)
    s = md3.nodes(IG, CA, set())[0]
    for x in np.unique(net["x"]).tolist():                       # known nodes without admissible evidence: neutral
        s.setdefault(int(x), 0.0)
    return s, disc


def reporting_bytes(net, z, bad, y):
    """reporting cost per network in bytes, with Tier 1's encodings (record 6 B, observer header 3 B, pair header
    2 B, count cell 5 B): full = every record (v4, v5 full); count = per-pair counts per stratum and channel state
    (the comparators); compact = counts + the audited records (v5 compact)."""
    ev = z["ev"]; other = ev[ev[:, 5] == 2] if len(ev) else ev
    key = (((net["o"].astype(np.int64) * 4096 + net["x"]) * 64 + net["c"]) * 2 + bad.astype(np.int64))
    cells = len(np.unique(key)); pairs = len(np.unique(key // 128))
    obs_any = len(np.unique(np.concatenate([net["o"], other[:, 0]]) if len(other) else net["o"])); obs = len(np.unique(net["o"]))
    full = 6 * (len(y) + len(other)) + 3 * obs_any
    count = 2 * pairs + 5 * cells + 3 * obs
    au = int(audited(z["s"], z["p"], AUDIT).sum()) + (int(audited(other[:, 2], other[:, 3], AUDIT).sum()) if len(other) else 0)
    return {"full": full, "count": count, "compact": count + 6 * au}
