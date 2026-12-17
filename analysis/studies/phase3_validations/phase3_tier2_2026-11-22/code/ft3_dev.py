#!/usr/bin/env python3
"""Phase III Tier 3 DEVELOPMENT ONLY (seeds 2501-2600; see ../../PHASE3_SEED_REGISTRY.md): closing the loop.
Paired design per seed:
  run 1  no response (the network as validated), observers recorded as usual
  flags  CCMF v4 (frozen) on the records decided by T_R = 1500 s, threshold = Tier 1's per-T E1 threshold at 1500 s
  run 2  same seed, response from T_R on: an honest forwarder with a flagged node ahead in its pipe marks the packet and
         receivers use a pipe twice as wide for it. Arms: CCMF flags | oracle (all malicious nodes) | always-wide | none.
Metrics after T_R, from the simulator's [DECISION] log: delivery ratio (unique packets reaching the sink / packets
originated), transmissions per delivered packet, mean delay.
Usage: ft3_dev.py simulate | flags | respond | metrics"""
import collections as C, json, os, pickle, re, subprocess, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T2 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import ft2_dev as F                                                       # noqa: E402  (pipeline functions, frozen modules)
md, md4, fsens = F.md, F.md4, F.fsens
T1 = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier1_2026-11-22")
sys.path.insert(0, f"{T1}/code")
from ft1_common import record_times                                      # noqa: E402

TR = 1500.0
SEEDS = range(2501, 2511)
COND = {"S75": F.A75, "P100": " --attackerFraction=0.2 --dropProbability=1.0"}
ARMS = ("none", "ccmf", "oracle", "wide")
D3 = f"{T2}/dev3"
RESP = " --ns3::AquaSimTrustQVBF::ResponseStart={} --ns3::AquaSimTrustQVBF::ResponseWidthFactor=2"


def thr_1500():
    R = json.load(open(f"{T1}/out/time_results.json"))
    return R["thresholds"]["E1_per_T"][str(TR)]["v4"]


def j1(c, n):
    return (c, n, f"{D3}/sims/{c}/run1_{n}", f"{D3}/opps/O1_{c}_run1_{n}.csv", "T3D")


def _run(args):
    rd, n, opt = args
    if os.path.exists(f"{rd}/stderr.log") and os.path.getsize(f"{rd}/stderr.log") > 0:
        return rd + " exists"
    return subprocess.run(f"{F.RUN} {rd} --run={n} --routing=trustq --priorityScale=0{opt}", shell=True,
                          capture_output=True, text=True).stdout.strip()


def simulate():
    with Pool(7) as pool:
        for m in pool.imap_unordered(_run, [(j1(c, n)[2], n, COND[c]) for c in COND for n in SEEDS]):
            print(m, flush=True)
    with Pool(6) as pool:
        pool.map(F._emu, [j1(c, n) for c in COND for n in SEEDS], chunksize=1)
    with Pool(6, initializer=md._init) as pool:
        pool.map(F._ext, [j1(c, n) for c in COND for n in SEEDS], chunksize=1)
    print("run 1 simulated, emulated and extracted")


def flags():
    """CCMF flags at T_R from run 1's records decided by then (t0 + 8 s <= T_R); oracle = all malicious nodes."""
    th = thr_1500(); fsens.set_config({"lam": fsens.FROZEN["SHRINK_W"], "zref": fsens.FROZEN["ZREF"], "tau": fsens.FROZEN["cut"]})
    Q = md.qarrays(); out = {}
    for c in COND:
        for n in SEEDS:
            net, z = _load(c, n)
            tr, te = record_times(net, z, j1(c, n)[3])
            m = tr + md.WINDOW <= TR; me = te + md.WINDOW <= TR
            nT = {"o": net["o"][m], "x": net["x"][m], "c": net["c"][m], "mal": net["mal"]}
            zT = {k: z[k][m] for k in ("o", "x", "s", "p", "u")}; zT["ev"] = z["ev"][me]
            bad, y = md.lie_rows(net, "truthful")
            s = fsens.v4_nodes(nT, zT, bad[m], y[m], "truthful", Q, 2)
            fl = sorted(x for x, v in s.items() if v > th)
            out[f"{c}|{n}"] = {"ccmf": fl, "oracle": sorted(net["mal"]), "active": sorted(net["active"]),
                               "true_flags": len(set(fl) & set(net["mal"])), "false_flags": len(set(fl) - set(net["mal"]))}
    json.dump({"threshold": th, "T_R": TR, "flags": out}, open(f"{D3}/flags.json", "w"), indent=1)
    tf = sum(v["true_flags"] for v in out.values()); ff = sum(v["false_flags"] for v in out.values())
    print(f"threshold {th:.3f}: {tf} true and {ff} false flags over {len(out)} networks")


def _load(c, n):
    p = f"{F.OUT}/ext/T3D_{c}_{n}.pkl"
    net = pickle.load(open(p, "rb")); net["dt"] = np.load(f"{F.OUT}/ext_dt/T3D_{c}_{n}.npy")
    z = np.load(f"{F.OUT}/ext_sp/T3D_{c}_{n}.npz")
    assert np.array_equal(z["o"], net["o"]) and np.array_equal(z["x"], net["x"])
    return net, z


def respond():
    fl = json.load(open(f"{D3}/flags.json"))["flags"]; J = []
    for c in COND:
        for n in SEEDS:
            f = fl[f"{c}|{n}"]
            for arm in ARMS[1:]:
                opt = COND[c] + RESP.format(TR)
                if arm == "wide":
                    opt += " --ns3::AquaSimTrustQVBF::ResponseAlways=true"
                else:
                    L = f[arm]
                    if not L:
                        continue
                    opt += " --ns3::AquaSimTrustQVBF::ResponseList=" + ",".join(str(x) for x in L)
                J.append((f"{D3}/sims/{c}/run2_{arm}_{n}", n, opt))
    with Pool(7) as pool:
        for m in pool.imap_unordered(_run, J):
            print(m, flush=True)


DEC = re.compile(r"\[DECISION\] node=(\d+) src=(\d+) pk=(\d+) up=\S+ act=(\w+).* t=(\S+)")


def decisions(stderr):
    orig, sink, tx = {}, {}, 0
    for line in open(stderr, errors="replace"):
        if line.startswith("[DECISION]"):
            m = DEC.match(line)
            if not m:
                continue
            src, pk, act, t = int(m[2]), int(m[3]), m[4], float(m[5])
            if act == "ORIGIN":
                orig[(src, pk)] = t
            elif act == "SINK":
                sink.setdefault((src, pk), t)
            if act in ("FWD", "ORIGIN") and t >= TR:
                tx += 1
    after = {k: t for k, t in orig.items() if t >= TR}
    dl = [sink[k] - after[k] for k in after if k in sink]
    return {"originated": len(after), "delivered": len(dl), "transmissions": tx,
            "delay": float(np.mean(dl)) if dl else None}


def metrics():
    R = C.defaultdict(list)
    for c in COND:
        for n in SEEDS:
            base = f"{D3}/sims/{c}/run1_{n}/stderr.log"
            if not os.path.exists(base):
                continue
            row = {"none": decisions(base)}
            for arm in ARMS[1:]:
                p = f"{D3}/sims/{c}/run2_{arm}_{n}/stderr.log"
                row[arm] = decisions(p) if os.path.exists(p) else row["none"]   # empty flag list: no response
            R[c].append(row)
    for c, rows in R.items():
        print(f"{c} ({len(rows)} networks): arm  delivery  tx/delivered  delay(s)")
        for arm in ARMS:
            o = sum(r[arm]["originated"] for r in rows); d = sum(r[arm]["delivered"] for r in rows); t = sum(r[arm]["transmissions"] for r in rows)
            dl = [r[arm]["delay"] for r in rows if r[arm]["delay"] is not None]
            print(f"   {arm:7s} {d / o * 100:7.1f}%  {t / max(d, 1):12.2f}  {np.mean(dl):8.2f}")


if __name__ == "__main__":
    {"simulate": simulate, "flags": flags, "respond": respond, "metrics": metrics}[sys.argv[1]]()
