#!/usr/bin/env python3
"""Tier 4 validation (../TIER4_PLAN.md): CCMF v5 against CCMF v4 and six adapted published methods on fresh networks.
Commands:
  test       development networks only (ft4_dev's sets, a few seeds): the whole scoring and statistics path end to end
  run        every commissioning and validation network: simulate -> K1 -> counts -> frozen O1 emulator -> frozen
             extraction -> gzip of files over 100 kB (md5s before compression recorded); idempotent
  evaluate   K2-K6, commissioning, scoring, bootstrap, Holm (runs once; refuses to overwrite)
  report     tables (formatting only)"""
import collections as C, hashlib, json, os, pickle, shutil, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T4 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
from ft4_common import md, md4, fsens, T2, frozen_cfg, arrays                     # noqa: E402
import ccmf_v5 as V5, ft4_comp as CP                                               # noqa: E402
sys.path.insert(0, f"{T2}/code")
import ft2_dev as F2, ft2_val as F2V                                               # noqa: E402  (pipeline pieces, frozen)
sys.path.insert(0, os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_tier1_2026-11-22/code"))
from ft1_common import auc_full_and_draws, ci                                     # noqa: E402

EXT0, SP0 = md.EXT, md4.SP                                                    # the method-development extraction folders
VAL = f"{T4}/val"; SIMS, OPPS, EXTD, OUTD = f"{VAL}/sims", f"{VAL}/opps", f"{VAL}/ext", f"{VAL}/out"
MANIFEST = f"{T4}/MANIFEST_TIER4_FREEZE.md5"; RES = f"{OUTD}/tier4_results.json"; PART = "T4V"
A75, A30 = " --attackerFraction=0.2 --dropProbability=0.75", " --attackerFraction=0.2 --dropProbability=0.3"
NOISE = " --ns3::AquaSimPhyCmn::NoiseMissProb=0.07 --ns3::AquaSimPhyCmn::NoiseCrcProb=0.07"
P13 = " --ns3::AquaSimPhyCmn::PhysChannel=true --ns3::AquaSimPhyCmn::PhysSnrRefDb=13"
P8 = " --ns3::AquaSimPhyCmn::PhysChannel=true --ns3::AquaSimPhyCmn::PhysSnrRefDb=8"
OPT = {"S75": A75, "S30": A30, "ENV": A75 + " --ns3::AquaSimTrustQVBF::AttackMode=1",
       "V06": A75 + " --ns3::McmMobilityModel::VelocityScale=0.6", "AF30": " --attackerFraction=0.3 --dropProbability=0.75",
       "NOISE_S75": A75 + NOISE, "NOISE_S30": A30 + NOISE,
       "PHYS13_S75": A75 + P13, "PHYS13_S30": A30 + P13, "PHYS8_S75": A75 + P8,
       "CAD75": A75 + " --ns3::AquaSimTrustQVBF::AttackMode=3", "CLU75": A75 + " --insiderPlacement=clustered",
       "STD_CL": "", "NOISE_CL": NOISE, "PHYS13_CL": P13, "PHYS8_CL": P8}
VALC = ["S75", "S30", "ENV", "V06", "AF30", "NOISE_S75", "NOISE_S30", "PHYS13_S75", "PHYS13_S30", "PHYS8_S75", "CAD75", "CLU75"]
COMM = {"STD": "STD_CL", "NOISE": "NOISE_CL", "PHYS13": "PHYS13_CL", "PHYS8": "PHYS8_CL"}
CHANNEL = {**{c: "STD" for c in ("S75", "S30", "ENV", "V06", "AF30", "CAD75", "CLU75")}, "NOISE_S75": "NOISE", "NOISE_S30": "NOISE",
           "PHYS13_S75": "PHYS13", "PHYS13_S30": "PHYS13", "PHYS8_S75": "PHYS8"}
SEEDS = {**{c: range(3501, 3701) for c in VALC}, **{c: range(3701, 3741) for c in COMM.values()}}
LIES7 = ("truthful", "worst_G", "worst_B", "camo_G", "camo_B", "vouch_G", "vouch_B")
LIES = {c: (("truthful",) if c.startswith("NOISE") else LIES7) for c in VALC}
FAM = {"T": ("truthful",), "W": ("worst_G", "worst_B"), "K": ("camo_G", "camo_B"), "V": ("vouch_G", "vouch_B")}
CELLS = [(f, c) for c in VALC for f in FAM if all(l in LIES[c] for l in FAM[f])]
METHODS = ("Signori_n1", "Signori_n2", "Donega", "Watchdog", "ATEM", "Almutairi", "CCMF_v4", "CCMF_v5", "CCMF_v5_compact")
NCOMP, I4, I5, I5C = 6, 6, 7, 8
B, BOOT_SEED, ALPHA, MARGIN, TOL, PROCS = 10_000, 20261124, 0.025, 0.01, 1e-12, 7


def jobs(conds=None):
    conds = conds or list(SEEDS)
    return [(c, n, f"{SIMS}/{c}/run_{n}", f"{OPPS}/O1_{c}_run_{n}.csv", PART) for c in conds for n in SEEDS[c]]


# ------------------------------------------------------------------ per-network pipeline (Tier 2's, unchanged)
def run_one(job):
    c, n, rd, tab, part = job
    if os.path.exists(f"{rd}/DONE"):
        return c, n, "done"
    if not (os.path.exists(f"{rd}/stderr.log") and F2V.complete(rd, n) == []):
        if os.path.exists(rd):
            shutil.rmtree(rd)                                            # an incomplete earlier attempt of this run
        r = subprocess.run(f"{F2.RUN} {rd} --run={n} --routing=trustq --priorityScale=0{OPT[c]}", shell=True,
                           capture_output=True, text=True).stdout.strip()
        if not r.endswith("exit=0"):
            return c, n, f"simulation failed: {r}"
        bad = F2V.complete(rd, n)
        if bad:
            return c, n, f"incomplete: {bad}"
    json.dump(F2V.counts(rd), open(f"{rd}/counts.json", "w"))
    if os.path.exists(tab):
        os.remove(tab)
    F2._emu((c, n, rd, tab, part))
    F2V.EXTD = EXTD; md.EXT = f"{EXTD}/ext"; md4.SP = f"{EXTD}/ext_sp"
    F2V._ext(job)
    F2V.compress(rd)
    drop_mobility(rd, n)
    gzip_table(tab)
    open(f"{rd}/DONE", "w").write(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    return c, n, "ok"


def drop_mobility(rd, n):
    """the raw mobility trace (70% of a run's storage) is needed only by the emulator; it is reproducible from the seed
    and the frozen binary. Its md5 before compression is already in RAW_MD5_BEFORE_COMPRESSION.md5; the md5 of the
    compressed file is recorded here before it is deleted."""
    p = f"{rd}/v1_{n}_mobility.csv.gz"
    if os.path.exists(p):
        h = hashlib.md5(open(p, "rb").read()).hexdigest()
        with open(f"{rd}/DELETED_AFTER_EMULATION.md5", "a") as fh:
            fh.write(f"{h}  v1_{n}_mobility.csv.gz\n")
        os.remove(p)


def gzip_table(tab):
    """after extraction the observer table is compressed (lossless, verified); its md5 is kept next to it."""
    import gzip
    if not os.path.exists(tab):
        return
    h = hashlib.md5(open(tab, "rb").read()).hexdigest()
    with open(tab, "rb") as fi, gzip.open(tab + ".gz", "wb", compresslevel=6) as fo:
        shutil.copyfileobj(fi, fo)
    assert hashlib.md5(gzip.open(tab + ".gz", "rb").read()).hexdigest() == h, ("gzip verification", tab)
    open(tab + ".md5", "w").write(f"{h}  {os.path.basename(tab)}\n"); os.remove(tab)


def run():
    J = jobs(); t0 = time.time(); bad = []
    os.makedirs(VAL, exist_ok=True)
    with open(f"{VAL}/run_started.txt", "a") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    with Pool(PROCS, initializer=F2V._init_run) as pool:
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
    return F2V.load(c, n, extd, part)


CAL = {}


def _init_eval(cal):
    CAL.update(cal)


def calibrations(load_fn, comm_seeds):
    """per channel: v4 values (frozen E1 on the standard and noisy channels, commissioned on the physical channels),
    v5 credibility values and ATEM's theta, all from the channel's commissioning networks."""
    cal = {}
    for ch, cl in COMM.items():
        nets = [load_fn(cl, n) for n in comm_seeds[cl]]
        v4cfg = frozen_cfg() if ch in ("STD", "NOISE") else F2.calibrate_on(nets)
        fsens.set_config(v4cfg)
        cal[ch] = {"v4": v4cfg, "cred": V5.calibrate_cred(nets),
                   "atem_theta": float(np.percentile([d for net, z in nets for d in CP.atem_deviations(net, net["bad"], net["y"])], 95))}
    return cal


def score_net(args):
    """per lie: arrays (methods x nodes) of the active droppers and the honest nodes (unscored nodes -inf), plus the
    discredited observers and the reporting bytes."""
    c, n, extd, part, ch = args
    net, z = load(c, n, extd, part); cal = CAL[ch]; fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]
    mal = set(net["mal"]); out = {}
    for lie in (LIES[c] if c in LIES else ("truthful",)):
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        assert np.array_equal(dt <= md.WINDOW, bad), ("K3", c, n, lie)
        S = fsens.comp_nodes(net, bad, y) + [CP.watchdog(net, y), CP.atem(net, bad, y, cal["atem_theta"]), CP.alm(net, bad, y)]
        s4 = fsens.v4_nodes(net, z, bad, y, lie, Q, 2); S.append(s4)
        s5, disc = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full"); S.append(s5)
        s5c, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "compact", disc); S.append(s5c)
        if lie == "truthful":                                            # K6: v5 with nobody discredited = v4 + neutral rule
            s0, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full", set())
            k6 = max([abs(s0[x] - s4[x]) for x in s4] + [0.0]); assert set(s4) <= set(s0) and k6 <= TOL, ("K6", c, n, k6)
            assert all(s0[x] == 0.0 for x in set(s0) - set(s4)), ("K6 neutral", c, n)
        P, N = arrays(net, S)
        assert not (np.isnan(P).any() or np.isnan(N).any())
        out[lie] = (P, N, {"disc": sorted(disc), "liars": sorted(disc & mal) if lie != "truthful" else []})
    out["bytes"] = V5.reporting_bytes(net, z, net["bad"], net["y"])
    out["info"] = {"active": len(net["active"]), "observers": int(len(np.unique(net["o"]))), "observing_liars": int(len(set(np.unique(net["o"]).tolist()) & mal))}
    return c, n, out


def holm(p):
    order = sorted(p, key=p.get); res = {}; stop = False
    for i, k in enumerate(order):
        if stop or p[k] > ALPHA / (len(order) - i):
            stop = True; res[k] = False
        else:
            res[k] = True
    return res


def analyse(D, conds, B_=B):
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); cells = {}; k4 = 0.0
    for c in conds:
        L = sorted(n for (cc, n) in D if cc == c); nn = len(L)
        Cn = np.array([np.bincount(rng.choice(nn, size=nn, replace=True), minlength=nn) for _ in range(B_)], float)
        for fam in [f for f in FAM if all(l in LIES[c] for l in FAM[f])]:
            full, draws = [], []
            for m in range(len(METHODS)):
                f_, d_ = None, None
                for lie in FAM[fam]:                                     # worse placement for every method
                    af, ad, e4 = auc_full_and_draws([D[(c, n)][lie][0][m] for n in L], [D[(c, n)][lie][1][m] for n in L], Cn)
                    k4 = max(k4, e4); f_ = af if f_ is None else min(f_, af); d_ = ad if d_ is None else np.minimum(d_, ad)
                full.append(f_); draws.append(d_)
            best = np.max(np.vstack(draws[:NCOMP]), axis=0); b0 = max(full[:NCOMP])
            d5, d5c, d54 = draws[I5] - best, draws[I5C] - best, draws[I5] - draws[I4]
            cells[f"{fam}|{c}"] = {"networks": nn, "AUC": dict(zip(METHODS, full)), "best_comp": METHODS[int(np.argmax(full[:NCOMP]))],
                                   "AUC_best_comp": b0,
                                   "delta_v5": full[I5] - b0, "delta_v5_ci95": ci(d5), "p_v5_sup": float((1 + (d5 <= 0).sum()) / (len(d5) + 1)),
                                   "p_v5_noninf": float((1 + (d5 <= -MARGIN).sum()) / (len(d5) + 1)),
                                   "p_v5": float((1 + (d5 <= (-MARGIN if fam == "T" else 0.0)).sum()) / (len(d5) + 1)),
                                   "delta_v5c": full[I5C] - b0, "delta_v5c_ci95": ci(d5c),
                                   "p_v5c": float((1 + (d5c <= (-MARGIN if fam == "T" else 0.0)).sum()) / (len(d5c) + 1)),
                                   "delta_v4": full[I4] - b0, "delta_v4_ci95": ci(draws[I4] - best),
                                   "v5_minus_v4": full[I5] - full[I4], "v5_minus_v4_ci95": ci(d54),
                                   "p_v5_gt_v4": float((1 + (d54 <= (-MARGIN if fam == "T" else 0.0)).sum()) / (len(d54) + 1)),
                                   "p_v5_noninf_v4": float((1 + (d54 <= -MARGIN).sum()) / (len(d54) + 1))}
    assert k4 <= TOL, ("K4 failed", k4)
    return cells, k4


def summaries(D, conds, comm, cal):
    """credibility accuracy, reporting bytes, detection and false alarms at the commissioning thresholds."""
    th = {ch: [md.nr95([v for v in comm[ch][i] if np.isfinite(v)]) for i in range(len(METHODS))] for ch in comm}
    det, cred, byt, info = {}, {}, {}, {}
    for c in conds:
        L = sorted(n for (cc, n) in D if cc == c); t = th[CHANNEL[c]]
        det[c] = {}
        for lie in LIES[c]:
            P = np.concatenate([D[(c, n)][lie][0] for n in L], axis=1); N = np.concatenate([D[(c, n)][lie][1] for n in L], axis=1)
            det[c][lie] = {m: {"det": float((P[i] > t[i]).mean()) if P.shape[1] else float("nan"),
                               "FA": float((N[i][np.isfinite(N[i])] > t[i]).mean())} for i, m in enumerate(METHODS)}
        cred[c] = {lie: {"discredited_per_net": float(np.mean([len(D[(c, n)][lie][2]["disc"]) for n in L])),
                         "liars_discredited_per_net": float(np.mean([len(D[(c, n)][lie][2]["liars"]) for n in L])),
                         "honest_discredited_per_net": float(np.mean([len(D[(c, n)][lie][2]["disc"]) - len(D[(c, n)][lie][2]["liars"]) for n in L])),
                         "observing_liars_per_net": float(np.mean([D[(c, n)]["info"]["observing_liars"] for n in L]))} for lie in LIES[c]}
        byt[c] = {k: float(np.median([D[(c, n)]["bytes"][k] for n in L])) for k in ("full", "count", "compact")}
    return th, det, cred, byt


def evaluate():
    assert not os.path.exists(RES)
    t0 = time.time(); k5 = check_manifest()
    J = jobs(); k1 = [j for j in J if not os.path.exists(f"{j[2]}/DONE")]
    assert not k1, ("K1 failed: unfinished networks", len(k1))
    k2 = {}                                                              # K2: fading fates on the physical-channel commissioning networks
    for ch in ("PHYS13", "PHYS8"):
        obs = C.defaultdict(C.Counter); ex = C.defaultdict(lambda: [0.0, 0.0])
        for n in SEEDS[COMM[ch]]:
            cj = json.load(open(f"{SIMS}/{COMM[ch]}/run_{n}/counts.json"))
            for b, v in cj["fates"].items():
                obs[b].update(v)
            for b, v in cj["expected"].items():
                ex[b][0] += v[0]; ex[b][1] += v[1]
        k2[ch] = max(max(abs(obs[b]["MISS"] - ex[b][0]), abs(obs[b]["CRC"] - ex[b][1])) / sum(obs[b].values()) for b in obs)
    assert all(v <= 0.01 for v in k2.values()), ("K2 failed", k2)
    cal = calibrations(load, SEEDS)
    with Pool(PROCS, initializer=_init_eval, initargs=(cal,)) as pool:
        comm = {}
        for ch, cl in COMM.items():
            R = pool.map(score_net, [(cl, n, EXTD, PART, ch) for n in SEEDS[cl]], chunksize=1)
            comm[ch] = [np.concatenate([o["truthful"][1][i] for _, _, o in R]) for i in range(len(METHODS))]
        R = pool.map(score_net, [(c, n, EXTD, PART, CHANNEL[c]) for c in VALC for n in SEEDS[c]], chunksize=1)
    D = {(c, n): o for c, n, o in R}; t1 = time.time()
    cells, k4 = analyse(D, VALC)
    p5 = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v5"] for f, c in CELLS}; sup5 = holm(p5)
    p54 = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v5_gt_v4"] for f, c in CELLS}; sup54 = holm(p54)
    p5c = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v5c"] for f, c in CELLS}; sup5c = holm(p5c)
    th, det, cred, byt = summaries(D, VALC, comm, cal)
    net_counts = {}
    for c in VALC + list(COMM.values()):
        cs = [json.load(open(f"{SIMS}/{c}/run_{n}/counts.json")) for n in SEEDS[c]]
        net_counts[c] = {"delivery": float(np.mean([x["delivered"] / max(x["originated"], 1) for x in cs])),
                         "drops_per_network": float(np.mean([x["actions"].get("DROP", 0) for x in cs])),
                         "forwards_per_network": float(np.mean([x["actions"].get("FWD", 0) for x in cs]))}
    res = {"banner": "Tier 4 validation (TIER4_PLAN.md)", "B": B, "bootstrap_seed": BOOT_SEED, "alpha_familywise": ALPHA,
           "checks": {"K1": "every network DONE", "K2_max_fate_difference": k2, "K3": "asserted in every row and lying model",
                      "K4_max_abs_difference": k4, "K5_manifest_files_verified": k5, "K6": "asserted in every network (truthful)"},
           "calibrations": {ch: {"cred": v["cred"], "atem_theta": v["atem_theta"],
                                 "v4": {k: vv for k, vv in v["v4"].items() if k != "Q"}} for ch, v in cal.items()},
           "thresholds": {ch: dict(zip(METHODS, v)) for ch, v in th.items()},
           "primary": {k: {"kind": "noninf" if k.startswith("T|") else "sup", "delta": cells[k]["delta_v5"], "ci95": cells[k]["delta_v5_ci95"],
                           "p": p5[k], "supported_holm": sup5[k], "best_comp": cells[k]["best_comp"],
                           "p_sup_secondary": cells[k]["p_v5_sup"]} for k in p5},
           "secondary_v5_vs_v4": {k: {"kind": "noninf" if k.startswith("T|") else "sup", "delta": cells[k]["v5_minus_v4"],
                                      "ci95": cells[k]["v5_minus_v4_ci95"], "p": p54[k],
                                      "superior_holm": sup54[k], "p_noninf": cells[k]["p_v5_noninf_v4"]} for k in p54},
           "secondary_compact": {k: {"delta": cells[k]["delta_v5c"], "ci95": cells[k]["delta_v5c_ci95"], "p": p5c[k],
                                     "supported_holm": sup5c[k]} for k in p5c},
           "cells": cells, "detection_FA": det, "credibility": cred, "reporting_bytes": byt, "network_counts": net_counts,
           "timing_s": {"scoring": t1 - t0, "total": time.time() - t0}}
    os.makedirs(OUTD, exist_ok=True)
    json.dump(res, open(RES, "x"), indent=1, default=float)
    print("written", RES, f"({time.time() - t0:.0f} s)")


def check_manifest():
    n, bad = 0, []
    for line in open(MANIFEST):
        h, pth = line.rstrip("\n").split("  ", 1); n += 1
        if hashlib.md5(open(pth, "rb").read()).hexdigest() != h:
            bad.append(pth)
    assert not bad, ("K5 failed", bad[:5])
    return n


def report():
    R = json.load(open(RES)); L = ["TIER 4 VALIDATION (TIER4_PLAN.md)", f"checks: {json.dumps(R['checks'])}", "",
                                  f"Primary tests: CCMF v5 vs the best of six adapted methods (Holm over {len(R['primary'])}, familywise 0.025):"]
    for k, t in R["primary"].items():
        L.append(f"  {k:16s} {t['kind']:6s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] p {t['p']:.5f} "
                 f"{'SUPPORTED' if t['supported_holm'] else 'not supported'}  (best: {t['best_comp']})")
    L += ["", f"{'cell':16s} " + " ".join(f"{m[:10]:>10s}" for m in METHODS) + "   v5-v4 [95%]"]
    for k, e in R["cells"].items():
        s = R["secondary_v5_vs_v4"][k]
        L.append(f"{k:16s} " + " ".join(f"{v:10.3f}" for v in e["AUC"].values()) + f"   {s['delta']:+.3f} [{s['ci95'][0]:+.3f},{s['ci95'][1]:+.3f}]")
    L += ["", "Compact v5 (counts + 10% audit) vs best adapted method:"]
    for k, t in R["secondary_compact"].items():
        L.append(f"  {k:16s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] {'supported' if t['supported_holm'] else 'not supported'}")
    L += ["", "Reporting bytes per network (median): full / per-pair counts / compact"]
    for c, v in R["reporting_bytes"].items():
        L.append(f"  {c:11s} {v['full']:9.0f} {v['count']:8.0f} {v['compact']:8.0f}")
    L += ["", "Credibility (per network): discredited liars / discredited honest / observing liars"]
    for c, v in R["credibility"].items():
        L.append(f"  {c:11s} " + "  ".join(f"{lie} {e['liars_discredited_per_net']:.1f}/{e['honest_discredited_per_net']:.1f}/{e['observing_liars_per_net']:.1f}" for lie, e in v.items()))
    L += ["", "Delivery / drops / forwards per network:"]
    for c, v in R["network_counts"].items():
        L.append(f"  {c:11s} delivery {v['delivery'] * 100:5.1f}%  drops {v['drops_per_network']:6.1f}  forwards {v['forwards_per_network']:7.1f}")
    txt = "\n".join(L) + "\n"
    open(f"{T4}/tier4_report.txt", "x").write(txt); print(txt)


def test_run(scratch):
    """code test of the run path on one Tier 4 DEVELOPMENT seed (3401) into a scratch folder: simulate, K1, counts,
    emulation, extraction, compression, mobility clean-up, then load and score the network."""
    global SIMS, OPPS, EXTD
    SIMS, OPPS, EXTD = f"{scratch}/sims", f"{scratch}/opps", f"{scratch}/ext"
    md._init()
    print(run_one(("CAD75", 3401, f"{SIMS}/CAD75/run_3401", f"{OPPS}/O1_CAD75_run_3401.csv", "T4DEV")))
    rd = f"{SIMS}/CAD75/run_3401"; print(sorted(os.listdir(rd)))
    net, z = load("CAD75", 3401, EXTD, "T4DEV"); print("rows", len(net["y"]), "active", len(net["active"]))
    import ft4_dev as FD
    md.EXT, md4.SP = EXT0, SP0                                           # run_one points these at the run's folders
    _init_eval(FD.calibrate()); c, n, o = score_net(("CAD75", 3401, EXTD, "T4DEV", "STD"))
    print({lie: o[lie][0].shape for lie in LIES["CAD75"]}, o["bytes"], o["info"])


def test():
    """development networks only: ft4_dev's calibration sets and three seeds of each development condition."""
    import ft4_dev as FD
    cal = FD.calibrate(); _init_eval(cal); D = {}
    sets = [(p, c, list(S)[:5], ch, lies) for p, c, S, ch, lies in FD.SETS]
    for p, c, S, ch, lies in sets:
        for n in S:
            net, z = FD.load(p, c, n)
            # reuse score_net's body through a temporary loader
            global load
            old = load; load = (lambda c_, n_, e_=None, p_=None, _p=p: FD.load(_p, c_, n_))
            try:
                LIES.setdefault(c, lies); CHANNEL.setdefault(c, ch)
                _, _, o = score_net((c, n, None, None, ch)); D[(c, n)] = o
            finally:
                load = old
    conds = sorted({c for c, n in D})
    for c in conds:
        LIES[c] = tuple(l for l in LIES[c] if l in D[(c, sorted(n for cc, n in D if cc == c)[0])])
    cells, k4 = analyse(D, conds, B_=200)
    for k, e in cells.items():
        print(f"  {k:18s} v5 {e['AUC']['CCMF_v5']:.3f} v4 {e['AUC']['CCMF_v4']:.3f} best {e['AUC_best_comp']:.3f} ({e['best_comp']}) "
              f"delta {e['delta_v5']:+.3f} p({'noninf' if k.startswith('T|') else 'sup'}) {e['p_v5']:.3f}")
    print("K4", k4, "K6 asserted; holm:", sum(holm({k: v["p_v5"] for k, v in cells.items()}).values()), "of", len(cells))


if __name__ == "__main__":
    {"test": test, "run": run, "evaluate": evaluate, "report": report, "test_run": lambda: test_run(sys.argv[2])}[sys.argv[1]]()
