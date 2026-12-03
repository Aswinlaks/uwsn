#!/usr/bin/env python3
"""Simulation video of one network of a pipeline run, rendered from that run's own outputs. Adapted from
../../video/make_video.py (which made the project's video of network 5008): same scenes and drawing, but every number,
example and setting is read from the run named in the configuration file that pipeline.py writes.

Every event shown is read from the network's own outputs: node positions (mobility log, 1 s), forwarding decisions
([DECISION] lines: ORIGIN, FWD, SUPPRESS, DROP, SINK), receptions and collisions ([RXHDR], [PHYEVAL] res=UNDEC) and the
passive observers' records (O1 table). Scores come from the frozen methods (CCMF v4 and the adapted comparators of the
comparison study, code/ffig.py) with the frozen thresholds. Node ids are the logs' addresses (mobility row id + 1).

  python3 video.py all <video_config.json>          # data + scores, frames (parallel), mp4
  python3 video.py still <video_config.json> <s>    # one frame at video second s (layout check)"""
import bisect, collections as C, csv, json, math, os, pickle, re, shutil, subprocess, sys, time
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
FR = os.path.abspath(os.path.join(HERE, "..", ".."))
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
sys.path.insert(0, f"{MD}/code"); sys.dont_write_bytecode = True
SINK = 1; PIPE_W = 400.0; RANGE = 1000.0; C_SOUND = 1500.0
CHECK_T = tuple(range(300, 3001, 300))
CFG = {}; SEED = COND = PART = RD = TAB = WORK = OUT = None; FPS, W_PX, H_PX, DPI = 12, 1280, 720, 80


def configure(path):
    """set the run this video shows; quick = 1280x720 at 12 frames/s, full = 1920x1080 at 24 frames/s (same layout)."""
    global CFG, SEED, COND, PART, RD, TAB, WORK, OUT, FPS, W_PX, H_PX, DPI
    CFG = json.load(open(path)); SEED, COND, PART = CFG["seed"], CFG["cond"], CFG["part"]
    RD, TAB, WORK, OUT = CFG["rd"], CFG["tab"], CFG["work"], CFG["out"]
    FPS, W_PX, H_PX, DPI = (24, 1920, 1080, 120) if CFG["quality"] == "full" else (12, 1280, 720, 80)


def card(fig, title, text):
    """a scene whose example does not occur in this network (e.g. no insider dropped a packet)."""
    fig.text(0.5, 0.60, title, fontsize=24, ha="center", color=INK, fontweight="bold")
    fig.text(0.5, 0.48, text, fontsize=16, ha="center", color=INK2, va="top")
NAMES = {"v4": "CCMF (proposed)", "g_CA_n2_k1": "Signori et al.", "DONEGA_n1": "Donegà et al.", "EAQTE": "EAQTE",
         "WATCHDOG": "Watchdog (Marti et al.)"}
INK, INK2, MUTED, GRID = "#0b0b0b", "#3a3a37", "#8a8983", "#e1e0d9"
BLUE, RED, GREEN, AMBER, GREY, TEAL = "#2a78d6", "#d03b3b", "#1baf7a", "#e8a33d", "#b9b8b0", "#13857a"


# ====================================================================== data preparation
def parse_log():
    dec, rx, und = [], [], []
    pd = re.compile(r"^\[DECISION\] node=(\d+) src=(\d+) pk=(\d+) up=(\d+) act=(\w*) n=\d+ t=([\d.e+-]+)")
    pr = re.compile(r"^\[RXHDR\] node=(\d+) tx=(\d+) src=(\d+) pk=(\d+) .* t=([\d.e+-]+)")
    pu = re.compile(r"^\[PHYEVAL\] node=(\d+) t=([\d.e+-]+) res=UNDEC tx=(\d+)")
    with open(f"{RD}/stderr.log", errors="replace") as f:
        for line in f:
            if line.startswith("[DECISION]"):
                m = pd.match(line)
                if m and m.group(5):
                    dec.append((int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), m.group(5), float(m.group(6))))
            elif line.startswith("[RXHDR]"):
                m = pr.match(line)
                if m:
                    rx.append((int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)), float(m.group(5))))
            elif line.startswith("[PHYEVAL]") and "res=UNDEC" in line:
                m = pu.match(line)
                if m:
                    und.append((int(m.group(1)), float(m.group(2)), int(m.group(3))))
    return dec, rx, und


def load_positions():
    a = np.loadtxt(f"{RD}/v1_{SEED}_mobility.csv", delimiter=",", skiprows=1, usecols=(0, 1, 2, 3, 4))
    T = int(a[:, 0].max() + 0.5); N = int(a[:, 1].max()) + 1
    P = np.zeros((T, N + 1, 3))                                         # P[k, address] = position at t = k + 0.5
    P[(a[:, 0] - 0.5).astype(int), a[:, 1].astype(int) + 1] = a[:, 2:5]
    return P


def meta():
    m = list(csv.reader(open(f"{RD}/v1_{SEED}_meta.csv"))); m = dict(zip(m[0], m[1]))
    return {"sources": [int(v) + 1 for v in m["sources"].split()], "mal": [int(v) + 1 for v in m["malicious_nodes"].split()],
            "drop": float(m["drop_probability"]), "n": None}


def chain(dec_pk, last):
    """transmitters from the source to `last`, following the upstream field of the FWD decisions."""
    fw = {d[0]: d for d in dec_pk if d[4] in ("FWD", "ORIGIN")}
    out, cur, guard = [], last, 0
    while cur in fw and guard < 20:
        out.append(fw[cur]); guard += 1
        if fw[cur][4] == "ORIGIN":
            break
        cur = fw[cur][3]
    return out[::-1]


def pick_examples(dec, rx, und, mal, P):
    by = C.defaultdict(list)
    for d in dec:
        by[(d[1], d[2])].append(d)
    rxby = C.defaultdict(list)
    for r in rx:
        rxby[(r[1], r[2], r[3])].append(r)                               # (tx, src, pk) -> receptions
    ex = {}
    for key in sorted(by, key=lambda k: min(d[5] for d in by[k])):      # first delivered packet with >= 2 relays, all honest
        ds = by[key]; sink = [d for d in ds if d[4] == "SINK"]
        if not sink or min(d[5] for d in ds) < 300:
            continue
        ch = chain(ds, sink[0][3])
        if ch and ch[0][4] == "ORIGIN" and len(ch) >= 3 and not any(d[0] in mal for d in ch):
            ex["deliver"] = {"key": key, "chain": ch, "sink": sink[0], "dec": ds}; break
    for key in sorted(by, key=lambda k: min(d[5] for d in by[k])):      # first packet after 300 s lost to an insider's drop
        ds = by[key]; dr = [d for d in ds if d[4] == "DROP"]
        if not dr or any(d[4] == "SINK" for d in ds) or min(d[5] for d in ds) < 300:
            continue
        ch = chain(ds, dr[0][3])
        if ch and ch[0][4] == "ORIGIN":
            ex["drop"] = {"key": key, "chain": ch, "drop": dr[0], "dec": ds}; break
    ex["rxby"] = rxby
    return ex


def pick_collision(dec, und, rows, mal):
    """first O1 row after 300 s where an honest node really forwarded but the observer's reception was a collision."""
    fwd = {(d[0], d[1], d[2]): d[5] for d in dec if d[4] == "FWD"}
    uo = C.defaultdict(list)
    for o, t, tx in und:
        uo[o].append((t, tx))
    for r in rows:
        if r["out"] != "SILENT" or not r["bad"] or r["x"] in mal or r["t0"] < 300:
            continue
        tf = fwd.get((r["x"], r["s"], r["p"]))
        if tf is None:
            continue
        hits = [(t, tx) for t, tx in uo[r["o"]] if tf <= t <= tf + 3.0]
        mine = [h for h in hits if h[1] == r["x"]]
        if not mine:
            continue
        others = sorted({tx for t, tx in uo[r["o"]] if abs(t - mine[0][0]) < 0.2 and tx != r["x"]})
        return {"row": r, "t_fwd": tf, "t_rx": mine[0][0], "interferers": others}
    return None


def scores(net, part, lie, Q, tau):
    import ffig
    return ffig.job((net, part, lie, Q, tau))


def prepare():
    import md, md3, md4, md5, fv4, ffig
    os.makedirs(WORK, exist_ok=True)
    Q, tau, TH, init = pickle.load(open(f"{FR}/demo/cache_setup.pkl", "rb"))
    fv4._init(*init)
    F = json.load(open(f"{MD}/FIGSTUDY_FROZEN.json")); TH, PI = F["thresholds"], F["tie_weights"]
    P = load_positions(); mt = meta(); dec, rx, und = parse_log(); mt["n"] = P.shape[1] - 1
    net = pickle.load(open(f"{md.EXT}/{PART}_{COND}_{SEED}.pkl", "rb"))
    net["dt"] = np.load(f"{MD}/out/ext_dt/{PART}_{COND}_{SEED}.npy")
    assert sorted(net["mal"]) == sorted(mt["mal"]), "address mapping"
    rows = []
    for r in csv.DictReader(open(TAB)):
        if r["out"] != "OTHER-UP":
            rows.append({"o": int(r["o"]), "x": int(r["x"]), "s": int(r["s"]), "p": int(r["p"]), "t0": float(r["t0"]), "out": r["out"]})
    assert len(rows) == len(net["y"]) and all(rows[i]["o"] == net["o"][i] and rows[i]["x"] == net["x"][i] for i in range(len(rows)))
    for i, r in enumerate(rows):
        r["bad"] = bool(net["bad"][i])
    ex = pick_examples(dec, rx, und, set(mt["mal"]), P); ex["collision"] = pick_collision(dec, und, rows, set(mt["mal"]))
    S = {lie: scores(net, PART, lie, Q, tau) for lie in (("truthful", "worst_G", "worst_B") if net["mal"] else ("truthful",))}
    aside = {lie: sorted(md5.set_aside(*md3.pair_level(net, lie, Q))) for lie in (("truthful", "worst_G") if net["mal"] else ("truthful",))}
    for lie in ("worst_G", "worst_B"):                                   # no insiders: nobody can lie, the records are the truthful ones
        S.setdefault(lie, S["truthful"]); aside.setdefault(lie, aside["truthful"])
    evol = {}
    md._init()
    for T in CHECK_T:                                                    # evidence up to time T (illustration of build-up)
        tab = f"{WORK}/O1_T{T}.csv"
        with open(TAB) as fi, open(tab, "w") as fo:
            hd = fi.readline(); fo.write(hd); it = hd.strip().split(",").index("t0")
            for line in fi:
                if float(line.split(",")[it]) <= T:
                    fo.write(line)
        job = (f"{COND}T{T}", SEED, RD, tab, "PVID")
        md.extract_one(job); md.extract_dt_one(job); md4.extract_sp_one(job)
        n2 = pickle.load(open(f"{md.EXT}/PVID_{COND}T{T}_{SEED}.pkl", "rb")); n2["dt"] = np.load(f"{MD}/out/ext_dt/PVID_{COND}T{T}_{SEED}.npy")
        evol[T] = {x: v.get("v4") for x, v in scores(n2, "PVID", "truthful", Q, tau).items()}
    acts = C.Counter(d[4] for d in dec)
    data = {"P": P, "meta": mt, "dec": dec, "und": und, "rows": rows, "ex": {k: v for k, v in ex.items() if k != "rxby"},
            "rx_deliver": {}, "rx_drop": {}, "scores": S, "aside": aside, "evol": evol, "TH": TH, "PI": PI,
            "active": sorted(net["active"]), "universe": sorted(net["universe"]), "acts": dict(acts)}
    for k in ("deliver", "drop"):
        for d in (ex[k]["chain"] if k in ex else []):
            data[f"rx_{k}"][d[0]] = ex["rxby"].get((d[0], ex[k]["key"][0], ex[k]["key"][1]), [])
    data["validated"] = validated_lines()
    pickle.dump(data, open(f"{WORK}/vdata.pkl", "wb"))
    print("      video examples:", {k: (v["key"] if v and "key" in v else ("observer row" if v else None)) for k, v in data["ex"].items()})


def validated_lines():
    """closing card, read from the locked validation results (md5 checked against their outputs manifests)."""
    import hashlib
    R = {}
    for v in ("val4", "val5"):
        rel = f"{v}/out/{v}_results.json"
        man = {l.split()[1]: l.split()[0] for l in open(f"{MD}/{v}/MANIFEST_{v.upper().replace('VAL', 'VALIDATION')}_OUTPUTS.md5") if l.strip()}
        assert hashlib.md5(open(f"{MD}/{rel}", "rb").read()).hexdigest() == man[rel], rel
        R[v] = json.load(open(f"{MD}/{rel}"))
    p4, p5 = R["val4"]["primary"], R["val5"]["primary"]
    cells = {k: v for k, v in p4.items() if v.get("holm_rejected") and v["margin"] == 0.0}
    cells.update({k: v for k, v in p5.items() if v.get("holm_rejected")})
    nets = sum(R["val4"]["networks"].values()) + sum(R["val5"]["networks"].values())
    tru = [v["delta"] for k, v in cells.items() if k.startswith("T|")]; wor = [v["delta"] for k, v in cells.items() if k.startswith("W|")]
    det = R["val4"]["detection_FA"]["S75|v4"]
    return [f"{len(cells)} of 22 combinations: CCMF ranks the droppers better than the best adapted published method",
            f"(validations 4 and 5: {nets:,} fresh simulated networks, one-sided tests with Holm correction)",
            f"Honest observers: +{min(tru):.3f} to +{max(tru):.3f} AUC;  worst-case lying insiders: +{min(wor):.3f} to +{max(wor):.3f} AUC",
            f"Standard attack, validation 4: {det['det_all'] * 100:.0f}% of droppers flagged at {det['FA'] * 100:.1f}% false alarms (frozen threshold)"]


def topk(R, act, uni, mal, m):
    """expected number of true droppers among the k = |active| most suspicious nodes (ties shared)."""
    k = len(act); v = sorted(((R.get(x, {}).get(m, -np.inf), x) for x in uni), reverse=True)
    vals = [s for s, _ in v]
    if k == 0 or not v:
        return 0.0
    cut = vals[k - 1]; above = [x for s, x in v if s > cut]; tie = [x for s, x in v if s == cut]
    return len([x for x in above if x in act]) + (k - len(above)) * len([x for x in tie if x in act]) / len(tie)


# ====================================================================== rendering
SCENES = [("title", 6), ("network", 12), ("deliver", 26), ("drop", 20), ("collision", 22), ("evidence", 26),
          ("ccmf", 30), ("liars", 20), ("result", 24), ("compare", 18), ("validated", 14)]
STARTS = np.cumsum([0] + [d for _, d in SCENES]); TOTAL = int(STARTS[-1])
D = None


def scene_at(t):
    i = int(np.searchsorted(STARTS, t, side="right") - 1); i = min(i, len(SCENES) - 1)
    return SCENES[i][0], t - STARTS[i], SCENES[i][1]


def pos(t):
    P = D["P"]; k = min(max(t - 0.5, 0.0), P.shape[0] - 1.001); i = int(k); f = k - i
    return P[i] * (1 - f) + P[min(i + 1, P.shape[0] - 1)] * f


def ease(u):
    u = min(max(u, 0.0), 1.0); return u * u * (3 - 2 * u)


def setup_fig():
    global Rectangle
    if f"{FR}/pylib" not in sys.path:                                    # matplotlib comes from the project's pylib
        sys.path.insert(0, f"{FR}/pylib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 13})
    fig = plt.figure(figsize=(W_PX / DPI, H_PX / DPI), dpi=DPI, facecolor="white")
    return fig, plt


def draw_frame(fig, t):
    fig.clf()
    name, u, dur = scene_at(t)
    {"title": f_title, "network": f_network, "deliver": f_deliver, "drop": f_drop, "collision": f_collision,
     "evidence": f_evidence, "ccmf": f_ccmf, "liars": f_liars, "result": f_result, "compare": f_compare,
     "validated": f_validated}[name](fig, u, dur, t)


def header(fig, step, title):
    fig.text(0.03, 0.955, step, fontsize=12, color=MUTED, ha="left", va="center")
    fig.text(0.03, 0.915, title, fontsize=22, color=INK, ha="left", va="center", fontweight="bold")


def caption(fig, text, u=1.0):
    a = ease(u * 4)
    fig.text(0.03, 0.045, text, fontsize=15, color=INK2, ha="left", va="center", alpha=a, wrap=True)


def ax3d(fig, t_video):
    ax = fig.add_axes([0.0, 0.09, 0.60, 0.80], projection="3d")
    ax.set_xlim(0, 3000); ax.set_ylim(0, 3000); ax.set_zlim(2500, 0)
    ax.set_box_aspect((1, 1, 0.8)); ax.view_init(elev=16, azim=-60 + 0.25 * t_video)
    for a in (ax.xaxis, ax.yaxis, ax.zaxis):
        a.set_pane_color((0.97, 0.98, 1.0, 1.0)); a._axinfo["grid"]["color"] = (0.88, 0.88, 0.86, 1)
    ax.set_xticks([0, 1500, 3000]); ax.set_yticks([0, 1500, 3000]); ax.set_zticks([0, 1000, 2000])
    ax.tick_params(labelsize=9, colors=MUTED); ax.set_zlabel("Depth (m)", fontsize=10, color=MUTED, labelpad=2)
    ax.text2D(0.02, 0.97, f"3 km x 3 km x 2.5 km volume  |  ns-3 + Aqua-Sim-NG  |  network seed {SEED}", transform=ax.transAxes,
              fontsize=10, color=MUTED)
    return ax


def nodes(ax, ts, colour=None, size=None, skip=()):
    p = pos(ts); src = set(D["meta"]["sources"]); colour = colour or {}; size = size or {}
    ids = [i for i in range(2, p.shape[0]) if i not in skip]
    xs, ys, zs = p[ids, 0], p[ids, 1], p[ids, 2]
    ax.scatter(xs, ys, zs, s=[size.get(i, 26 if i not in src else 34) for i in ids],
               c=[colour.get(i, "#7d7c75" if i not in src else INK) for i in ids],
               marker="o", depthshade=False, edgecolors="white", linewidths=0.5)
    s = p[SINK]; ax.scatter([s[0]], [s[1]], [s[2]], s=260, marker="*", c=INK, edgecolors="white", linewidths=0.8, depthshade=False)
    return p


def pipe(ax, a, b, colour=BLUE, alpha=0.10):
    """the HH-VBF virtual pipe: cylinder of radius W around the segment from forwarder a to the sink b."""
    v = b - a; L = np.linalg.norm(v)
    if L < 1:
        return
    v = v / L; n1 = np.cross(v, [1, 0, 0]); n1 = n1 / np.linalg.norm(n1) if np.linalg.norm(n1) > 1e-6 else np.array([0, 1, 0])
    n2 = np.cross(v, n1); th = np.linspace(0, 2 * np.pi, 28); s = np.linspace(0, L, 2)
    T, S = np.meshgrid(th, s)
    X = a[0] + v[0] * S + PIPE_W * (np.cos(T) * n1[0] + np.sin(T) * n2[0])
    Y = a[1] + v[1] * S + PIPE_W * (np.cos(T) * n1[1] + np.sin(T) * n2[1])
    Z = a[2] + v[2] * S + PIPE_W * (np.cos(T) * n1[2] + np.sin(T) * n2[2])
    Z = np.clip(Z, 0, 2500)
    ax.plot_surface(X, Y, Z, color=colour, alpha=alpha, linewidth=0, shade=False)


def pulse(ax, p, frac, colour):
    """an acoustic transmission: an expanding, fading ring around the transmitter (screen size grows with time)."""
    if 0 <= frac <= 1:
        ax.scatter([p[0]], [p[1]], [p[2]], s=200 + 5200 * frac, facecolors="none", edgecolors=colour,
                   linewidths=2.2 * (1 - frac) + 0.3, alpha=0.9 * (1 - frac), depthshade=False)


def link(ax, a, b, colour, lw=1.6, alpha=0.9, ls="-"):
    ax.plot([a[0], b[0]], [a[1], b[1]], [a[2], b[2]], color=colour, lw=lw, alpha=alpha, ls=ls)


def panel(fig):
    ax = fig.add_axes([0.62, 0.10, 0.36, 0.76]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    return ax


def legend_rows(ax, rows, y0=0.95, dy=0.065):
    for k, (mk, col, txt) in enumerate(rows):
        y = y0 - k * dy
        ax.scatter([0.03], [y], s=180 if mk == "*" else 70, marker=mk, c=col, edgecolors="white" if mk != "x" else None)
        ax.text(0.08, y, txt, fontsize=13, color=INK2, va="center")


# ---------------------------------------------------------------------- scenes
def f_title(fig, u, dur, t):
    a = ease(u / 1.2)
    for k, line in enumerate(("Multi-Observer Passive Attribution of", "Selective Forwarding Attacks in HH-VBF-Based",
                              "Underwater Acoustic Sensor Networks")):
        fig.text(0.5, 0.69 - k * 0.08, line, fontsize=32, ha="center", color=INK, alpha=a, fontweight="bold")
    fig.text(0.5, 0.40, "How the simulation and the proposed method (CCMF) work, shown on one simulated network",
             fontsize=18, ha="center", color=INK2, alpha=ease((u - 1) / 1.2))
    fig.text(0.5, 0.32, "Every event in this video is read from the simulator's own logs", fontsize=15, ha="center",
             color=MUTED, alpha=ease((u - 2) / 1.2))
    fig.text(0.5, 0.24, f"This run: {CFG['description']}; network seed {SEED}", fontsize=14, ha="center", color=BLUE,
             alpha=ease((u - 2.5) / 1.2))


def f_network(fig, u, dur, t):
    mt = D["meta"]; n, ns, ni = mt["n"], len(mt["sources"]), len(mt["mal"])
    header(fig, "1 / 8  The network", f"{n} nodes drift with the current; data goes hop by hop to a surface sink")
    ts = 40 + u / dur * 2400                                             # 40 min of drift in 12 s
    ax = ax3d(fig, t); nodes(ax, ts)
    P = panel(fig)
    legend_rows(P, [("*", INK, "sink buoy on the surface"), ("o", INK, f"{ns} source nodes (send data)"),
                    ("o", "#7d7c75", f"{n - 1 - ns} relay / sensor nodes")])
    P.text(0.0, 0.66, f"Hidden among them: {ni} compromised insider{'s' if ni != 1 else ''}.\nThey look and move like every other node.",
           fontsize=14, color=INK2, va="top")
    P.text(0.0, 0.46, f"Simulated time: {ts / 60:5.1f} min", fontsize=14, color=MUTED, va="top")
    P.text(0.0, 0.36, f"Acoustic range 1 km, sound speed 1.5 km/s,\nmedian drift {CFG['setting']['speed']:g} m/s, 50-minute run.",
           fontsize=13, color=MUTED, va="top")
    caption(fig, "Underwater, radio does not work: nodes talk with sound, slowly and with frequent losses.", u)


def hop_times(ch):
    return [d[5] for d in ch]


def f_deliver(fig, u, dur, t):
    header(fig, "2 / 8  Routing: hop-by-hop vector-based forwarding (HH-VBF)", "Each packet travels inside a virtual pipe towards the sink")
    if "deliver" not in D["ex"]:
        return card(fig, "No suitable packet in this network", "No packet after the first 5 minutes reached the sink over 2 or more honest relays.")
    e = D["ex"]["deliver"]; ch = e["chain"]; ts_hops = hop_times(ch) + [e["sink"][5]]
    t0, t1 = ts_hops[0] - 0.5, ts_hops[-1] + 1.0; ts = t0 + (t1 - t0) * min(u / (dur - 4), 1.0)
    ax = ax3d(fig, t); col = {d[0]: BLUE for d in ch if d[5] <= ts}; size = {d[0]: 70 for d in ch if d[5] <= ts}
    p = nodes(ax, ts, col, size)
    cur = [d for d in ch if d[5] <= ts]
    if cur:
        a = p[cur[-1][0]]; pipe(ax, a, p[SINK])
        frac = (ts - cur[-1][5]) / 1.2; pulse(ax, a, frac, BLUE)
        for r in D["rx_deliver"].get(cur[-1][0], []):
            if r[4] <= ts and np.linalg.norm(p[r[0]] - a) < RANGE:
                link(ax, a, p[r[0]], BLUE, lw=0.8, alpha=0.35)
    for d1, d2 in zip(ch, ch[1:] + [e["sink"]]):
        if d2[5] <= ts:
            link(ax, p[d1[0]], p[d2[0]], BLUE, lw=2.6, alpha=0.95)
    sup = [d for d in e["dec"] if d[4] == "SUPPRESS" and d[5] <= ts]
    if sup:
        ax.scatter(*p[[d[0] for d in sup]].T, s=40, c=GREY, edgecolors=BLUE, linewidths=0.8, depthshade=False)
    P = panel(fig)
    n = len([d for d in ch if d[5] <= ts]) - 1
    P.text(0.0, 0.95, f"Packet {e['key'][1]} from source node {e['key'][0]}", fontsize=16, color=INK, va="top", fontweight="bold")
    lines = ["1. The sender broadcasts the packet (acoustic ring).",
             "2. Nodes inside the pipe (radius 400 m) towards the\n    sink are candidates; others ignore it.",
             "3. Each candidate waits a hold time: the best-placed\n    (furthest ahead, nearest the axis) forwards first.",
             "4. The others overhear that forward and stay silent\n    (grey).",
             "5. The pipe is re-drawn at every hop (hop by hop)."]
    for k, s in enumerate(lines):
        P.text(0.0, 0.84 - k * 0.12, s, fontsize=13, color=INK2 if (k <= n + 1 or ts >= e["sink"][5]) else GREY, va="top")
    done = ts >= e["sink"][5]
    P.text(0.0, 0.18, f"Hops so far: {max(n, 0) + (1 if done else 0)}   simulated time {ts:7.2f} s", fontsize=13, color=MUTED, va="top")
    if done:
        P.text(0.0, 0.10, "Delivered to the sink.", fontsize=15, color=GREEN, va="top", fontweight="bold")
    caption(fig, "Slow motion of one real packet: the blue path is the route it took, decided hop by hop.", u)


def f_drop(fig, u, dur, t):
    header(fig, "3 / 8  The attack: selective forwarding", "A compromised relay accepts the packet and quietly drops it")
    if "drop" not in D["ex"]:
        return card(fig, "No packet was lost to an insider in this network",
                    f"(insiders: {len(D['meta']['mal'])}, drop probability {D['meta']['drop']:g}; drops counted after the first 5 minutes)")
    e = D["ex"]["drop"]; ch = e["chain"]; dr = e["drop"]; A = dr[0]
    t0, t1 = ch[0][5] - 0.5, dr[5] + 3.0; ts = t0 + (t1 - t0) * min(u / (dur - 5), 1.0)
    ax = ax3d(fig, t); col = {d[0]: BLUE for d in ch if d[5] <= ts}; size = {d[0]: 70 for d in ch if d[5] <= ts}
    if ts >= dr[5]:
        col[A] = RED; size[A] = 120
    p = nodes(ax, ts, col, size)
    cur = [d for d in ch if d[5] <= ts]
    if cur:
        a = p[cur[-1][0]]
        if ts < dr[5] + 0.3:
            pipe(ax, a, p[SINK]); pulse(ax, a, (ts - cur[-1][5]) / 1.2, BLUE)
    for d1, d2 in zip(ch, ch[1:]):
        if d2[5] <= ts:
            link(ax, p[d1[0]], p[d2[0]], BLUE, lw=2.6)
    if len(cur) == len(ch) and ts >= ch[-1][5] + 0.3:                 # the last honest transmission reaches the insider
        link(ax, p[ch[-1][0]], p[A], BLUE, lw=2.6, ls="--")
    if ts >= dr[5]:
        q = p[A]; ax.scatter([q[0]], [q[1]], [q[2]], s=900, marker="x", c=RED, linewidths=4, depthshade=False)
    P = panel(fig)
    P.text(0.0, 0.95, f"Packet {e['key'][1]} from source node {e['key'][0]}", fontsize=16, color=INK, va="top", fontweight="bold")
    same = [d for d in e["dec"] if d[3] == dr[3] and d[0] != A]                 # other receivers of the same transmission
    nin = len({d[0] for d in same if d[4] in ("FWD", "SUPPRESS", "DROP")}); nout = len({d[0] for d in same if d[4] == "OUTPIPE"})
    where = (f"the only node\ninside the pipe ({nout} other node{'s' if nout != 1 else ''} heard the packet\nbut {'are' if nout != 1 else 'is'} outside it)"
             if nin == 0 else f"one of {nin + 1} nodes\ninside the pipe at this hop")
    P.text(0.0, 0.85, f"Node {A} is one of the {len(D['meta']['mal'])} insiders and {where}.\nIt receives the packet, waits its "
           "hold time,\nand then never transmits.", fontsize=13, color=INK2, va="top")
    if ts >= dr[5]:
        P.text(0.0, 0.60, f"Dropped at t = {dr[5]:.1f} s. The packet is lost.", fontsize=15, color=RED, va="top", fontweight="bold")
        P.text(0.0, 0.51, f"Insiders drop {int(D['meta']['drop'] * 100)}% of the packets they should forward\n"
               "and forward the rest, to look like a node with a bad link.", fontsize=13, color=INK2, va="top")
        P.text(0.0, 0.34, f"In this run: {D['acts'].get('DROP', 0)} drops by {len(D['active'])} insiders that were on routes,\n"
               f"against {D['acts'].get('FWD', 0):,} honest forwards.", fontsize=13, color=MUTED, va="top")
    caption(fig, "The attacker sends nothing: the only trace of the attack is a silence where a forward was expected.", u)


def f_collision(fig, u, dur, t):
    header(fig, "4 / 8  Why this is hard", "An honest node's forward can be lost too: silence is ambiguous")
    if not D["ex"].get("collision"):
        return card(fig, "No collision example in this network", "No honest forward after the first 5 minutes was lost to a collision at an observer.")
    c = D["ex"]["collision"]; r = c["row"]; X, O = r["x"], r["o"]
    ts = c["t_fwd"] - 0.6 + 3.0 * min(u / (dur - 6), 1.0)
    ax = ax3d(fig, t); col = {X: BLUE, O: TEAL}; size = {X: 110, O: 110}
    for y in c["interferers"]:
        col[y] = AMBER; size[y] = 90
    p = nodes(ax, ts, col, size)
    pulse(ax, p[X], (ts - c["t_fwd"]) / 1.4, BLUE)
    for y in c["interferers"]:
        pulse(ax, p[y], (ts - (c["t_fwd"] + 0.02)) / 1.4, AMBER)
    if ts >= c["t_rx"]:
        q = p[O]; ax.scatter([q[0]], [q[1]], [q[2]], s=1400, marker="*", c=AMBER, alpha=0.85, depthshade=False)
        link(ax, p[X], q, AMBER, lw=1.4, ls=":")
    P = panel(fig)
    P.text(0.0, 0.95, f"Honest node {X} forwards packet {r['p']} at t = {c['t_fwd']:.1f} s.", fontsize=14, color=INK, va="top", fontweight="bold")
    P.text(0.0, 0.86, f"Observer {O} (teal) is listening, but another\ntransmission arrives at the same moment "
           f"(amber{', node ' + ', '.join(map(str, c['interferers'][:2])) if c['interferers'] else ''}).", fontsize=13, color=INK2, va="top")
    if ts >= c["t_rx"]:
        P.text(0.0, 0.70, "Collision: observer " + str(O) + " cannot decode the forward.", fontsize=14, color=AMBER, va="top", fontweight="bold")
        P.text(0.0, 0.61, "To the observer, node " + str(X) + " was silent, exactly as if\nit had dropped the packet.", fontsize=13, color=INK2, va="top")
        mal = set(D["meta"]["mal"]); sil = [q for q in D["rows"] if q["out"] == "SILENT"]; hon = [q for q in sil if q["x"] not in mal] or [{"bad": 0}]
        P.text(0.0, 0.45, f"In this network, {len(hon):,} of the {len(sil):,} silences the observers\nrecorded ({100 * len(hon) / max(len(sil), 1):.0f}%) "
               "were about honest nodes. A detector\nthat counts every silence as a drop blames them.", fontsize=13, color=INK2, va="top")
        P.text(0.0, 0.25, "But the observer knows one thing: its own receiver\nreported a failed decode at that moment. "
               "CCMF uses\nthat as the channel state (busy = BAD, clear = GOOD).\n"
               f"{100 * sum(q['bad'] for q in hon) / len(hon):.0f}% of the honest nodes' silences here were on\na busy channel.",
               fontsize=13, color=BLUE, va="top")
    caption(fig, "Same silence, innocent cause. The method must tell the two apart without any extra transmissions.", u)


def f_evidence(fig, u, dur, t):
    header(fig, "5 / 8  Passive observers", "Neighbours only listen and note what they hear about each node")
    rows = D["rows"]; A = max(D["active"] or D["meta"]["mal"] or D["universe"], key=lambda x: sum(1 for r in rows if r["x"] == x))
    H = max((x for x in D["universe"] if x not in D["meta"]["mal"]), key=lambda x: sum(1 for r in rows if r["x"] == x))
    ts = 60 + (3000 - 60) * min(u / (dur - 3), 1.0)
    ax = ax3d(fig, t); p = nodes(ax, ts, {A: RED, H: BLUE}, {A: 130, H: 130})
    tally = {A: C.Counter(), H: C.Counter()}; recent = []
    for r in rows:
        if r["x"] in (A, H) and r["t0"] <= ts:
            k = "heard" if r["out"] == "MATCH" else ("busy" if r["bad"] else "clear")
            tally[r["x"]][k] += 1
            if ts - r["t0"] < 60:
                recent.append((r, k))
    for r, k in recent[-40:]:
        link(ax, p[r["o"]], p[r["x"]], {"heard": GREEN, "clear": RED, "busy": GREY}[k], lw=1.0, alpha=0.6)
    obs = {r["o"] for r, _ in recent}
    if obs:
        ax.scatter(*p[sorted(obs)].T, s=45, c=TEAL, edgecolors="white", linewidths=0.5, depthshade=False)
    P = panel(fig)
    P.text(0.0, 0.96, f"Simulated time {ts / 60:5.1f} min (time-lapse)", fontsize=13, color=MUTED, va="top")
    for k, (x, lab, colr) in enumerate(((A, f"Node {A}", RED), (H, f"Node {H}", BLUE))):
        y = 0.86 - k * 0.32; tl = tally[x]; n = sum(tl.values()) or 1
        P.text(0.0, y, lab + ("  (an insider: revealed later)" if x == A else "  (honest)"), fontsize=15, color=colr, va="top", fontweight="bold")
        for j, (kk, nm, cc) in enumerate((("heard", "Forward heard", GREEN), ("clear", "Silent, clear channel", RED),
                                         ("busy", "Silent, channel busy", GREY))):
            w = 0.55 * tl[kk] / n; yy = y - 0.08 - j * 0.065
            P.add_patch(Rectangle((0.0, yy - 0.02), max(w, 0.002), 0.04, color=cc))
            P.text(0.58, yy, f"{nm}: {tl[kk]}", fontsize=12.5, color=INK2, va="center")
    P.text(0.0, 0.16, "Each line is one record: an observer expected node x\nto forward a packet it had just received.",
           fontsize=12.5, color=MUTED, va="top")
    caption(fig, "No extra packets are sent: observers only listen and keep records. Drops show up as silences on a clear channel.", u)


def bars(P, vals, th, y0, h, labels=True, colour_of=None, top=12):
    v = sorted(((s, x) for x, s in vals.items() if s is not None and np.isfinite(s)), reverse=True)[:top]
    if not v:
        return
    vmax = max(max(s for s, _ in v), th) * 1.08; vmin = min(0.0, min(s for s, _ in v))
    bw = h / max(len(v), 1)
    for k, (s, x) in enumerate(v):
        yy = y0 - k * bw; w = 0.70 * (s - vmin) / (vmax - vmin)
        P.add_patch(Rectangle((0.16, yy - bw * 0.36), max(w, 0.002), bw * 0.72, color=(colour_of(x) if colour_of else BLUE)))
        if labels:
            P.text(0.14, yy, f"Node {x}", fontsize=11, color=INK2, va="center", ha="right")
    xt = 0.16 + 0.70 * (th - vmin) / (vmax - vmin)
    P.plot([xt, xt], [y0 - h + bw * 0.3, y0 + bw * 0.5], color=INK, lw=1.4, ls="--")
    P.text(xt, y0 + bw * 0.8, "Threshold", fontsize=11, color=INK, ha="center")


def f_ccmf(fig, u, dur, t):
    header(fig, "6 / 8  The proposed method: CCMF", "Clear-channel evidence, fused across observers, checked for consistency")
    k = min(int(u / (dur - 4) * len(CHECK_T)), len(CHECK_T) - 1); T = CHECK_T[k]
    ax = ax3d(fig, t); vals = D["evol"][T]; th = D["TH"]["v4"]
    col = {x: BLUE for x, s in vals.items() if s is not None and s > th}; size = {x: 110 for x in col}
    nodes(ax, T, col, size)
    P = panel(fig)
    steps = ["1  Per observer and node: silences on a CLEAR channel\n    beyond what is expected for that position",
             "2  Fuse the observers: median (one observer cannot\n    decide alone)",
             "3  Set aside observers whose reports disagree with\n    everyone else's",
             "4  Re-check a silence when most other observers\n    heard the forward"]
    for j, s in enumerate(steps):
        P.text(0.0, 0.98 - j * 0.105, s, fontsize=12.5, color=INK2 if u > j * 1.5 else GREY, va="top")
    P.text(0.0, 0.53, f"Suspicion scores with the evidence up to {T // 60} min", fontsize=13, color=INK, va="top", fontweight="bold")
    bars(P, vals, th, 0.46, 0.40)
    caption(fig, "Scores grow as evidence accumulates; nodes above the frozen threshold are flagged (blue on the map).", u)


def f_liars(fig, u, dur, t):
    header(fig, "7 / 8  Lying observers", "The insiders also lie: they frame honest nodes and cover for each other")
    S = D["scores"]["worst_G"]; th = D["TH"]["v4"]; aside = set(D["aside"]["worst_G"]); mal = set(D["meta"]["mal"])
    if not mal:
        return card(fig, "No insiders in this network, so no observer lies", f"(CCMF's consistency check still sets aside "
                    f"{len(D['aside']['truthful'])} observers whose reports disagree with everyone else's)")
    ax = ax3d(fig, t); col = {x: GREY for x in aside}; size = {x: 70 for x in aside}
    p = nodes(ax, 3000, col, size)
    if aside and u > 3:
        ax.scatter(*p[sorted(aside)].T, s=170, marker="x", c=INK, linewidths=1.8, depthshade=False)
    P = panel(fig)
    P.text(0.0, 0.97, "Worst case: every insider, as an observer, reports\nhonest nodes as silent on a clear channel and\n"
           "reports its fellow insiders as forwarding.", fontsize=13, color=INK2, va="top")
    if u > 3:
        n_ins = len(aside & mal)
        P.text(0.0, 0.76, f"CCMF sets aside {len(aside)} observers (crosses):\n{n_ins} of them are insiders.", fontsize=14,
               color=INK, va="top", fontweight="bold")
    if u > 7:
        P.text(0.0, 0.60, "CCMF scores with lying insiders", fontsize=13, color=INK, va="top", fontweight="bold")
        bars(P, {x: v.get("v4") for x, v in S.items()}, th, 0.53, 0.42)
    caption(fig, "Such lies cost the published methods much of their accuracy; CCMF's consistency check and majority re-check resist them.", u)


def f_result(fig, u, dur, t):
    header(fig, "8 / 8  Result on this network", "Ground truth revealed only now")
    th = D["TH"]["v4"]; act = set(D["active"]); mal = set(D["meta"]["mal"])
    fl = {lie: {x for x, v in D["scores"][lie].items() if v.get("v4", -np.inf) > th} for lie in ("truthful", "worst_G", "worst_B")}
    ax = ax3d(fig, t); col, size = {}, {}
    for x in fl["truthful"]:
        col[x] = BLUE; size[x] = 120
    p = nodes(ax, 3000, col, size)
    if u > 2:
        for x in act:
            ax.scatter([p[x][0]], [p[x][1]], [p[x][2]], s=420, facecolors="none", edgecolors=RED, linewidths=2.2, depthshade=False)
    P = panel(fig)
    hon = len([x for x in D["universe"] if x not in mal and "v4" in D["scores"]["truthful"].get(x, {})])
    c0, f0 = len(fl["truthful"] & act), len(fl["truthful"] - mal)
    P.text(0.0, 0.97, (f"Red rings: the {len(act)} insiders that dropped packets." if act else
                       f"No insider dropped a packet here ({len(mal)} insiders).") + "\nBlue: the nodes CCMF flagged.", fontsize=14, color=INK2, va="top")
    if u > 3:
        P.text(0.0, 0.80, (f"Caught {c0} of {len(act)} droppers, " if act else "No droppers to catch; ")
               + f"{f0} false alarm{'s' if f0 != 1 else ''}\n({hon} honest nodes were judged).", fontsize=16, color=BLUE, va="top", fontweight="bold")
    if u > 7 and mal:
        same = fl["worst_G"] == fl["truthful"] == fl["worst_B"]
        cl, fa = len(fl["worst_G"] & act), len(fl["worst_G"] - mal)
        P.text(0.0, 0.63, ("With lying insiders (worst case, both placements):\nthe same " if same else "With lying insiders (worst case):\n")
               + f"{cl} droppers caught, {fa} false alarm{'s' if fa != 1 else ''}.", fontsize=14, color=INK2, va="top")
    if u > 11:
        miss = sorted(act - fl["truthful"]); sc = [D["scores"]["truthful"].get(x, {}).get("v4", np.nan) for x in miss]
        sc = [s for s in sc if np.isfinite(s)]
        txt = (f"The {len(miss)} not flagged score {min(sc):.1f}-{max(sc):.1f}, below the frozen\n" if sc else
               ("Nodes are flagged above the frozen\n" if not act else
                f"{'Every dropper was flagged' if not miss else f'The {len(miss)} not flagged had no score'}; nodes are flagged above the frozen\n"))
        P.text(0.0, 0.46, txt + f"threshold {th:.2f}, which is set on clean networks so that\nabout 5% of honest nodes are flagged"
               + (": weaker evidence is not\nenough." if sc else "."), fontsize=13, color=INK2, va="top")
    if u > 15:
        P.text(0.0, 0.18, f"One network is one example. The comparison with the\npublished methods pools all {CFG['networks']} networks "
               f"of this run (next).", fontsize=12.5, color=MUTED, va="top")
    caption(fig, "Observers never saw the ground truth; it is shown only to check the result.", u)


def f_compare(fig, u, dur, t):
    sw = CFG.get("sweep")
    header(fig, "Comparison with published methods (this run)", f"{CFG['networks']} new simulated networks"
           + (f" at each {sw['param']} value" if sw else "") + ", all methods on the same observer records")
    import matplotlib.image as mpimg
    pth = CFG["figures"][0]
    if os.path.exists(pth) and u > 0.5:
        ax = fig.add_axes([0.10, 0.09, 0.80, 0.78]); ax.imshow(mpimg.imread(pth)); ax.axis("off")
    caption(fig, (f"Droppers caught, honest nodes flagged, ranking quality and matched-budget detection against {sw['param']}." if sw else
                  "Droppers caught, honest nodes flagged (dashed: 5% target), ranking quality and the ROC curve, 95% intervals."), u)


def f_validated(fig, u, dur, t):
    a = ease(u / 1.5)
    fig.text(0.5, 0.80, "Validated on fresh networks, evaluated once under frozen plans", fontsize=26, ha="center", color=INK,
             fontweight="bold", alpha=a)
    for k, s in enumerate(VALIDATED):
        fig.text(0.5, 0.66 - k * 0.085, s, fontsize=18, ha="center", color=INK2, alpha=ease((u - 1 - k) / 1.2))
    fig.text(0.5, 0.20, f"This video: network {SEED} of a run with {CFG['description']} ({CFG['networks']} networks).", fontsize=14,
             ha="center", color=BLUE, alpha=ease((u - 5) / 1.5))
    fig.text(0.5, 0.14, "ns-3.41 + Aqua-Sim-NG simulation; published methods adapted to the same observers.", fontsize=14,
             ha="center", color=MUTED, alpha=ease((u - 6) / 1.5))


VALIDATED = []


def worker(chunk):
    global D
    D = pickle.load(open(f"{WORK}/vdata.pkl", "rb")); VALIDATED[:] = D["validated"]
    fig, plt = setup_fig()
    for i in chunk:
        p = f"{WORK}/frames/{i:05d}.png"
        if os.path.exists(p):
            continue
        draw_frame(fig, i / FPS); fig.savefig(p, dpi=DPI, facecolor="white")
    plt.close(fig)
    return len(chunk)


def render(procs=6):
    os.makedirs(f"{WORK}/frames", exist_ok=True); t0 = time.time()
    n = TOTAL * FPS; chunks = [list(range(k, n, procs * 4)) for k in range(procs * 4)]; done = 0
    with Pool(procs) as pool:
        for k in pool.imap_unordered(worker, chunks, chunksize=1):
            done += k
            print(f"\r      video: {done} of {n} frames drawn ({time.time() - t0:.0f} s)", end="", flush=True)
    print()


def encode():
    if f"{FR}/pylib" not in sys.path:
        sys.path.insert(0, f"{FR}/pylib")
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    subprocess.run([ff, "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", f"{WORK}/frames/%05d.png", "-c:v", "libx264",
                    "-pix_fmt", "yuv420p", "-crf", "20", "-preset", "medium", OUT], check=True)
    os.makedirs(f"{WORK}/stills", exist_ok=True)                           # three frames kept; the rest are rebuilt on demand
    for sec in (int(STARTS[2] + 18), int(STARTS[3] + 15), int(STARTS[8] + 12)):
        f = f"{WORK}/frames/{sec * FPS:05d}.png"
        if os.path.exists(f):
            shutil.copy(f, f"{WORK}/stills/frame_t{sec}.png")
    shutil.rmtree(f"{WORK}/frames")


def still(sec):
    global D
    D = pickle.load(open(f"{WORK}/vdata.pkl", "rb")); VALIDATED[:] = D["validated"]
    fig, plt = setup_fig(); draw_frame(fig, sec); p = f"{WORK}/still_{sec:g}.png"; fig.savefig(p, dpi=DPI, facecolor="white")
    print(p)


if __name__ == "__main__":
    cmd = sys.argv[1]; configure(sys.argv[2])
    if cmd == "all":
        prepare(); render(); encode()
    elif cmd == "check":                                                 # one frame per scene, no video (quick test)
        prepare()
        for k, (nm, du) in enumerate(SCENES):
            still(float(STARTS[k] + du * 0.8))
    elif cmd == "still":
        for s in sys.argv[3:]:
            still(float(s))
