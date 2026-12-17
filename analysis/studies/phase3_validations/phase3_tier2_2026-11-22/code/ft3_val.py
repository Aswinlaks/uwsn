#!/usr/bin/env python3
"""Tier 3 validation (../TIER3_PLAN.md): closing the loop. Commands:
  test      development seeds only (2511-2512): the whole per-seed pipeline and the statistics, into dev3/valtest
  run       every validation seed: run 1 -> K1 -> emulate -> extract -> CCMF flags at T_R -> compress; then the clean,
            ccmf, oracle and wide arms -> K1 -> measures; idempotent
  evaluate  K2-K4, paired bootstrap, Holm (runs once; refuses to overwrite)
  report    tables (formatting only)"""
import collections as C, glob, gzip, hashlib, json, os, pickle, re, shutil, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T2 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import ft2_dev as F                                                       # noqa: E402
import ft2_val as V                                                       # noqa: E402  (K1 markers, compression, extraction)
sys.path.insert(0, os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier1_2026-11-22/code"))
from ft1_common import record_times, ci                                  # noqa: E402
md, md4, fsens = F.md, F.md4, F.fsens

TR = 1500.0
THR = json.load(open(os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier1_2026-11-22/out/time_results.json")))["thresholds"]["E1_per_T"]["1500.0"]["v4"]
assert abs(THR - 3.198) < 0.001, THR                                    # Tier 1 Part C, E1 cut at 1500 s (locked output)
OPT = {"S75": F.A75, "AF30": " --attackerFraction=0.3 --dropProbability=0.75"}
SEEDS = {"S75": range(2601, 2801), "AF30": range(2801, 3001)}
ARMS = ("clean", "none", "ccmf", "oracle", "wide")
RESP = " --ns3::AquaSimTrustQVBF::ResponseStart=1500 --ns3::AquaSimTrustQVBF::ResponseWidthFactor=2"
B, BOOT_SEED, ALPHA = 10_000, 20261124, 0.025
ROOT = {"val": f"{T2}/val3", "test": f"{T2}/dev3/valtest"}
DEC = re.compile(r"\[DECISION\] node=\d+ src=(\d+) pk=(\d+) up=\S+ act=(\w+).* t=(\S+)")
MODE = ["val"]


def paths(c, n, arm):
    R = ROOT[MODE[0]]
    return f"{R}/sims/{c}/{arm}_{n}", f"{R}/opps/O1_{c}_{n}.csv", f"{R}/ext"


def simulate(rd, n, opt):
    if os.path.exists(f"{rd}/stderr.log") and V.complete(rd, n) == []:
        return "exists"
    if os.path.exists(rd):
        shutil.rmtree(rd)
    r = subprocess.run(f"{F.RUN} {rd} --run={n} --routing=trustq --priorityScale=0{opt}", shell=True, capture_output=True, text=True).stdout.strip()
    if not r.endswith("exit=0"):
        return f"failed: {r}"
    bad = V.complete(rd, n)
    return f"incomplete {bad}" if bad else "ok"


def measures(rd):
    """delivery, transmissions and delay after T_R; and the md5 of the [DECISION] lines before T_R (check K2)."""
    orig, sink, tx, pre = {}, {}, 0, hashlib.md5()
    op = gzip.open if os.path.exists(f"{rd}/stderr.log.gz") else open
    with op(f"{rd}/stderr.log.gz" if op is gzip.open else f"{rd}/stderr.log", "rt", errors="replace") as fh:
        for line in fh:
            if not line.startswith("[DECISION]"):
                continue
            m = DEC.match(line)
            if not m:
                continue
            k, act, t = (int(m[1]), int(m[2])), m[3], float(m[4])
            if t < TR:
                pre.update(line.encode())
            if act == "ORIGIN" and t >= TR:
                orig[k] = t
            elif act == "SINK":
                sink.setdefault(k, t)
            if act in ("FWD", "ORIGIN") and t >= TR:
                tx += 1
    dl = [sink[k] - t for k, t in orig.items() if k in sink]
    return {"originated": len(orig), "delivered": len(dl), "transmissions": tx, "delay_sum": float(sum(dl)), "pre_TR_md5": pre.hexdigest()}


def flags(c, n, rd, tab, extd):
    """CCMF v4 (frozen) on run 1's records decided by T_R, truthful observers; the oracle list is every malicious node."""
    part = "T3V"
    net = pickle.load(open(f"{extd}/ext/{part}_{c}_{n}.pkl", "rb")); net["dt"] = np.load(f"{extd}/ext_dt/{part}_{c}_{n}.npy")
    assert np.array_equal(net["dt"] <= md.WINDOW, net["bad"]), ("K3", c, n)
    z = np.load(f"{extd}/ext_sp/{part}_{c}_{n}.npz")
    tr, te = record_times(net, z, tab)                                   # C5 of Tier 1 (part of K3)
    m = tr + md.WINDOW <= TR; me = te + md.WINDOW <= TR
    nT = {"o": net["o"][m], "x": net["x"][m], "c": net["c"][m], "mal": net["mal"]}
    zT = {k: z[k][m] for k in ("o", "x", "s", "p", "u")}; zT["ev"] = z["ev"][me]
    bad, y = md.lie_rows(net, "truthful")
    fsens.set_config({"lam": fsens.FROZEN["SHRINK_W"], "zref": fsens.FROZEN["ZREF"], "tau": fsens.FROZEN["cut"]})
    s = fsens.v4_nodes(nT, zT, bad[m], y[m], "truthful", md.qarrays(), 2)
    fl = sorted(int(x) for x, v in s.items() if v > THR)
    return {"ccmf": fl, "oracle": sorted(int(x) for x in net["mal"]), "active": sorted(int(x) for x in net["active"]),
            "true_flags": len(set(fl) & set(net["mal"])), "false_flags": len(set(fl) - set(net["mal"]))}


def slim(rd):
    """response arms: keep the measures and the compressed simulator log; delete the regenerable position log and
    trace after recording their md5s and sizes."""
    rec = []
    for f in sorted(os.listdir(rd)):
        p = f"{rd}/{f}"
        if f.endswith("_mobility.csv") or f.endswith(".tr"):
            rec.append(f"{hashlib.md5(open(p, 'rb').read()).hexdigest()}  {os.path.getsize(p)}  {f}"); os.remove(p)
    with open(f"{rd}/DELETED_REGENERABLE.md5", "a") as fh:
        fh.write("".join(r + "\n" for r in rec))
    V.compress(rd)


def run_seed(args):
    c, n = args
    rd1, tab, extd = paths(c, n, "none")
    if os.path.exists(f"{rd1}/DONE3"):
        return c, n, "done"
    msg = simulate(rd1, n, OPT[c])
    if msg not in ("ok", "exists"):
        return c, n, f"run 1 {msg}"
    if not os.path.exists(f"{rd1}/measures.json"):
        json.dump(measures(rd1), open(f"{rd1}/measures.json", "w"))
    if not os.path.exists(f"{rd1}/flags.json"):
        if os.path.exists(tab):
            os.remove(tab)
        F._emu((c, n, rd1, tab, "T3V"))
        md.EXT = f"{extd}/ext"; md4.SP = f"{extd}/ext_sp"; V.EXTD = extd
        V._ext((c, n, rd1, tab, "T3V"))
        json.dump(flags(c, n, rd1, tab, extd), open(f"{rd1}/flags.json", "w"))
    if not os.path.exists(f"{rd1}/RAW_MD5_BEFORE_COMPRESSION.md5"):
        V.compress(rd1)
    fl = json.load(open(f"{rd1}/flags.json"))
    for arm in ("clean", "ccmf", "oracle", "wide"):
        rd, _, _ = paths(c, n, arm)
        if os.path.exists(f"{rd}/measures.json"):
            continue
        if arm == "ccmf" and not fl["ccmf"]:
            os.makedirs(rd, exist_ok=True)
            json.dump({**json.load(open(f"{rd1}/measures.json")), "no_flags": True}, open(f"{rd}/measures.json", "w")); continue
        opt = {"clean": "", "ccmf": OPT[c] + RESP + " --ns3::AquaSimTrustQVBF::ResponseList=" + ",".join(map(str, fl["ccmf"])),
               "oracle": OPT[c] + RESP + " --ns3::AquaSimTrustQVBF::ResponseList=" + ",".join(map(str, fl["oracle"])),
               "wide": OPT[c] + RESP + " --ns3::AquaSimTrustQVBF::ResponseAlways=true"}[arm]
        msg = simulate(rd, n, opt)
        if msg not in ("ok", "exists"):
            return c, n, f"{arm} {msg}"
        json.dump(measures(rd), open(f"{rd}/measures.json", "w")); slim(rd)
    open(f"{rd1}/DONE3", "w").write(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    return c, n, "ok"


def run(seeds=None):
    J = [(c, n) for c in SEEDS for n in (seeds or SEEDS[c])]; bad = []; t0 = time.time()
    R = ROOT[MODE[0]]; os.makedirs(R, exist_ok=True)
    with open(f"{R}/run_started.txt", "a") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    with Pool(V.PROCS, initializer=md._init) as pool:
        for k, (c, n, msg) in enumerate(pool.imap_unordered(run_seed, J, chunksize=1)):
            if msg not in ("ok", "done"):
                bad.append((c, n, msg))
            if k % 25 == 0:
                print(f"{k + 1}/{len(J)} {time.time() - t0:.0f} s", flush=True)
    with open(f"{R}/run_finished.txt", "a") as fh:
        fh.write(time.strftime("%Y-%m-%dT%H:%M:%S") + f" problems={len(bad)}\n")
    print("problems:", bad[:10])


def stats(M, Cn):
    """pooled delivery of each arm in the full sample and in every replicate (Cn: replicates x networks)."""
    out = {}
    for arm in ARMS:
        o = np.array([m[arm]["originated"] for m in M], float); d = np.array([m[arm]["delivered"] for m in M], float)
        out[arm] = (d.sum() / o.sum(), (Cn @ d) / (Cn @ o))
    return out


def evaluate(seeds=None):
    R = ROOT[MODE[0]]; res_path = f"{R}/out/tier3_results.json"; assert not os.path.exists(res_path)
    t0 = time.time(); k4 = check_manifest()
    rng = np.random.Generator(np.random.PCG64(BOOT_SEED)); res = {"conditions": {}}; p = {}
    for c in SEEDS:
        L = list(seeds or SEEDS[c]); M = []; k2 = 0; fl = []
        for n in L:
            rd1 = paths(c, n, "none")[0]
            assert os.path.exists(f"{rd1}/DONE3"), ("K1 failed", c, n)
            row = {a: json.load(open(f"{paths(c, n, a)[0]}/measures.json")) for a in ARMS}
            for a in ("ccmf", "oracle", "wide"):                         # K2: identical before T_R
                if not row[a].get("no_flags"):
                    k2 += int(row[a]["pre_TR_md5"] != row["none"]["pre_TR_md5"])
            M.append(row); fl.append(json.load(open(f"{rd1}/flags.json")))
        assert k2 == 0, ("K2 failed", c, k2)
        nn = len(L); Cn = np.array([np.bincount(rng.choice(nn, size=nn, replace=True), minlength=nn) for _ in range(B)], float)
        S = stats(M, Cn); gain = S["ccmf"][1] - S["none"][1]; loss = S["clean"][1] - S["none"][1]
        p[c] = float((1 + (gain <= 0).sum()) / (B + 1))
        e = {"networks": nn, "delivery": {a: S[a][0] for a in ARMS}, "delivery_ci95": {a: ci(S[a][1]) for a in ARMS},
             "gain_ccmf": S["ccmf"][0] - S["none"][0], "gain_ccmf_ci95": ci(gain),
             "loss_to_droppers": S["clean"][0] - S["none"][0], "loss_ci95": ci(loss),
             "recovery": {a: (S[a][0] - S["none"][0]) / (S["clean"][0] - S["none"][0]) for a in ("ccmf", "oracle", "wide")},
             "recovery_ci95": {a: ci((S[a][1] - S["none"][1]) / np.where(loss != 0, loss, np.nan)) for a in ("ccmf", "oracle", "wide")},
             "tx_per_delivered": {a: sum(m[a]["transmissions"] for m in M) / max(sum(m[a]["delivered"] for m in M), 1) for a in ARMS},
             "delay_mean": {a: sum(m[a]["delay_sum"] for m in M) / max(sum(m[a]["delivered"] for m in M), 1) for a in ARMS},
             "flags_per_network": {"true": float(np.mean([f["true_flags"] for f in fl])), "false": float(np.mean([f["false_flags"] for f in fl])),
                                   "networks_without_flags": sum(1 for f in fl if not f["ccmf"])},
             "p_one_sided": p[c], "K2_pre_TR_mismatches": k2}
        res["conditions"][c] = e
    sup = V.holm({"R1": p["S75"], "R2": p["AF30"]}) if len(p) == 2 else {}
    res.update({"banner": "Tier 3 validation (TIER3_PLAN.md)", "B": B, "bootstrap_seed": BOOT_SEED, "threshold": THR, "T_R": TR,
                "tests": {"R1": {"cond": "S75", "p": p.get("S75"), "supported_holm": sup.get("R1")},
                          "R2": {"cond": "AF30", "p": p.get("AF30"), "supported_holm": sup.get("R2")}},
                "checks": {"K1": "every seed DONE3, every arm's markers checked", "K2": "0 mismatches before T_R",
                           "K3": "BAD flags and record times asserted", "K4_manifest_files_verified": k4}, "timing_s": time.time() - t0})
    os.makedirs(f"{R}/out", exist_ok=True); json.dump(res, open(res_path, "x"), indent=1, default=float)
    print("written", res_path)
    return res


def check_manifest():
    M = f"{T2}/MANIFEST_TIER3_FREEZE.md5"
    if MODE[0] == "test":
        return 0
    n, bad = 0, []
    for line in open(M):
        h, pth = line.rstrip("\n").split("  ", 1); n += 1
        if hashlib.md5(open(pth, "rb").read()).hexdigest() != h:
            bad.append(pth)
    assert not bad, ("K4 failed", bad[:5])
    return n


def report():
    R = json.load(open(f"{ROOT[MODE[0]]}/out/tier3_results.json")); L = ["TIER 3 VALIDATION (TIER3_PLAN.md)", ""]
    for c, e in R["conditions"].items():
        L.append(f"{c} ({e['networks']} networks): loss to droppers {e['loss_to_droppers'] * 100:+.2f} points "
                 f"[{e['loss_ci95'][0] * 100:+.2f}, {e['loss_ci95'][1] * 100:+.2f}]; ccmf gain {e['gain_ccmf'] * 100:+.2f} "
                 f"[{e['gain_ccmf_ci95'][0] * 100:+.2f}, {e['gain_ccmf_ci95'][1] * 100:+.2f}], p {e['p_one_sided']:.5f}")
        for a in ARMS:
            rec = f"   recovery {e['recovery'][a] * 100:6.1f}%" if a in e["recovery"] else ""
            L.append(f"   {a:7s} delivery {e['delivery'][a] * 100:5.1f}%  tx/delivered {e['tx_per_delivered'][a]:6.2f}  "
                     f"delay {e['delay_mean'][a]:5.2f} s{rec}")
        L.append(f"   flags per network: {e['flags_per_network']}")
    L.append(f"tests: {R['tests']}")
    txt = "\n".join(L) + "\n"; out = f"{T2}/tier3_report.txt" if MODE[0] == "val" else f"{ROOT['test']}/tier3_report.txt"
    open(out, "x").write(txt); print(txt)


def test():
    MODE[0] = "test"; seeds = range(2511, 2513)
    global SEEDS
    SEEDS = {c: seeds for c in SEEDS}
    run(seeds); evaluate(seeds); report()


if __name__ == "__main__":
    {"test": test, "run": run, "evaluate": evaluate, "report": report}[sys.argv[1]]()
