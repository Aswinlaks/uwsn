#!/usr/bin/env python3
"""Live demonstration: simulate one fresh HH-VBF network with selective-forwarding insiders, let the passive observers
record what they overhear, attribute the drops with CCMF (v4, exactly as validated) and with the adapted published
methods, then reveal the ground truth.

  ./run_demo.sh                       # 12 fresh networks, standard attack (S75), truthful observers
  ./run_demo.sh --networks 12         # more networks (pooled results; the map shows the first one)
  ./run_demo.sh --cond AF30           # 30% insiders            (also S30, ENV, V06, NOISE_S75, NOISE_S30)
  ./run_demo.sh --liars vouch         # insiders lie: worst | camo | vouch (colluding)
  ./run_demo.sh --replay --seed 5001  # re-score networks simulated before (no simulation; instant)
  ./run_demo.sh --prepare             # one-off: cache the frozen calibration values (about a minute)

Demo seeds are 5001-5999; no evaluation of this project uses them."""
import argparse, glob, json, os, pickle, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
sys.path.insert(0, f"{MD}/code"); sys.dont_write_bytecode = True
import md, md4, fv2, fv4                                                 # noqa: E402  (fv4 imports md5: lying models)

CACHE = f"{HERE}/cache_setup.pkl"
TIES = f"{HERE}/cache_ties.json"      # frozen thresholds + tie weights from the clean calibration networks (see the file)
RUNS = f"{HERE}/runs"
LIE = {"none": "truthful", "worst": "worst_G", "camo": "camo_G", "vouch": "vouch_G"}
METHODS = [("v4", "CCMF (proposed)"), ("g_CA_n2_k1", "Signori et al. (adapted)"), ("DONEGA_n1", "Donega et al. (adapted)"),
           ("R3", "R3 (our earlier rule)")]
B, D, G, R_, Y, Z = "\033[1m", "\033[2m", "\033[32m", "\033[31m", "\033[33m", "\033[0m"


def say(msg):
    print(f"{B}{msg}{Z}", flush=True)


def prepare():
    say("Caching the frozen calibration values (clean calibration networks 12-21) ...")
    t = time.time(); Q, tau, TH, init = fv4.setup()
    pickle.dump((Q, tau, TH, init), open(CACHE, "wb")); print(f"done in {time.time() - t:.0f} s -> {CACHE}")


def next_seeds(k):
    used = {int(p.rsplit("_", 1)[1]) for p in glob.glob(f"{RUNS}/*/run_*")}
    return [s for s in range(5001, 6000) if s not in used][:k]


def sim_cmd(cond, seed, rd):
    if cond.startswith("NOISE"):
        att = {"NOISE_S75": " --attackerFraction=0.2 --dropProbability=0.75", "NOISE_S30": " --attackerFraction=0.2 --dropProbability=0.3"}[cond]
        cmd = f"{MD}/code/runargs_sc2.sh {rd} --run={seed} --routing=trustq --priorityScale=0{att}{fv4.NOPT}"
    else:
        cmd = f"{MD}/code/runargs_md.sh {rd} --run={seed} --routing=trustq --priorityScale=0{fv2.CMDS[cond]}"
    return cmd


def prepare_net(args):
    """emulate the observers' records (if needed) and extract one network; runs in a worker."""
    cond, seed = args
    rd = f"{RUNS}/{cond}/run_{seed}"; tab = f"{RUNS}/{cond}/O1_{cond}_run_{seed}.csv"
    if not os.path.exists(tab):
        emulate(rd, seed, tab)
    return extract(cond, seed, rd, tab)


def emulate(rd, seed, tab):
    sys.path.insert(0, f"{md.DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    check_frozen(); E.write(rd, seed, "O1", tab); check_frozen()


def extract(cond, seed, rd, tab):
    job = (cond, seed, rd, tab, "DEMO"); md._init()
    md.extract_one(job); md.extract_dt_one(job); md4.extract_sp_one(job)
    net = pickle.load(open(f"{md.EXT}/DEMO_{cond}_{seed}.pkl", "rb"))
    net["dt"] = np.load(f"{MD}/out/ext_dt/DEMO_{cond}_{seed}.npy")
    assert np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
    return net


def positions(rd, seed):
    """last logged (x, y) of every node, keyed by its address: the mobility log numbers nodes from 0 (the sink is 0),
    the routing logs and all scores use the Aqua-Sim address, which is that number + 1."""
    pos = {}
    with open(f"{rd}/v1_{seed}_mobility.csv") as f:
        next(f)
        for line in f:
            t, n, x, y = line.split(",")[:4]
            pos[int(n) + 1] = (float(x), float(y))
    return pos


def flagged(v, th, pi):
    """nodes flagged (an expected count when scores tie): scores above the frozen threshold, plus the frozen tie weight for
    each score exactly at it. This is the rule of the comparison across settings; only Donega's score ties at its
    threshold, which is also its highest possible value (1.0)."""
    v = np.asarray(v, float)
    return float((v > th).sum() + pi * (v == th).sum())


def count(v):
    return f"{v:.0f}" if abs(v - round(v)) < 1e-9 else f"{v:.1f}"


def figure(net, R, TH, rd, seed, cond, lie, path):
    sys.path.insert(0, os.path.join(HERE, "..", "pylib"))
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.lines import Line2D
    pos = positions(rd, seed); act = set(net["active"]); mal = set(net["mal"])
    fig, ax = plt.subplots(figsize=(6.2, 5.6))
    for n, (x, y) in pos.items():
        s = R.get(n, {}).get("v4")
        flagged = s is not None and s > TH["v4"]
        ax.plot([x], [y], marker="o", ms=7 if flagged else 5, mfc="#2a78d6" if flagged else "#c3c2b7", mec="white", mew=0.8, ls="none", zorder=3)
        if n in act:
            ax.plot([x], [y], marker="o", ms=12, mfc="none", mec="#0b0b0b", mew=1.2, ls="none", zorder=4)
    ax.plot([1500], [1500], marker="*", ms=14, mfc="#0b0b0b", mec="white", ls="none", zorder=5)
    caught = len([n for n in act if R.get(n, {}).get("v4", -np.inf) > TH["v4"]])
    fa = len([n for n in net["universe"] if n not in mal and R.get(n, {}).get("v4", -np.inf) > TH["v4"]])
    ax.set_title(f"Network {seed} ({cond}, observers: {lie}) - CCMF flagged {caught} of {len(act)} droppers, {fa} false alarm(s)",
                 fontsize=8.5, color="#0b0b0b")
    ax.legend(handles=[Line2D([], [], marker="o", ls="none", ms=7, mfc="#2a78d6", mec="white", label="Flagged by CCMF"),
                       Line2D([], [], marker="o", ls="none", ms=5, mfc="#c3c2b7", mec="white", label="Not flagged"),
                       Line2D([], [], marker="o", ls="none", ms=12, mfc="none", mec="#0b0b0b", label="True dropper (revealed after scoring)"),
                       Line2D([], [], marker="*", ls="none", ms=12, mfc="#0b0b0b", mec="white", label="Sink")],
              loc="upper center", bbox_to_anchor=(0.5, -0.08), ncol=2, fontsize=7.5, frameon=False)
    ax.set_xlabel("x (m), end of run", fontsize=8); ax.set_ylabel("y (m)", fontsize=8); ax.tick_params(labelsize=7)
    ax.grid(color="#e1e0d9", lw=0.5); ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.savefig(path, dpi=160, bbox_inches="tight", facecolor="white"); plt.close(fig)


def validated(cond, liars):
    """the locked validation result for this condition and observer behaviour (md5 checked against its manifest)."""
    import hashlib
    fam = {"none": "T", "worst": "W", "camo": "K", "vouch": "V"}[liars]
    for v, sec in (("val5", (fam, cond) in {("T", "S75"), ("T", "AF30"), ("K", "S75"), ("K", "AF30"), ("V", "S75"), ("V", "AF30"),
                                            ("W", "S75"), ("W", "AF30")}), ("val4", True)):
        if not sec:
            continue
        rel = f"{v}/out/{v}_results.json"
        man = {l.split()[1]: l.split()[0] for l in open(f"{MD}/{v}/MANIFEST_{v.upper().replace('VAL', 'VALIDATION')}_OUTPUTS.md5") if l.strip()}
        if hashlib.md5(open(f"{MD}/{rel}", "rb").read()).hexdigest() != man[rel]:
            print("validated results: hash mismatch, not shown"); return
        R = json.load(open(f"{MD}/{rel}")); e = R["primary"].get(f"{fam}|{cond}") or R["secondary"].get(f"{fam}|{cond}")
        if e is None:
            continue
        n = R["networks"].get(cond); lo, hi = e["ci95"]; best = {"DONEGA_n1": "Donega", "g_CA_n1_k1": "Signori", "g_CA_n2_k1": "Signori"}[e["best_comp"]]
        print(f"\n{B}Validated result ({v[:3]}idation {v[-1]}, {n} fresh networks of this condition, evaluated once){Z}")
        print(f"  CCMF {e['AUC_v4']:.3f} vs best published ({best}) {e['AUC_best_comp']:.3f}: "
              f"difference {e['delta']:+.3f}, 95% interval [{lo:+.3f}, {hi:+.3f}]")
        return


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--cond", default="S75", choices=["S75", "S30", "ENV", "V06", "AF30", "NOISE_S75", "NOISE_S30"])
    ap.add_argument("--liars", default="none", choices=list(LIE))
    ap.add_argument("--networks", type=int, default=12)
    ap.add_argument("--seed", type=int); ap.add_argument("--replay", action="store_true"); ap.add_argument("--prepare", action="store_true")
    a = ap.parse_args()
    if a.prepare:
        return prepare()
    if not os.path.exists(CACHE):
        sys.exit("run ./run_demo.sh --prepare once first")
    seeds = list(range(a.seed, a.seed + a.networks)) if a.seed else next_seeds(a.networks)
    assert seeds and all(5001 <= s <= 5999 for s in seeds), "demo seeds are 5001-5999"
    rds = {s: f"{RUNS}/{a.cond}/run_{s}" for s in seeds}
    t0 = time.time()
    if a.replay:
        assert all(os.path.exists(f"{RUNS}/{a.cond}/O1_{a.cond}_run_{s}.csv") for s in seeds), "nothing to replay for these seeds"
        say(f"Replaying {len(seeds)} networks ({a.cond}, seeds {seeds[0]}-{seeds[-1]}) simulated earlier")
    else:
        assert not any(os.path.exists(rd) for rd in rds.values()), "a seed was already simulated; use --replay"
        say(f"[1/4] Simulating {len(seeds)} fresh networks in parallel: {a.cond}, seeds {seeds[0]}-{seeds[-1]}, 100 nodes each, 3000 s of traffic ...")
        procs = [subprocess.Popen(sim_cmd(a.cond, s, rds[s]), shell=True, stdout=subprocess.PIPE, text=True) for s in seeds]
        outs = [p.communicate()[0].strip() for p in procs]
        assert all(o.endswith("exit=0") for o in outs), f"a simulation failed: {outs}"
        print(f"      done in {time.time() - t0:.0f} s")
        say("[2/4] Recording what every passive observer overheard (no ground truth used) ...")
    with Pool(min(6, len(seeds))) as pool:
        nets = pool.map(prepare_net, [(a.cond, s) for s in seeds])
    say("[3/4] Attributing drops: CCMF and the adapted published methods ...")
    Q, tau, TH, init = pickle.load(open(CACHE, "rb")); fv4._init(*init)
    lie = LIE[a.liars]; scored = [fv4.job((n, "DEMO", lie, Q, tau)) for n in nets]
    nmal = sum(len(n["mal"]) for n in nets); nact = sum(len(n["active"]) for n in nets)
    say(f"[4/4] Ground truth revealed: {nmal} insiders in {len(nets)} networks, {nact} of them actually dropped packets\n")
    TIE = json.load(open(TIES))["methods"]
    print(f"{'Method':28s} {'AUC':>6s}  {'Droppers caught':>16s}  {'False alarms':>13s}")
    lines = []
    for m, name in METHODS:
        if m == "R3" and a.liars == "vouch":
            continue
        P, N = [], []
        for n, (R, _) in zip(nets, scored):
            mal = set(n["mal"])
            P += [R.get(x, {}).get(m, -np.inf) for x in n["active"]]
            N += [R.get(x, {}).get(m, -np.inf) for x in n["universe"] if x not in mal]
        th, pi = TIE[m]["threshold"], TIE[m]["tie_weight"]
        assert th == TH[m], "tie weights belong to other thresholds"
        auc = md.auc(P, N); c, f = flagged(P, th, pi), flagged(N, th, pi)
        row = f"{name:28s} {auc:6.3f}  {count(c):>7s} of {len(P):<6d}  {count(f):>5s} of {len(N):<5d}"
        lines.append(row); print((G if m == "v4" else "") + row + Z)
    print(f"\n{D}AUC = chance that a true dropper is ranked above an honest node (1.0 perfect, 0.5 guessing), pooled over the networks.")
    print("Caught / false alarms: each method's threshold is set on clean networks so that 5% of honest nodes there are flagged;")
    print("a node exactly at a threshold counts with the frozen tie weight, so counts can be fractional. Donega's score cannot")
    print("exceed 1.0 and 9.1% of clean honest nodes already score exactly 1.0, so its threshold is 1.0 and a node at 1.0 counts 0.552.")
    print(f"On a handful of networks AUC differences of about 0.01 are noise; the validated comparison is shown below.{Z}")
    if a.liars != "none":
        sa = sum(st["set_aside"] for _, st in scored); ob = sum(st["observers"] for _, st in scored)
        print(f"{D}Observers set aside by CCMF's consistency filter: {sa} of {ob}.{Z}")
    net, (R, _) = nets[0], scored[0]; act, mal = set(net["active"]), set(net["mal"])
    rank = sorted(((v.get("v4"), x) for x, v in R.items() if v.get("v4") is not None), reverse=True)
    print(f"\n{B}Network {seeds[0]}: most suspicious nodes according to CCMF{Z}")
    for i, (s_, x) in enumerate(rank[:10], 1):
        truth = f"{R_}dropper{Z}" if x in act else (f"{Y}insider, did not drop{Z}" if x in mal else "honest")
        flag = f"{G}FLAGGED{Z}" if s_ > TH["v4"] else "       "
        print(f"  {i:2d}. node {x:3d}  score {s_:6.2f}  {flag}  -> {truth}")
    os.makedirs(f"{HERE}/out", exist_ok=True)
    png = f"{HERE}/out/demo_{a.cond}_{seeds[0]}-{seeds[-1]}_{a.liars}.png"; figure(net, R, TH, rds[seeds[0]], seeds[0], a.cond, a.liars, png)
    open(png.replace(".png", ".txt"), "w").write("\n".join(lines) + "\n")
    validated(a.cond, a.liars)
    print(f"\nNetwork map ({seeds[0]}): {png}\nTotal time: {time.time() - t0:.0f} s")


if __name__ == "__main__":
    main()
