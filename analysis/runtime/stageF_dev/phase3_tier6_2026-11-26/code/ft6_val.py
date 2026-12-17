#!/usr/bin/env python3
"""Tier 6 = validation 9 (../TIER6_PLAN.md): CCMF v7 (v6 with stratum-aware credibility and a pooled clear-channel
component) against the six adapted
published methods and CCMF v4, v5 and v6, on fresh networks of the 13 conditions of validation 8.
Commands:
  test       development networks only (spent networks of validation 8): the whole scoring and statistics path
  run        every commissioning and validation network: simulate -> K1 -> counts -> frozen O1 emulator -> frozen
             extraction -> compression (Tier 5's per-network pipeline with Tier 5's simulator copy simcopy5); idempotent
  evaluate   K1-K8, commissioning, scoring, bootstrap, Holm (runs once; refuses to overwrite)
  report     tables (formatting only)
  dryrun     run -> evaluate -> report on Tier 6 dry-run seeds into dev/dryrun"""
import collections as C, hashlib, json, os, pickle, shutil, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T6 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import ccmf_v7 as V7                                                              # noqa: E402
import ft5_val as F5                                                              # noqa: E402  (frozen in Tier 5; read only)
from ft5_val import F2, F2V, md, md4, fsens, frozen_cfg, arrays, V5, CP, LR, T4V  # noqa: E402
from ft5_val import auc_full_and_draws, ci                                        # noqa: E402
V6 = F5.V6
assert V6 is V7.V6 and "phase3_tier5" in V6.M.__file__

RUN5 = f"bash {V7.T5C}/runargs_sc5.sh"                  # Tier 5's simulator wrapper and simcopy5, unchanged
VAL = f"{T6}/val"; SIMS, OPPS, EXTD, OUTD = f"{VAL}/sims", f"{VAL}/opps", f"{VAL}/ext", f"{VAL}/out"
MANIFEST = f"{T6}/MANIFEST_TIER6_FREEZE.md5"; RES = f"{OUTD}/tier6_results.json"; PART = "T6V"
OPT, VALC, COMM, CHANNEL = F5.OPT, list(F5.VALC), dict(F5.COMM), dict(F5.CHANNEL)
SEEDS = {**{c: range(4101, 4301) for c in VALC}, **{c: range(4061, 4101) for c in COMM.values()}}
LIES7, LIES, FAM = F5.LIES7, dict(F5.LIES), F5.FAM
CELLS = [(f, c) for c in VALC for f in FAM if all(l in LIES[c] for l in FAM[f])]
METHODS = ("Signori_n1", "Signori_n2", "Donega", "Watchdog", "ATEM", "Almutairi", "CCMF_v4", "CCMF_v5", "CCMF_v6",
           "CCMF_v7", "CCMF_v7_compact", "CCMF_v7_nopool", "oracle_v7")
NCOMP, I4, I5, I6, I7, I7C, I7NP, IOR = 6, 6, 7, 8, 9, 10, 11, 12
ROB_CONDS, ROB_LIES, ROB_FAM = F5.ROB_CONDS, F5.ROB_LIES, F5.ROB_FAM
ROB_METHODS = METHODS[:NCOMP] + ("CCMF_v5", "CCMF_v6", "CCMF_v7", "oracle_v7")
B, BOOT_SEED, ALPHA, MARGIN, TOL, PROCS = 10_000, 20261127, 0.025, 0.01, 1e-12, 7
REPORT, DRY = f"{T6}/tier6_report.txt", False
DRY_SEEDS = {**{c: range(4041, 4043) for c in VALC}, **{c: range(4043, 4045) for c in COMM.values()}}


def jobs(conds=None):
    conds = conds or list(SEEDS)
    return [(c, n, f"{SIMS}/{c}/run_{n}", f"{OPPS}/O1_{c}_run_{n}.csv", PART) for c in conds for n in SEEDS[c]]


# ------------------------------------------------------------------ per-network pipeline (Tier 5's, unchanged)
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
    """per channel, from its commissioning networks: Tier 5's values (v4, v5 credibility, M1 gates, ATEM theta), the
    gates of v7's stratum-aware model and the reference of v7's pooled component (full and compact mode)."""
    cal = {}
    for ch, cl in COMM.items():
        nets = [load_fn(cl, n) for n in comm_seeds[cl]]
        v4cfg = frozen_cfg() if ch in ("STD", "NOISE") else F2.calibrate_on(nets)
        fsens.set_config(v4cfg)
        cred = V5.calibrate_cred(nets)
        cal[ch] = {"v4": v4cfg, "cred": cred, "m1": V6.calibrate_m1(nets, cred),
                   "atem_theta": float(np.percentile([d for net, z in nets for d in CP.atem_deviations(net, net["bad"], net["y"])], 95))}
        cal[ch]["m1s"] = V7.calibrate_m1s(nets, cal[ch])
        cal[ch]["pooled_ref"] = V7.calibrate_pooled(nets, cal[ch])
    return cal


def score_net(args):
    """per lie: arrays (methods x nodes) of the active droppers and the honest nodes (unscored nodes -inf), the
    discredited observers of v5, v6 and v7; robustness lies on ROB_CONDS; reporting bytes."""
    c, n, extd, part, ch = args
    net, z = load(c, n, extd, part); cal = CAL[ch]; fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]
    mal = set(net["mal"]); obs = set(np.unique(net["o"]).tolist()); out = {}; cache = {}; cache7 = {}
    for lie in (LIES[c] if c in LIES else ("truthful",)):
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        assert np.array_equal(dt <= md.WINDOW, bad), ("K3", c, n, lie)
        S = fsens.comp_nodes(net, bad, y) + [CP.watchdog(net, y), CP.atem(net, bad, y, cal["atem_theta"]), CP.alm(net, bad, y)]
        s4 = fsens.v4_nodes(net, z, bad, y, lie, Q, 2); S.append(s4)
        s5, d5 = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full"); S.append(s5)
        fam = lie.split("_")[0]                                  # M1 reads the same claims for the _G and _B placements
        if fam not in cache:
            cache[fam] = {m: V6.credibility(net, z, y, dt, cal, m) for m in ("full", "compact")}
            cache7[fam] = {m: V7.credibility(net, z, y, dt, cal, m, cache[fam][m][0]) for m in ("full", "compact")}
        (d6, i6), (d6c, i6c) = cache[fam]["full"], cache[fam]["compact"]
        (d7, i7), (d7c, i7c) = cache7[fam]["full"], cache7[fam]["compact"]
        s6, _ = V6.v6_nodes(net, z, bad, y, dt, lie, Q, cal, "full", d6); S.append(s6)
        s6c, _ = V6.v6_nodes(net, z, bad, y, dt, lie, Q, cal, "compact", d6c)
        s7, _, s7np = V7.v7_nodes(net, z, bad, y, dt, lie, Q, cal, "full", d7); S.append(s7)
        s7c, _, _ = V7.v7_nodes(net, z, bad, y, dt, lie, Q, cal, "compact", d7c); S.append(s7c)
        S.append(s7np)                                           # v7 without the pooled component
        lh = set(net["mal"]) if lie != "truthful" else set()
        s6r = V7.nodes(net, z, bad, y, Q, d6, lh, cal["pooled_ref"]["full"], "full")[1]
        s6cr = V7.nodes(net, z, bad, y, Q, d6c, lh, cal["pooled_ref"]["compact"], "compact")[1]
        for a, b_ in ((s6r, s6), (s6cr, s6c)):                   # K8: v7's scoring, v6's set, no pooled component = v6
            assert set(a) == set(b_) and max([abs(a[x] - b_[x]) for x in a] + [0.0]) <= TOL, ("K8", c, n, lie)
        for i_, d_, dv6 in ((i7, d7, d6), (i7c, d7c, d6c)):      # K9: v7 not confident -> v6's own decision
            assert not i_["fallback"] or d_ == dv6, ("K9", c, n, lie)
        S.append(V7.nodes(net, z, bad, y, Q, obs & mal, lh, cal["pooled_ref"]["full"], "full")[0] if lie != "truthful" else s7)   # oracle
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
                           "v6c": {"disc": len(d6c), "liars": len(d6c & mal) if liar else 0, "gain": i6c["gain"], "margin": i6c["margin"], "fallback": i6c["fallback"]},
                           "v7": {"disc": len(d7), "liars": len(d7 & mal) if liar else 0, "gain": i7["gain"], "margin": i7["margin"], "fallback": i7["fallback"]},
                           "v7c": {"disc": len(d7c), "liars": len(d7c & mal) if liar else 0, "gain": i7c["gain"], "margin": i7c["margin"], "fallback": i7c["fallback"]}})
    if c in ROB_CONDS:
        rob, rc, rc7 = {}, {}, {}
        for lie in ROB_LIES:
            bad, y, dt, L = LR.lie_rows_set(net, lie, n)
            S = fsens.comp_nodes(net, bad, y) + [CP.watchdog(net, y), CP.atem(net, bad, y, cal["atem_theta"]), CP.alm(net, bad, y)]
            d5, _ = V5.credibility(z, y, dt, cal["cred"]); S.append(LR.nodes_liars(net, z, bad, y, Q, d5, L))
            key = lie[:-2]
            if key not in rc:
                rc[key] = V6.credibility(net, z, y, dt, cal, "full")[0]
            d6 = rc[key]; S.append(LR.nodes_liars(net, z, bad, y, Q, d6, L))
            if key not in rc7:
                rc7[key] = V7.credibility(net, z, y, dt, cal, "full", rc[key])[0]
            d7 = rc7[key]; S.append(V7.nodes(net, z, bad, y, Q, d7, L, cal["pooled_ref"]["full"], "full")[0])
            S.append(V7.nodes(net, z, bad, y, Q, L & obs, L, cal["pooled_ref"]["full"], "full")[0])
            P, N = arrays(net, S)
            rob[lie] = (P, N, {"v5_liars": len(d5 & L), "v5_honest": len(d5 - L), "v6_liars": len(d6 & L), "v6_honest": len(d6 - L),
                               "v7_liars": len(d7 & L), "v7_honest": len(d7 - L), "liars_observing": len(L & obs)})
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


def _p(mask):
    return float((1 + mask.sum()) / (len(mask) + 1))


def analyse(D, conds, B_=B):
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); cells = {}; rob = {}; k4 = 0.0
    for c in conds:
        L = sorted(n for (cc, n) in D if cc == c)
        if DRY:                                                      # dry run only (2 networks per condition): networks
            L = [n for n in L if D[(c, n)]["truthful"][0].shape[1] > 0]   # without active droppers leave no positives
        nn = len(L)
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
            d7, d7c, d76, d75, d7o = draws[I7] - best, draws[I7C] - best, draws[I7] - draws[I6], draws[I7] - draws[I5], draws[I7] - draws[IOR]
            dnp6, d7np = draws[I7NP] - draws[I6], draws[I7] - draws[I7NP]
            cells[f"{fam}|{c}"] = {"networks": nn, "AUC": dict(zip(METHODS, full)), "best_comp": METHODS[int(np.argmax(full[:NCOMP]))],
                                   "AUC_best_comp": b0,
                                   "delta_v7": full[I7] - b0, "delta_v7_ci95": ci(d7), "p_v7": _p(d7 <= thr), "p_v7_sup": _p(d7 <= 0),
                                   "delta_v7c": full[I7C] - b0, "delta_v7c_ci95": ci(d7c), "p_v7c": _p(d7c <= thr),
                                   "v7_minus_v6": full[I7] - full[I6], "v7_minus_v6_ci95": ci(d76),
                                   "p_v7_noninf_v6": _p(d76 <= -MARGIN), "p_v7_gt_v6": _p(d76 <= 0),
                                   "v7_minus_v5": full[I7] - full[I5], "v7_minus_v5_ci95": ci(d75), "p_v7_gt_v5": _p(d75 <= 0),
                                   "v7_minus_oracle": full[I7] - full[IOR], "v7_minus_oracle_ci95": ci(d7o),
                                   "cred_effect_v7nopool_minus_v6": full[I7NP] - full[I6], "cred_effect_ci95": ci(dnp6),
                                   "pool_effect_v7_minus_v7nopool": full[I7] - full[I7NP], "pool_effect_ci95": ci(d7np),
                                   "delta_v6": full[I6] - b0}
        if c in ROB_CONDS:
            for fam, lies in ROB_FAM.items():
                a = [min(md.auc(np.concatenate([D[(c, n)]["robust"][l][0][m] for n in L]), np.concatenate([D[(c, n)]["robust"][l][1][m] for n in L]))
                         for l in lies) for m in range(len(ROB_METHODS))]
                info = lambda k: float(np.mean([D[(c, n)]["robust"][l][2][k] for n in L for l in lies]))   # noqa: E731
                rob[f"{fam}|{c}"] = {"AUC": dict(zip(ROB_METHODS, a)), "best_comp": ROB_METHODS[int(np.argmax(a[:NCOMP]))],
                                     "v7_minus_best": a[NCOMP + 2] - max(a[:NCOMP]), "v7_minus_v6": a[NCOMP + 2] - a[NCOMP + 1],
                                     "v7_minus_oracle": a[NCOMP + 2] - a[NCOMP + 3],
                                     **{k: info(k) for k in ("v5_liars", "v5_honest", "v6_liars", "v6_honest", "v7_liars", "v7_honest", "liars_observing")}}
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
                         for v in ("v5", "v6", "v6c", "v7", "v7c")} | {"observing_liars_per_net": float(np.mean([D[(c, n)]["info"]["observing_liars"] for n in L]))}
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
    pickle.dump(D, open(f"{OUTD}/tier6_scores.pkl", "xb"))
    cells, rob, k4 = analyse(D, VALC)
    pA = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v7"] for f, c in CELLS}; supA = holm(pA)
    pB = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v7_noninf_v6"] for f, c in CELLS}; supB = holm(pB)
    pC = {f"{f}|{c}": cells[f"{f}|{c}"]["p_v7c"] for f, c in CELLS}; supC = holm(pC)
    pV = {f"V|{c}": cells[f"V|{c}"]["p_v7_gt_v5"] for f, c in CELLS if f == "V"}; supV = holm(pV)
    th, det, cred, byt = summaries(D, VALC, comm)
    net_counts = {}
    for c in VALC + list(COMM.values()):
        cs = [json.load(open(f"{SIMS}/{c}/run_{n}/counts.json")) for n in SEEDS[c]]
        net_counts[c] = {"delivery": float(np.mean([x["delivered"] / max(x["originated"], 1) for x in cs])),
                         "drops_per_network": float(np.mean([x["actions"].get("DROP", 0) for x in cs])),
                         "forwards_per_network": float(np.mean([x["actions"].get("FWD", 0) for x in cs]))}
    res = {"banner": "Tier 6 = validation 9 (TIER6_PLAN.md)", "B": B, "bootstrap_seed": BOOT_SEED, "alpha_familywise": ALPHA,
           "checks": {"K1": "every network DONE", "K2_max_fate_difference": k2, "K3": "asserted in every row and lying model",
                      "K4_max_abs_difference": k4, "K5_manifest_files_verified": k5, "K6": "asserted in every network (truthful)",
                      "K7": "asserted wherever v6 fell back to v5 (scores identical)",
                      "K8": "asserted in every network, lie and mode: v7's scoring with v6's discredited set and without the pooled component equals v6",
                      "K9": "asserted wherever v7 was not confident: its discredited set equals v6's decision"},
           "calibrations": {ch: {"cred": v["cred"], "m1": v["m1"], "m1s": v["m1s"], "atem_theta": v["atem_theta"], "pooled_ref": v["pooled_ref"],
                                 "v4": {k: vv for k, vv in v["v4"].items() if k != "Q"}} for ch, v in cal.items()},
           "thresholds": {ch: dict(zip(METHODS, v)) for ch, v in th.items()},
           "primary_A_v7_vs_best": {k: {"kind": "noninf" if k.startswith("T|") else "sup", "delta": cells[k]["delta_v7"], "ci95": cells[k]["delta_v7_ci95"],
                                        "p": pA[k], "supported_holm": supA[k], "best_comp": cells[k]["best_comp"],
                                        "p_sup_secondary": cells[k]["p_v7_sup"]} for k in pA},
           "primary_B_v7_noninf_v6": {k: {"delta": cells[k]["v7_minus_v6"], "ci95": cells[k]["v7_minus_v6_ci95"], "p": pB[k],
                                          "supported_holm": supB[k], "p_sup_secondary": cells[k]["p_v7_gt_v6"]} for k in pB},
           "secondary_compact_v7_vs_best": {k: {"delta": cells[k]["delta_v7c"], "ci95": cells[k]["delta_v7c_ci95"], "p": pC[k],
                                                "supported_holm": supC[k]} for k in pC},
           "secondary_v7_vs_v5_vouching": {k: {"delta": cells[k]["v7_minus_v5"], "ci95": cells[k]["v7_minus_v5_ci95"], "p": pV[k],
                                               "supported_holm": supV[k]} for k in pV},
           "oracle_lying_cells": {k: {"v7_minus_oracle": e["v7_minus_oracle"], "ci95": e["v7_minus_oracle_ci95"], "AUC_oracle": e["AUC"]["oracle_v7"]}
                                  for k, e in cells.items() if not k.startswith("T|")},
           "robustness": rob, "cells": cells, "detection_FA": det, "credibility": cred, "reporting_bytes": byt,
           "network_counts": net_counts, "timing_s": {"scoring": t1 - t0, "total": time.time() - t0}}
    json.dump(res, open(RES, "x"), indent=1, default=float)
    print("written", RES, f"({time.time() - t0:.0f} s)")


def report():
    R = json.load(open(RES)); L = ["TIER 6 = VALIDATION 9 (TIER6_PLAN.md)", f"checks: {json.dumps(R['checks'])}", "",
                                  f"Primary A: CCMF v7 vs the best of six adapted methods (Holm over {len(R['primary_A_v7_vs_best'])}, familywise 0.025):"]
    for k, t in R["primary_A_v7_vs_best"].items():
        L.append(f"  {k:16s} {t['kind']:6s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] p {t['p']:.5f} "
                 f"{'SUPPORTED' if t['supported_holm'] else 'not supported'}  (best: {t['best_comp']})")
    L += ["", f"Primary B: CCMF v7 non-inferior to CCMF v6, margin 0.01 (Holm over {len(R['primary_B_v7_noninf_v6'])}, familywise 0.025):"]
    for k, t in R["primary_B_v7_noninf_v6"].items():
        L.append(f"  {k:16s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] p {t['p']:.5f} "
                 f"{'SUPPORTED' if t['supported_holm'] else 'not supported'}  (superiority p {t['p_sup_secondary']:.4f}, not tested)")
    L += ["", f"{'cell':16s} " + " ".join(f"{m[:10]:>10s}" for m in METHODS) + "   v7-v6 [95%]"]
    for k, e in R["cells"].items():
        L.append(f"{k:16s} " + " ".join(f"{v:10.3f}" for v in e["AUC"].values()) + f"   {e['v7_minus_v6']:+.4f} [{e['v7_minus_v6_ci95'][0]:+.4f},{e['v7_minus_v6_ci95'][1]:+.4f}]")
    L += ["", "Secondary: compact v7 vs best adapted method (own Holm family):"]
    for k, t in R["secondary_compact_v7_vs_best"].items():
        L.append(f"  {k:16s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] {'supported' if t['supported_holm'] else 'not supported'}")
    L += ["", "Secondary: v7 vs v5 with vouching observers (own Holm family):"]
    for k, t in R["secondary_v7_vs_v5_vouching"].items():
        L.append(f"  {k:16s} delta {t['delta']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}] {'supported' if t['supported_holm'] else 'not supported'}")
    L += ["", "Descriptive: v7 against the oracle (every insider observer discredited, v7's scoring), lying cells:"]
    for k, t in R["oracle_lying_cells"].items():
        L.append(f"  {k:16s} oracle {t['AUC_oracle']:.3f}  v7 - oracle {t['v7_minus_oracle']:+.4f} [{t['ci95'][0]:+.4f}, {t['ci95'][1]:+.4f}]")
    L += ["", "Robustness (descriptive): AUC of " + ", ".join(ROB_METHODS) + "; v7 - best; v7 - v6; v7 - oracle"]
    for k, e in R["robustness"].items():
        L.append(f"  {k:12s} " + " ".join(f"{v:.3f}" for v in e["AUC"].values()) + f" | {e['v7_minus_best']:+.3f} {e['v7_minus_v6']:+.3f} {e['v7_minus_oracle']:+.3f}")
    L += ["", "Decomposition (descriptive): credibility effect = v7 without pooling - v6; pooling effect = v7 - v7 without pooling"]
    for k, e in R["cells"].items():
        L.append(f"  {k:16s} cred {e['cred_effect_v7nopool_minus_v6']:+.4f} [{e['cred_effect_ci95'][0]:+.4f},{e['cred_effect_ci95'][1]:+.4f}]  pool {e['pool_effect_v7_minus_v7nopool']:+.4f} [{e['pool_effect_ci95'][0]:+.4f},{e['pool_effect_ci95'][1]:+.4f}]")
    L += ["", "Credibility per network (discredited liars / honest): v5 | v6 | v7 | v7 compact; observing liars"]
    for c, v in R["credibility"].items():
        L.append(f"  {c:11s} " + "  ".join(f"{lie} {e['v5']['liars_discredited_per_net']:.1f}/{e['v5']['honest_discredited_per_net']:.1f} | "
                                           f"{e['v6']['liars_discredited_per_net']:.1f}/{e['v6']['honest_discredited_per_net']:.1f} | "
                                           f"{e['v7']['liars_discredited_per_net']:.1f}/{e['v7']['honest_discredited_per_net']:.1f} | "
                                           f"{e['v7c']['liars_discredited_per_net']:.1f}/{e['v7c']['honest_discredited_per_net']:.1f} ({e['observing_liars_per_net']:.1f})"
                                           for lie, e in v.items()))
    L += ["", "Reporting bytes per network (median): full / per-pair counts / compact"]
    for c, v in R["reporting_bytes"].items():
        L.append(f"  {c:11s} {v['full']:9.0f} {v['count']:8.0f} {v['compact']:8.0f}")
    L += ["", "Delivery / drops / forwards per network:"]
    for c, v in R["network_counts"].items():
        L.append(f"  {c:11s} delivery {v['delivery'] * 100:5.1f}%  drops {v['drops_per_network']:6.1f}  forwards {v['forwards_per_network']:7.1f}")
    txt = "\n".join(L) + "\n"
    open(REPORT, "x").write(txt); print(txt)


# ------------------------------------------------------------------ code test on spent networks of validation 8
T5V_EXT = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_tier5_2026-11-25/val/ext")


def _load_t5v(c, n, extd=None, part=None):
    return F2V.load(c, n, T5V_EXT, "T5V")


def _init_test(cal):
    global load
    CAL.update(cal); load = _load_t5v


def test():
    """the whole scoring and statistics path on spent networks of validation 8 (2 per condition), calibrated on 10
    of its commissioning networks per channel; nothing is written to val/."""
    global load
    t0 = time.time(); load = _load_t5v
    cal = calibrations(_load_t5v, {cl: range(3801, 3811) for cl in COMM.values()})
    print("pooled references", {ch: v["pooled_ref"] for ch, v in cal.items()}, f"{time.time() - t0:.0f} s", flush=True)
    J = [(c, n, None, None, CHANNEL[c]) for c in VALC for n in (3841, 3843)]   # both have active droppers in every condition
    with Pool(PROCS, initializer=_init_test, initargs=(cal,)) as pool:
        R = pool.map(score_net, J, chunksize=1)
    D = {(c, n): o for c, n, o in R}
    cells, rob, k4 = analyse(D, VALC, B_=200)
    for k, e in cells.items():
        print(f"  {k:16s} v7 {e['AUC']['CCMF_v7']:.3f} v6 {e['AUC']['CCMF_v6']:.3f} best {e['AUC_best_comp']:.3f} ({e['best_comp']}) "
              f"oracle {e['AUC']['oracle_v7']:.3f} v7-v6 {e['v7_minus_v6']:+.4f} p_A {e['p_v7']:.3f} p_B {e['p_v7_noninf_v6']:.3f}")
    for k, e in rob.items():
        print(f"  ROB {k:14s} v7-best {e['v7_minus_best']:+.3f} v7-v6 {e['v7_minus_v6']:+.3f} v7-oracle {e['v7_minus_oracle']:+.3f}")
    print("K4", k4, "K3/K6/K7/K8/K9 asserted;", len(D), "networks", f"{time.time() - t0:.0f} s")


# ------------------------------------------------------------------ dry run of the whole path on dry-run seeds
def dryrun():
    """run -> evaluate -> report end to end on Tier 6 dry-run seeds into dev/dryrun: 2 networks per test condition
    (4041-4042) and 2 per commissioning channel (4043-4044). K2 and K5 reported but not enforced."""
    global VAL, SIMS, OPPS, EXTD, OUTD, RES, SEEDS, REPORT, DRY
    VAL = f"{T6}/dev/dryrun"; SIMS, OPPS, EXTD, OUTD = f"{VAL}/sims", f"{VAL}/opps", f"{VAL}/ext", f"{VAL}/out"
    RES, REPORT, DRY = f"{OUTD}/tier6_results.json", f"{VAL}/tier6_report.txt", True
    SEEDS = dict(DRY_SEEDS)
    run(); evaluate(); report()


if __name__ == "__main__":
    {"test": test, "run": run, "evaluate": evaluate, "report": report, "dryrun": dryrun}[sys.argv[1]]()
