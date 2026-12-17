#!/usr/bin/env python3
"""Tier 2 validation (../TIER2_PLAN.md). Commands:
  test       development seeds only (1401-1410, the networks of ft2_dev): the scoring and statistics path end to end
  run        every commissioning and validation network: simulate -> K1 -> delivery and fading counts -> frozen O1
             emulator -> frozen extraction -> gzip of files over 100 kB (md5s before compression recorded); idempotent
  evaluate   K2-K5, commissioning calibration, scoring, bootstrap, Holm (runs once; refuses to overwrite)
  report     tables (formatting only)"""
import collections as C, glob, gzip, hashlib, json, math, os, pickle, re, shutil, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T2 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import ft2_dev as F                                                       # noqa: E402  (pipeline pieces; frozen modules)
sys.path.insert(0, os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_tier1_2026-11-22/code"))
from ft1_common import boot_counts, auc_full_and_draws, ci              # noqa: E402
md, md4, fsens = F.md, F.md4, F.fsens

VAL = f"{T2}/val"; SIMS, OPPS, EXTD, OUTD = f"{VAL}/sims", f"{VAL}/opps", f"{VAL}/ext", f"{VAL}/out"
MANIFEST = f"{T2}/MANIFEST_TIER2_FREEZE.md5"; RES = f"{OUTD}/tier2_results.json"
PART = "T2V"
P13 = " --ns3::AquaSimPhyCmn::PhysChannel=true --ns3::AquaSimPhyCmn::PhysSnrRefDb=13"
P8 = " --ns3::AquaSimPhyCmn::PhysChannel=true --ns3::AquaSimPhyCmn::PhysSnrRefDb=8"
OPT = {"PHYS13_S75": F.A75 + P13, "PHYS13_S30": F.A30 + P13, "PHYS8_S75": F.A75 + P8,
       "CAD75": F.A75 + " --ns3::AquaSimTrustQVBF::AttackMode=3", "CLU75": F.A75 + " --insiderPlacement=clustered",
       "PHYS13_CL": P13, "PHYS8_CL": P8}
SEEDS = {"PHYS13_S75": range(1601, 1801), "PHYS13_S30": range(1601, 1801), "PHYS8_S75": range(1801, 2001),
         "CAD75": range(2001, 2201), "CLU75": range(2201, 2401), "PHYS13_CL": range(1501, 1541), "PHYS8_CL": range(1541, 1581)}
CHANNEL = {"PHYS13_S75": "PHYS13", "PHYS13_S30": "PHYS13", "PHYS8_S75": "PHYS8", "CAD75": None, "CLU75": None,
           "PHYS13_CL": "PHYS13", "PHYS8_CL": "PHYS8"}             # commissioning networks: their channel's calibration
COMMISSION = {"PHYS13": "PHYS13_CL", "PHYS8": "PHYS8_CL"}
VALC = ["PHYS13_S75", "PHYS13_S30", "PHYS8_S75", "CAD75", "CLU75"]
LIES = {c: ("truthful", "worst_G", "worst_B") + (("vouch_G", "vouch_B") if c == "CLU75" else ()) for c in VALC}
FAM = {"T": ("truthful",), "W": ("worst_G", "worst_B"), "V": ("vouch_G", "vouch_B")}
TESTS = [("H1", "PHYS13_S75", "T", "noninf"), ("H2", "PHYS13_S75", "W", "sup"), ("H3", "PHYS13_S30", "T", "sup"),
         ("H4", "PHYS13_S30", "W", "sup"), ("H5", "PHYS8_S75", "T", "sup"), ("H6", "PHYS8_S75", "W", "sup"),
         ("H7", "CAD75", "T", "sup"), ("H8", "CAD75", "W", "sup")]
B, BOOT_SEED, ALPHA, MARGIN, TOL, PROCS = 10_000, 20261123, 0.025, 0.01, 1e-12, 7
METHODS = list(fsens.COMP) + ["CCMF", "CCMF_E1"]                         # CCMF = primary version of the condition
NM = len(fsens.COMP)
DEC = re.compile(r"\[DECISION\] node=\d+ src=(\d+) pk=(\d+) up=\S+ act=(\w+)")
FATE = re.compile(r"\[PHYSEVAL\] node=\d+ t=\S+ tx=\d+ d=(\S+) mean=(\S+) snr=\S+ fate=(\w+)")


def jobs(conds=None, seeds=None, part=PART, sims=SIMS, opps=OPPS):
    conds = conds or list(SEEDS)
    return [(c, n, f"{sims}/{c}/run_{n}", f"{opps}/O1_{c}_run_{n}.csv", part) for c in conds for n in (seeds or SEEDS[c])]


# ------------------------------------------------------------------ per-network pipeline
def last_line(p):
    with open(p, "rb") as f:
        f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 4096))
        return f.read().decode("utf-8", "replace").rstrip("\n").split("\n")[-1] if size else ""


def complete(rd, n):
    """K1: the end-of-simulation markers of val3_complete_check."""
    bad = []
    if not last_line(f"{rd}/stderr.log").startswith("App packets sent (correct PDR denominator): "):
        bad.append("stderr")
    if not last_line(f"{rd}/v1_{n}_mobility.csv").startswith("2999.5,"):
        bad.append("mobility")
    if not last_line(f"{rd}/v1_{n}_energy.csv").startswith("2990,"):
        bad.append("energy")
    if sum(1 for _ in open(f"{rd}/v1_{n}_meta.csv")) != 2:
        bad.append("meta")
    for f in (f"v1_{n}.tr", f"v1_{n}_observed.csv", f"v1_{n}_trust.csv"):
        if not os.path.exists(f"{rd}/{f}") or os.path.getsize(f"{rd}/{f}") == 0:
            bad.append(f)
    return bad


def counts(rd):
    """delivery (unique packets at the sink / originated), drops, transmissions; fading fates by 200 m bin."""
    orig, sink, act = set(), set(), C.Counter(); fates = C.defaultdict(C.Counter); expd = C.defaultdict(lambda: [0.0, 0.0])
    for line in open(f"{rd}/stderr.log", errors="replace"):
        if line.startswith("[DECISION]"):
            m = DEC.match(line)
            if m:
                k = (int(m[1]), int(m[2])); act[m[3]] += 1
                if m[3] == "ORIGIN":
                    orig.add(k)
                elif m[3] == "SINK":
                    sink.add(k)
        elif line.startswith("[PHYSEVAL]"):
            m = FATE.match(line); b = min(int(float(m[1]) // 200), 4); fates[b][m[3]] += 1
            g = 10 ** (float(m[2]) / 10); e = expd[b]
            e[0] += 1 - math.exp(-10 ** 0.5 / g); e[1] += math.exp(-10 ** 0.5 / g) - math.exp(-10.0 / g)
    return {"originated": len(orig), "delivered": len(sink & orig), "actions": dict(act),
            "fates": {str(b): dict(v) for b, v in fates.items()}, "expected": {str(b): v for b, v in expd.items()}}


def compress(rd):
    """gzip every file over 100 kB (lossless); md5 of each original recorded first; nothing deleted unverified."""
    rec = []
    for f in sorted(os.listdir(rd)):
        p = f"{rd}/{f}"
        if f.endswith(".gz") or not os.path.isfile(p) or os.path.getsize(p) <= 100_000:
            continue
        h = hashlib.md5(open(p, "rb").read()).hexdigest()
        with open(p, "rb") as fi, gzip.open(p + ".gz", "wb", compresslevel=6) as fo:
            shutil.copyfileobj(fi, fo)
        assert hashlib.md5(gzip.open(p + ".gz", "rb").read()).hexdigest() == h, ("gzip verification", p)
        os.remove(p); rec.append(f"{h}  {f}")
    with open(f"{rd}/RAW_MD5_BEFORE_COMPRESSION.md5", "a") as fh:
        fh.write("".join(r + "\n" for r in rec))


def run_one(job):
    c, n, rd, tab, part = job
    if os.path.exists(f"{rd}/DONE"):
        return c, n, "done"
    if not (os.path.exists(f"{rd}/stderr.log") and complete(rd, n) == []):
        if os.path.exists(rd):
            shutil.rmtree(rd)                                            # an incomplete earlier attempt of this run
        r = subprocess.run(f"{F.RUN} {rd} --run={n} --routing=trustq --priorityScale=0{OPT[c]}", shell=True,
                           capture_output=True, text=True).stdout.strip()
        if not r.endswith("exit=0"):
            return c, n, f"simulation failed: {r}"
        bad = complete(rd, n)
        if bad:
            return c, n, f"incomplete: {bad}"
    json.dump(counts(rd), open(f"{rd}/counts.json", "w"))
    if os.path.exists(tab):
        os.remove(tab)                                                   # an incomplete earlier emulation of this run
    F._emu((c, n, rd, tab, part))
    md.EXT = f"{EXTD}/ext"; md4.SP = f"{EXTD}/ext_sp"
    _ext(job)
    compress(rd)
    open(f"{rd}/DONE", "w").write(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    return c, n, "ok"


def _ext(job):
    """frozen extraction (md.extract_one, md4.extract_sp_one, md.extract_dt_one's logic) into val/ext."""
    import bisect
    c, n, rd, tab, part = job
    for p in (f"{EXTD}/ext/{part}_{c}_{n}.pkl", f"{EXTD}/ext_sp/{part}_{c}_{n}.npz", f"{EXTD}/ext_dt/{part}_{c}_{n}.npy"):
        if os.path.exists(p):
            os.remove(p)                                                 # an incomplete earlier extraction
    md.extract_one(job); md4.extract_sp_one(job)
    T = md.cv.undec_times(f"{rd}/stderr.log"); dts = []
    for r in md.diag.read_rows(tab):
        if r["out"] == "OTHER-UP":
            continue
        o, t0 = int(r["o"]), float(r["t0"]); L = T.get(o, []); i = bisect.bisect_right(L, t0)
        dts.append(L[i] - t0 if i < len(L) else np.inf)
    os.makedirs(f"{EXTD}/ext_dt", exist_ok=True); np.save(f"{EXTD}/ext_dt/{part}_{c}_{n}.npy", np.array(dts, float))


def _init_run():
    md._init()


def run():
    J = jobs(); t0 = time.time(); bad = []
    with open(f"{VAL}/run_started.txt", "a") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    with Pool(PROCS, initializer=_init_run) as pool:
        for k, (c, n, msg) in enumerate(pool.imap_unordered(run_one, J, chunksize=1)):
            if msg not in ("ok", "done"):
                bad.append((c, n, msg))
            if k % 50 == 0:
                print(f"{k + 1}/{len(J)} {time.time() - t0:.0f} s", flush=True)
    with open(f"{VAL}/run_finished.txt", "a") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%S") + f" problems={len(bad)}\n")
    print("problems:", bad[:10])


# ------------------------------------------------------------------ evaluation
def load(c, n, extd=EXTD, part=PART):
    net = pickle.load(open(f"{extd}/ext/{part}_{c}_{n}.pkl", "rb"))
    net["dt"] = np.load(f"{extd}/ext_dt/{part}_{c}_{n}.npy")
    assert len(net["dt"]) == len(net["y"]) and np.array_equal(net["dt"] <= md.WINDOW, net["bad"]), ("K3", c, n)
    z = np.load(f"{extd}/ext_sp/{part}_{c}_{n}.npz")
    assert np.array_equal(z["o"], net["o"]) and np.array_equal(z["x"], net["x"])
    return net, z


CFG = {}


def _init_eval(cfg):
    CFG.update(cfg)


def frozen_cfg():
    return {"Q": md.qarrays(), "lam": fsens.FROZEN["SHRINK_W"], "zref": fsens.FROZEN["ZREF"], "tau": fsens.FROZEN["cut"]}


def score_net(args):
    """per lie: arrays (methods x nodes): comparators, CCMF (primary version of the condition), CCMF frozen from E1."""
    c, n, extd, part = args
    net, z = load(c, n, extd, part)
    mal = set(net["mal"]); act = sorted(net["active"]); hon = [x for x in net["universe"] if x not in mal]
    prim = CFG[CHANNEL.get(c)] if CHANNEL.get(c) else CFG[None]
    out = {}
    for lie in (LIES[c] if c in LIES else ("truthful",)):
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        assert np.array_equal(dt <= md.WINDOW, bad), ("K3", c, n, lie)
        S = fsens.comp_nodes(net, bad, y)
        for cfg in (prim, CFG[None]):
            fsens.set_config(cfg); S.append(fsens.v4_nodes(net, z, bad, y, lie, cfg["Q"], 2))
        P = np.array([[s.get(x, -np.inf) for x in act] for s in S], float).reshape(len(S), len(act))
        N = np.array([[s.get(x, -np.inf) for x in hon] for s in S], float).reshape(len(S), len(hon))
        assert not (np.isnan(P).any() or np.isnan(N).any())
        out[lie] = (P, N)
    return c, n, out


def calibrations(extd=EXTD, part=PART, seeds=None):
    cfg = {None: frozen_cfg()}
    for ch, cl in COMMISSION.items():
        cfg[ch] = F.calibrate_on([load(cl, n, extd, part) for n in (seeds or SEEDS[cl])])
    return cfg


def holm(p):
    order = sorted(p, key=p.get); res = {}; stop = False
    for i, k in enumerate(order):
        thr = ALPHA / (len(order) - i)
        if stop or p[k] > thr:
            stop = True; res[k] = False
        else:
            res[k] = True
    return res


def analyse(D, cfg, comm_scores, conds, B_=B):
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); cells = {}; k4 = 0.0
    for c in conds:
        L = sorted(n for (cc, n) in D if cc == c); nn = len(L); Cn = boot_counts(nn, rng) if B_ == B else np.array(
            [np.bincount(rng.choice(nn, size=nn, replace=True), minlength=nn) for _ in range(B_)], float)
        for fam in [f for f in FAM if all(l in LIES[c] for l in FAM[f])]:
            full, draws = [], []
            for m in range(len(METHODS)):
                f_, d_ = None, None
                for lie in FAM[fam]:
                    af, ad, e4 = auc_full_and_draws([D[(c, n)][lie][0][m] for n in L], [D[(c, n)][lie][1][m] for n in L], Cn)
                    k4 = max(k4, e4); f_ = af if f_ is None else min(f_, af); d_ = ad if d_ is None else np.minimum(d_, ad)
                full.append(f_); draws.append(d_)
            best = np.max(np.vstack(draws[:NM]), axis=0); b0 = max(full[:NM]); d = draws[NM] - best
            cells[f"{fam}|{c}"] = {"networks": nn, "AUC": dict(zip(METHODS, full)), "best_comp": fsens.COMP[int(np.argmax(full[:NM]))],
                                   "AUC_best_comp": b0, "delta": full[NM] - b0, "delta_ci95": ci(d),
                                   "p_sup": float((1 + (d <= 0).sum()) / (len(d) + 1)),
                                   "p_noninf": float((1 + (d <= -MARGIN).sum()) / (len(d) + 1)),
                                   "delta_E1": full[NM + 1] - b0, "delta_E1_ci95": ci(draws[NM + 1] - best),
                                   "CCMF_minus_E1_version": full[NM] - full[NM + 1]}
    assert k4 <= TOL, ("K4 failed", k4)
    return cells, k4


def thresholds(cfg, comm_scores):
    """flagging thresholds: commissioning networks for the physical channels (every method), frozen E1 otherwise."""
    th = {None: [fsens.FROZEN["thresholds"][m] for m in fsens.COMP] + [fsens.FROZEN["thresholds"]["v4"]] * 2}
    for ch, S in comm_scores.items():
        th[ch] = [md.nr95([v for v in S[i] if np.isfinite(v)]) for i in range(NM)] + [cfg[ch]["thr"], fsens.FROZEN["thresholds"]["v4"]]
    return th


def evaluate():
    assert not os.path.exists(RES)
    t0 = time.time(); k5 = F_check_manifest()
    J = jobs(); k1 = [j for j in J if not os.path.exists(f"{j[2]}/DONE")]
    assert not k1, ("K1 failed: unfinished networks", len(k1))
    k2 = {}                                                              # K2: fading fates on the commissioning networks
    for ch, cl in COMMISSION.items():
        obs = C.defaultdict(C.Counter); ex = C.defaultdict(lambda: [0.0, 0.0])
        for n in SEEDS[cl]:
            cj = json.load(open(f"{SIMS}/{cl}/run_{n}/counts.json"))
            for b, v in cj["fates"].items():
                obs[b].update(v)
            for b, v in cj["expected"].items():
                ex[b][0] += v[0]; ex[b][1] += v[1]
        diff = max(max(abs(obs[b]["MISS"] / sum(obs[b].values()) - ex[b][0] / sum(obs[b].values())),
                       abs(obs[b]["CRC"] / sum(obs[b].values()) - ex[b][1] / sum(obs[b].values()))) for b in obs)
        k2[ch] = diff
    assert all(v <= 0.01 for v in k2.values()), ("K2 failed", k2)
    cfg = calibrations()
    comm = {}
    with Pool(PROCS, initializer=_init_eval, initargs=(cfg,)) as pool:
        for ch, cl in COMMISSION.items():
            R = pool.map(score_net, [(cl, n, EXTD, PART) for n in SEEDS[cl]], chunksize=1)
            comm[ch] = [np.concatenate([o["truthful"][1][i] for _, _, o in R]) for i in range(len(METHODS))]
        R = pool.map(score_net, [(c, n, EXTD, PART) for c in VALC for n in SEEDS[c]], chunksize=1)
    D = {(c, n): o for c, n, o in R}; t1 = time.time()
    cells, k4 = analyse(D, cfg, comm, VALC)
    p = {h: (cells[f"{fam}|{c}"]["p_noninf"] if kind == "noninf" else cells[f"{fam}|{c}"]["p_sup"]) for h, c, fam, kind in TESTS}
    sup = holm(p)
    th = thresholds(cfg, comm); det = {}
    for c in VALC:
        t = th[CHANNEL[c]]; e = {}
        for lie in LIES[c]:
            P = np.concatenate([D[(c, n)][lie][0] for n in SEEDS[c]], axis=1); N = np.concatenate([D[(c, n)][lie][1] for n in SEEDS[c]], axis=1)
            e[lie] = {m: {"det": float((P[i] > t[i]).mean()), "FA": float((N[i][np.isfinite(N[i])] > t[i]).mean())} for i, m in enumerate(METHODS)}
        det[c] = e
    clean_fa = {ch: {m: float((comm[ch][i][np.isfinite(comm[ch][i])] > th[ch][i]).mean()) for i, m in enumerate(METHODS)} for ch in COMMISSION}
    net_counts = {}
    for c in VALC + list(COMMISSION.values()):
        cs = [json.load(open(f"{SIMS}/{c}/run_{n}/counts.json")) for n in SEEDS[c]]
        net_counts[c] = {"delivery": float(np.mean([x["delivered"] / max(x["originated"], 1) for x in cs])),
                         "drops_per_network": float(np.mean([x["actions"].get("DROP", 0) for x in cs])),
                         "forwards_per_network": float(np.mean([x["actions"].get("FWD", 0) for x in cs]))}
    res = {"banner": "Tier 2 validation (TIER2_PLAN.md)", "B": B, "bootstrap_seed": BOOT_SEED, "alpha_familywise": ALPHA,
           "checks": {"K1": "every network DONE (markers checked before emulation)", "K2_max_fate_difference": k2,
                      "K3": "asserted in every row of every network and lying model", "K4_max_abs_difference": k4,
                      "K5_manifest_files_verified": k5},
           "calibrations": {str(k): {kk: (vv if kk != "Q" else None) for kk, vv in v.items() if kk != "Q"} for k, v in cfg.items()},
           "thresholds": {str(k): dict(zip(METHODS, v)) for k, v in th.items()},
           "tests": {h: {"cell": f"{fam}|{c}", "kind": kind, "delta": cells[f"{fam}|{c}"]["delta"], "ci95": cells[f"{fam}|{c}"]["delta_ci95"],
                         "p": p[h], "supported_holm": sup[h]} for h, c, fam, kind in TESTS},
           "cells": cells, "detection_FA": det, "clean_FA_commissioning": clean_fa, "network_counts": net_counts,
           "timing_s": {"scoring": t1 - t0, "total": time.time() - t0}}
    os.makedirs(OUTD, exist_ok=True)
    json.dump(res, open(RES, "x"), indent=1, default=float)
    print("written", RES, f"({time.time() - t0:.0f} s)")


def F_check_manifest():
    n, bad = 0, []
    for line in open(MANIFEST):
        h, pth = line.rstrip("\n").split("  ", 1); n += 1
        if hashlib.md5(open(pth, "rb").read()).hexdigest() != h:
            bad.append(pth)
    assert not bad, ("K5 failed", bad[:5])
    return n


def report():
    R = json.load(open(RES)); L = ["TIER 2 VALIDATION (TIER2_PLAN.md)", f"checks: {json.dumps(R['checks'])}", "",
                                  "Primary tests (Holm over 8, familywise 0.025):"]
    for h, t in R["tests"].items():
        L.append(f"  {h} {t['cell']:15s} {t['kind']:7s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] "
                 f"p {t['p']:.5f}  {'SUPPORTED' if t['supported_holm'] else 'not supported'}")
    L += ["", f"{'cell':15s} " + " ".join(f"{m:>11s}" for m in R["cells"][next(iter(R["cells"]))]["AUC"]) + "    delta [95%]   delta(E1 CCMF)"]
    for cell, e in R["cells"].items():
        L.append(f"{cell:15s} " + " ".join(f"{v:11.3f}" for v in e["AUC"].values())
                 + f"  {e['delta']:+.3f} [{e['delta_ci95'][0]:+.3f},{e['delta_ci95'][1]:+.3f}]  {e['delta_E1']:+.3f}")
    L += ["", "Delivery / drops / forwards per network:"]
    for c, v in R["network_counts"].items():
        L.append(f"  {c:11s} delivery {v['delivery'] * 100:5.1f}%  drops {v['drops_per_network']:6.1f}  forwards {v['forwards_per_network']:7.1f}")
    txt = "\n".join(L) + "\n"
    open(f"{T2}/tier2_report.txt", "x").write(txt); print(txt)


def test():
    """development networks only (ft2_dev's PHYS13/PHYS8 commissioning stand-ins and conditions, seeds 1401-1410)."""
    cfg = {None: frozen_cfg()}
    for ch, cl in COMMISSION.items():
        cfg[ch] = F.calibrate_on([F.load(cl, n) for n in F.SEEDS])
    _init_eval(cfg); D = {}
    for c in ("PHYS13_S75", "PHYS8_S75", "CAD75", "CLU75"):
        for n in F.SEEDS:
            _, _, o = score_net((c, n, F.OUT, "T2D")); D[(c, n)] = o
    cells, k4 = analyse(D, cfg, None, ["PHYS13_S75", "PHYS8_S75", "CAD75", "CLU75"], B_=500)
    for k, e in cells.items():
        print(f"  {k:15s} CCMF {e['AUC']['CCMF']:.3f} (E1 {e['AUC']['CCMF_E1']:.3f}) best {e['AUC_best_comp']:.3f} delta {e['delta']:+.3f} "
              f"p_sup {e['p_sup']:.3f}")
    print("K4", k4, "| holm on the dev p-values:", holm({k: v["p_sup"] for k, v in cells.items()}))
    rd = f"{F.SIMS}/PHYS13_CL/run_1401"; print("K1 markers on a development run:", complete(rd, 1401) or "complete")


if __name__ == "__main__":
    {"test": test, "run": run, "evaluate": evaluate, "report": report}[sys.argv[1]]()
