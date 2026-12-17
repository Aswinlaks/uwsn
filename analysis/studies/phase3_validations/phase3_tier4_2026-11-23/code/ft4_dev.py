#!/usr/bin/env python3
"""Tier 4 DEVELOPMENT ONLY (nothing here is a result): CCMF v5 against v4 and six adapted published methods on
development networks (parts A/B of the method development, Tier 2 development networks, and networks of earlier
validations whose results are already reported), never on Tier 4 validation networks.
Usage: ft4_dev.py run | table"""
import collections as C, json, os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T4 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from ft4_common import md, md4, fsens, MDR, T2, T2OUT, frozen_cfg, arrays        # noqa: E402
import ccmf_v5 as V5, ft4_comp as CP                                               # noqa: E402
sys.path.insert(0, f"{T2}/code")
import ft2_dev as F2                                                               # noqa: E402

OUTF = f"{T4}/dev/dev_results.pkl"
LIES7 = ("truthful", "worst_G", "worst_B", "camo_G", "camo_B", "vouch_G", "vouch_B")
FAM = {"T": ("truthful",), "W": ("worst_G", "worst_B"), "K": ("camo_G", "camo_B"), "V": ("vouch_G", "vouch_B")}
METHODS = ("Signori_n1", "Signori_n2", "Donega", "Watchdog", "ATEM", "Almutairi", "CCMF_v4", "CCMF_v5", "CCMF_v5_compact")
NCOMP = 6
# development sets: (part, condition, seeds, channel, lies)
STD = [("A", c, range(241, 281)) for c in ("S75", "S30", "ENV")] + [("B", c, range(281, 301)) for c in ("V06", "AF30")] + \
      [("T2D", c, range(1401, 1411)) for c in ("CAD75", "CLU75")]
SETS = [(p, c, s, "STD", LIES7) for p, c, s in STD] + \
       [("V4", c, range(731, 831), "NOISE", ("truthful",)) for c in ("NOISE_S75", "NOISE_S30")] + \
       [("T2D", c, range(1401, 1411), c.split("_")[0], LIES7) for c in ("PHYS13_S75", "PHYS13_S30", "PHYS8_S75")]
CLEAN = {"STD": [("E1", "E1", range(12, 22)), ("A", "CL03", range(241, 281)), ("B", "CL03", range(281, 301)), ("B", "CL06", range(281, 301))],
         "NOISE": [("V4", "NOISE_CL03", range(731, 801)), ("SCEN_DEV", "NOISE_CL03", range(451, 461))],
         "PHYS13": [("T2D", "PHYS13_CL", range(1401, 1411))], "PHYS8": [("T2D", "PHYS8_CL", range(1401, 1411))]}


def load(part, cfg, seed):
    if part == "T2D":
        net = pickle.load(open(f"{T2OUT}/ext/T2D_{cfg}_{seed}.pkl", "rb")); net["dt"] = np.load(f"{T2OUT}/ext_dt/T2D_{cfg}_{seed}.npy")
        z = np.load(f"{T2OUT}/ext_sp/T2D_{cfg}_{seed}.npz")
    else:
        net = pickle.load(open(f"{md.EXT}/{part}_{cfg}_{seed}.pkl", "rb")); net["dt"] = np.load(f"{MDR}/out/ext_dt/{part}_{cfg}_{seed}.npy")
        z = md4.load_sp(net, part)
    assert np.array_equal(net["dt"] <= md.WINDOW, net["bad"]) and np.array_equal(z["o"], net["o"])
    return net, z


CAL = {}


def calibrate():
    cal = {}
    for ch, L in CLEAN.items():
        nets = [load(p, c, n) for p, c, S in L for n in S]
        v4cfg = frozen_cfg() if ch in ("STD", "NOISE") else F2.calibrate_on(nets)
        fsens.set_config(v4cfg)
        cred = V5.calibrate_cred(nets)
        theta = float(np.percentile([d for net, z in nets for d in CP.atem_deviations(net, net["bad"], net["y"])], 95))
        cal[ch] = {"v4": v4cfg, "cred": cred, "atem_theta": theta}
        print(ch, "clean networks", len(nets), "| cred", {k: (round(v, 5) if isinstance(v, float) else v) for k, v in cred.items()},
              "| ATEM theta", round(theta, 4), flush=True)
    return cal


def _init(cal):
    CAL.update(cal)


def job(a):
    part, cfg, seed, ch, lies = a
    net, z = load(part, cfg, seed); c = CAL[ch]; fsens.set_config(c["v4"]); Q = c["v4"]["Q"]
    out = {}
    for lie in lies:
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        S = fsens.comp_nodes(net, bad, y)                                     # Signori n1, n2, Donega (as validated)
        S += [CP.watchdog(net, y), CP.atem(net, bad, y, c["atem_theta"]), CP.alm(net, bad, y)]
        S.append(fsens.v4_nodes(net, z, bad, y, lie, Q, 2))
        s5, disc = V5.v5_nodes(net, z, bad, y, dt, lie, Q, c["cred"], "full"); S.append(s5)
        s5c, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, c["cred"], "compact", disc); S.append(s5c)
        mal = set(net["mal"])
        out[lie] = (arrays(net, S), {"disc": len(disc), "disc_liars": len(disc & mal) if lie != "truthful" else 0,
                                     "disc_honest": len(disc - mal) if lie != "truthful" else len(disc)})
    out["bytes"] = V5.reporting_bytes(net, z, net["bad"], net["y"])
    return part, cfg, seed, out


def run():
    t0 = time.time(); cal = calibrate()
    J = [(p, c, n, ch, lies) for p, c, S, ch, lies in SETS for n in S]
    with Pool(6, initializer=_init, initargs=(cal,)) as pool:
        R = pool.map(job, J, chunksize=1)
    os.makedirs(os.path.dirname(OUTF), exist_ok=True)
    pickle.dump({"cal": cal, "R": R}, open(OUTF, "wb"))
    print("done", len(R), f"{time.time() - t0:.0f} s"); table()


def table():
    D = pickle.load(open(OUTF, "rb")); R = D["R"]
    conds = []
    for p, c, n, o in R:
        if (p, c) not in conds:
            conds.append((p, c))
    print(f"{'cell':18s} " + " ".join(f"{m[:9]:>9s}" for m in METHODS) + "   v5-best  v5-v4  v5c-best | disc liars/honest")
    for p, c in conds:
        L = [o for pp, cc, n, o in R if (pp, cc) == (p, c)]
        for fam, lies in FAM.items():
            if not all(l in L[0] for l in lies):
                continue
            a = []
            for m in range(len(METHODS)):
                a.append(min(md.auc(np.concatenate([o[l][0][0][m] for o in L]), np.concatenate([o[l][0][1][m] for o in L])) for l in lies))
            best = max(a[:NCOMP]); dl = np.mean([o[l][1]["disc_liars"] for o in L for l in lies]); dh = np.mean([o[l][1]["disc_honest"] for o in L for l in lies])
            print(f"{fam}|{p}_{c:12s} " + " ".join(f"{v:9.3f}" for v in a) + f"   {a[7] - best:+.3f}  {a[7] - a[6]:+.3f}  {a[8] - best:+.3f} | {dl:4.1f}/{dh:4.1f}")
    by = C.defaultdict(list)
    for p, c, n, o in R:
        by[c].append(o["bytes"])
    print("\nreporting bytes per network (median): " + "; ".join(f"{c} full {np.median([b['full'] for b in L]):.0f} count {np.median([b['count'] for b in L]):.0f} compact {np.median([b['compact'] for b in L]):.0f}" for c, L in by.items()))


if __name__ == "__main__":
    {"run": run, "table": table}[sys.argv[1]]()
