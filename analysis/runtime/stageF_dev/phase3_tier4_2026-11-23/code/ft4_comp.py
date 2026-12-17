#!/usr/bin/env python3
"""Tier 4: two more published comparators, adapted to passive multi-observer attribution (one fusion centre receives
every observer's per-pair counts). Higher score = more suspicious. Every choice the papers leave open is marked
[choice] and is fixed before any validation network exists.

ATEM  Liu, Ye, An, Jiang, "An adaptive trust evaluation model for detecting abnormal nodes in underwater acoustic
      sensor networks", Sensors 24 (2024) 2880.
ALM   Almutairi, Carpent, Furnell, "Recommendation-based trust evaluation model for the Internet of Underwater Things",
      Future Internet 16 (2024) 346.

Both use the subjective-logic direct trust of the papers: with s successes (the observer heard the node forward) and
f failures (clear-channel silences), b = s/(s+f+1), u = 1/(s+f+1):
  ATEM Eq. (2): T_com = (2b + u)/2;    ALM Eq. (5) (expectation, base rate r = 1/2): c = b + u r.
These are the same number, (s + 1/2)/(s + f + 1). Only clear-channel opportunities are used: ATEM suspends trust
updates while the link quality is poor (Sect. 3.2); here a busy observer channel is the poor-link state [choice]."""
import collections as C, math, statistics as st
import numpy as np

MAD_K = 3.0          # [choice] ALM uses an unspecified MAD outlier rule; the conventional 3-scaled-MAD rule (Leys 2013)
DH, VH = 0.1, 2      # ALM Sect. 7: deviation threshold dh = 0.1, violation threshold vh = 2


def direct_trust(net, bad, y):
    """(observer, node) -> (s, f, DT) from clear-channel rows only."""
    s = C.Counter(); f = C.Counter()
    for oi, xi, b, yi in zip(net["o"].tolist(), net["x"].tolist(), bad.tolist(), y.tolist()):
        if b:
            continue
        (f if yi else s)[(oi, xi)] += 1
    return {k: (s[k], f[k], (s[k] + 0.5) / (s[k] + f[k] + 1)) for k in set(s) | set(f)}


def node_trust(D):
    """trust of every node as seen by its judges (median of their direct trust) [choice: the centre's trust in a
    recommender k, DT_ik in ATEM Eq. (10) and T_ki in ALM Eq. (10), is k's trust as judged by the network]."""
    by = C.defaultdict(list)
    for (o, x), (s, f, t) in D.items():
        by[x].append(t)
    return {x: st.median(L) for x, L in by.items()}


# ------------------------------------------------------------------ ATEM (Sect. 4.2, Eqs. 9-19)
def atem_it(dts, rts, theta):
    """indirect trust of one target from its recommenders: dts = their direct trust DT_kj, rts = RT_kj = DT_ik DT_kj.
    Fuzzy closeness rho_kl = min/max (Eq. 11); mean closeness of k to the others (Eq. 13); deviation from the central
    value d_k = |rho_k - rho_0| with rho_0 the mean closeness (Eqs. 14-15); recommenders with d_k > theta discarded;
    weights r_k = D / d_k normalised (Eqs. 16-18); IT = sum w_k RT_kj (Eq. 19)."""
    q = len(dts)
    if q == 1:
        return float(rts[0])
    d = np.array(dts, float); r = np.array(rts, float)
    mx = np.maximum.outer(d, d); mn = np.minimum.outer(d, d)
    rho = np.where(mx > 0, mn / np.where(mx > 0, mx, 1.0), 1.0)
    rk = (rho.sum(1) - 1.0) / (q - 1)                                    # Eq. 13 (self-closeness 1 removed)
    rho0 = float(rk.mean())                                              # Eq. 15 as the central value [choice: mean]
    dk = np.abs(rk - rho0)
    keep = dk <= theta
    if not keep.any():
        keep = np.ones(q, bool)
    inv = 1.0 / np.maximum(dk[keep], 1e-6)                               # r_k = D / d_k; D cancels in Eq. 18
    w = inv / inv.sum()
    return float((w * r[keep]).sum())


def atem(net, bad, y, theta):
    D = direct_trust(net, bad, y); T = node_trust(D)
    by = C.defaultdict(list)
    for (o, x), (s, f, t) in D.items():
        by[x].append((t, T.get(o, 1.0) * t))
    return {x: 1.0 - atem_it([a for a, _ in L], [b for _, b in L], theta) for x, L in by.items()}


def atem_deviations(net, bad, y):
    """every d_k of every target with >= 2 recommenders (for theta on clean networks)."""
    D = direct_trust(net, bad, y); by = C.defaultdict(list); out = []
    for (o, x), (s, f, t) in D.items():
        by[x].append(t)
    for x, L in by.items():
        if len(L) < 2:
            continue
        d = np.array(L, float); mx = np.maximum.outer(d, d); mn = np.minimum.outer(d, d)
        rho = np.where(mx > 0, mn / np.where(mx > 0, mx, 1.0), 1.0); rk = (rho.sum(1) - 1.0) / (len(L) - 1)
        out += np.abs(rk - rk.mean()).tolist()
    return out


# ------------------------------------------------------------------ ALM (Sect. 5, Algorithms 1-2, Eqs. 1, 2, 10, 11)
def alm(net, bad, y):
    """initial filter: MAD outliers (S1) that also deviate from the reference by more than dh (S2, Eq. 2 with no decay);
    the reference T_ij is the centre's majority opinion, the median recommendation [choice: the centre has no
    personal experience]. Belief B_k ~ s_ik Gamma (1 - dT) T_ki (Eq. 10) with one snapshot (Gamma = 1, d = 0) and
    similarity s_ik = c_ik, the confidence of Eq. (5) = k's trust [choice: no adjacency history at the centre, w1 = 0,
    w2 = 1]. Violations: in S2 and belief below the average (Algorithm 1, line 11); with >= vh violations the
    recommender's trust is penalised, T_ki <- T_ki exp(-lambda) [choice: Eq. (11) read as an exponential decrease in
    the number of violations lambda, as its text and Fig. 7 describe]. Indirect trust Eq. (1) over R_j minus S2."""
    D = direct_trust(net, bad, y); T = node_trust(D)
    by = C.defaultdict(list)
    for (o, x), (s, f, t) in D.items():
        by[x].append((o, t))
    viol = C.Counter(); S2 = {}
    for x, L in by.items():
        v = np.array([t for _, t in L]); s2 = set()
        if len(L) > 2:
            med = float(np.median(v)); mad = 1.4826 * float(np.median(np.abs(v - med)))
            for (o, t) in L:
                if abs(t - med) > MAD_K * max(mad, 1e-9) and abs(med - t) > DH:
                    s2.add(o)
            B = {o: T.get(o, 1.0) ** 2 for o, _ in L}; mb = float(np.mean(list(B.values())))
            for o in s2:
                if B[o] < mb:
                    viol[o] += 1
        S2[x] = s2
    Tp = {o: (t * math.exp(-viol[o]) if viol[o] >= VH else t) for o, t in T.items()}
    out = {}
    for x, L in by.items():
        num = den = 0.0
        for o, t in L:
            if o in S2[x]:
                continue
            b = Tp.get(o, math.exp(-viol[o]) if viol[o] >= VH else 1.0) ** 2
            num += b * t; den += b
        out[x] = 1.0 - (num / den if den > 0 else float(np.mean([t for _, t in L])))
    return out


# ------------------------------------------------------------------ watchdog (as adapted in the comparison across settings)
def watchdog(net, y):
    """Marti et al. 2000, adapted exactly as in the comparison across settings (method_dev code/ffig.py): failures /
    opportunities pooled over all observers, every silence a failure."""
    x = net["x"].astype(np.int64)
    if not len(x):
        return {}
    uk, inv = np.unique(x, return_inverse=True)
    f = np.bincount(inv, weights=y.astype(float), minlength=len(uk)); n = np.bincount(inv, minlength=len(uk))
    return {int(k): float(f[i] / n[i]) for i, k in enumerate(uk)}


# ------------------------------------------------------------------ fidelity checks (toy inputs, the papers' formulas)
def selftest():
    ok = []
    s, f = 7, 3; b, u = s / (s + f + 1), 1 / (s + f + 1)
    ok.append(abs((2 * b + u) / 2 - (s + 0.5) / (s + f + 1)) < 1e-15)                   # ATEM Eq. 2 == ALM Eq. 5
    dts = [0.9, 0.85, 0.2, 0.88]; rts = [0.9 * 0.9, 0.85, 0.2, 0.88]
    # by hand: rho matrix, mean closeness, deviation, filter theta = 0.2, inverse-deviation weights
    rho = [[min(a, c) / max(a, c) for c in dts] for a in dts]
    rk = [(sum(r) - 1) / 3 for r in rho]; r0 = sum(rk) / 4; dk = [abs(v - r0) for v in rk]
    keep = [i for i in range(4) if dk[i] <= 0.2]; inv = [1 / dk[i] for i in keep]
    it = sum(inv[j] / sum(inv) * rts[i] for j, i in enumerate(keep))
    ok.append(abs(atem_it(dts, rts, 0.2) - it) < 1e-12 and 2 not in keep)                 # the 0.2 recommender is dropped
    toy = {"o": np.array([1, 2, 3, 4, 1, 2]), "x": np.array([9, 9, 9, 9, 8, 8]), "bad": np.zeros(6, bool)}
    y = np.array([False, False, False, True, False, True])
    D = direct_trust(toy, toy["bad"], y)
    ok.append(D[(4, 9)] == (0, 1, 0.5 / 2) and D[(1, 9)] == (1, 0, 1.5 / 2))
    a = alm(toy, toy["bad"], y)
    ok.append(set(a) == {8, 9} and 0.0 <= a[9] <= 1.0)
    print("ft4_comp selftest:", ok); assert all(ok)
    return ok


if __name__ == "__main__":
    selftest()
