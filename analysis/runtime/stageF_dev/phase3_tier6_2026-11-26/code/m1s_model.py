#!/usr/bin/env python3
"""M1 with stratum-aware forwarding: the credibility model of CCMF v7 (developed in ../../phase3_v7_dev_2026-11-26).
Same model as m1_model (Tier 5) except the relay term: an event's chance that x forwarded depends on the event's
stratum c (the candidate's holding-time rank and position) instead of one rate per class:
    P(T_e = 1 | z_x = 0) = f_c * r0,   P(T_e = 1 | z_x = 1) = f_c * r1,   r1 <= r0 - 0.05,
where f_c = (1 - q_c) / (1 - m) is the honest forwarding rate of stratum c on the channel's clean networks (q_c: v4's
clean GOOD-state silence rate; m: the channel's miss rate). A vouching insider claims MATCH for every opportunity of a
fellow insider, including strata where honest relays are usually silent for a legitimate reason; with f_c those claims
become implausible for an honest observer, which breaks the mirror labelling. FIX0 = True keeps r0 = 1 (the clean
rates); otherwise r0 is estimated too. Unchanged parts are taken from the frozen m1_model."""
import math, os, sys
import numpy as np
T5C = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_tier5_2026-11-25/code")
if T5C not in sys.path:
    sys.path.insert(0, T5C)
import m1_model as M0                                                             # noqa: E402  (frozen; read only)
assert "phase3_tier5" in M0.__file__, M0.__file__
EPS, R_GAP = M0.EPS, 0.05
FIX0 = True
observer_llr, starts_hard, _node_index, _tables = M0.observer_llr, M0.starts_hard, M0._node_index, M0._tables


def fwd_rates(Q, miss):
    """honest forwarding rate per stratum from v4's clean GOOD-state silence rates."""
    return np.clip((1.0 - Q[2][:, 0]) / max(1.0 - miss, 1e-3), 0.02, 0.98)


def build(z, y, dt, frac, w_con, audited, c_rows, fwd):
    o, x, s, p, u = (z[k].astype(np.int64) for k in ("o", "x", "s", "p", "u"))
    sel = audited(z["s"], z["p"], frac) & (~y | (dt > w_con))
    o, x, s, p, u, c, cs = o[sel], x[sel], s[sel], p[sel], u[sel], (~y[sel]).astype(np.int8), np.asarray(c_rows)[sel].astype(np.int64)
    key = (x << 40) | (s << 28) | (p << 12) | u
    ok = np.unique(np.stack([key, o], 1), axis=0, return_index=True)[1]          # one claim per (event, observer)
    o, x, c, key, cs = o[ok], x[ok], c[ok], key[ok], cs[ok]
    ev, ke = np.unique(key, return_inverse=True)
    nodes, inv = np.unique(np.concatenate([o, x]), return_inverse=True)
    ko, kx_rows = inv[:len(o)], inv[len(o):]
    ex = np.zeros(len(ev), np.int64); ex[ke] = kx_rows
    first = np.zeros(len(ev), np.int64); first[ke[::-1]] = np.arange(len(ke))[::-1]   # first claim of every event
    fe = np.clip(fwd[cs[first]], 0.02, 0.98) if len(ev) else np.zeros(0)
    return {"nodes": nodes, "ko": ko, "ke": ke, "kc": c.astype(float), "ex": ex, "N": len(nodes), "E": len(ev), "fe": fe}


def _p1(D, zl, r):
    return np.clip(D["fe"] * r[zl[D["ex"]]], EPS, 1 - EPS)


def score(D, zl, r, th, miss, delta, pmax=0.4, tables=None):
    ko, ke, ex, E = D["ko"], D["ke"], D["ex"], D["E"]; c = D["kc"].astype(np.int64)
    lh, lt = tables if tables is not None else _tables(miss, delta, th)
    zo, zx = zl[ko], zl[ex[ke]]
    lp = [np.where(zo == 0, lh[T, c], lt[zx, T, c]) for T in (0, 1)]
    p1 = _p1(D, zl, r)
    S1 = np.log(p1) + np.bincount(ke, lp[1], E); S0 = np.log(1 - p1) + np.bincount(ke, lp[0], E)
    pi = min(max(zl.mean(), 1e-3), pmax)
    return float(np.logaddexp(S1, S0).sum() + zl.sum() * math.log(pi) + (len(zl) - zl.sum()) * math.log(1 - pi)), S1, S0


def _mult(f, t, lo, hi, start):
    """maximise sum t log(f r) + (1 - t) log(1 - f r) over r in [lo, hi] (concave; Newton, clipped)."""
    if len(f) == 0 or hi <= lo:
        return float(min(max(start, lo), hi))
    r = float(min(max(start, lo), hi))
    for _ in range(25):
        q = np.clip(f * r, EPS, 1 - EPS)
        g = float((t / r - (1 - t) * f / (1 - q)).sum()); h = float((-t / r ** 2 - (1 - t) * f ** 2 / (1 - q) ** 2).sum())
        if h >= 0:
            break
        rn = min(max(r - g / h, lo), hi)
        if abs(rn - r) < 1e-7:
            r = rn; break
        r = rn
    return r


def em_params(D, zl, r, th, miss, delta, liar_free=True, iters=5):
    ko, ke, ex, kc, fe = D["ko"], D["ke"], D["ex"], D["kc"], D["fe"]
    zo, zx = zl[ko], zl[ex[ke]]
    hi = 0.999 / max(float(fe.max()) if len(fe) else 1.0, 1e-3)
    for _ in range(iters):
        _, S1, S0 = score(D, zl, r, th, miss, delta)
        tau = 1 / (1 + np.exp(np.clip(S0 - S1, -50, 50)))
        zxe = zl[ex]
        r0 = 1.0 if FIX0 else _mult(fe[zxe == 0], tau[zxe == 0], 0.3, min(1.5, hi), r[0])
        r1 = _mult(fe[zxe == 1], tau[zxe == 1], 0.01, max(0.01, r0 - R_GAP), r[1])
        r = np.array([r0, min(r1, max(0.01, r0 - R_GAP))])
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


def fit_hard_joint_fast(D, miss, delta=1e-4, z0=None, liar_free=True, pmax=0.4, rounds=30, seed=0):
    N = D["N"]; rng = np.random.default_rng(seed); nix = _node_index(D)
    ko, ke, ex, fe = D["ko"], D["ke"], D["ex"], D["fe"]; c = D["kc"].astype(np.int64)
    zl = np.zeros(N, np.int64) if z0 is None else (np.asarray(z0) > 0.5).astype(np.int64)
    if zl.mean() > pmax:
        zl[:] = 0
    r = np.array([1.0, 0.5]); th = np.array([[delta, 1 - miss], [0.9, 0.9]]) if liar_free else np.array([[delta, 1 - miss], [delta, 1 - miss]])

    def prior(k):
        pi = min(max(k / N, 1e-3), pmax)
        return k * math.log(pi) + (N - k) * math.log(1 - pi)
    best = -np.inf
    for _ in range(rounds):
        r, th = em_params(D, zl, r, th.copy(), miss, delta, liar_free)
        lh, lt = _tables(miss, delta, th)
        cur, S1, S0 = score(D, zl, r, th, miss, delta, pmax, (lh, lt))
        lle = np.logaddexp(S1, S0); k = int(zl.sum()); changed = False
        for i in rng.permutation(N):
            if zl[i] == 0 and (k + 1) / N > pmax:
                continue
            zl[i] ^= 1; kn = k + (1 if zl[i] else -1)
            ev, cl, pos = nix[i]
            zo, zx = zl[ko[cl]], zl[ex[ke[cl]]]; cc = c[cl]
            pe = np.clip(fe[ev] * r[zl[ex[ev]]], EPS, 1 - EPS)
            s1 = np.log(pe) + np.bincount(pos, np.where(zo == 0, lh[1, cc], lt[zx, 1, cc]), len(ev))
            s0 = np.log(1 - pe) + np.bincount(pos, np.where(zo == 0, lh[0, cc], lt[zx, 0, cc]), len(ev))
            ln = np.logaddexp(s1, s0)
            dv = float((ln - lle[ev]).sum()) + prior(kn) - prior(k)
            if dv > 1e-9:
                cur += dv; k = kn; S1[ev], S0[ev], lle[ev] = s1, s0, ln; changed = True
                continue
            zl[i] ^= 1
        cur = score(D, zl, r, th, miss, delta, pmax, (lh, lt))[0]
        if not changed and cur <= best + 1e-9:
            break
        best = max(best, cur)
    r, th = em_params(D, zl, r, th.copy(), miss, delta, liar_free)
    sc, S1, S0 = score(D, zl, r, th, miss, delta, pmax)
    tau = 1 / (1 + np.exp(np.clip(S0 - S1, -50, 50)))
    return {"z": zl, "r": r, "th": th, "score": sc, "tau": tau,
            "obs_llr": observer_llr(D, zl.astype(float), tau, th, np.array([delta, 1 - miss]))}


def fit_best_hard(D, miss, delta=1e-4, pmax=0.4, extra_starts=()):
    S = starts_hard(D) + [np.asarray(s, float) for s in extra_starts if s is not None]
    fits = [fit_hard_joint_fast(D, miss, delta, s, True, pmax) for s in S]
    best = max(fits, key=lambda f: f["score"])
    nolie = max((fit_hard_joint_fast(D, miss, delta, s, False, pmax) for s in S[:4]), key=lambda f: f["score"])
    best["gain_lie"] = best["score"] - nolie["score"]; best["start_scores"] = [f["score"] for f in fits]
    best["fits"] = fits
    best["q"] = best["z"].astype(float); best["pi"] = float(best["z"].mean())
    return best
