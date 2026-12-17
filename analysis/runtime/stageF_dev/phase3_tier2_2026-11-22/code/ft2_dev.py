#!/usr/bin/env python3
"""Phase III Tier 2 DEVELOPMENT ONLY (seeds 1401-1500, see ../../PHASE3_SEED_REGISTRY.md). Nothing here is a result.
Checks the new simulator copy and sizes the Tier 2 validation:
  determinism   simcopy3 with default options reproduces stored validation-4 runs byte for byte (and the noisy copy)
  simulate      development networks of the candidate conditions (simcopy3)
  emulate       frozen O1 observer emulator (bpipe_emulate) -> observer tables
  extract       frozen extraction (md.extract_one, the dt logic of md.extract_dt_one, md4.extract_sp_one) into ../out
  channel       empirical fates of the fading model against its analytic probabilities, by distance
  score         frozen v4 and the three adapted comparators (AUC, detection, false alarms) per condition
Usage: ft2_dev.py <command> [conditions...]"""
import bisect, collections as C, glob, gzip, hashlib, math, os, pickle, re, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T2 = os.path.abspath(os.path.join(HERE, ".."))
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev"); MDR = f"{DEV}/method_dev_2026-10-28"
sys.path.insert(0, f"{MDR}/code")
import md, md4, md5, fsens                                               # noqa: E402,F401  (md5 installs the vouch model)

RUN = f"{HERE}/runargs_sc3.sh"
SIMS, OPPS, OUT = f"{T2}/dev/sims", f"{T2}/dev/opps", f"{T2}/out"
A75 = " --attackerFraction=0.2 --dropProbability=0.75"
A30 = " --attackerFraction=0.2 --dropProbability=0.3"
PHYS = " --ns3::AquaSimPhyCmn::PhysChannel=true --ns3::AquaSimPhyCmn::PhysSnrRefDb={}"
CONDS = {"PHYS13_CL": PHYS.format(13), "PHYS13_S75": A75 + PHYS.format(13), "PHYS13_S30": A30 + PHYS.format(13),
         "PHYS8_CL": PHYS.format(8), "PHYS8_S75": A75 + PHYS.format(8),
         "CAD75": A75 + " --ns3::AquaSimTrustQVBF::AttackMode=3", "CLU75": A75 + " --insiderPlacement=clustered"}
SEEDS = range(1401, 1411)                                                # development seeds (10 per condition)
COMMISSION = {"PHYS13": "PHYS13_CL", "PHYS8": "PHYS8_CL"}               # thresholds for the new channels (dev only)
PART = "T2D"


def jobs(conds):
    return [(c, n, f"{SIMS}/{c}/run_{n}", f"{OPPS}/O1_{c}_run_{n}.csv", PART) for c in conds for n in SEEDS]


def _sim(job):
    c, n, rd, tab, part = job
    if os.path.exists(f"{rd}/stderr.log") and os.path.getsize(f"{rd}/stderr.log") > 0:
        return rd, "exists"
    cmd = f"{RUN} {rd} --run={n} --routing=trustq --priorityScale=0{CONDS[c]}"
    r = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    return rd, r.stdout.strip()


def simulate(conds):
    with Pool(7) as pool:
        for rd, msg in pool.imap_unordered(_sim, jobs(conds)):
            print(msg, flush=True)


def _emu(job):
    sys.path.insert(0, f"{DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    c, n, rd, tab, part = job
    if os.path.exists(tab):
        return tab
    os.makedirs(os.path.dirname(tab), exist_ok=True)
    check_frozen(); E.write(rd, n, "O1", tab); check_frozen()
    return tab


def emulate(conds):
    with Pool(6) as pool:
        print("emulated", len(pool.map(_emu, jobs(conds), chunksize=1)))


def _ext(job):
    md.EXT = f"{OUT}/ext"; md4.SP = f"{OUT}/ext_sp"                      # redirect the outputs (paths only)
    md.extract_one(job); md4.extract_sp_one(job)
    c, n, rd, tab, part = job                                            # md.extract_dt_one's logic, output in ../out
    path = f"{OUT}/ext_dt/{part}_{c}_{n}.npy"
    if not os.path.exists(path):
        T = md.cv.undec_times(f"{rd}/stderr.log"); dts = []
        for r in md.diag.read_rows(tab):
            if r["out"] == "OTHER-UP":
                continue
            o, t0 = int(r["o"]), float(r["t0"]); L = T.get(o, []); i = bisect.bisect_right(L, t0)
            dts.append(L[i] - t0 if i < len(L) else np.inf)
        os.makedirs(os.path.dirname(path), exist_ok=True); np.save(path, np.array(dts, float))
    return job[:2]


def extract(conds):
    with Pool(6, initializer=md._init) as pool:
        print("extracted", len(pool.map(_ext, jobs(conds), chunksize=1)))


def load(c, n):
    net = pickle.load(open(f"{OUT}/ext/{PART}_{c}_{n}.pkl", "rb"))
    net["dt"] = np.load(f"{OUT}/ext_dt/{PART}_{c}_{n}.npy")
    assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
    z = np.load(f"{OUT}/ext_sp/{PART}_{c}_{n}.npz")
    assert np.array_equal(z["o"], net["o"]) and np.array_equal(z["x"], net["x"])
    return net, z


def _score(args):
    c, n = args
    fsens.set_config({"lam": fsens.FROZEN["SHRINK_W"], "zref": fsens.FROZEN["ZREF"], "tau": fsens.FROZEN["cut"]})
    Q = md.qarrays(); net, z = load(c, n)
    mal = set(net["mal"]); act = sorted(net["active"]); hon = [x for x in net["universe"] if x not in mal]
    lies = ("truthful",) if not mal else (("truthful", "worst_G", "worst_B", "vouch_G", "vouch_B") if c == "CLU75" else ("truthful", "worst_G", "worst_B"))
    out = {}
    for lie in lies:
        bad, y = md.lie_rows(net, lie)
        S = fsens.comp_nodes(net, bad, y) + [fsens.v4_nodes(net, z, bad, y, lie, Q, 2)]
        out[lie] = ([[s.get(x, -np.inf) for x in act] for s in S], [[s.get(x, -np.inf) for x in hon] for s in S])
    return c, n, out, {"drops": net["drops"], "active": len(act), "rows": len(net["y"]), "bad_share": float(net["bad"].mean())}


def score(conds):
    allc = sorted(set(conds) | {COMMISSION[k] for k in COMMISSION if any(c.startswith(k) for c in conds)})
    with Pool(7) as pool:
        R = pool.map(_score, [(c, n) for c in allc for n in SEEDS], chunksize=1)
    D = C.defaultdict(dict); info = C.defaultdict(list)
    for c, n, out, inf in R:
        D[c][n] = out; info[c].append(inf)
    names = ["Signori n1", "Signori n2", "Donega", "CCMF v4"]
    th = {}
    for k, cl in COMMISSION.items():                                     # dev commissioning thresholds per channel
        if cl in D:
            th[k] = [md.nr95([v for n in D[cl] for v in D[cl][n]["truthful"][1][i] if np.isfinite(v)]) for i in range(4)]
    frozen = [fsens.FROZEN["thresholds"][m] for m in fsens.COMP] + [fsens.FROZEN["thresholds"]["v4"]]
    print(f"{'condition':12s} {'lie':9s} " + " ".join(f"{m:>11s}" for m in names) + "   v4 det (FA)   rows/net  BAD share  drops/net")
    for c in sorted(D):
        thr = th.get(c.split("_")[0], frozen) if c.startswith("PHYS") else frozen
        lies = sorted(next(iter(D[c].values())).keys())
        for lie in lies:
            P = [np.concatenate([np.array(D[c][n][lie][0][i]) for n in D[c]]) for i in range(4)]
            N = [np.concatenate([np.array(D[c][n][lie][1][i]) for n in D[c]]) for i in range(4)]
            auc = [md.auc(P[i], N[i]) if P[i].size else float("nan") for i in range(4)]
            det = (P[3] > thr[3]).mean() if P[3].size else float("nan"); fa = (N[3][np.isfinite(N[3])] > thr[3]).mean()
            I = info[c]
            print(f"{c:12s} {lie:9s} " + " ".join(f"{a:11.3f}" for a in auc) + f"   {det * 100:5.1f}% ({fa * 100:4.1f}%)"
                  f"   {np.mean([i['rows'] for i in I]):8.0f}  {np.mean([i['bad_share'] for i in I]):9.3f}  {np.mean([i['drops'] for i in I]):9.1f}")
    print("dev thresholds:", {k: [round(t, 3) for t in v] for k, v in th.items()}, "frozen:", [round(t, 3) for t in frozen])


def channel(conds):
    """fading fates of every arrival ([PHYSEVAL]) by distance bin, against the analytic probabilities of the model."""
    pat = re.compile(r"\[PHYSEVAL\] node=\d+ t=\S+ tx=\d+ d=(\S+) mean=(\S+) snr=\S+ fate=(\w+)")
    for c in conds:
        bins = C.defaultdict(lambda: C.Counter()); mean = C.defaultdict(list)
        for n in SEEDS:
            f = f"{SIMS}/{c}/run_{n}/stderr.log"
            if not os.path.exists(f):
                continue
            for line in open(f, errors="replace"):
                if line.startswith("[PHYSEVAL]"):
                    m = pat.match(line)
                    d, mu, fate = float(m[1]), float(m[2]), m[3]; b = min(int(d // 200), 4)
                    bins[b][fate] += 1; mean[b].append(mu)
        print(f"{c}: distance bin  arrivals  miss obs/exp   crc obs/exp")
        for b in sorted(bins):
            k = bins[b]; tot = sum(k.values()); mu = np.array(mean[b]); g = 10 ** (mu / 10)
            pm = float(np.mean(1 - np.exp(-10 ** 0.5 / g))); pc = float(np.mean(np.exp(-10 ** 0.5 / g) - np.exp(-10 ** 1.0 / g)))
            print(f"   {b * 200:4d}-{b * 200 + 200:4d} m {tot:9d}  {k['MISS'] / tot:.4f}/{pm:.4f}  {k['CRC'] / tot:.4f}/{pc:.4f}")


def _md5(p):
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rb") as f:
        return hashlib.md5(f.read()).hexdigest()


def determinism(_):
    """default options of simcopy3 must reproduce stored runs exactly: V4 S75 631 (validated copy) and V4 NOISE_S75 731
    (noise copy simcopy2, with the noise options). Stored large files are gzip-compressed: compared decompressed."""
    cases = [("S75", 631, f" --attackerFraction=0.2 --dropProbability=0.75"),
             ("NOISE_S75", 731, A75 + " --ns3::AquaSimPhyCmn::NoiseMissProb=0.07 --ns3::AquaSimPhyCmn::NoiseCrcProb=0.07")]
    for c, n, opt in cases:
        ref = f"{MDR}/val4/sims/{c}/run_{n}"; new = f"{T2}/dev/determinism/{c}/run_{n}"
        if not os.path.exists(f"{new}/stderr.log"):
            print(subprocess.run(f"{RUN} {new} --run={n} --routing=trustq --priorityScale=0{opt}", shell=True,
                                 capture_output=True, text=True).stdout.strip())
        bad = []
        for f in sorted(os.listdir(new)):
            r = f"{ref}/{f}" if os.path.exists(f"{ref}/{f}") else f"{ref}/{f}.gz"
            if not os.path.exists(r):
                bad.append(f"{f}: no stored copy"); continue
            if _md5(f"{new}/{f}") != _md5(r):
                bad.append(f)
        print(f"determinism {c} {n}: {len(os.listdir(new))} files compared, differing: {bad or 'none'}")




# ------------------------------------------------------------------ development: recalibration on commissioning networks
def calibrate_on(nets):
    """the frozen rules of validation 4 (q per stratum, lambda = 5 / mean q, robust-z references, tau = 90th percentile
    of D, threshold = nearest-rank 95th percentile of v4) applied to the given clean networks instead of E1."""
    import md2, md3, md5 as M5
    Q = fsens.q_table([n for n, z in nets], 8.0, "18")
    lam = 5.0 / float(np.mean(np.concatenate([Q[2][n["c"].astype(int), 0] for n, z in nets])))
    md2.SHRINK_W = lam; rows = []
    for n, z in nets:
        bad, y = md.lie_rows(n, "truthful"); rows.append((n, z, bad, y, md4.pair_level_rows(n, bad, y, np.ones(len(y), bool), Q)))
    zref = {"IGwf_a5": fsens.robust([v for r in rows for v in fsens.node_medians(r[4][0])]),
            "g_CA_n2_k1": fsens.robust([v for r in rows for v in fsens.node_medians(r[4][1])])}
    md2.ZREF.update({m: tuple(v) for m, v in zref.items()})
    tau = float(np.percentile([d for r in rows for d in md3.deviation(*r[4]).values()], 90.0)); M5.CUT = tau
    thr = md.nr95([s for n, z, bad, y, _ in rows for s in fsens.v4_nodes(n, z, bad, y, "truthful", Q, 2).values()])
    return {"Q": Q, "lam": lam, "zref": zref, "tau": tau, "thr": thr}


def recal(_):
    for ch in ("PHYS13", "PHYS8"):
        cal = calibrate_on([load(f"{ch}_CL", n) for n in SEEDS])
        print(f"{ch}: recalibrated lambda {cal['lam']:.2f} (frozen {fsens.FROZEN['SHRINK_W']:.2f}), tau {cal['tau']:.3f} "
              f"(frozen {fsens.FROZEN['cut']:.3f}), threshold {cal['thr']:.3f}")
        for c in [k for k in CONDS if k.startswith(ch) and not k.endswith("_CL")]:
            for lie in ("truthful", "worst_G", "worst_B"):
                P, N = [[], []], [[], []]
                for n in SEEDS:
                    net, z = load(c, n); mal = set(net["mal"]); act = sorted(net["active"]); hon = [x for x in net["universe"] if x not in mal]
                    bad, y = md.lie_rows(net, lie)
                    fsens.set_config({"lam": fsens.FROZEN["SHRINK_W"], "zref": fsens.FROZEN["ZREF"], "tau": fsens.FROZEN["cut"]})
                    s0 = fsens.v4_nodes(net, z, bad, y, lie, md.qarrays(), 2)
                    fsens.set_config({"lam": cal["lam"], "zref": cal["zref"], "tau": cal["tau"]})
                    s1 = fsens.v4_nodes(net, z, bad, y, lie, cal["Q"], 2)
                    for k, s in enumerate((s0, s1)):
                        P[k] += [s.get(x, -np.inf) for x in act]; N[k] += [s.get(x, -np.inf) for x in hon]
                print(f"   {c:11s} {lie:9s} v4 frozen {md.auc(np.array(P[0]), np.array(N[0])):.3f}   v4 recalibrated {md.auc(np.array(P[1]), np.array(N[1])):.3f}")



if __name__ == "__main__":
    cmd = sys.argv[1]; conds = sys.argv[2:] or list(CONDS)
    {"simulate": simulate, "emulate": emulate, "extract": extract, "score": score, "channel": channel,
     "determinism": determinism, "recal": recal}[cmd](conds)
