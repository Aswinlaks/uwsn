#!/usr/bin/env python3
"""M1 (DEVELOPMENT ONLY): one latent class per node for both of its roles, fitted by mean-field EM.

Data: audited events e = (x, s, p, u) (node x's opportunity to forward packet (s, p) heard from upstream u) with the
claims of their observers: MATCH (c = 1, the observer heard x forward) or clear-channel SILENT (c = 0), one claim per
observer and event (v5's selection).

Model (Dawid-Skene style, with the target's class in the liar's confusion matrix):
  z_i in {0 honest, 1 insider}, P(z_i = 1) = pi, for every node, as relay AND as observer;
  T_e in {1 forwarded, 0 not}, P(T_e = 1 | z_x) = r[z_x]                       (insiders drop: r1 < r0);
  honest observer:  P(c = 1 | T) = h[T], h[1] = 1 - miss, h[0] = delta        (fixed from clean networks);
  insider observer: P(c = 1 | T, z_x) = th[z_x, T]                            (estimated; vouching: th[1, .] ~ 1).
Mean-field posteriors q_i = P(z_i = 1), tau_e = P(T_e = 1); coordinate ascent on the ELBO from several starts, the
best ELBO kept. The starts include a Rezvani-style robust one (per-observer error rates from pairwise disagreements)."""
import math
import numpy as np

EPS = 1e-6
R_GAP = 0.05


def build(z, y, dt, frac, w_con, audited):
    """events and claims of one network (lie-applied y, dt)."""
    o, x, s, p, u = (z[k].astype(np.int64) for k in ("o", "x", "s", "p", "u"))
    sel = audited(z["s"], z["p"], frac) & (~y | (dt > w_con))
    o, x, s, p, u, c = o[sel], x[sel], s[sel], p[sel], u[sel], (~y[sel]).astype(np.int8)
    key = (x << 40) | (s << 28) | (p << 12) | u
    ok = np.unique(np.stack([key, o], 1), axis=0, return_index=True)[1]          # one claim per (event, observer)
    o, x, c, key = o[ok], x[ok], c[ok], key[ok]
    ev, ke = np.unique(key, return_inverse=True)
    nodes, inv = np.unique(np.concatenate([o, x]), return_inverse=True)
    ko, kx_rows = inv[:len(o)], inv[len(o):]
    ex = np.zeros(len(ev), np.int64); ex[ke] = kx_rows
    return {"nodes": nodes, "ko": ko, "ke": ke, "kc": c.astype(float), "ex": ex, "N": len(nodes), "E": len(ev)}


def _lb(a, b):
    """log Bernoulli(b) of outcome a (a in {0,1}, arrays)."""
    b = np.clip(b, EPS, 1 - EPS)
    return a * np.log(b) + (1 - a) * np.log(1 - b)


def fit(D, miss, delta=1e-4, q0=None, iters=150, pmax=0.4, damp=0.5, liar_free=True):
    """mean-field EM. liar_free=False ties th to h (no lying: z only changes the relay behaviour)."""
    N, E, ko, ke, kc, ex = D["N"], D["E"], D["ko"], D["ke"], D["kc"], D["ex"]
    kx = ex[ke]
    h = np.array([delta, 1 - miss])                                              # h[T]
    q = np.full(N, 0.1) if q0 is None else np.clip(np.asarray(q0, float), 0.02, 0.98)
    pi, r = 0.1, np.array([0.7, 0.4])
    th = np.array([[delta, 1 - miss], [0.9, 0.9]])                               # th[z_x, T]
    lh = {T: _lb(kc, h[T]) for T in (0, 1)}
    ll_hist = []
    for it in range(iters):
        if not liar_free:
            th = np.array([[h[0], h[1]], [h[0], h[1]]])
        lt = {(zx, T): _lb(kc, th[zx, T]) for zx in (0, 1) for T in (0, 1)}
        # --- events
        qo, qx = q[ko], q[kx]
        a = {T: (1 - qo) * lh[T] + qo * ((1 - qx) * lt[(0, T)] + qx * lt[(1, T)]) for T in (0, 1)}
        prior = (1 - q[ex]) * (np.log(r[0]) - np.log(1 - r[0])) + q[ex] * (np.log(r[1]) - np.log(1 - r[1]))
        lo = prior + np.bincount(ke, a[1] - a[0], E)
        tau = 1 / (1 + np.exp(-np.clip(lo, -50, 50)))
        # --- nodes
        Pk = {1: tau[ke], 0: 1 - tau[ke]}
        cand = np.bincount(ex, tau * math.log(r[1] / r[0]) + (1 - tau) * math.log((1 - r[1]) / (1 - r[0])), N)
        obs_role = np.bincount(ko, sum(Pk[T] * ((1 - qx) * lt[(0, T)] + qx * lt[(1, T)] - lh[T]) for T in (0, 1)), N)
        tgt_role = np.bincount(kx, qo * sum(Pk[T] * (lt[(1, T)] - lt[(0, T)]) for T in (0, 1)), N)
        lq = math.log(pi / (1 - pi)) + cand + obs_role + tgt_role
        qn = 1 / (1 + np.exp(-np.clip(lq, -50, 50)))
        q = damp * q + (1 - damp) * qn
        # --- parameters
        pi = float(np.clip(q.mean(), 1e-3, pmax))
        w1 = q[ex]
        r = np.clip(np.array([((1 - w1) * tau).sum() / max((1 - w1).sum(), EPS), (w1 * tau).sum() / max(w1.sum(), EPS)]), 0.01, 0.99)
        if r[1] > r[0] - R_GAP:                                                    # insiders are the class that drops
            r[1] = max(0.01, r[0] - R_GAP)
        if liar_free:
            qo, qx = q[ko], q[kx]
            for zx in (0, 1):
                wz = qx if zx else 1 - qx
                for T in (0, 1):
                    w = qo * wz * Pk[T]
                    th[zx, T] = float(np.clip((w * kc).sum() / max(w.sum(), EPS), 1e-3, 1 - 1e-3))
        ll_hist.append(elbo(D, q, tau, pi, r, th, h))
    return {"q": q, "tau": tau, "pi": pi, "r": r, "th": th, "elbo": ll_hist[-1], "elbo_hist": ll_hist,
            "obs_llr": observer_llr(D, q, tau, th, h)}


def elbo(D, q, tau, pi, r, th, h):
    ko, ke, kc, ex = D["ko"], D["ke"], D["kc"], D["ex"]; kx = ex[ke]
    qo, qx = q[ko], q[kx]; Pk = {1: tau[ke], 0: 1 - tau[ke]}
    v = (q * math.log(pi) + (1 - q) * math.log(1 - pi)).sum()
    v += ((1 - q[ex]) * (tau * np.log(r[0]) + (1 - tau) * np.log(1 - r[0])) + q[ex] * (tau * np.log(r[1]) + (1 - tau) * np.log(1 - r[1]))).sum()
    for T in (0, 1):
        v += (Pk[T] * ((1 - qo) * _lb(kc, h[T]) + qo * ((1 - qx) * _lb(kc, th[0, T]) + qx * _lb(kc, th[1, T])))).sum()
    ent = lambda a: -(a * np.log(a + 1e-12) + (1 - a) * np.log(1 - a + 1e-12)).sum()   # noqa: E731
    return float(v + ent(q) + ent(tau))


def observer_llr(D, q, tau, th, h):
    """per node: expected log-likelihood ratio of its own claims, insider model vs honest model."""
    ko, ke, kc, ex = D["ko"], D["ke"], D["kc"], D["ex"]; kx = ex[ke]
    qx = q[kx]; Pk = {1: tau[ke], 0: 1 - tau[ke]}
    v = sum(Pk[T] * ((1 - qx) * _lb(kc, th[0, T]) + qx * _lb(kc, th[1, T]) - _lb(kc, h[T])) for T in (0, 1))
    return np.bincount(ko, v, D["N"])


# ------------------------------------------------------------------ starts
def start_silence(D, top=0.2):
    """relay role: nodes whose events draw the most clear SILENT claims."""
    ke, kc, ex, N = D["ke"], D["kc"], D["ex"], D["N"]
    kx = ex[ke]
    n = np.bincount(kx, minlength=N); s = np.bincount(kx, 1 - kc, N)
    rate = np.where(n > 0, (s + 1) / (n + 2), 0.0)
    q = np.full(N, 0.05); q[np.argsort(-rate)[:max(1, int(round(top * N)))]] = 0.9
    return q


def start_pairwise(D, top=0.2):
    """Rezvani-style robust start: per-observer error rates e_a from the pairwise disagreement rates
    d_ab ~ e_a + e_b (weighted least squares over pairs that share events), then the highest e_a."""
    ko, ke, kc, N = D["ko"], D["ke"], D["kc"], D["N"]
    order = np.argsort(ke, kind="stable"); ko, ke, kc = ko[order], ke[order], kc[order]
    bounds = np.flatnonzero(np.diff(np.r_[-1, ke, ke[-1] + 1 if len(ke) else 0]))
    A, Bv, W = [], [], []
    import collections as C
    n = C.Counter(); k = C.Counter()
    for i in range(len(bounds) - 1):
        a0, a1 = bounds[i], bounds[i + 1]
        if a1 - a0 < 2:
            continue
        oo, cc = ko[a0:a1], kc[a0:a1]
        for x in range(len(oo)):
            for yv in range(x + 1, len(oo)):
                key = (int(min(oo[x], oo[yv])), int(max(oo[x], oo[yv])))
                n[key] += 1; k[key] += int(cc[x] != cc[yv])
    if not n:
        return np.full(N, 0.05)
    rows = list(n)
    M = np.zeros((len(rows), N)); b = np.zeros(len(rows)); w = np.zeros(len(rows))
    for j, (a, bb) in enumerate(rows):
        M[j, a] = 1; M[j, bb] = 1; b[j] = k[(a, bb)] / n[(a, bb)]; w[j] = math.sqrt(n[(a, bb)])
    e, *_ = np.linalg.lstsq(M * w[:, None], b * w, rcond=None)
    q = np.full(N, 0.05); q[np.argsort(-e)[:max(1, int(round(top * N)))]] = 0.9
    return q


def start_contested(D, top=0.2):
    """relay role, majority-free: nodes whose events most often draw both a MATCH and a clear SILENT."""
    ke, kc, ex, N, E = D["ke"], D["kc"], D["ex"], D["N"], D["E"]
    m = np.bincount(ke, kc, E); n = np.bincount(ke, minlength=E)
    cont = ((m > 0) & (m < n)).astype(float)
    tot = np.bincount(ex, minlength=N); k = np.bincount(ex, cont, N)
    rate = np.where(tot > 0, (k + 0.5) / (tot + 1), 0.0)
    q = np.full(N, 0.05); q[np.argsort(-rate)[:max(1, int(round(top * N)))]] = 0.9
    return q


def fit_best(D, miss, delta=1e-4, extra_starts=()):
    """several starts; the best ELBO. Also the no-lying model (th tied to h) for the gate."""
    starts = [None, start_silence(D), start_pairwise(D), start_contested(D)] + [s for s in extra_starts if s is not None]
    fits = [fit(D, miss, delta, q0) for q0 in starts]
    best = max(fits, key=lambda f: f["elbo"])
    nolie = max((fit(D, miss, delta, q0, liar_free=False) for q0 in starts[:2]), key=lambda f: f["elbo"])
    best["gain_lie"] = best["elbo"] - nolie["elbo"]
    best["start_elbos"] = [f["elbo"] for f in fits]
    return best


# ------------------------------------------------------------------ exact hard-label search (collapsed over T_e)
def _tables(miss, delta, th):
    h = np.array([delta, 1 - miss])
    lh = np.log(np.clip(np.stack([1 - h, h], 1), EPS, 1))                         # lh[T, c]
    lt = np.log(np.clip(np.stack([1 - th, th], 2), EPS, 1))                        # lt[zx, T, c]
    return lh, lt


def score(D, zl, r, th, miss, delta, pmax=0.4, tables=None):
    """exact log-likelihood of the claims given hard labels zl (events' T summed out) + label prior."""
    ko, ke, ex, E = D["ko"], D["ke"], D["ex"], D["E"]; c = D["kc"].astype(np.int64)
    lh, lt = tables if tables is not None else _tables(miss, delta, th)
    zo, zx = zl[ko], zl[ex[ke]]
    lp = [np.where(zo == 0, lh[T, c], lt[zx, T, c]) for T in (0, 1)]
    zxe = zl[ex]
    S1 = np.log(r[zxe]) + np.bincount(ke, lp[1], E); S0 = np.log(1 - r[zxe]) + np.bincount(ke, lp[0], E)
    pi = min(max(zl.mean(), 1e-3), pmax)
    return float(np.logaddexp(S1, S0).sum() + zl.sum() * math.log(pi) + (len(zl) - zl.sum()) * math.log(1 - pi)), S1, S0


def em_params(D, zl, r, th, miss, delta, liar_free=True, iters=5):
    ko, ke, ex, kc = D["ko"], D["ke"], D["ex"], D["kc"]
    zo, zx = zl[ko], zl[ex[ke]]
    for _ in range(iters):
        _, S1, S0 = score(D, zl, r, th, miss, delta)
        tau = 1 / (1 + np.exp(np.clip(S0 - S1, -50, 50)))
        zxe = zl[ex]
        r = np.array([tau[zxe == 0].mean() if (zxe == 0).any() else 0.8, tau[zxe == 1].mean() if (zxe == 1).any() else 0.3])
        r = np.clip(r, 0.01, 0.99)
        if r[1] > r[0] - R_GAP:
            r[1] = max(0.01, r[0] - R_GAP)
        if liar_free:
            t = tau[ke]
            for a in (0, 1):
                m = (zo == 1) & (zx == a)
                for T, w in ((1, t), (0, 1 - t)):
                    ww = w[m]
                    th[a, T] = float(np.clip((ww * kc[m]).sum() / ww.sum(), 1e-3, 1 - 1e-3)) if ww.sum() > 0.5 else th[a, T]
        else:
            th = np.array([[delta, 1 - miss], [delta, 1 - miss]])
    return r, th


def fit_hard_joint(D, miss, delta=1e-4, z0=None, liar_free=True, pmax=0.4, rounds=30, seed=0):
    N = D["N"]; rng = np.random.default_rng(seed)
    zl = np.zeros(N, np.int64) if z0 is None else (np.asarray(z0) > 0.5).astype(np.int64)
    if zl.mean() > pmax:
        zl[:] = 0
    r = np.array([0.8, 0.3]); th = np.array([[delta, 1 - miss], [0.9, 0.9]]) if liar_free else np.array([[delta, 1 - miss], [delta, 1 - miss]])
    best = -np.inf
    for _ in range(rounds):
        r, th = em_params(D, zl, r, th.copy(), miss, delta, liar_free)
        tab = _tables(miss, delta, th)
        cur = score(D, zl, r, th, miss, delta, pmax, tab)[0]
        changed = False
        for i in rng.permutation(N):
            zl[i] ^= 1
            if zl.mean() <= pmax:
                v = score(D, zl, r, th, miss, delta, pmax, tab)[0]
                if v > cur + 1e-9:
                    cur = v; changed = True
                    continue
            zl[i] ^= 1
        if not changed and cur <= best + 1e-9:
            break
        best = max(best, cur)
    r, th = em_params(D, zl, r, th.copy(), miss, delta, liar_free)
    sc, S1, S0 = score(D, zl, r, th, miss, delta, pmax)
    tau = 1 / (1 + np.exp(np.clip(S0 - S1, -50, 50)))
    return {"z": zl, "r": r, "th": th, "score": sc, "tau": tau,
            "obs_llr": observer_llr(D, zl.astype(float), tau, th, np.array([delta, 1 - miss]))}


def starts_hard(D):
    """label starts: the mean-field starts, plus both sides of the contested events."""
    ke, kc, ko, ex, N, E = D["ke"], D["kc"], D["ko"], D["ex"], D["N"], D["E"]
    m = np.bincount(ke, kc, E); n = np.bincount(ke, minlength=E); cont = ((m > 0) & (m < n))[ke]
    k_cand = np.bincount(ex[ke][cont], minlength=N) > 0                               # candidates of contested events
    match_side = np.bincount(ko[cont & (kc == 1)], minlength=N) > 0
    silent_side = np.bincount(ko[cont & (kc == 0)], minlength=N) > 0
    S = [np.zeros(N), start_silence(D), start_pairwise(D), start_contested(D),
         (k_cand | match_side).astype(float), (k_cand & ~silent_side | match_side & ~silent_side).astype(float), silent_side.astype(float)]
    return S


def fit_best_hard(D, miss, delta=1e-4, pmax=0.4, extra_starts=()):
    S = starts_hard(D) + [np.asarray(s, float) for s in extra_starts if s is not None]
    fits = [fit_hard_joint_fast(D, miss, delta, s, True, pmax) for s in S]               # = fit_hard_joint (verified)
    best = max(fits, key=lambda f: f["score"])
    nolie = max((fit_hard_joint_fast(D, miss, delta, s, False, pmax) for s in S[:4]), key=lambda f: f["score"])
    best["gain_lie"] = best["score"] - nolie["score"]; best["start_scores"] = [f["score"] for f in fits]
    best["fits"] = fits
    best["q"] = best["z"].astype(float); best["pi"] = float(best["z"].mean())
    return best


# ------------------------------------------------------------------ the same search, with incremental flip scoring
def _node_index(D):
    """per node: the events it touches (as relay or observer) and those events' claims, for incremental scoring."""
    if "_nix" in D:
        return D["_nix"]
    ko, ke, ex, N, E = D["ko"], D["ke"], D["ex"], D["N"], D["E"]
    order = np.argsort(ke, kind="stable"); off = np.r_[0, np.cumsum(np.bincount(ke, minlength=E))]
    by_node = [set() for _ in range(N)]
    for e, x in enumerate(ex.tolist()):
        by_node[x].add(e)
    for k, o in zip(ke.tolist(), ko.tolist()):
        by_node[o].add(k)
    nix = []
    for i in range(N):
        ev = np.array(sorted(by_node[i]), np.int64)
        if len(ev):
            cl = np.concatenate([order[off[e]:off[e + 1]] for e in ev.tolist()])
            pos = np.repeat(np.arange(len(ev)), off[ev + 1] - off[ev])
        else:
            cl = np.zeros(0, np.int64); pos = np.zeros(0, np.int64)
        nix.append((ev, cl, pos))
    D["_nix"] = nix
    return nix


def fit_hard_joint_fast(D, miss, delta=1e-4, z0=None, liar_free=True, pmax=0.4, rounds=30, seed=0):
    """fit_hard_joint with each flip scored on the events the node touches only (same moves, same acceptance)."""
    N = D["N"]; rng = np.random.default_rng(seed); nix = _node_index(D)
    ko, ke, ex = D["ko"], D["ke"], D["ex"]; c = D["kc"].astype(np.int64)
    zl = np.zeros(N, np.int64) if z0 is None else (np.asarray(z0) > 0.5).astype(np.int64)
    if zl.mean() > pmax:
        zl[:] = 0
    r = np.array([0.8, 0.3]); th = np.array([[delta, 1 - miss], [0.9, 0.9]]) if liar_free else np.array([[delta, 1 - miss], [delta, 1 - miss]])

    def prior(k):
        pi = min(max(k / N, 1e-3), pmax)
        return k * math.log(pi) + (N - k) * math.log(1 - pi)
    best = -np.inf
    for _ in range(rounds):
        r, th = em_params(D, zl, r, th.copy(), miss, delta, liar_free)
        lh, lt = _tables(miss, delta, th); lr1, lr0 = np.log(r), np.log(1 - r)
        cur, S1, S0 = score(D, zl, r, th, miss, delta, pmax, (lh, lt))
        lle = np.logaddexp(S1, S0); k = int(zl.sum()); changed = False
        for i in rng.permutation(N):
            if zl[i] == 0 and (k + 1) / N > pmax:
                continue
            zl[i] ^= 1; kn = k + (1 if zl[i] else -1)
            ev, cl, pos = nix[i]
            zo, zx = zl[ko[cl]], zl[ex[ke[cl]]]; cc = c[cl]
            s1 = lr1[zl[ex[ev]]] + np.bincount(pos, np.where(zo == 0, lh[1, cc], lt[zx, 1, cc]), len(ev))
            s0 = lr0[zl[ex[ev]]] + np.bincount(pos, np.where(zo == 0, lh[0, cc], lt[zx, 0, cc]), len(ev))
            ln = np.logaddexp(s1, s0)
            dv = float((ln - lle[ev]).sum()) + prior(kn) - prior(k)
            if dv > 1e-9:
                cur += dv; k = kn; S1[ev], S0[ev], lle[ev] = s1, s0, ln; changed = True
                continue
            zl[i] ^= 1
        cur = score(D, zl, r, th, miss, delta, pmax, (lh, lt))[0]        # exact value after the sweep
        if not changed and cur <= best + 1e-9:
            break
        best = max(best, cur)
    r, th = em_params(D, zl, r, th.copy(), miss, delta, liar_free)
    sc, S1, S0 = score(D, zl, r, th, miss, delta, pmax)
    tau = 1 / (1 + np.exp(np.clip(S0 - S1, -50, 50)))
    return {"z": zl, "r": r, "th": th, "score": sc, "tau": tau,
            "obs_llr": observer_llr(D, zl.astype(float), tau, th, np.array([delta, 1 - miss]))}
