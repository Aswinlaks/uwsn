#!/usr/bin/env python3
"""M1 development, robustness of the joint-class assumption (DEVELOPMENT ONLY), standard-channel development sets.
Lies (m1_lies): half of the insiders lie; or the liars are honest relays (outsiders) and the insiders are truthful.
Methods: the six adapted comparators, v4 (= v5 scoring with nobody discredited), v5, final v6 credibility (full mode; m1a column = v6 full, m1a_c = v6 compact scoring with the full-mode set),
oracle (the true liars discredited). Calibrations from m1_dev.pkl (dev).
Usage: m1_robust.py run | table"""
import collections as C, os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
T4C = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code")
sys.path.insert(0, T4C)
import ft4_dev as D4, ft4_comp as CP                                               # noqa: E402
import ccmf_v5 as V5                                                               # noqa: E402
from ft4_common import md, fsens, arrays                                           # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
sys.path.insert(0, os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier5_2026-11-25/code"))
import ccmf_v6 as V6, m1_model as _M                                              # noqa: E402  (Tier 5 versions first)
assert "phase3_tier5" in _M.__file__, _M.__file__
import m1_lies as ML                                                              # noqa: E402
class MD:                                                                         # paths only (m1_dev not imported: it would load the old m1_model)
    OUT = os.path.abspath(os.path.join(HERE, "..", "out")); RES = f"{OUT}/m1_dev.pkl"

OUT = MD.OUT; RES = f"{OUT}/m1_robust_v6.pkl"
LIES = ("vouch_half_G", "vouch_half_B", "worst_half_G", "worst_half_B", "vouch_out_G", "vouch_out_B", "worst_out_G", "worst_out_B")
FAMS = {"Vhalf": ("vouch_half_G", "vouch_half_B"), "Whalf": ("worst_half_G", "worst_half_B"),
        "Vout": ("vouch_out_G", "vouch_out_B"), "Wout": ("worst_out_G", "worst_out_B")}
NAMES = ("Signori_n1", "Signori_n2", "Donega", "Watchdog", "ATEM", "Almutairi", "v4n", "v5", "m1a", "m1a_c", "orc")
CAL = {}


def _init(cal):
    CAL.update(cal)


def job(a):
    part, cfg, seed, ch = a
    net, z = D4.load(part, cfg, seed); c = CAL[ch]; fsens.set_config(c["v4"]); Q = c["v4"]["Q"]
    obs = set(np.unique(net["o"]).tolist()); out = {}; cache = {}
    for lie in LIES:
        bad, y, dt, L = ML.lie_rows_set(net, lie, seed)
        S = fsens.comp_nodes(net, bad, y) + [CP.watchdog(net, y), CP.atem(net, bad, y, c["atem_theta"]), CP.alm(net, bad, y)]
        S.append(ML.nodes_liars(net, z, bad, y, Q, set(), L))
        d5, _ = V5.credibility(z, y, dt, c["cred"]); S.append(ML.nodes_liars(net, z, bad, y, Q, d5, L))
        key = lie[:-2]
        if key not in cache:
            cache[key] = (V6.credibility(net, z, y, dt, {"cred": c["cred"], "m1": {"gate_full": c["m1"]["gate_f"], "gate_compact": c["m1"]["gate_a"]}}, "full")[0], 0.0)
        dm, gm = cache[key]
        S.append(ML.nodes_liars(net, z, bad, y, Q, dm, L)); S.append(ML.nodes_liars(net, z, bad, y, Q, dm, L, "compact"))
        S.append(ML.nodes_liars(net, z, bad, y, Q, L & obs, L))
        out[lie] = (arrays(net, S), {"v5_L": len(d5 & L), "v5_H": len(d5 - L), "m1_L": len(dm & L), "m1_H": len(dm - L),
                                     "liars_obs": len(L & obs), "gain": gm})
    return part, cfg, seed, out


def run():
    t0 = time.time(); cal = pickle.load(open(MD.RES, "rb"))["cal"]
    J = [(p, c, n, ch) for p, c, S, ch, lies in D4.SETS if ch == "STD" and len(lies) > 1 for n in S]
    with Pool(6, initializer=_init, initargs=(cal,)) as pool:
        R = pool.map(job, J, chunksize=1)
    pickle.dump({"R": R}, open(RES, "wb")); print("done", len(R), f"{time.time() - t0:.0f} s"); table()


def table():
    R = pickle.load(open(RES, "rb"))["R"]
    conds = []
    for p, c, n, o in R:
        if (p, c) not in conds:
            conds.append((p, c))
    print(f"{'cell':22s} " + " ".join(f"{m[:7]:>7s}" for m in NAMES) + " | m1a-best m1a-v5 | disc v5 L/H  m1 L/H  (liars observing)")
    for p, c in conds:
        nets = [o for pp, cc, n, o in R if (pp, cc) == (p, c)]
        for f, lies in FAMS.items():
            a = [min(md.auc(np.concatenate([o[l][0][0][m] for o in nets]), np.concatenate([o[l][0][1][m] for o in nets])) for l in lies) for m in range(len(NAMES))]
            best = max(a[:6]); mean = lambda k: np.mean([o[l][1][k] for o in nets for l in lies])   # noqa: E731
            print(f"{f}|{p}_{c:14s} " + " ".join(f"{v:7.3f}" for v in a) + f" | {a[8] - best:+.3f}  {a[8] - a[7]:+.3f} |"
                  f" {mean('v5_L'):4.1f}/{mean('v5_H'):3.1f}  {mean('m1_L'):4.1f}/{mean('m1_H'):3.1f}  ({mean('liars_obs'):4.1f})")


if __name__ == "__main__":
    {"run": run, "table": table}[sys.argv[1]]()
