#!/usr/bin/env python3
"""Tier 4 DEVELOPMENT: observer credibility from contradictions on audited packet events (CCMF v5 candidate).
An audited event is (x, s, p, u): node x's opportunity to forward packet (s, p) heard from upstream u. Each observer of
the event claims MATCH (it heard x forward) or SILENT; a SILENT claim counts only when the observer's own channel was
clear (no undecodable arrival within w_con seconds after t0). Two observers contradict when one claims MATCH and the
other a clear-channel SILENT. Honest observers contradict each other only at the honest disagreement rate eps of the
channel (measured on clean networks); a two-class latent model (honest / liar) is fitted to the pairwise counts by
mean-field EM, and its fit is compared with the all-honest model."""
import collections as C, math
import numpy as np

AUDIT_MOD = 1000


def audited(s, p, frac):
    """packet-level audit selection: the same packets for every observer (deterministic hash of the packet id)."""
    h = ((s.astype(np.int64) * 73856093) ^ (p.astype(np.int64) * 19349663)) % AUDIT_MOD
    return h < int(round(frac * AUDIT_MOD))


def pair_counts(z, y, dt, frac, w_con, allowed=None):
    """n[a,b] shared audited events with MATCH / clear-SILENT claims from both; k[a,b] contradictions."""
    o = z["o"]; sel = audited(z["s"], z["p"], frac) & (~y | (dt > w_con))
    if allowed is not None:
        sel &= np.isin(o, list(allowed))
    idx = np.nonzero(sel)[0]
    ev = C.defaultdict(list)
    xs, ss, ps, us = z["x"], z["s"], z["p"], z["u"]
    for i in idx.tolist():
        ev[(int(xs[i]), int(ss[i]), int(ps[i]), int(us[i]))].append((int(o[i]), bool(y[i])))
    n = C.Counter(); k = C.Counter()
    for L in ev.values():
        if len(L) < 2:
            continue
        for a in range(len(L)):
            oa, ya = L[a]
            for b in range(a + 1, len(L)):
                ob, yb = L[b]
                if oa == ob:
                    continue
                key = (oa, ob) if oa < ob else (ob, oa)
                n[key] += 1; k[key] += (ya != yb)
    return n, k


def _ll(k, n, r):
    r = min(max(r, 1e-6), 1 - 1e-6)
    return k * math.log(r) + (n - k) * math.log(1 - r)


def fit(n, k, eps, iters=60, inits=(0.05, 0.15, 0.3)):
    """mean-field EM of the two-class model; returns (q: observer -> P(liar), info). The honest-honest rate is fixed at
    eps; the cross rate rho and the liar-liar rate lam are estimated; prior pi <= 0.5. Several starts, best ELBO kept."""
    obs = sorted({a for ab in n for a in ab}); ix = {a: i for i, a in enumerate(obs)}; m = len(obs)
    if m < 3 or not n:
        return {a: 0.0 for a in obs}, {"gain": 0.0}
    P = np.array([(ix[a], ix[b]) for a, b in n], int); N = np.array([n[ab] for ab in n], float); K = np.array([k[ab] for ab in n], float)
    eps = max(eps, 1e-4)
    ll0 = float(np.sum(K * math.log(eps) + (N - K) * math.log(1 - eps)))        # all honest
    best = None
    for pi0 in inits:
        # start: excess contradiction per observer
        Ka = np.bincount(P[:, 0], K, m) + np.bincount(P[:, 1], K, m); Na = np.bincount(P[:, 0], N, m) + np.bincount(P[:, 1], N, m)
        ex = (Ka - eps * Na) / np.sqrt(eps * Na + 1.0)
        q = np.clip(1 / (1 + np.exp(-(ex - np.quantile(ex, 1 - pi0)))), 0.01, 0.99)
        rho, lam, pi = 0.3, eps, pi0
        for _ in range(iters):
            lr = lambda r: K * math.log(min(max(r, 1e-6), 1 - 1e-6)) + (N - K) * math.log(1 - min(max(r, 1e-6), 1 - 1e-6))
            lHH, lHL, lLL = lr(eps), lr(rho), lr(lam)
            for _inner in range(3):
                qa, qb = q[P[:, 0]], q[P[:, 1]]
                # contribution to node a from edge (a,b): q_b (lLL - lHL) + (1 - q_b)(lHL - lHH); symmetric for b
                ca = qb * (lLL - lHL) + (1 - qb) * (lHL - lHH); cb = qa * (lLL - lHL) + (1 - qa) * (lHL - lHH)
                s = np.bincount(P[:, 0], ca, m) + np.bincount(P[:, 1], cb, m)
                q = 1 / (1 + np.exp(-np.clip(math.log(pi / (1 - pi)) + s, -50, 50)))
            qa, qb = q[P[:, 0]], q[P[:, 1]]
            wHL = qa * (1 - qb) + (1 - qa) * qb; wLL = qa * qb
            rho = float(np.clip((wHL * K).sum() / max((wHL * N).sum(), 1e-9), eps, 0.999))
            lam = float(np.clip((wLL * K).sum() / max((wLL * N).sum(), 1e-9), 1e-4, 0.999))
            pi = float(np.clip(q.mean(), 1e-3, 0.5))
        qa, qb = q[P[:, 0]], q[P[:, 1]]
        wHH = (1 - qa) * (1 - qb); wHL = qa * (1 - qb) + (1 - qa) * qb; wLL = qa * qb
        lr = lambda r: K * math.log(min(max(r, 1e-6), 1 - 1e-6)) + (N - K) * math.log(1 - min(max(r, 1e-6), 1 - 1e-6))
        ent = -np.sum(q * np.log(q + 1e-12) + (1 - q) * np.log(1 - q + 1e-12))
        elbo = float((wHH * lr(eps) + wHL * lr(rho) + wLL * lr(lam)).sum() + np.sum(q * math.log(pi) + (1 - q) * math.log(1 - pi)) + ent)
        if best is None or elbo > best[0]:
            best = (elbo, q.copy(), rho, lam, pi)
    elbo, q, rho, lam, pi = best
    return {a: float(q[ix[a]]) for a in obs}, {"gain": elbo - ll0, "rho": rho, "lam": lam, "pi": pi, "ll0": ll0}


# ---------------------------------------------------------------- directional (asymmetric) truth model
def event_claims(z, y, dt, frac, w_con=8.0):
    """audited events -> list of (observer index array, claim array 1=MATCH 0=clear SILENT); observers list."""
    o = z["o"]; sel = audited(z["s"], z["p"], frac) & (~y | (dt > w_con))
    idx = np.nonzero(sel)[0]
    ev = C.defaultdict(list)
    xs, ss, ps, us = z["x"], z["s"], z["p"], z["u"]
    for i in idx.tolist():
        ev[(int(xs[i]), int(ss[i]), int(ps[i]), int(us[i]))].append((int(o[i]), 0 if y[i] else 1))
    obs = sorted({a for L in ev.values() for a, _ in L}); ix = {a: i for i, a in enumerate(obs)}
    E_o, E_c, E_e = [], [], []
    for j, L in enumerate(ev.values()):
        seen = set()
        for a, c in L:
            if a in seen:
                continue
            seen.add(a); E_o.append(ix[a]); E_c.append(c); E_e.append(j)
    return obs, np.array(E_o, int), np.array(E_c, int), np.array(E_e, int), len(ev)


def fit_dir(obs, Eo, Ec, Ee, ne, miss, delta=1e-4, iters=50, pi0=0.1):
    """latent event truth T (transmitted or not) and observer class (honest / liar). Honest: P(MATCH|tx) = 1 - miss,
    P(MATCH|no tx) = delta. Liar: P(MATCH) = mu, independent of T. Mean-field EM; returns q (P(liar)), info with the
    log-likelihood gain over the all-honest model."""
    m = len(obs)
    if m < 3 or ne == 0:
        return {a: 0.0 for a in obs}, {"gain": 0.0}
    miss = min(max(miss, 1e-4), 0.5)
    lHt = np.where(Ec == 1, math.log(1 - miss), math.log(miss)); lHn = np.where(Ec == 1, math.log(delta), math.log(1 - delta))

    def event_post(q, mu, rt):
        lL = np.where(Ec == 1, math.log(mu), math.log(1 - mu))
        qa = q[Eo]
        at = np.logaddexp(np.log(1 - qa + 1e-300) + lHt, np.log(qa + 1e-300) + lL)
        an = np.logaddexp(np.log(1 - qa + 1e-300) + lHn, np.log(qa + 1e-300) + lL)
        St = np.bincount(Ee, at, ne) + math.log(rt); Sn = np.bincount(Ee, an, ne) + math.log(1 - rt)
        tau = 1 / (1 + np.exp(np.clip(Sn - St, -50, 50)))
        return tau, float(np.sum(np.logaddexp(St, Sn)))

    def honest_ll():
        tau, ll = event_post(np.zeros(m), 0.5, rt0)
        return ll
    rt0 = float(np.clip(np.bincount(Ee, Ec, ne).clip(0, 1).mean(), 0.05, 0.95))
    ll0 = honest_ll()
    q = np.full(m, pi0); mu, pi, rt = 0.5, pi0, rt0
    for _ in range(iters):
        tau, ll = event_post(q, mu, rt)
        lL = np.where(Ec == 1, math.log(mu), math.log(1 - mu))
        ta = tau[Ee]
        lH = np.logaddexp(np.log(ta + 1e-300) + lHt, np.log(1 - ta + 1e-300) + lHn)
        s = np.bincount(Eo, lL - lH, m)
        q = 1 / (1 + np.exp(-np.clip(math.log(pi / (1 - pi)) + s, -50, 50)))
        w = q[Eo]
        mu = float(np.clip((w * Ec).sum() / max(w.sum(), 1e-9), 1e-3, 1 - 1e-3))
        pi = float(np.clip(q.mean(), 1e-3, 0.5)); rt = float(np.clip(tau.mean(), 0.02, 0.98))
    tau, ll = event_post(q, mu, rt)
    ent = -np.sum(q * np.log(q + 1e-12) + (1 - q) * np.log(1 - q + 1e-12))
    prior = float(np.sum(q * math.log(pi) + (1 - q) * math.log(1 - pi)))
    return {a: float(q[i]) for i, a in enumerate(obs)}, {"gain": ll + prior + ent - ll0, "mu": mu, "pi": pi, "ll": ll, "ll0": ll0}


def miss_rate(nets_rows, frac=1.0, w_con=8.0):
    """honest miss rate of a channel from clean networks: among events with at least one MATCH claim (transmitted,
    since honest observers cannot hear a transmission that did not happen), the share of clear-channel SILENT claims."""
    k = n = 0
    for z, y, dt in nets_rows:
        obs, Eo, Ec, Ee, ne = event_claims(z, y, dt, frac, w_con)
        anyM = np.bincount(Ee, Ec, ne) > 0
        sel = anyM[Ee]
        n += int(sel.sum()) - int(np.sum(anyM)); k += int(((Ec == 0) & sel).sum())   # excludes one MATCH per event
    return k / max(n, 1)


# ---------------------------------------------------------------- symmetric model, exact hard-label search
def _hard_ll(lab, P, N, K, eps, pmax):
    """complete-data log-likelihood of hard labels (1 = liar) with the cross / liar-liar rates at their MLEs."""
    a, b = lab[P[:, 0]], lab[P[:, 1]]
    cross = a != b; ll2 = (a == 1) & (b == 1); hh = (a == 0) & (b == 0)
    rho = float(np.clip(K[cross].sum() / max(N[cross].sum(), 1e-9), eps, 0.999)) if cross.any() else 0.5
    lam = float(np.clip(K[ll2].sum() / max(N[ll2].sum(), 1e-9), 1e-4, 0.999)) if ll2.any() else eps
    pi = min(max(lab.mean(), 1e-3), pmax)
    lr = lambda r: K * math.log(min(max(r, 1e-6), 1 - 1e-6)) + (N - K) * math.log(1 - min(max(r, 1e-6), 1 - 1e-6))
    ll = float(lr(eps)[hh].sum() + lr(rho)[cross].sum() + lr(lam)[ll2].sum())
    return ll + lab.sum() * math.log(pi) + (len(lab) - lab.sum()) * math.log(1 - pi), rho, lam


def fit_hard(n, k, eps, pmax=0.4, starts=None, sweeps=20):
    """symmetric two-class model: several starts, then single-flip local search on the exact hard-label likelihood
    (rates re-estimated after every sweep). Returns (q: observer -> 0/1, info with gain over all-honest)."""
    obs = sorted({a for ab in n for a in ab}); ix = {a: i for i, a in enumerate(obs)}; m = len(obs)
    if m < 3 or not n:
        return {a: 0.0 for a in obs}, {"gain": 0.0}
    P = np.array([(ix[a], ix[b]) for a, b in n], int); N = np.array([n[ab] for ab in n], float); K = np.array([k[ab] for ab in n], float)
    eps = max(eps, 1e-4)
    ll0 = float(np.sum(K * math.log(eps) + (N - K) * math.log(1 - eps))) + m * math.log(1 - 1e-3)
    Ka = np.bincount(P[:, 0], K, m) + np.bincount(P[:, 1], K, m); Na = np.bincount(P[:, 0], N, m) + np.bincount(P[:, 1], N, m)
    sig = (K > eps * N + 2 * np.sqrt(eps * N + 1e-9) + 1).astype(float)                # significant conflict edges
    deg = np.bincount(P[:, 0], minlength=m) + np.bincount(P[:, 1], minlength=m)
    cdeg = np.bincount(P[:, 0], sig, m) + np.bincount(P[:, 1], sig, m)
    ratio = cdeg / np.maximum(deg, 1); ex = (Ka - eps * Na) / np.sqrt(eps * Na + 1.0)
    inits = []
    for stat in (ratio, ex):
        for frac in (0.1, 0.2, 0.3):
            lab = np.zeros(m, int); lab[np.argsort(-stat)[:max(1, int(frac * m))]] = 1; inits.append(lab)
    inits.append(np.zeros(m, int))
    for s in (starts or []):
        inits.append(np.array([1 if s.get(a, 0) > 0.5 else 0 for a in obs], int))
    adj = [[] for _ in range(m)]
    for e, (i, j) in enumerate(P):
        adj[i].append((e, j)); adj[j].append((e, i))
    best = None
    for lab in inits:
        lab = lab.copy()
        cur, rho, lam = _hard_ll(lab, P, N, K, eps, pmax)
        for _ in range(sweeps):
            lr = {r: (K * math.log(min(max(r, 1e-6), 1 - 1e-6)) + (N - K) * math.log(1 - min(max(r, 1e-6), 1 - 1e-6))) for r in (eps, rho, lam)}
            changed = False
            for i in range(m):
                d = 0.0
                for e, j in adj[i]:
                    cls_now = (lab[i], lab[j]); cls_new = (1 - lab[i], lab[j])
                    rate = lambda c: eps if c == (0, 0) else (lam if c == (1, 1) else rho)   # noqa: E731
                    d += lr[rate(cls_new)][e] - lr[rate(cls_now)][e]
                pi = min(max(lab.mean(), 1e-3), pmax)
                d += (math.log(pi) - math.log(1 - pi)) * (1 if lab[i] == 0 else -1)
                if d > 1e-9 and (lab[i] == 1 or lab.mean() + 1 / m <= pmax):
                    lab[i] = 1 - lab[i]; changed = True
            new, rho, lam = _hard_ll(lab, P, N, K, eps, pmax)
            if not changed:
                break
            cur = new
        if best is None or cur > best[0]:
            best = (cur, lab.copy(), rho, lam)
    cur, lab, rho, lam = best
    return {a: float(lab[ix[a]]) for a in obs}, {"gain": cur - ll0, "rho": rho, "lam": lam, "pi": float(lab.mean())}
