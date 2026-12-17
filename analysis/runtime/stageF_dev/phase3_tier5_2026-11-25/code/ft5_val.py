#!/usr/bin/env python3
"""Tier 5 validation (../TIER5_PLAN.md): CCMF v6 (v5 + the joint latent-class credibility M1) against v5, v4 and six
adapted published methods on fresh networks, including droppers that switch on and off.
Commands:
  test       development networks only (Tier 4's development sets and Tier 5's on-off development networks, a few
             seeds each): the whole scoring and statistics path end to end
  run        every commissioning and validation network: simulate -> K1 -> counts -> frozen O1 emulator -> frozen
             extraction -> compression (Tier 4's per-network pipeline with simcopy5); idempotent
  evaluate   K1-K7, commissioning, scoring, bootstrap, Holm (runs once; refuses to overwrite)
  report     tables (formatting only)"""
import collections as C, hashlib, json, os, pickle, shutil, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T5 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import ccmf_v6 as V6, lies_robust as LR                                          # noqa: E402
T4C = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_tier4_2026-11-23/code"); sys.path.insert(0, T4C)
import ft4_val as T4V                                                            # noqa: E402  (frozen; read only)
from ft4_val import F2, F2V, md, md4, fsens, frozen_cfg, arrays, V5, CP          # noqa: E402
from ft4_val import auc_full_and_draws, ci                                       # noqa: E402

RUN5 = f"{HERE}/runargs_sc5.sh"
VAL = f"{T5}/val"; SIMS, OPPS, EXTD, OUTD = f"{VAL}/sims", f"{VAL}/opps", f"{VAL}/ext", f"{VAL}/out"
MANIFEST = f"{T5}/MANIFEST_TIER5_FREEZE.md5"; RES = f"{OUTD}/tier5_results.json"; PART = "T5V"
OPT = {**T4V.OPT, "OO75": T4V.A75 + " --ns3::AquaSimTrustQVBF::AttackMode=4"}
VALC = T4V.VALC + ["OO75"]
COMM = dict(T4V.COMM)
CHANNEL = {**T4V.CHANNEL, "OO75": "STD"}
SEEDS = {**{c: range(3841, 4041) for c in VALC}, **{c: range(3801, 3841) for c in COMM.values()}}
LIES7 = T4V.LIES7
LIES = {c: (("truthful",) if c.startswith("NOISE") else LIES7) for c in VALC}
FAM = T4V.FAM
CELLS = [(f, c) for c in VALC for f in FAM if all(l in LIES[c] for l in FAM[f])]
METHODS = ("Signori_n1", "Signori_n2", "Donega", "Watchdog", "ATEM", "Almutairi", "CCMF_v4", "CCMF_v5", "CCMF_v6", "CCMF_v6_compact")
NCOMP, I4, I5, I6, I6C = 6, 6, 7, 8, 9
ROB_CONDS = ("S75", "AF30", "CLU75")
ROB_LIES = ("vouch_half_G", "vouch_half_B", "worst_half_G", "worst_half_B", "vouch_out_G", "vouch_out_B", "worst_out_G", "worst_out_B")
ROB_FAM = {"Vhalf": ("vouch_half_G", "vouch_half_B"), "Whalf": ("worst_half_G", "worst_half_B"),
           "Vout": ("vouch_out_G", "vouch_out_B"), "Wout": ("worst_out_G", "worst_out_B")}
ROB_METHODS = METHODS[:NCOMP] + ("CCMF_v5", "CCMF_v6", "oracle")
B, BOOT_SEED, ALPHA, MARGIN, TOL, PROCS = 10_000, 20261126, 0.025, 0.01, 1e-12, 7
REPORT, DRY = f"{T5}/tier5_report.txt", False


def jobs(conds=None):
    conds = conds or list(SEEDS)
    return [(c, n, f"{SIMS}/{c}/run_{n}", f"{OPPS}/O1_{c}_run_{n}.csv", PART) for c in conds for n in SEEDS[c]]


# ------------------------------------------------------------------ per-network pipeline (Tier 4's, with simcopy5)
def run_one(job):
    c, n, rd, tab, part = job
    if os.path.exists(f"{rd}/DONE"):
        return c, n, "done"
    if not (os.path.exists(f"{rd}/stderr.log") and F2V.complete(rd, n) == []):
        if os.path.exists(rd):
            shutil.rmtree(rd)
        r = subprocess.run(f"{RUN5} {rd} --run={n} --routing=trustq --priorityScale=0{OPT[c]}", shell=True,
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
    F2V.compress(rd); T4V.drop_mobility(rd, n); T4V.gzip_table(tab)
    open(f"{rd}/DONE", "w").write(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    return c, n, "ok"


def run():
    J = jobs(); t0 = time.time(); bad = []
    for d in (SIMS, OPPS, f"{EXTD}/ext", f"{EXTD}/ext_sp", f"{EXTD}/ext_dt"):
        os.makedirs(d, exist_ok=True)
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
def load(c, n, extd=None, part=None):
    return F2V.load(c, n, extd or EXTD, part or PART)


CAL = {}


def _init_eval(cal):
    CAL.update(cal)


def calibrations(load_fn, comm_seeds):
    """per channel: Tier 4's values (v4, v5 credibility, ATEM theta) and M1's gates, all from the channel's
    commissioning networks."""
    cal = {}
    for ch, cl in COMM.items():
        nets = [load_fn(cl, n) for n in comm_seeds[cl]]
        v4cfg = frozen_cfg() if ch in ("STD", "NOISE") else F2.calibrate_on(nets)
        fsens.set_config(v4cfg)
        cred = V5.calibrate_cred(nets)
        cal[ch] = {"v4": v4cfg, "cred": cred, "m1": V6.calibrate_m1(nets, cred),
                   "atem_theta": float(np.percentile([d for net, z in nets for d in CP.atem_deviations(net, net["bad"], net["y"])], 95))}
    return cal


def score_net(args):
    """per lie: arrays (methods x nodes) of the active droppers and the honest nodes (unscored nodes -inf), plus the
    discredited observers of v5 and v6; robustness lies on ROB_CONDS; reporting bytes."""
    c, n, extd, part, ch = args
    net, z = load(c, n, extd, part); cal = CAL[ch]; fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]
    mal = set(net["mal"]); obs = set(np.unique(net["o"]).tolist()); out = {}; cache = {}
    for lie in (LIES[c] if c in LIES else ("truthful",)):
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        assert np.array_equal(dt <= md.WINDOW, bad), ("K3", c, n, lie)
        S = fsens.comp_nodes(net, bad, y) + [CP.watchdog(net, y), CP.atem(net, bad, y, cal["atem_theta"]), CP.alm(net, bad, y)]
        s4 = fsens.v4_nodes(net, z, bad, y, lie, Q, 2); S.append(s4)
        s5, d5 = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full"); S.append(s5)
        fam = lie.split("_")[0]                                  # M1 reads the same claims for the _G and _B placements
        if fam not in cache:
            cache[fam] = {m: V6.credibility(net, z, y, dt, cal, m) for m in ("full", "compact")}
        (d6, i6), (d6c, i6c) = cache[fam]["full"], cache[fam]["compact"]
        s6, _ = V6.v6_nodes(net, z, bad, y, dt, lie, Q, cal, "full", d6); S.append(s6)
        s6c, _ = V6.v6_nodes(net, z, bad, y, dt, lie, Q, cal, "compact", d6c); S.append(s6c)
        if i6["fallback"]:                                       # K7: when M1 is not confident, v6 = v5 exactly
            assert d6 == d5 and set(s6) == set(s5) and all(s6[x] == s5[x] for x in s5), ("K7", c, n, lie)
        if lie == "truthful":                                    # K6 (v5 with nobody discredited = v4 + neutral rule)
            s0, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full", set())
            k6 = max([abs(s0[x] - s4[x]) for x in s4] + [0.0]); assert set(s4) <= set(s0) and k6 <= TOL, ("K6", c, n, k6)
            assert all(s0[x] == 0.0 for x in set(s0) - set(s4)), ("K6 neutral", c, n)
        P, N = arrays(net, S)
        assert not (np.isnan(P).any() or np.isnan(N).any())
        liar = lie != "truthful"
        out[lie] = (P, N, {"v5": {"disc": len(d5), "liars": len(d5 & mal) if liar else 0},
                           "v6": {"disc": len(d6), "liars": len(d6 & mal) if liar else 0, "gain": i6["gain"], "margin": i6["margin"], "fallback": i6["fallback"]},
                           "v6c": {"disc": len(d6c), "liars": len(d6c & mal) if liar else 0, "gain": i6c["gain"], "margin": i6c["margin"], "fallback": i6c["fallback"]}})
    if c in ROB_CONDS:
        rob, rc = {}, {}
        for lie in ROB_LIES:
            bad, y, dt, L = LR.lie_rows_set(net, lie, n)
            S = fsens.comp_nodes(net, bad, y) + [CP.watchdog(net, y), CP.atem(net, bad, y, cal["atem_theta"]), CP.alm(net, bad, y)]
            d5, _ = V5.credibility(z, y, dt, cal["cred"]); S.append(LR.nodes_liars(net, z, bad, y, Q, d5, L))
            key = lie[:-2]
            if key not in rc:
                rc[key] = V6.credibility(net, z, y, dt, cal, "full")[0]
            d6 = rc[key]; S.append(LR.nodes_liars(net, z, bad, y, Q, d6, L))
            S.append(LR.nodes_liars(net, z, bad, y, Q, L & obs, L))
            P, N = arrays(net, S)
            rob[lie] = (P, N, {"v5_liars": len(d5 & L), "v5_honest": len(d5 - L), "v6_liars": len(d6 & L), "v6_honest": len(d6 - L),
                               "liars_observing": len(L & obs)})
        out["robust"] = rob
    out["bytes"] = V5.reporting_bytes(net, z, net["bad"], net["y"])
    out["info"] = {"observers": len(obs), "observing_liars": len(obs & mal)}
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
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); cells = {}; rob = {}; k4 = 0.0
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
            thr = -MARGIN if fam == "T" else 0.0
            d6, d6c, d65, d64 = draws[I6] - best, draws[I6C] - best, draws[I6] - draws[I5], draws[I6] - draws[I4]
            cells[f"{fam}|{c}"] = {"networks": nn, "AUC": dict(zip(METHODS, full)), "best_comp": METHODS[int(np.argmax(full[:NCOMP]))],
                                   "AUC_best_comp": b0,
                                   "delta_v6": full[I6] - b0, "delta_v6_ci95": ci(d6), "p_v6": float((1 + (d6 <= thr).sum()) / (len(d6) + 1)),
                                   "p_v6_sup": float((1 + (d6 <= 0).sum()) / (len(d6) + 1)),
                                   "delta_v6c": full[I6C] - b0, "delta_v6c_ci95": ci(d6c), "p_v6c": float((1 + (d6c <= thr).sum()) / (len(d6c) + 1)),
                                   "v6_minus_v5": full[I6] - full[I5], "v6_minus_v5_ci95": ci(d65),
                                   "p_v6_gt_v5": float((1 + (d65 <= 0).sum()) / (len(d65) + 1)),
                                   "p_v6_noninf_v5": float((1 + (d65 <= -MARGIN).sum()) / (len(d65) + 1)),
                                   "v6_minus_v4": full[I6] - full[I4], "v6_minus_v4_ci95": ci(d64),
                                   "delta_v5": full[I5] - b0}
        if c in ROB_CONDS:
            for fam, lies in ROB_FAM.items():
                a = [min(md.auc(np.concatenate([D[(c, n)]["robust"][l][0][m] for n in L]), np.concatenate([D[(c, n)]["robust"][l][1][m] for n in L]))
                         for l in lies) for m in range(len(ROB_METHODS))]
                info = lambda k: float(np.mean([D[(c, n)]["robust"][l][2][k] for n in L for l in lies]))   # noqa: E731
                rob[f"{fam}|{c}"] = {"AUC": dict(zip(ROB_METHODS, a)), "best_comp": ROB_METHODS[int(np.argmax(a[:NCOMP]))],
                                     "v6_minus_best": a[NCOMP + 1] - max(a[:NCOMP]), "v6_minus_v5": a[NCOMP + 1] - a[NCOMP],
                                     **{k: info(k) for k in ("v5_liars", "v5_honest", "v6_liars", "v6_honest", "liars_observing")}}
    assert k4 <= TOL, ("K4 failed", k4)
    return cells, rob, k4


def summaries(D, conds, comm):
    th = {ch: [md.nr95([v for v in comm[ch][i] if np.isfinite(v)]) for i in range(len(METHODS))] for ch in comm}
    det, cred, byt = {}, {}, {}
    for c in conds:
        L = sorted(n for (cc, n) in D if cc == c); t = th[CHANNEL[c]]
        det[c] = {}
        for lie in LIES[c]:
            P = np.concatenate([D[(c, n)][lie][0] for n in L], axis=1); N = np.concatenate([D[(c, n)][lie][1] for n in L], axis=1)
            det[c][lie] = {m: {"det": float((P[i] > t[i]).mean()) if P.shape[1] else float("nan"),
                               "FA": float((N[i][np.isfinite(N[i])] > t[i]).mean())} for i, m in enumerate(METHODS)}
        cred[c] = {lie: {v: {"discredited_per_net": float(np.mean([D[(c, n)][lie][2][v]["disc"] for n in L])),
                             "liars_discredited_per_net": float(np.mean([D[(c, n)][lie][2][v]["liars"] for n in L])),
                             "honest_discredited_per_net": float(np.mean([D[(c, n)][lie][2][v]["disc"] - D[(c, n)][lie][2][v]["liars"] for n in L]))}
                         for v in ("v5", "v6", "v6c")} | {"observing_liars_per_net": float(np.mean([D[(c, n)]["info"]["observing_liars"] for n in L]))}
                   for lie in LIES[c]}
        byt[c] = {k: float(np.median([D[(c, n)]["bytes"][k] for n in L])) for k in ("full", "count", "compact")}
    return th, det, cred, byt


def check_manifest():
    n, bad = 0, []
    for line in open(MANIFEST):
        h, pth = line.rstrip("\n").split("  ", 1); n += 1
        if hashlib.md5(open(pth, "rb").read()).hexdigest() != h:
            bad.append(pth)
    assert not bad, ("K5 failed", bad[:5])
    return n


def evaluate():
    assert not os.path.exists(RES)
    os.makedirs(OUTD, exist_ok=True)
    t0 = time.time(); k5 = check_manifest() if not DRY else "skipped (dry run: no manifest yet)"
    J = jobs(); k1 = [j for j in J if not os.path.exists(f"{j[2]}/DONE")]
    assert not k1, ("K1 failed: unfinished networks", len(k1))
    k2 = {}
    for ch in ("PHYS13", "PHYS8"):
        obs = C.defaultdict(C.Counter); ex = C.defaultdict(lambda: [0.0, 0.0])
        for n in SEEDS[COMM[ch]]:
            cj = json.load(open(f"{SIMS}/{COMM[ch]}/run_{n}/counts.json"))
            for b, v in cj["fates"].items():
                obs[b].update(v)
            for b, v in cj["expected"].items():
                ex[b][0] += v[0]; ex[b][1] += v[1]
        k2[ch] = max(max(abs(obs[b]["MISS"] - ex[b][0]), abs(obs[b]["CRC"] - ex[b][1])) / sum(obs[b].values()) for b in obs)
    assert DRY or all(v <= 0.01 for v in k2.values()), ("K2 failed", k2)
    cal = calibrations(load, SEEDS)
    with Pool(PROCS, initializer=_init_eval, initargs=(cal,)) as pool:
        comm = {}
        for ch, cl in COMM.items():
            R = pool.map(score_net, [(cl, n, EXTD, PART, ch) for n in SEEDS[cl]], chunksize=1)
            comm[ch] = [np.concatenate([o["truthful"][1][i] for _, _, o in R]) for i in range(len(METHODS))]
        R = pool.map(score_net, [(c, n, EXTD, PART, CHANNEL[c]) for c in VALC for n in SEEDS[c]], chunksize=1)
    D = {(c, n): o for c, n, o in R}; t1 = time.time()
    pickle.dump(D, open(f"{OUTD}/tier5_scores.pkl", "xb"))
    cells, rob, k4 = analyse(D, VALC)
    pA = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v6"] for f, c in CELLS}; supA = holm(pA)
    pB = {f"V|{c}": cells[f"V|{c}"]["p_v6_gt_v5"] for f, c in CELLS if f == "V"}; supB = holm(pB)
    pN = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v6_noninf_v5"] for f, c in CELLS if f != "V"}; supN = holm(pN)
    pC = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v6c"] for f, c in CELLS}; supC = holm(pC)
    th, det, cred, byt = summaries(D, VALC, comm)
    net_counts = {}
    for c in VALC + list(COMM.values()):
        cs = [json.load(open(f"{SIMS}/{c}/run_{n}/counts.json")) for n in SEEDS[c]]
        net_counts[c] = {"delivery": float(np.mean([x["delivered"] / max(x["originated"], 1) for x in cs])),
                         "drops_per_network": float(np.mean([x["actions"].get("DROP", 0) for x in cs])),
                         "forwards_per_network": float(np.mean([x["actions"].get("FWD", 0) for x in cs]))}
    res = {"banner": "Tier 5 validation (TIER5_PLAN.md)", "B": B, "bootstrap_seed": BOOT_SEED, "alpha_familywise": ALPHA,
           "checks": {"K1": "every network DONE", "K2_max_fate_difference": k2, "K3": "asserted in every row and lying model",
                      "K4_max_abs_difference": k4, "K5_manifest_files_verified": k5, "K6": "asserted in every network (truthful)",
                      "K7": "asserted wherever v6 fell back to v5 (scores identical)"},
           "calibrations": {ch: {"cred": v["cred"], "m1": v["m1"], "atem_theta": v["atem_theta"],
                                 "v4": {k: vv for k, vv in v["v4"].items() if k != "Q"}} for ch, v in cal.items()},
           "thresholds": {ch: dict(zip(METHODS, v)) for ch, v in th.items()},
           "primary_A_v6_vs_best": {k: {"kind": "noninf" if k.startswith("T|") else "sup", "delta": cells[k]["delta_v6"], "ci95": cells[k]["delta_v6_ci95"],
                                        "p": pA[k], "supported_holm": supA[k], "best_comp": cells[k]["best_comp"],
                                        "p_sup_secondary": cells[k]["p_v6_sup"]} for k in pA},
           "primary_B_v6_vs_v5_vouching": {k: {"delta": cells[k]["v6_minus_v5"], "ci95": cells[k]["v6_minus_v5_ci95"], "p": pB[k],
                                               "supported_holm": supB[k]} for k in pB},
           "secondary_v6_noninf_v5": {k: {"delta": cells[k]["v6_minus_v5"], "ci95": cells[k]["v6_minus_v5_ci95"], "p": pN[k],
                                          "supported_holm": supN[k]} for k in pN},
           "secondary_compact_v6_vs_best": {k: {"delta": cells[k]["delta_v6c"], "ci95": cells[k]["delta_v6c_ci95"], "p": pC[k],
                                                "supported_holm": supC[k]} for k in pC},
           "robustness": rob, "cells": cells, "detection_FA": det, "credibility": cred, "reporting_bytes": byt,
           "network_counts": net_counts, "timing_s": {"scoring": t1 - t0, "total": time.time() - t0}}
    json.dump(res, open(RES, "x"), indent=1, default=float)
    print("written", RES, f"({time.time() - t0:.0f} s)")


def report():
    R = json.load(open(RES)); L = ["TIER 5 VALIDATION (TIER5_PLAN.md)", f"checks: {json.dumps(R['checks'])}", "",
                                  f"Primary A: CCMF v6 vs the best of six adapted methods (Holm over {len(R['primary_A_v6_vs_best'])}, familywise 0.025):"]
    for k, t in R["primary_A_v6_vs_best"].items():
        L.append(f"  {k:16s} {t['kind']:6s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] p {t['p']:.5f} "
                 f"{'SUPPORTED' if t['supported_holm'] else 'not supported'}  (best: {t['best_comp']})")
    L += ["", f"Primary B: CCMF v6 vs CCMF v5 with vouching observers (Holm over {len(R['primary_B_v6_vs_v5_vouching'])}, familywise 0.025):"]
    for k, t in R["primary_B_v6_vs_v5_vouching"].items():
        L.append(f"  {k:16s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] p {t['p']:.5f} {'SUPPORTED' if t['supported_holm'] else 'not supported'}")
    L += ["", f"{'cell':16s} " + " ".join(f"{m[:10]:>10s}" for m in METHODS) + "   v6-v5 [95%]"]
    for k, e in R["cells"].items():
        L.append(f"{k:16s} " + " ".join(f"{v:10.3f}" for v in e["AUC"].values()) + f"   {e['v6_minus_v5']:+.3f} [{e['v6_minus_v5_ci95'][0]:+.3f},{e['v6_minus_v5_ci95'][1]:+.3f}]")
    L += ["", "Secondary: v6 non-inferior to v5 (margin 0.01) outside the vouching cells:"]
    for k, t in R["secondary_v6_noninf_v5"].items():
        L.append(f"  {k:16s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] {'non-inferior' if t['supported_holm'] else 'not shown'}")
    L += ["", "Secondary: compact v6 vs best adapted method:"]
    for k, t in R["secondary_compact_v6_vs_best"].items():
        L.append(f"  {k:16s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] {'supported' if t['supported_holm'] else 'not supported'}")
    L += ["", "Robustness (descriptive): AUC of " + ", ".join(ROB_METHODS) + "; v6 - best; v6 - v5; discredited liars/honest (v5, v6) of observing liars"]
    for k, e in R["robustness"].items():
        L.append(f"  {k:12s} " + " ".join(f"{v:.3f}" for v in e["AUC"].values()) + f" | {e['v6_minus_best']:+.3f} {e['v6_minus_v5']:+.3f} | "
                 f"v5 {e['v5_liars']:.1f}/{e['v5_honest']:.1f} v6 {e['v6_liars']:.1f}/{e['v6_honest']:.1f} of {e['liars_observing']:.1f}")
    L += ["", "Credibility per network (discredited liars / honest): v5 | v6 | v6 compact; observing liars"]
    for c, v in R["credibility"].items():
        L.append(f"  {c:11s} " + "  ".join(f"{lie} {e['v5']['liars_discredited_per_net']:.1f}/{e['v5']['honest_discredited_per_net']:.1f} | "
                                           f"{e['v6']['liars_discredited_per_net']:.1f}/{e['v6']['honest_discredited_per_net']:.1f} | "
                                           f"{e['v6c']['liars_discredited_per_net']:.1f}/{e['v6c']['honest_discredited_per_net']:.1f} ({e['observing_liars_per_net']:.1f})"
                                           for lie, e in v.items()))
    L += ["", "Reporting bytes per network (median): full / per-pair counts / compact"]
    for c, v in R["reporting_bytes"].items():
        L.append(f"  {c:11s} {v['full']:9.0f} {v['count']:8.0f} {v['compact']:8.0f}")
    L += ["", "Delivery / drops / forwards per network:"]
    for c, v in R["network_counts"].items():
        L.append(f"  {c:11s} delivery {v['delivery'] * 100:5.1f}%  drops {v['drops_per_network']:6.1f}  forwards {v['forwards_per_network']:7.1f}")
    txt = "\n".join(L) + "\n"
    open(REPORT, "x").write(txt); print(txt)


# ------------------------------------------------------------------ code test on development networks only
def _init_test(cal, dev_load, t5d):
    """worker set-up of the code test: development calibrations and a loader for the development networks."""
    global load
    import ft4_dev as D4
    CAL.update(cal)

    def load_dev(c, n, extd=None, part=None):
        p, ch = dev_load[(c, n)]
        return F2V.load(c, n, t5d, "T5D") if p == "T5D" else D4.load(p, c, n)
    load = load_dev


def test():
    """the scoring and statistics path end to end on development networks: Tier 4's development sets (calibrated as in
    Tier 4's development, ft4_dev) and Tier 5's on-off development networks (T5D). Nothing is written to val/."""
    import ft4_dev as D4
    sys.path.insert(0, os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_m1_dev_2026-11-25/code"))
    cal = pickle.load(open(D4.OUTF, "rb"))["cal"]
    m1cal = pickle.load(open(os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_m1_dev_2026-11-25/out/m1_dev.pkl"), "rb"))["cal"]
    for ch in cal:
        cal[ch]["m1"] = {"gate_full": m1cal[ch]["m1"]["gate_f"], "gate_compact": m1cal[ch]["m1"]["gate_a"]}
    dev_load = {}
    for p, c, S, ch, lies in D4.SETS:
        for n in list(S)[:3]:
            dev_load[(c, n)] = (p, ch)
    t5d = f"{T5}/dev/ext"
    for n in range(3741, 3751):
        if os.path.exists(f"{t5d}/ext/T5D_OO75_{n}.pkl"):
            dev_load[("OO75", n)] = ("T5D", "STD")
    J = [(c, n, None, None, ch) for (c, n), (p, ch) in dev_load.items()]
    t0 = time.time()
    with Pool(6, initializer=_init_test, initargs=(cal, dev_load, t5d)) as pool:
        R = pool.map(score_net, J, chunksize=1)
    D = {(c, n): o for c, n, o in R}
    conds = sorted({c for c, n in D}, key=lambda c: VALC.index(c) if c in VALC else 99)
    for c in conds:
        if c not in LIES:
            LIES[c] = LIES7
    cells, rob, k4 = analyse(D, conds, B_=200)
    for k, e in cells.items():
        print(f"  {k:18s} v6 {e['AUC']['CCMF_v6']:.3f} v5 {e['AUC']['CCMF_v5']:.3f} v4 {e['AUC']['CCMF_v4']:.3f} best {e['AUC_best_comp']:.3f} ({e['best_comp']}) "
              f"delta {e['delta_v6']:+.3f} v6-v5 {e['v6_minus_v5']:+.3f} p {e['p_v6']:.3f}")
    for k, e in rob.items():
        print(f"  ROB {k:14s} v6-best {e['v6_minus_best']:+.3f} v6-v5 {e['v6_minus_v5']:+.3f}")
    print("K4", k4, "K3/K6/K7 asserted;", len(D), "networks", f"{time.time() - t0:.0f} s")


# ------------------------------------------------------------------ dry run of the whole path on development seeds
def dryrun():
    """run -> evaluate -> report end to end on Tier 5 DEVELOPMENT seeds into dev/dryrun: 2 networks per test condition
    (3772-3773) and 2 per commissioning channel (3774-3775). K2 and K5 are reported but not enforced (too few networks;
    no manifest yet). Nothing is written outside dev/dryrun."""
    global VAL, SIMS, OPPS, EXTD, OUTD, RES, SEEDS, REPORT, DRY
    VAL = f"{T5}/dev/dryrun"; SIMS, OPPS, EXTD, OUTD = f"{VAL}/sims", f"{VAL}/opps", f"{VAL}/ext", f"{VAL}/out"
    RES, REPORT, DRY = f"{OUTD}/tier5_results.json", f"{VAL}/tier5_report.txt", True
    SEEDS = {**{c: range(3772, 3774) for c in VALC}, **{c: range(3774, 3776) for c in COMM.values()}}
    run(); evaluate(); report()


if __name__ == "__main__":
    {"test": test, "run": run, "evaluate": evaluate, "report": report, "dryrun": dryrun}[sys.argv[1]]()
