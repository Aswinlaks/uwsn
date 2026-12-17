#!/usr/bin/env python3
"""The whole project in one command: simulate fresh HH-VBF networks with the chosen settings (ns-3.41 + Aqua-Sim-NG), let
every passive observer record what it overhears, score every node with CCMF v7 (the final method) and the six adapted
published methods of validation 9 (its frozen code, calibration and thresholds; no ground truth), reveal the ground
truth, and write this run's results and graphs.

  ./run_pipeline.sh                              standard setting: 100 nodes, 20% insiders, drop probability 0.75, 12 networks
  ./run_pipeline.sh --nodes 140 --attackers 30   change any setting (list below); graphs and video follow the new setting
  ./run_pipeline.sh --sweep nodes=70,100,140     vary one setting: every graph is drawn against it (same seeds at each value)
  ./run_pipeline.sh --video quick                also render the November explanatory video of the first network (it explains
                                                 CCMF v4, the method of the November review; full = 1920x1080, about 6 min)
  ./run_pipeline.sh --again results/<run>        redo an earlier run from its stored simulations (no simulation, same output)
  ./run_pipeline.sh --sources 20 --rate 0.05     more traffic (needs the demonstration simulator copy ../simlive)

Everything a run writes goes to results/<date>_<time>_<setting>/: summary.txt, results.json, scores.json, figures/.
Seeds come from the demonstration range 5001-5999 (shared with run_demo.sh, never reused); no evaluation used them."""
import argparse, datetime, glob, json, os, pickle, shutil, subprocess, sys, time
from multiprocessing import Pool
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))                       # demo/pipeline
DEMO = os.path.dirname(HERE)                                              # demo (run_demo.sh, the simulated networks)
FR = os.path.dirname(DEMO)
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
sys.path.insert(0, f"{MD}/code"); sys.path.insert(0, DEMO); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import md, md4, fv4, ffig                                                 # noqa: E402  (ffig: CCMF + adapted methods, one job)
import run_demo                                                           # noqa: E402  (map, validated result, flag rule)
import final_methods as FM                                                # noqa: E402  (CCMF v7 + validation 9's methods)

RUNS, RESULTS, CACHE = f"{DEMO}/runs", f"{DEMO}/results", f"{DEMO}/cache_setup.pkl"
FROZEN = json.load(open(f"{MD}/FIGSTUDY_FROZEN.json"))                   # thresholds + tie weights, clean calibration networks
TH, PI = FROZEN["thresholds"], FROZEN["tie_weights"]
SIM = f"{MD}/code/runargs_sc2.sh"            # ns-3.41 + Aqua-Sim-NG simulator copy with the numNodes and noise options
SIM_LIVE = f"{FR}/simlive/runargs_live.sh"   # the same simulator plus --numSources and --packetRate (demonstration copy)
PART = "PIPE"                                # prefix of this tool's extraction files (run_demo.sh uses DEMO)
STD = {"nodes": 100, "attackers": 20.0, "drop": 0.75, "speed": 0.3, "attack": "plain", "noise": "off", "sources": 10, "rate": 0.033}
METHODS = [(k, lab) for k, lab, *_ in FM.METHODS]       # CCMF v7, Signori, Donega, Watchdog, ATEM, Almutairi, CCMF v4
LEAD = FM.LEAD                                          # the method the top-10 list, the map and the animation follow
LIE = {"none": "truthful", "worst": "worst_G", "camo": "camo_G", "vouch": "vouch_G"}
LIE_TXT = {"none": "truthful observers", "worst": "worst-case lying insiders", "camo": "camouflaged lying insiders",
           "vouch": "colluding (vouching) insiders"}
SWEEPABLE = {"nodes": int, "attackers": float, "drop": float, "speed": float, "sources": int, "rate": float}
B_BOOT, BOOT_SEED = 2000, 20261114
B, D, G, R_, Y, Z = "\033[1m", "\033[2m", "\033[32m", "\033[31m", "\033[33m", "\033[0m"


def say(msg):
    print(f"{B}{msg}{Z}", flush=True)


# ------------------------------------------------------------------ settings
def describe(s):
    return (f"{s['nodes']} nodes, {s['attackers']:g}% insiders, drop probability {s['drop']:g}, median speed {s['speed']:g} m/s"
            + (", adaptive droppers" if s["attack"] == "adaptive" else "") + (", noisy channel" if s["noise"] == "on" else "")
            + (f", {s['sources']} sources" if s["sources"] != STD["sources"] else "")
            + (f", {s['rate']:g} packets/s per source" if s["rate"] != STD["rate"] else ""))


def label(s):
    return (f"n{s['nodes']}_a{s['attackers']:g}_p{s['drop']:g}_v{s['speed']:g}" + ("_adaptive" if s["attack"] == "adaptive" else "")
            + ("_noise" if s["noise"] == "on" else "") + (f"_src{s['sources']}" if s["sources"] != STD["sources"] else "")
            + (f"_r{s['rate']:g}" if s["rate"] != STD["rate"] else ""))


def sim_args(s):
    """the simulator's command-line options for a setting; options at their default are left out, so the standard setting
    runs exactly the command of the validations."""
    a = f" --attackerFraction={s['attackers'] / 100:g} --dropProbability={s['drop']:g}"
    if s["nodes"] != 100:
        a += f" --numNodes={s['nodes']}"
    if s["speed"] != 0.3:
        a += f" --ns3::McmMobilityModel::VelocityScale={s['speed']:g}"
    if s["attack"] == "adaptive":
        a += " --ns3::AquaSimTrustQVBF::AttackMode=1"
    if s["noise"] == "on":
        a += fv4.NOPT
    if s["sources"] != STD["sources"]:
        a += f" --numSources={s['sources']}"
    if s["rate"] != STD["rate"]:
        a += f" --packetRate={s['rate']:g}"
    return a


def sim_script(s):
    """the validated simulator copy, unless the traffic differs from the validated one (then the demonstration copy)."""
    if s["sources"] == STD["sources"] and s["rate"] == STD["rate"]:
        return SIM
    assert os.path.exists(SIM_LIVE), "the traffic options need the demonstration simulator copy (../simlive/build_simlive.sh)"
    return SIM_LIVE


def validated_cond(s):
    """name of the validated condition with exactly this setting, if there is one (its locked result is printed)."""
    for c, v in {"S75": {}, "S30": {"drop": 0.3}, "AF30": {"attackers": 30.0}, "ENV": {"attack": "adaptive"}, "V06": {"speed": 0.6},
                 "NOISE_S75": {"noise": "on"}, "NOISE_S30": {"noise": "on", "drop": 0.3}}.items():
        if s == {**STD, **v}:
            return c
    return None


def check(s):
    assert 30 <= s["nodes"] <= 250, "nodes: 30 to 250 (the volume stays 3 km x 3 km x 2.5 km)"
    assert 0 <= s["attackers"] <= 60, "attackers: percent of the non-sink nodes, 0 to 60"
    assert 0 <= s["drop"] <= 1, "drop: probability, 0 to 1"
    assert 0.05 <= s["speed"] <= 2.0, "speed: median drift speed in m/s, 0.05 to 2"
    assert 1 <= s["sources"] <= min(40, s["nodes"] - 1), "sources: 1 to 40 (and fewer than the nodes)"
    assert 0.01 <= s["rate"] <= 0.1, "rate: packets per second per source, 0.01 to 0.1"


# ------------------------------------------------------------------ simulation, observers, extraction
def used_seeds():
    return {int(p.rsplit("_", 1)[1]) for p in glob.glob(f"{RUNS}/*/run_*")}


def fresh_seeds(k):
    u = used_seeds(); s = [x for x in range(5001, 6000) if x not in u][:k]
    assert len(s) == k, "demonstration seeds 5001-5999 used up"
    return s


def disk_check(n_nets, nodes):
    st = os.statvfs("/mnt/c") if os.path.isdir("/mnt/c") else os.statvfs(os.path.expanduser("~"))
    free = st.f_bavail * st.f_frsize / 2**30; need = n_nets * 0.09 * nodes / 100 + 10
    print(f"      Windows C: drive {free:.0f} GB free; this run needs about {need - 10:.1f} GB while it runs (10 GB kept spare)")
    assert free > need, "not enough free space on C: (the WSL disk lives there); free some space first"


def simulate(jobs, par):
    """jobs: (setting, seed, run dir); at most `par` simulations at once; returns the seconds taken."""
    t0 = time.time(); todo = list(jobs); run = []; done = 0
    while todo or run:
        while todo and len(run) < par:
            s, seed, rd = todo.pop(0)
            cmd = f"{sim_script(s)} {rd} --run={seed} --routing=trustq --priorityScale=0{sim_args(s)}"
            run.append((subprocess.Popen(cmd, shell=True, stdout=subprocess.PIPE, text=True), rd))
        time.sleep(0.5)
        for p, rd in list(run):
            if p.poll() is not None:
                out = p.communicate()[0].strip(); run.remove((p, rd)); done += 1
                assert out.endswith("exit=0"), f"simulation failed: {out} (see {rd}/stderr.log)"
                print(f"\r      {done} of {len(jobs)} networks simulated ({time.time() - t0:.0f} s)", end="", flush=True)
    print()
    return time.time() - t0


def prepare_net(args):
    """observers' records (emulated from each node's own log) and the extraction of one network; runs in a worker."""
    cond, seed = args
    rd = f"{RUNS}/{cond}/run_{seed}"; tab = f"{RUNS}/{cond}/O1_{cond}_run_{seed}.csv"
    if not os.path.exists(tab):
        run_demo.emulate(rd, seed, tab)
    job = (cond, seed, rd, tab, PART); md._init()
    md.extract_one(job); md.extract_dt_one(job); md4.extract_sp_one(job)
    net = pickle.load(open(f"{md.EXT}/{PART}_{cond}_{seed}.pkl", "rb"))
    net["dt"] = np.load(f"{MD}/out/ext_dt/{PART}_{cond}_{seed}.npy")
    assert np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
    return net


def score_net(args):
    """every method's node scores for each placement of the lies, and CCMF v7's credibility decision (final_methods)."""
    net, liars, ch = args
    return FM.score(net, md4.load_sp(net, PART), liars, ch)


def compress(rds):
    """gzip the bulky raw logs (trace, full log, mobility) of networks no longer needed uncompressed; they stay recoverable
    with gunzip, and every simulation can be rerun exactly from its seed."""
    files = [f for rd in rds for f in glob.glob(f"{rd}/stderr.log") + glob.glob(f"{rd}/v1_*.tr") + glob.glob(f"{rd}/v1_*_mobility.csv")]
    if files:
        subprocess.run(["xargs", "-0", "-n", "4", "-P", "8", "gzip", "-1", "-f"], input="\0".join(files), text=True, check=True)


# ------------------------------------------------------------------ measures
def flagged(v, th, pi):
    return run_demo.flagged(v, th, pi)


def roc(P, N):
    """pooled ROC vertices with ties as straight segments (the curve that AUC integrates)."""
    s = np.concatenate([P, N]); lab = np.concatenate([np.ones(len(P)), np.zeros(len(N))])
    o = np.argsort(-s, kind="mergesort"); s, lab = s[o], lab[o]
    last = np.nonzero(np.append(s[1:] != s[:-1], True))[0]
    tp = np.concatenate([[0.0], np.cumsum(lab)[last] / max(len(P), 1)]); fp = np.concatenate([[0.0], np.cumsum(1 - lab)[last] / max(len(N), 1)])
    return fp.tolist(), tp.tolist()


def pools(nets, scored, comp, lie):
    """per network (droppers' scores, honest nodes' scores) of one method's component at one placement of the lies; a node
    the method cannot judge scores -inf (lowest), as in validation 9."""
    out = []
    for net, (S, _) in zip(nets, scored):
        d = (S[lie] if lie in S else S["truthful"])[comp]; mal = set(net["mal"])
        out.append((np.array([d.get(x, -np.inf) for x in sorted(net["active"])], float),
                    np.array([d.get(x, -np.inf) for x in net["universe"] if x not in mal], float)))
    return out


def choose(nets, scored, liars):
    """(component, placement) every method is shown with: with lying observers, its worse placement of the lies (GOOD or BAD
    channel state; the lower pooled AUC), as in validation 9; Signori et al. at the better of its two variants."""
    lies = FM.FAMILY[liars] if any(len(n["mal"]) for n in nets) else ("truthful",)

    def worse(comp):
        best = None
        for lie in lies:
            PN = pools(nets, scored, comp, lie); P = np.concatenate([p for p, _ in PN]); N = np.concatenate([n for _, n in PN])
            a = md.auc(P, N) if len(P) and len(N) else None
            if best is None or (a is not None and (best[1] is None or a < best[1])):
                best = (lie, a)
        return best
    pick = {}
    for m, _ in METHODS:
        if m == "Signori":
            c = [(v,) + worse(v) for v in FM.SIGNORI]; ok = [x for x in c if x[2] is not None]
            comp, lie, _ = max(ok, key=lambda x: x[2]) if ok else c[-1]
            pick[m] = (comp, lie)
        else:
            pick[m] = (m, worse(m)[0])
    return pick


def as_shown(S, pick):
    """node -> {method: score} of one network, every method at the component and placement it is shown with."""
    out = {}
    for m, (comp, lie) in pick.items():
        for x, v in (S[lie] if lie in S else S["truthful"])[comp].items():
            out.setdefault(int(x), {})[m] = v
    return out


def measures(nets, scored, pick, th):
    """per method: pooled AUC, detection and false-alarm rates at validation 9's thresholds (flagged = score above it),
    detection at a matched 5% false-alarm rate; 95% network-cluster bootstrap intervals (as in the comparison across settings)."""
    K = len(nets); rng = np.random.Generator(np.random.PCG64(BOOT_SEED))
    draws = [rng.choice(K, size=K, replace=True) for _ in range(B_BOOT)] if K >= 4 else []
    out, curves = {}, {}
    for m, _ in METHODS:
        comp, lie = pick[m]
        PN = [(P, N, flagged(P, th[m], 0.0), flagged(N, th[m], 0.0)) for P, N in pools(nets, scored, comp, lie)]

        def stat(ix):
            P = np.concatenate([PN[i][0] for i in ix]); N = np.concatenate([PN[i][1] for i in ix])
            a, h = len(P), len(N)
            return (md.auc(P, N) if a and h else None, sum(PN[i][2] for i in ix) / a if a else None,
                    sum(PN[i][3] for i in ix) / h if h else None, ffig.tpr_at(P, N) if a and h else None)
        full = stat(range(K)); reps = [stat(ix) for ix in draws]
        ci = lambda j: (lambda v: [float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))] if len(v) > 1 else None)(   # noqa: E731
            [r[j] for r in reps if r[j] is not None])
        Pa = np.concatenate([p[0] for p in PN]); Na = np.concatenate([p[1] for p in PN])
        out[m] = {"AUC": full[0], "AUC_ci": ci(0), "det": full[1], "det_ci": ci(1), "FA": full[2], "FA_ci": ci(2),
                  "det_at_FA5": full[3], "det_at_FA5_ci": ci(3), "caught": sum(p[2] for p in PN), "active": int(len(Pa)),
                  "false_alarms": sum(p[3] for p in PN), "honest": int(len(Na)), "threshold": th[m], "tie_weight": 0.0,
                  "component": comp, "placement": lie}
        curves[m] = roc(Pa, Na) if len(Pa) and len(Na) else None
    return out, curves


# ------------------------------------------------------------------ report on the terminal
def f3(v):
    return "  -  " if v is None else f"{v:.3f}"


def pc(v, d=0):
    return "  - " if v is None else f"{100 * v:.{d}f}%"


def table(res, s, liars, K):
    L = [f"Setting: {describe(s)}; {LIE_TXT[liars]}; {K} networks",
         f"{'Method':33s} {'AUC [95% interval]':>21s}  {'droppers caught':>20s}  {'false alarms':>19s}  {'caught at 5% f.a.':>17s}"]
    for m, name in METHODS:
        r = res[m]; ci = f"[{r['AUC_ci'][0]:.2f}, {r['AUC_ci'][1]:.2f}]" if r["AUC_ci"] else ""
        L.append(f"{name:33s} {f3(r['AUC']):>6s} {ci:>14s}  {run_demo.count(r['caught']):>6s} of {r['active']:<4d} ({pc(r['det']):>4s})"
                 f"  {run_demo.count(r['false_alarms']):>5s} of {r['honest']:<4d} ({pc(r['FA'], 1):>5s})  {pc(r['det_at_FA5']):>16s}")
    return L


def explain():
    return [f"{D}AUC: chance that a true dropper is ranked above an honest node (1.0 perfect, 0.5 guessing), pooled over the networks.",
            "Caught / false alarms: each method's threshold from validation 9 (it flags 5% of honest nodes on 40 clean networks of",
            "this channel); a node is flagged when its score is above it. Lying observers: every method is shown at its worse",
            "placement of the lies (GOOD or BAD channel state), as in the paper; Signori et al. at the better of its two variants.",
            "Caught at 5% f.a.: each method's ROC curve read at exactly 5% false alarms (the budget is matched, not calibrated).",
            f"95% intervals: network-cluster bootstrap ({B_BOOT} resamples); on a dozen networks they are wide.{Z}"]


def validated9(cond, liars):
    """validation 9's locked result for this condition and observer behaviour (final_methods checked the file's md5)."""
    fam = {"none": "T", "worst": "W", "camo": "K", "vouch": "V"}[liars]; k = f"{fam}|{cond}"
    e, p = FM.R6["cells"].get(k), FM.R6["primary_A_v7_vs_best"].get(k)
    if not e or not p:
        print(f"\n{D}Validation 9 tested {cond} with truthful observers only, not with {LIE_TXT[liars]}.{Z}"); return
    best = {"Signori_n1": "Signori et al.", "Signori_n2": "Signori et al.", "Donega": "Donega et al.", "Watchdog": "Watchdog",
            "ATEM": "ATEM", "Almutairi": "Almutairi et al."}[e["best_comp"]]
    lo, hi = p["ci95"]
    print(f"\n{B}Validated result (validation 9, {e['networks']} new networks of this condition, evaluated once){Z}")
    print(f"  CCMF v7 {e['AUC']['CCMF_v7']:.3f} vs best published ({best}) {e['AUC_best_comp']:.3f}: difference {p['delta']:+.3f}, "
          f"95% interval [{lo:+.3f}, {hi:+.3f}]; " + ("non-inferior" if p["kind"] == "noninf" else "better")
          + (" (supported under Holm)" if p["supported_holm"] else " (NOT supported)"))


# ------------------------------------------------------------------ main
def parse():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--nodes", type=int, default=STD["nodes"], help="number of nodes including the sink (default 100)")
    ap.add_argument("--attackers", type=float, default=STD["attackers"], help="insiders, %% of the non-sink nodes (default 20)")
    ap.add_argument("--drop", type=float, default=STD["drop"], help="probability that an insider drops a packet it should forward (0.75)")
    ap.add_argument("--speed", type=float, default=STD["speed"], help="median drift speed of the nodes, m/s (default 0.3)")
    ap.add_argument("--attack", choices=["plain", "adaptive"], default=STD["attack"], help="adaptive: drop only while the node has fewer neighbours than its own running average")
    ap.add_argument("--noise", choices=["off", "on"], default=STD["noise"], help="noisy channel: 7%% extra missed and corrupted receptions")
    ap.add_argument("--sources", type=int, default=STD["sources"], help="source nodes sending data packets (default 10)")
    ap.add_argument("--rate", type=float, default=STD["rate"], help="packets per second sent by each source (default 0.033, about one every 30 s)")
    ap.add_argument("--liars", choices=list(LIE), default="none", help="what the insiders report when they act as observers")
    ap.add_argument("--networks", type=int, default=12, help="networks simulated per setting (default 12)")
    ap.add_argument("--sweep", help="vary one setting, e.g. nodes=70,100,140 (nodes, attackers, drop or speed)")
    ap.add_argument("--video", choices=["quick", "full", "none"], default="none",
                    help="also render the November explanatory video of the first network (it explains CCMF v4)")
    ap.add_argument("--seed", type=int, help="first seed (default: the next unused demonstration seeds)")
    ap.add_argument("--again", help="results folder of an earlier run: redo it from its stored simulations")
    ap.add_argument("--open", action="store_true", help="open the results folder in Windows Explorer at the end")
    ap.add_argument("--vscode", action="store_true", help="open the summary and the main graph inside VS Code at the end")
    return ap.parse_args()


def main():
    a = parse(); t_start = time.time()
    if a.again:                                                          # same settings, same seeds: nothing is simulated again
        old = json.load(open(os.path.join(a.again, "results.json")))["params"]
        for k in ("nodes", "attackers", "drop", "speed", "attack", "noise", "liars", "networks", "sweep", "sources", "rate"):
            setattr(a, k, old.get(k, STD.get(k)))
        a.seed = old["seeds"][0]
    base = {k: getattr(a, k) for k in STD}; base["attackers"] = float(base["attackers"])
    settings, sweep = [base], None
    if a.sweep:
        p, vals = a.sweep.split("=")
        assert p in SWEEPABLE, f"--sweep: one of {', '.join(SWEEPABLE)}"
        vals = [SWEEPABLE[p](v) for v in vals.split(",")]
        settings = [{**base, p: (float(v) if p == "attackers" else v)} for v in vals]; sweep = {"param": p, "values": vals}
    for s in settings:
        check(s)
    assert 2 <= a.networks <= 48, "networks: 2 to 48 per setting"
    if not os.path.exists(CACHE):
        sys.exit("run ./run_demo.sh --prepare once first")
    seeds = list(range(a.seed, a.seed + a.networks)) if a.seed else fresh_seeds(a.networks)
    assert all(5001 <= x <= 5999 for x in seeds), "demonstration seeds are 5001-5999"
    stamp = datetime.datetime.now().strftime("%Y-%m-%d_%H%M%S")
    name = f"{stamp}_{label(base) if not sweep else 'sweep_' + sweep['param'] + '_' + '-'.join(f'{v:g}' for v in sweep['values'])}"
    out = f"{RESULTS}/{name}"; os.makedirs(f"{out}/figures")
    params = {**{k: getattr(a, k) for k in ("nodes", "attackers", "drop", "speed", "attack", "noise", "sources", "rate", "liars",
                                            "networks", "sweep", "video")},
              "seeds": seeds, "settings": settings, "commands": [], "started": stamp}
    say(f"UASN pipeline: {len(settings)} setting(s) x {len(seeds)} networks (seeds {seeds[0]}-{seeds[-1]}); results -> {out}")
    for s in settings:
        print(f"      {describe(s)}")

    jobs = []
    for s in settings:
        for x in seeds:
            rd = f"{RUNS}/{label(s)}/run_{x}"
            params["commands"].append(f"{os.path.basename(sim_script(s))} {rd} --run={x} --routing=trustq --priorityScale=0{sim_args(s)}")
            if not os.path.exists(f"{RUNS}/{label(s)}/O1_{label(s)}_run_{x}.csv"):
                assert not os.path.exists(rd), f"{rd} exists but has no observer table; remove it or use other seeds"
                jobs.append((s, x, rd))
    if jobs:
        disk_check(len(jobs), max(s["nodes"] for s in settings))
        say(f"[1/5] Simulating {len(jobs)} fresh networks with ns-3.41 + Aqua-Sim-NG ({min(len(jobs), 12)} at a time) ...")
        simulate(jobs, 12 if max(s["nodes"] for s in settings) <= 150 else 8)
    else:
        say("[1/5] All networks of this run were simulated before: using their stored outputs")

    say("[2/5] Every passive observer records what it overheard (from its own log; no ground truth used) ...")
    Q, tau, _, init = pickle.load(open(CACHE, "rb"))
    nets = {}
    with Pool(6) as pool:
        for s in settings:
            nets[label(s)] = pool.map(prepare_net, [(label(s), x) for x in seeds])
    say("[3/5] Scoring every node: CCMF v7 and the adapted published methods (validation 9's frozen code and values) ...")
    ch = FM.channel(base["noise"]); scored = {}
    with Pool(6) as pool:
        for s in settings:
            scored[label(s)] = pool.map(score_net, [(n, a.liars, ch) for n in nets[label(s)]])
    fv4._init(*init)
    compress([f"{RUNS}/{label(s)}/run_{x}" for s in settings for x in seeds[1:]])     # first network of each setting stays as is

    res, curves, lines, picks, ths = [], [], [], [], []
    allnets = [n for s in settings for n in nets[label(s)]]
    say(f"[4/5] Ground truth revealed (only now): {sum(len(n['mal']) for n in allnets)} insiders in {len(allnets)} networks, "
        f"{sum(len(n['active']) for n in allnets)} of them actually dropped packets\n")
    for s in settings:
        L = label(s); nn = nets[L]
        nact = sum(len(n["active"]) for n in nn)
        pk = choose(nn, scored[L], a.liars); th = {m: FM.THRESHOLDS[ch][pk[m][0]] for m, _ in METHODS}
        r, c = measures(nn, scored[L], pk, th); res.append(r); curves.append(c); picks.append(pk); ths.append(th)
        T = table(r, s, a.liars, len(nn)); lines += T + [""]
        print(B + T[0] + Z); print(T[1])
        for k, row in enumerate(T[2:]):
            print((G if k == 0 else "") + row + Z)
        if nact == 0:
            print(f"{Y}No insider dropped a packet in these networks, so AUC and detection are undefined; false alarms still count.{Z}")
        print()
    for e in explain():
        print(e)
    s0, n0 = settings[0], nets[label(settings[0])][0]
    R0 = as_shown(scored[label(s0)][0][0], picks[0])                   # node -> {method: score}, each as it is shown
    act, mal = set(n0["active"]), set(n0["mal"])
    rank = sorted(((v.get(LEAD), x) for x, v in R0.items() if v.get(LEAD) is not None), reverse=True)
    top = [f"Network {seeds[0]} ({describe(s0)}): most suspicious nodes according to CCMF v7"]
    for i, (sc, x) in enumerate(rank[:10], 1):
        truth = "dropper" if x in act else ("insider, did not drop" if x in mal else "honest")
        top.append(f"  {i:2d}. node {x:3d}  score {sc:6.2f}  {'FLAGGED' if sc > ths[0][LEAD] else '       '}  -> {truth}")
    print("\n" + B + top[0] + Z); print("\n".join(top[1:]))
    vc = validated_cond(s0) if not sweep else None
    if vc:
        validated9(vc, a.liars)
    else:
        print(f"\n{D}No validation was run with exactly this setting; the report's comparison across settings (100 networks per point)"
              f"\nvaried the share of insiders, the drop probability, the speed and the number of nodes one at a time.{Z}")

    say("\n[5/5] Graphs of this run" + (" and the November explanatory video" if a.video != "none" else "") + " ...")
    R = {"params": params, "lead": LEAD, "methods_meta": FM.METHODS, "channel": ch,
         "frozen": {"thresholds": ths[0], "tie_weights": {m: 0.0 for m, _ in METHODS}, "bootstrap": [B_BOOT, BOOT_SEED],
                    "source": f"validation 9 (osf.io/wuqbz): every method's threshold flags 5% of the honest nodes of 40 clean "
                              f"networks of the {'noisy' if ch == 'NOISE' else 'standard'} channel"},
         "sweep": sweep,
         "settings": [{"label": label(s), "setting": s, "description": describe(s), "networks": len(seeds), "seeds": seeds,
                       "insiders": sum(len(n["mal"]) for n in nets[label(s)]), "droppers": sum(len(n["active"]) for n in nets[label(s)]),
                       "methods": r, "roc": c, "thresholds": th, "credibility": [cr for _, cr in scored[label(s)]]}
                      for s, r, c, th in zip(settings, res, curves, ths)]}
    json.dump(R, open(f"{out}/results.json", "w"), indent=1)
    nan = lambda v: None if v is None or not np.isfinite(v) else round(float(v), 6)                     # noqa: E731
    json.dump({"methods": [m for m, _ in METHODS], "lead": LEAD, "settings": [{"label": label(s), "networks": [
        {"seed": x, "insiders": sorted(int(i) for i in n["mal"]), "droppers": sorted(int(i) for i in n["active"]),
         "universe": sorted(int(i) for i in n["universe"]), "discredited": cr["discredited"],
         "scores": {m: {str(i): nan(v.get(m)) for i, v in as_shown(Sn, pk).items()} for m, _ in METHODS}}
        for x, n, (Sn, cr) in zip(seeds, nets[label(s)], scored[label(s)])]} for s, pk in zip(settings, picks)]},
              open(f"{out}/scores.json", "w"))
    open(f"{out}/summary.txt", "w").write("\n".join(lines + [e.replace(D, "").replace(Z, "") for e in explain()] + [""] + top) + "\n")
    import plots
    figs = plots.all_figures(R, f"{out}/figures")
    run_demo.figure(n0, {x: {"v4": v[LEAD]} for x, v in R0.items() if LEAD in v}, {"v4": ths[0][LEAD]},   # the map shows CCMF v7
                    f"{RUNS}/{label(s0)}/run_{seeds[0]}", seeds[0], label(s0), a.liars, f"{out}/figures/fig_map.png")
    figs.append(f"{out}/figures/fig_map.png")
    print("      graphs: " + ", ".join(os.path.basename(f) for f in figs if f.endswith(".png")))
    if True:                                                             # the configuration is written even without a video
        f = f"{out}/figures"
        shown = [f"{f}/fig_sweep_panels.png"] if sweep else [f"{f}/fig_overview.png"]
        r0 = res[0]
        cfg = {"seed": seeds[0], "cond": label(s0), "part": PART, "rd": f"{RUNS}/{label(s0)}/run_{seeds[0]}",
               "tab": f"{RUNS}/{label(s0)}/O1_{label(s0)}_run_{seeds[0]}.csv", "work": f"{out}/video_work",
               "out": f"{out}/simulation_video.mp4", "quality": a.video, "setting": s0, "description": describe(s0),
               "networks": len(seeds), "liars": a.liars, "figures": shown, "sweep": sweep,
               "run_lines": [f"{name}: AUC {f3(r0[m]['AUC'])}, caught {run_demo.count(r0[m]['caught'])} of {r0[m]['active']}, "
                             f"false alarms {run_demo.count(r0[m]['false_alarms'])} of {r0[m]['honest']}" for m, name in METHODS]}
        json.dump(cfg, open(f"{out}/video_config.json", "w"), indent=1)
    if a.video != "none":
        print(f"{D}      the video explains CCMF v4, the method of the November review; the numbers above are CCMF v7's{Z}")
        v0 = time.time()
        subprocess.run([sys.executable, "-B", f"{HERE}/video.py", "all", f"{out}/video_config.json"], check=True,
                       env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        print(f"      video: {out}/simulation_video.mp4 ({time.time() - v0:.0f} s to prepare and render)")
    print(f"\n{B}Results folder:{Z} {out}\nTotal time: {time.time() - t_start:.0f} s")
    if a.open:
        subprocess.run(f'explorer.exe "$(wslpath -w "{out}")"', shell=True)
    if a.vscode:                                                         # VS Code's own terminal provides the code command
        main_fig = f"{out}/figures/fig_sweep_panels.png" if sweep else f"{out}/figures/fig_overview.png"
        if shutil.which("code"):
            subprocess.run(["code", "-r", f"{out}/summary.txt", main_fig, f"{out}/figures/fig_map.png"])
            print("      opened in VS Code: summary.txt and the graphs (the live dashboard also shows this run)")


if __name__ == "__main__":
    main()
