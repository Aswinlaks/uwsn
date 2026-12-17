#!/usr/bin/env python3
"""Animation data of the first network of a pipeline run, for the live dashboard (web/app.js draws it).

Everything is read from that network's own outputs, with the readers of the run's video (pipeline/video.py):
  - node positions: the mobility log (1 s), kept every 10 s here (the dashboard interpolates);
  - forwarding decisions: [DECISION] lines (ORIGIN, FWD, SUPPRESS, DROP, SINK) with node, packet, upstream and time;
  - receptions: [RXHDR] lines; undecodable receptions (collisions): [PHYEVAL] res=UNDEC lines;
  - the passive observers' records: the O1 table (MATCH / SILENT), with each observer's own collision flag.
CCMF's score of every node is recomputed from the evidence available at 300, 600, ..., 3000 s (frozen values, the run's
own observer behaviour), so the dashboard can show suspicion building up: CCMF v7 with validation 9's frozen code and
values for runs of the final methods (17 Dec on; the ten time points in parallel), CCMF v4 for earlier runs. The final
scores of the methods are the run's own (scores.json, written by pipeline.py), or recomputed for runs made before that
file existed.
Ground truth (insiders, actual droppers) is stored separately and is shown only when the dashboard reveals it.

  python3 anim_export.py <results folder>        -> <results folder>/anim.json
  python3 anim_export.py <results folder> <k>    a run that varied one setting: the first network of its value number k
                                                 (0, 1, ...) -> anim_s<k>.json (k = 0 -> anim.json)"""
import csv, gzip, json, os, pickle, sys, time
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.dirname(HERE); PIPE = f"{DEMO}/pipeline"
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
sys.path.insert(0, f"{MD}/code"); sys.path.insert(0, DEMO); sys.path.insert(0, PIPE); sys.dont_write_bytecode = True
import video as V                                                          # noqa: E402  (the video's log readers)

LIE = {"none": "truthful", "worst": "worst_G", "camo": "camo_G", "vouch": "vouch_G"}
METHODS = ["v4", "g_CA_n2_k1", "DONEGA_n1", "WATCHDOG"]
ACT = {"ORIGIN": 0, "FWD": 1, "SUPPRESS": 2, "DROP": 3, "SINK": 4, "INELIG": 5, "OUTPIPE": 6, "NOHASH": 7, "MAXNBR": 8}
# ORIGIN: the source sends a new packet; FWD: relays it when its hold timer expires; DROP: an insider drops a packet it
# would have relayed; SINK: the sink receives it; SUPPRESS: stands down, it heard better-placed nodes relay it; INELIG:
# stands down, not placed well enough relative to the sender; OUTPIPE: heard it but is outside the routing pipe.
CHECK_T = tuple(range(300, 3001, 300))
DT_POS = 10
PART_T = "PLIV"                                                             # prefix of the temporary time-cut extractions


def opener(path):
    """a log that the pipeline may have gzip-compressed."""
    if os.path.exists(path):
        return open(path, errors="replace")
    if os.path.exists(path + ".gz"):
        return gzip.open(path + ".gz", "rt", errors="replace")
    raise FileNotFoundError(path)


def anim_file(out, k=0):
    return f"{out}/anim.json" if k == 0 else f"{out}/anim_s{k}.json"


def setting_config(out, k=0):
    """the configuration of the network to animate. video_config.json (written by pipeline.py) describes the first network
    of the run's first setting; for value number k of a varied setting it is the same seed in that setting's folder (the
    pipeline keeps the first network of every setting uncompressed)."""
    c = json.load(open(f"{out}/video_config.json"))
    if k == 0:
        return c
    S = json.load(open(f"{out}/results.json"))["settings"][k]
    assert S["seeds"][0] == c["seed"], "the settings of a run share their seeds"
    runs, L = os.path.dirname(os.path.dirname(c["rd"])), S["label"]
    return {**c, "cond": L, "rd": f"{runs}/{L}/run_{c['seed']}", "tab": f"{runs}/{L}/O1_{L}_run_{c['seed']}.csv",
            "setting": S["setting"], "description": S["description"]}


def available(out, k=0):
    """'ready', 'possible' (raw logs of the first network still exist) or the reason it is not possible."""
    if os.path.exists(anim_file(out, k)):
        return "ready"
    if not os.path.exists(f"{out}/video_config.json"):
        return "this run has no record of its first network"
    try:
        c = setting_config(out, k)
    except (IndexError, KeyError, OSError, ValueError, AssertionError):
        return "this run has no such setting"
    rd, seed = c["rd"], c["seed"]
    need = [f"{rd}/stderr.log", f"{rd}/v1_{seed}_mobility.csv", f"{rd}/v1_{seed}_meta.csv", c["tab"]]
    missing = [f for f in need if not (os.path.exists(f) or os.path.exists(f + ".gz"))]
    return "possible" if not missing else "the raw logs of its first network were removed in the 22 Nov clean-up"


def r3(v):
    return None if v is None or not np.isfinite(v) else round(float(v), 4)


def main(out, si=0):
    """si: value number of a varied setting (0 otherwise). Not called k: main uses k for packet keys below."""
    t_start = time.time()
    work = f"{out}/anim_work_{si}"; os.makedirs(work, exist_ok=True)
    cfg_path = f"{out}/video_config.json"
    if si:                                                                  # value number si of a varied setting
        cfg_path = f"{work}/video_config.json"
        with open(cfg_path, "w") as f:
            json.dump(setting_config(out, si), f, indent=1)
    V.configure(cfg_path); cfg = V.CFG
    import md, md4, fv4, ffig                                               # noqa: F401  (ffig: CCMF + adapted methods)
    Q, tau, _, init = pickle.load(open(f"{DEMO}/cache_setup.pkl", "rb")); fv4._init(*init)
    F = json.load(open(f"{MD}/FIGSTUDY_FROZEN.json")); TH, PI = F["thresholds"], F["tie_weights"]

    P = V.load_positions(); mt = V.meta(); dec, rx, und = V.parse_log()
    N = P.shape[1] - 1
    net = pickle.load(open(f"{md.EXT}/{V.PART}_{V.COND}_{V.SEED}.pkl", "rb"))
    net["dt"] = np.load(f"{MD}/out/ext_dt/{V.PART}_{V.COND}_{V.SEED}.npy")
    assert sorted(net["mal"]) == sorted(mt["mal"]), "address mapping"
    lie = LIE[cfg["liars"]] if net["mal"] else "truthful"                   # without insiders nobody can lie

    rows = []
    for r in csv.DictReader(opener(V.TAB)):
        if r["out"] != "OTHER-UP":
            rows.append({"o": int(r["o"]), "x": int(r["x"]), "s": int(r["s"]), "p": int(r["p"]), "t0": float(r["t0"]), "out": r["out"]})
    assert len(rows) == len(net["y"]) and all(rows[i]["o"] == net["o"][i] and rows[i]["x"] == net["x"][i] for i in range(len(rows)))
    for i, r in enumerate(rows):
        r["bad"] = bool(net["bad"][i])

    # packets: one entry per (source, packet number), in order of their first event
    first = {}
    for d in dec:
        k = (d[1], d[2])
        first[k] = min(first.get(k, d[5]), d[5])
    keys = sorted(first, key=lambda k: first[k]); pid = {k: i for i, k in enumerate(keys)}
    fate = [0] * len(keys); t_end = [None] * len(keys)
    for d in sorted(dec, key=lambda d: d[5]):
        i = pid[(d[1], d[2])]
        if d[4] == "SINK" and fate[i] != 1:
            fate[i], t_end[i] = 1, d[5]
        elif d[4] == "DROP" and fate[i] == 0:
            fate[i], t_end[i] = 2, d[5]
    decs = sorted(dec, key=lambda d: d[5])
    rxs = sorted((r for r in rx if (r[2], r[3]) in pid), key=lambda r: r[4])
    unds = sorted(und, key=lambda u: u[1])
    obs = sorted(rows, key=lambda r: r["t0"])

    # scores: the run's own final scores if the pipeline stored them, else recomputed the same way
    final, methods, lead, TH0, PI0, lead_lie, ch, disc = None, METHODS, "v4", TH, PI, None, None, []
    sp = f"{out}/scores.json"
    if os.path.exists(sp):
        S = json.load(open(sp)); n0 = S["settings"][si]["networks"][0]
        if n0["seed"] == V.SEED:
            methods, lead, disc = S.get("methods", METHODS), S.get("lead", "v4"), n0.get("discredited", [])
            final = {m: {int(k): v for k, v in n0["scores"][m].items()} for m in methods}
    if lead != "v4":                       # a run of the final methods: thresholds and CCMF v7's placement from results.json
        RJ = json.load(open(f"{out}/results.json")); MS = RJ["settings"][si]["methods"]
        TH0 = {m: MS[m]["threshold"] for m in methods}; PI0 = {m: 0.0 for m in methods}
        lead_lie, ch = MS[lead]["placement"], RJ["channel"]
    if final is None:
        R = ffig.job((net, V.PART, lie, Q, tau))
        final = {m: {int(x): r3(v.get(m)) for x, v in R.items()} for m in METHODS}

    # CCMF's view as the evidence builds up (what the observers had recorded by time T)
    evol, made = {}, []
    md._init()
    stale = [f"{md.EXT}/{PART_T}_{V.COND}T{T}_{V.SEED}.pkl" for T in CHECK_T] + \
            [f"{MD}/out/ext_dt/{PART_T}_{V.COND}T{T}_{V.SEED}.npy" for T in CHECK_T] + _sp_files(md4, PART_T, V.COND, V.SEED)
    for f in stale:                                                         # the extractors reuse existing files
        if os.path.exists(f):
            os.remove(f)
    if lead == "v4":                                                         # a run made before 17 Dec: CCMF v4
        for T in CHECK_T:
            _, _, mk = cut(work, T); made += mk
            n2 = pickle.load(open(mk[0], "rb")); n2["dt"] = np.load(mk[1])
            R2 = ffig.job((n2, PART_T, lie, Q, tau))
            evol[T] = {int(x): r3(v.get("v4")) for x, v in R2.items()}
    else:                                                                    # CCMF v7, the ten time points in parallel
        from multiprocessing import Pool
        with Pool(5) as pool:
            for T, ev, mk in pool.map(_cut_v7, [(work, T, cfg["liars"], ch, lead, lead_lie) for T in CHECK_T]):
                evol[T] = ev; made += mk
    for f in made + [p for p in _sp_files(md4, PART_T, V.COND, V.SEED)]:   # temporary files of this script only
        if os.path.exists(f):
            os.remove(f)
    for T in CHECK_T:
        os.remove(f"{work}/O1_T{T}.csv")
    if si:
        os.remove(cfg_path)                                                 # the temporary copy, never the run's own file
    os.rmdir(work)

    # the examples the video uses (first delivered packet with >= 2 honest relays, first packet lost to a drop, ...)
    mal = set(mt["mal"])
    ex = V.pick_examples(dec, rx, und, mal, P); col = V.pick_collision(dec, und, rows, mal)
    examples = {}
    if "deliver" in ex:
        e = ex["deliver"]; examples["deliver"] = {"pkt": pid[e["key"]], "chain": [d[0] for d in e["chain"]] + [e["sink"][0]]}
    if "drop" in ex:
        e = ex["drop"]; examples["drop"] = {"pkt": pid[e["key"]], "chain": [d[0] for d in e["chain"]] + [e["drop"][0]],
                                            "dropper": e["drop"][0]}
    if col:
        r = col["row"]; examples["collision"] = {"o": r["o"], "x": r["x"], "pkt": pid.get((r["s"], r["p"])),
                                                 "t_fwd": round(col["t_fwd"], 3), "t_rx": round(col["t_rx"], 3),
                                                 "interferers": col["interferers"]}

    ms = lambda t: int(round(t * 1000))                                     # noqa: E731
    pos = np.rint(P[::DT_POS, 1:, :]).astype(int)                            # frame k = t (10 k + 0.5) s, addresses 1..N
    A = {
        "version": 1, "seed": V.SEED, "cond": V.COND, "description": cfg["description"], "liars": cfg["liars"],
        "networks": cfg["networks"], "setting": cfg["setting"], "setting_index": si, "sweep": cfg.get("sweep"),
        "area": [3000, 3000, 2500], "range": V.RANGE, "pipe": V.PIPE_W, "sound": V.C_SOUND, "sink": V.SINK, "n": N,
        "T": int(P.shape[0]), "dt_pos": DT_POS, "pos": pos.reshape(pos.shape[0], -1).tolist(),
        "sources": sorted(mt["sources"]), "drop_probability": mt["drop"],
        "packets": {"src": [k[0] for k in keys], "pk": [k[1] for k in keys], "t0": [ms(first[k]) for k in keys], "fate": fate,
                    "t_end": [None if t is None else ms(t) for t in t_end]},
        "dec": {"t": [ms(d[5]) for d in decs], "node": [d[0] for d in decs], "pkt": [pid[(d[1], d[2])] for d in decs],
                "up": [d[3] for d in decs], "act": [ACT[d[4]] for d in decs]},
        "rx": {"t": [ms(r[4]) for r in rxs], "node": [r[0] for r in rxs], "tx": [r[1] for r in rxs], "pkt": [pid[(r[2], r[3])] for r in rxs]},
        "und": {"t": [ms(u[1]) for u in unds], "node": [u[0] for u in unds], "tx": [u[2] for u in unds]},
        "obs": {"t": [ms(r["t0"]) for r in obs], "o": [r["o"] for r in obs], "x": [r["x"] for r in obs],
                "pkt": [pid.get((r["s"], r["p"]), -1) for r in obs], "out": [0 if r["out"] == "MATCH" else 1 for r in obs],
                "bad": [1 if r["bad"] else 0 for r in obs]},
        "lead": lead, "evol": {"T": list(CHECK_T), lead: [evol[T] for T in CHECK_T]}, "discredited": disc,
        "final": final, "methods": methods, "threshold": {m: TH0[m] for m in methods}, "tie_weight": {m: PI0[m] for m in methods},
        "universe": sorted(int(x) for x in net["universe"]),
        "truth": {"insiders": sorted(int(x) for x in net["mal"]), "droppers": sorted(int(x) for x in net["active"])},
        "examples": examples,
        "counts": {"packets": len(keys), "delivered": fate.count(1), "lost_to_drop": fate.count(2),
                   "decisions": len(decs), "drops": sum(1 for d in decs if d[4] == "DROP"),
                   "receptions": len(rxs), "collisions": len(unds), "records": len(obs),
                   "app_packets_sent": int(next(csv.DictReader(open(f"{V.RD}/v1_{V.SEED}_meta.csv")))["app_packets_sent"])},
        "made": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    tmp = anim_file(out, si) + ".part"
    with open(tmp, "w") as f:
        json.dump(A, f, separators=(",", ":"))
    os.replace(tmp, anim_file(out, si))
    print(f"      animation data: network {V.SEED}, {len(keys)} packets, {len(decs)} decisions, {len(obs)} observer records, "
          f"{len(unds)} collisions ({os.path.getsize(anim_file(out, si)) / 1e6:.1f} MB, {time.time() - t_start:.0f} s)")


def cut(work, T):
    """the observers' records made by time T, extracted like a whole network (PLIV_ files; main removes them)."""
    import md, md4
    tab = f"{work}/O1_T{T}.csv"
    with opener(V.TAB) as fi, open(tab, "w") as fo:
        hd = fi.readline(); fo.write(hd); it = hd.strip().split(",").index("t0")
        for line in fi:
            if float(line.split(",")[it]) <= T:
                fo.write(line)
    cond = f"{V.COND}T{T}"; job = (cond, V.SEED, V.RD, tab, PART_T)
    md.extract_one(job); md.extract_dt_one(job); md4.extract_sp_one(job)
    return tab, cond, [f"{md.EXT}/{PART_T}_{cond}_{V.SEED}.pkl", f"{MD}/out/ext_dt/{PART_T}_{cond}_{V.SEED}.npy"]


def _cut_v7(args):
    """CCMF v7's node scores from the records made by time T (a run of the final methods; runs in a worker process)."""
    work, T, liars, ch, lead, lie = args
    import md, md4, final_methods as FM
    md._init()
    _, _, mk = cut(work, T)
    n2 = pickle.load(open(mk[0], "rb")); n2["dt"] = np.load(mk[1])
    S, _ = FM.score(n2, md4.load_sp(n2, PART_T), liars, ch)
    return T, {int(x): r3(v) for x, v in (S[lie] if lie in S else S["truthful"])[lead].items()}, mk


def _sp_files(md4, part, cond, seed):
    """the time-cut files md4.extract_sp_one wrote (its folder is read from md4, so nothing else is touched)."""
    base = getattr(md4, "SP", None) or getattr(md4, "EXT_SP", None)
    if not base:
        return []
    return [f"{base}/{part}_{cond}T{T}_{seed}.npz" for T in CHECK_T]


if __name__ == "__main__":
    main(os.path.abspath(sys.argv[1]), int(sys.argv[2]) if len(sys.argv) > 2 else 0)
