#!/usr/bin/env python3
"""M1 development step 1 (DEVELOPMENT ONLY): ceiling and audit-fraction check on Tier 4's development networks.
Variants (full mode, v4 values and credibility calibrations of ft4_dev):
  v5        stored (ft4_dev dev_results.pkl)
  v5_all    v5's credibility on every event (frac 1.0) instead of the 10% audit; gate recalibrated the same way
            (2 x the largest gain on the channel's clean development networks, with frac 1.0)
  v5_orc    oracle: every insider observer discredited (lying families only)
Usage: m1_ceiling.py run | table"""
import collections as C, os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
T4C = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code")
sys.path.insert(0, T4C)
import ft4_dev as D4                                                               # noqa: E402  (read only)
import ccmf_v5 as V5                                                               # noqa: E402
from ft4_cred import pair_counts, fit_hard, event_claims, fit_dir                  # noqa: E402
from ft4_common import md, fsens, arrays                                           # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.abspath(os.path.join(HERE, "..", "out"))
RES = f"{OUT}/ceiling.pkl"
LIES = ("truthful", "worst_G", "worst_B", "vouch_G", "vouch_B")
VARS = ("v5_all", "v5_orc")


def cred_frac(z, y, dt, cal, frac):
    N, K = pair_counts(z, y, dt, frac, V5.W_CON)
    qd, _ = fit_dir(*event_claims(z, y, dt, frac, V5.W_CON), cal["miss"])
    q, info = fit_hard(N, K, cal["eps"], pmax=V5.PMAX, starts=[qd])
    disc = {a for a, v in q.items() if v > 0.5} if info["gain"] > cal["gate"] else set()
    return disc, info


def _gain(a):
    part, cfg, seed, cal = a
    net, z = D4.load(part, cfg, seed)
    _, info = cred_frac(z, net["y"], net["dt"], {**cal, "gate": float("inf")}, 1.0)
    return info["gain"]


CAL = {}


def _init(cal):
    CAL.update(cal)


def job(a):
    part, cfg, seed, ch = a
    net, z = D4.load(part, cfg, seed); c = CAL[ch]; fsens.set_config(c["v4"]); Q = c["v4"]["Q"]
    mal = set(net["mal"]); out = {}
    for lie in LIES:
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        d_all, info = cred_frac(z, y, dt, c["cred_all"], 1.0)
        s_all, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, c["cred"], "full", d_all)
        orc = (set(np.unique(net["o"]).tolist()) & mal) if lie != "truthful" else set()
        s_orc, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, c["cred"], "full", orc)
        out[lie] = (arrays(net, [s_all, s_orc]), {"all_disc_liars": len(d_all & mal) if lie != "truthful" else 0,
                                                   "all_disc_honest": len(d_all - mal) if lie != "truthful" else len(d_all),
                                                   "orc_n": len(orc), "gain_all": info["gain"]})
    return part, cfg, seed, out


def run():
    t0 = time.time()
    D = pickle.load(open(D4.OUTF, "rb")); cal = D["cal"]
    for ch, L in D4.CLEAN.items():                                   # gate for frac 1.0 on the same clean dev networks
        jobs = [(p, c, n, cal[ch]["cred"]) for p, c, S in L for n in S]
        with Pool(6) as pool:
            g = pool.map(_gain, jobs, chunksize=1)
        cal[ch]["cred_all"] = {**cal[ch]["cred"], "gate": V5.GATE_FACTOR * max(max(g), 1.0), "clean_gain_max": max(g)}
        print(ch, "frac 1.0 clean gain max", round(max(g), 2), "gate", round(cal[ch]["cred_all"]["gate"], 2),
              "(audit gate", round(cal[ch]["cred"]["gate"], 2), ")", flush=True)
    J = [(p, c, n, ch) for p, c, S, ch, lies in D4.SETS if len(lies) > 1 for n in S]
    with Pool(6, initializer=_init, initargs=(cal,)) as pool:
        R = pool.map(job, J, chunksize=1)
    pickle.dump({"cal": cal, "R": R}, open(RES, "wb"))
    print("done", len(R), f"{time.time() - t0:.0f} s"); table()


def table():
    S = pickle.load(open(D4.OUTF, "rb"))["R"]; R = pickle.load(open(RES, "rb"))["R"]
    st = {(p, c, n): o for p, c, n, o in S}
    conds = []
    for p, c, n, o in R:
        if (p, c) not in conds:
            conds.append((p, c))
    FAM = {"T": ("truthful",), "W": ("worst_G", "worst_B"), "V": ("vouch_G", "vouch_B")}
    print(f"{'cell':20s} {'best':>6s} {'v4':>6s} {'v5':>6s} {'v5_all':>6s} {'v5_orc':>6s}   all-best orc-best | v5 disc L/H  all disc L/H  orc n")
    for p, c in conds:
        nets = [(n, o) for pp, cc, n, o in R if (pp, cc) == (p, c)]
        for f, lies in FAM.items():
            def a(src, m):
                return min(md.auc(np.concatenate([src(n, o)[l][0][0][m] for n, o in nets]),
                                  np.concatenate([src(n, o)[l][0][1][m] for n, o in nets])) for l in lies)
            old = lambda n, o: st[(p, c, n)]                                       # noqa: E731
            new = lambda n, o: o                                                   # noqa: E731
            best = max(a(old, m) for m in range(D4.NCOMP)); v4 = a(old, 6); v5 = a(old, 7); va = a(new, 0); vo = a(new, 1)
            dl5 = np.mean([st[(p, c, n)][l][1]["disc_liars"] for n, o in nets for l in lies]); dh5 = np.mean([st[(p, c, n)][l][1]["disc_honest"] for n, o in nets for l in lies])
            dla = np.mean([o[l][1]["all_disc_liars"] for n, o in nets for l in lies]); dha = np.mean([o[l][1]["all_disc_honest"] for n, o in nets for l in lies])
            on = np.mean([o[l][1]["orc_n"] for n, o in nets for l in lies])
            print(f"{f}|{p}_{c:15s} {best:6.3f} {v4:6.3f} {v5:6.3f} {va:6.3f} {vo:6.3f}   {va - best:+.3f}   {vo - best:+.3f}  | {dl5:4.1f}/{dh5:3.1f}     {dla:4.1f}/{dha:3.1f}     {on:4.1f}")


if __name__ == "__main__":
    {"run": run, "table": table}[sys.argv[1]]()
