#!/usr/bin/env python3
"""v7 development (DEVELOPMENT ONLY): a pooled clear-channel component as a third fused component of CCMF.
pooled(x) = sum over the kept observers' GOOD rows about x of w (y - q) / (sum of w + lam), with v6's own rows
(credibility, consistency filter, corroboration), so only the fusion changes. Variants per network:
  v6      CCMF v6 exactly (asserted equal to the frozen v5_nodes with v6's discredited set)
  pool    pooled component alone (lam = v4's shrinkage)
  H3      mean of the robust z of the two medians (v4) and of the pooled component
  H2      mean of the robust z of the pooled component and of the Signori median
  wd      the adapted watchdog (reference)
The pooled reference (median, 1.4826 x MAD) comes from each channel's commissioning networks (honest nodes).
Spent networks only. Usage: diag_fusion.py PART FAMILY   (FAMILY = truthful | worst | camo | vouch)"""
import collections as C, os, pickle, statistics as st, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
import devlib as DL                                                               # noqa: E402
F5 = DL.F5; V6 = F5.V6; V5 = F5.V5
md2, md3, md4, md5, md6 = V5.md2, V5.md3, V5.md4, V5.md5, V5.md6
PART = sys.argv[1] if len(sys.argv) > 1 else "T5V"
FAMILY = sys.argv[2] if len(sys.argv) > 2 else "truthful"
NAMES = ("v6", "pool", "H3", "H2", "wd")
CAL, REF = {}, {}


def evidence(net, z, bad, y, lie, Q, disc):
    """ccmf_v5.pair_evidence (full mode), also returning the re-examined rows."""
    keep0 = ~np.isin(net["o"], list(disc)) if disc else np.ones(len(y), bool)
    IG, CA = md4.pair_level_rows(net, bad, y, keep0, Q)
    ex2 = md5.set_aside(IG, CA) | set(disc)
    liars = set(net["mal"]) if lie != "truthful" else set()
    y2, keep = md6.corroborate_m(z, y, bad, set(net["o"].tolist()) - ex2, liars, 2)
    keep = keep & keep0
    IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
    return ({k: v for k, v in IG2.items() if k[0] not in ex2}, {k: v for k, v in CA2.items() if k[0] not in ex2}, y2, keep, ex2)


def pooled(net, bad, y2, keep, ex2):
    k = keep & ~np.isin(net["o"], list(ex2)) & ~bad
    Q = CAL["_Q"]; x = net["x"][k].astype(np.int64); c = net["c"][k].astype(int); yy = y2[k].astype(float)
    q = Q[2][c, 0]; w = 1.0 / np.clip(q, 1e-3, 1 - 1e-3)
    ux, inv = np.unique(x, return_inverse=True)
    num = np.bincount(inv, weights=(yy - q) * w, minlength=len(ux)); den = np.bincount(inv, weights=w, minlength=len(ux))
    return {int(a): float(n / (d + md2.SHRINK_W)) for a, n, d in zip(ux.tolist(), num, den)}


def medz(P, m):
    by = C.defaultdict(list)
    for (o, x), s in P.items():
        by[x].append(s)
    return {x: (st.median(v) - md2.ZREF[m][0]) / md2.ZREF[m][1] for x, v in by.items()}


def scores(net, z, bad, y, lie, Q, disc, ref):
    IG2, CA2, y2, keep, ex2 = evidence(net, z, bad, y, lie, Q, disc)
    zi, zc = medz(IG2, "IGwf_a5"), medz(CA2, "g_CA_n2_k1")
    pl = pooled(net, bad, y2, keep, ex2) if ref is not None else {}
    zp = {x: (v - ref[0]) / ref[1] for x, v in pl.items()} if ref is not None else {}
    known = np.unique(net["x"]).tolist()
    def comb(parts):
        out = {}
        for x in set().union(*[p.keys() for p in parts]):
            v = [p[x] for p in parts if x in p]; out[x] = sum(v) / len(v)
        for x in known:
            out.setdefault(int(x), 0.0)
        return out
    return comb([zi, zc]), pl, comb([zi, zc, zp]), comb([zp, zc])


def _init(cal, ref):
    CAL.update(cal); REF.update(ref)


def ref_job(a):
    ch, n = a
    cl = F5.COMM[ch]; net, z = DL.load(PART, cl, n); cal = CAL[ch]; F5.fsens.set_config(cal["v4"]); CAL["_Q"] = cal["v4"]["Q"]
    bad, y, dt = F5.md.lie_rows(net, "truthful", with_dt=True)
    d6, _ = V6.credibility(net, z, y, dt, cal, "full")
    IG2, CA2, y2, keep, ex2 = evidence(net, z, bad, y, "truthful", CAL["_Q"], d6)
    return ch, list(pooled(net, bad, y2, keep, ex2).values())


def job(a):
    c, n = a
    ch = F5.CHANNEL[c]; net, z = DL.load(PART, c, n); cal = CAL[ch]; F5.fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]; CAL["_Q"] = Q
    lies = [l for l in F5.LIES[c] if l.split("_")[0] == FAMILY]
    if not lies:
        return c, n, None
    bad, y, dt = F5.md.lie_rows(net, lies[0], with_dt=True)
    d6, _ = V6.credibility(net, z, y, dt, cal, "full")
    out = {}
    for lie in lies:
        bad, y, dt = F5.md.lie_rows(net, lie, with_dt=True)
        s6, sp, h3, h2 = scores(net, z, bad, y, lie, Q, d6, REF[ch])
        ref6 = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full", d6)[0]
        assert set(ref6) == set(s6) and max(abs(ref6[x] - s6[x]) for x in ref6) < 1e-9, ("v6 not reproduced", c, n, lie)
        out[lie] = F5.arrays(net, [s6, sp, h3, h2, F5.CP.watchdog(net, y)])
    return c, n, out


def main():
    t0 = time.time(); cal = DL.calibrations(PART)
    rf = f"{DL.OUT}/pooled_ref_{PART}.pkl"
    if os.path.exists(rf):
        ref = pickle.load(open(rf, "rb"))
    else:
        with Pool(7, initializer=_init, initargs=(cal, {})) as pool:
            R = pool.map(ref_job, [(ch, n) for ch in F5.COMM for n in DL.SETS[PART]["comm"]], chunksize=1)
        ref = {}
        for ch in F5.COMM:
            v = np.array([x for c, L in R if c == ch for x in L]); med = float(np.median(v)); mad = float(np.median(np.abs(v - med))) * 1.4826
            ref[ch] = (med, mad if mad > 0 else float(np.std(v)) or 1.0)
        pickle.dump(ref, open(rf, "wb"))
    print("pooled references", {k: (round(a, 4), round(b, 4)) for k, (a, b) in ref.items()}, flush=True)
    J = [(c, n) for c in DL.SETS[PART]["conds"] for n in DL.SETS[PART]["val"]]
    with Pool(7, initializer=_init, initargs=(cal, ref)) as pool:
        R = [r for r in pool.map(job, J, chunksize=2) if r[2] is not None]
    pickle.dump(R, open(f"{DL.OUT}/diag_fusion_{PART}_{FAMILY}.pkl", "wb"))
    print(f"{PART} {FAMILY}: {len(R)} networks, {time.time() - t0:.0f} s")
    print(f"{'cell':14s} " + " ".join(f"{m:>7s}" for m in NAMES) + "   H3-v6   H2-v6")
    for c in DL.SETS[PART]["conds"]:
        rs = [o for cc, n, o in R if cc == c]
        if not rs:
            continue
        a = [min(F5.md.auc(np.concatenate([o[l][0][m] for o in rs]), np.concatenate([o[l][1][m] for o in rs])) for l in rs[0]) for m in range(len(NAMES))]
        print(f"{FAMILY[0].upper()}|{c:12s} " + " ".join(f"{v:7.4f}" for v in a) + f"  {a[2] - a[0]:+.4f} {a[3] - a[0]:+.4f}")


if __name__ == "__main__":
    main()
