#!/usr/bin/env python3
"""M1 development comparison (DEVELOPMENT ONLY) on Tier 4's development networks.
Credibility by M1 (exact hard-label search of the joint model) instead of v5's symmetric model; scoring = v5's (v4 with
the discredited observers removed). Variants:
  m1a    M1 on the 10% audit (as v5), full reporting mode
  m1a_c  the same discredited set, compact mode
  m1f    M1 on every event (full mode only)
Discredited = observers labelled insider whose own claims favour the insider model (observer LLR > LLR_MIN), only when
the joint model's gain over the no-lying model exceeds the channel's gate (GATE_FACTOR x the largest gain on the
channel's clean development networks, as v5).
Usage: m1_dev.py run | table"""
import collections as C, os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
T4C = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code")
sys.path.insert(0, T4C)
import ft4_dev as D4                                                               # noqa: E402  (read only)
import ccmf_v5 as V5                                                               # noqa: E402
from ft4_cred import audited, pair_counts, fit_hard, event_claims, fit_dir          # noqa: E402
from ft4_common import md, fsens, arrays                                           # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import m1_model as M                                                               # noqa: E402

OUT = os.path.abspath(os.path.join(HERE, "..", "out")); RES = f"{OUT}/m1_dev.pkl"
LLR_MIN, GATE_FACTOR = 3.0, 2.0
FAMS = {"T": ("truthful",), "W": ("worst_G", "worst_B"), "K": ("camo_G", "camo_B"), "V": ("vouch_G", "vouch_B")}


def v5_labels(z, y, dt, cal, frac):
    """v5's own credibility labels before its gate (fit_dir start -> fit_hard), used as extra starts for M1."""
    N, K = pair_counts(z, y, dt, frac, V5.W_CON)
    qd, _ = fit_dir(*event_claims(z, y, dt, frac, V5.W_CON), cal["miss"])
    q, _ = fit_hard(N, K, cal["eps"], pmax=V5.PMAX, starts=[qd])
    return {a for a, v in q.items() if v > 0.5}, {a for a, v in qd.items() if v > 0.5}


def m1_disc(net, z, y, dt, miss, frac, gate, cal=None):
    D = M.build(z, y, dt, frac, V5.W_CON, audited)
    if D["E"] == 0:
        return set(), 0.0
    extra = []
    if cal is not None:
        for L in v5_labels(z, y, dt, cal, frac):
            extra.append(np.isin(D["nodes"], list(L)).astype(float))
    f = M.fit_best_hard(D, miss, extra_starts=extra)
    obs = set(np.unique(net["o"]).tolist())
    lab = {int(D["nodes"][i]) for i in np.flatnonzero((f["z"] == 1) & (f["obs_llr"] > LLR_MIN))} & obs
    return (lab if f["gain_lie"] > gate else set()), float(f["gain_lie"])


CRED = [None]


def _clean_gain(a):
    part, cfg, seed, miss, cred = a
    CRED[0] = cred
    net, z = D4.load(part, cfg, seed)
    return (m1_disc(net, z, net["y"], net["dt"], miss, 0.1, float("inf"), CRED[0])[1],
            m1_disc(net, z, net["y"], net["dt"], miss, 1.0, float("inf"), CRED[0])[1])


CAL = {}


def _init(cal):
    CAL.update(cal)


def job(a):
    part, cfg, seed, ch, lies = a
    net, z = D4.load(part, cfg, seed); c = CAL[ch]; fsens.set_config(c["v4"]); Q = c["v4"]["Q"]
    mal = set(net["mal"]); out = {}; cache = {}
    for lie in lies:
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        fam = lie.split("_")[0]
        if fam not in cache:                     # the claims M1 reads are the same for the _G and _B placements
            cache[fam] = (m1_disc(net, z, y, dt, c["cred"]["miss"], 0.1, c["m1"]["gate_a"], c["cred"]),
                          m1_disc(net, z, y, dt, c["cred"]["miss"], 1.0, c["m1"]["gate_f"], c["cred"]))
        (da, ga), (df, gf) = cache[fam]
        sa, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, c["cred"], "full", da)
        sac, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, c["cred"], "compact", da)
        sf, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, c["cred"], "full", df)
        liar = lie != "truthful"
        out[lie] = (arrays(net, [sa, sac, sf]), {"a_L": len(da & mal) if liar else 0, "a_H": len(da - mal) if liar else len(da),
                                                 "f_L": len(df & mal) if liar else 0, "f_H": len(df - mal) if liar else len(df),
                                                 "obs_ins": len(set(np.unique(net["o"]).tolist()) & mal), "gain_a": ga, "gain_f": gf})
    return part, cfg, seed, out


def run():
    t0 = time.time()
    cal = pickle.load(open(D4.OUTF, "rb"))["cal"]
    for ch, L in D4.CLEAN.items():
        jobs = [(p, c, n, cal[ch]["cred"]["miss"], cal[ch]["cred"]) for p, c, S in L for n in S]
        with Pool(6) as pool:
            g = pool.map(_clean_gain, jobs, chunksize=1)
        ga, gf = max(x[0] for x in g), max(x[1] for x in g)
        cal[ch]["m1"] = {"gate_a": GATE_FACTOR * max(ga, 1.0), "gate_f": GATE_FACTOR * max(gf, 1.0), "clean_max_a": ga, "clean_max_f": gf, "n": len(g)}
        print(ch, "M1 clean gains: audit max", round(ga, 2), "all-events max", round(gf, 2), "->", cal[ch]["m1"], flush=True)
    J = [(p, c, n, ch, lies) for p, c, S, ch, lies in D4.SETS for n in S]
    with Pool(6, initializer=_init, initargs=(cal,)) as pool:
        R = pool.map(job, J, chunksize=1)
    pickle.dump({"cal": cal, "R": R}, open(RES, "wb"))
    print("done", len(R), f"{time.time() - t0:.0f} s"); table()


def table():
    S = {(p, c, n): o for p, c, n, o in pickle.load(open(D4.OUTF, "rb"))["R"]}
    R = pickle.load(open(RES, "rb"))["R"]
    O = {}
    if os.path.exists(f"{OUT}/ceiling.pkl"):
        O = {(p, c, n): o for p, c, n, o in pickle.load(open(f"{OUT}/ceiling.pkl", "rb"))["R"]}
    conds = []
    for p, c, n, o in R:
        if (p, c) not in conds:
            conds.append((p, c))
    print(f"{'cell':20s} {'best':>6s} {'v4':>6s} {'v5':>6s} {'v5c':>6s} {'m1a':>6s} {'m1a_c':>6s} {'m1f':>6s} {'orc':>6s} | m1a-best m1a-v5 m1ac-best m1f-best | disc v5 L/H  m1a L/H  m1f L/H (of obs ins)")
    summ = C.defaultdict(list)
    for p, c in conds:
        nets = [(n, o) for pp, cc, n, o in R if (pp, cc) == (p, c)]
        for f, lies in FAMS.items():
            if not all(l in nets[0][1] for l in lies):
                continue
            def a(get, m):
                return min(md.auc(np.concatenate([get(n, o)[l][0][0][m] for n, o in nets]),
                                  np.concatenate([get(n, o)[l][0][1][m] for n, o in nets])) for l in lies)
            old = lambda n, o: S[(p, c, n)]                                        # noqa: E731
            new = lambda n, o: o                                                   # noqa: E731
            best = max(a(old, m) for m in range(D4.NCOMP)); v4, v5, v5c = a(old, 6), a(old, 7), a(old, 8)
            ma, mac, mf = a(new, 0), a(new, 1), a(new, 2)
            orc = a(lambda n, o: O[(p, c, n)], 1) if (f in ("W", "V", "T") and all((p, c, n) in O for n, o in nets)) else float("nan")
            mean = lambda k: np.mean([o[l][1][k] for n, o in nets for l in lies])   # noqa: E731
            d5L = np.mean([S[(p, c, n)][l][1]["disc_liars"] for n, o in nets for l in lies]); d5H = np.mean([S[(p, c, n)][l][1]["disc_honest"] for n, o in nets for l in lies])
            print(f"{f}|{p}_{c:15s} {best:6.3f} {v4:6.3f} {v5:6.3f} {v5c:6.3f} {ma:6.3f} {mac:6.3f} {mf:6.3f} {orc:6.3f} | {ma - best:+.3f}  {ma - v5:+.3f}   {mac - best:+.3f}  {mf - best:+.3f}  |"
                  f" {d5L:4.1f}/{d5H:3.1f}  {mean('a_L'):4.1f}/{mean('a_H'):3.1f}  {mean('f_L'):4.1f}/{mean('f_H'):3.1f} ({mean('obs_ins'):4.1f})")
            summ[f].append((ma - best, ma - v5, mac - best, mf - best, v5 - best))
    print("\nper family: cells, m1a>best, mean(m1a-best), mean(m1a-v5), m1a_c>best, m1f>best, v5>best")
    for f, L in summ.items():
        L = np.array(L)
        print(f"  {f}: {len(L)} cells | m1a>best {int((L[:, 0] > 0).sum())} mean {L[:, 0].mean():+.3f} | m1a-v5 mean {L[:, 1].mean():+.3f} min {L[:, 1].min():+.3f}"
              f" | m1a_c>best {int((L[:, 2] > 0).sum())} | m1f>best {int((L[:, 3] > 0).sum())} | v5>best {int((L[:, 4] > 0).sum())}")


if __name__ == "__main__":
    {"run": run, "table": table}[sys.argv[1]]()
