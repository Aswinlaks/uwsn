#!/usr/bin/env python3
"""Genuine-opportunity reception-loss diagnosis - extraction (DEVELOPMENT-ONLY, evaluator-side). See ../PLAN.md.
Inputs per run: frozen observer.load_inputs (decodes, own 't' transmissions of every node, true mobility), [DECISION]
lines, the saved O1 opportunity table. Ground truth / simulator state used only for evaluation."""
import bisect, collections as C, json, math, os, re, sys
from multiprocessing import Pool
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev")
sys.path.insert(0, f"{DEV}/opp_rule_feasibility_2026-10-23/code"); sys.dont_write_bytecode = True
from extract import POPS, load_inputs, R                                # noqa: E402  (population table; frozen observer loader)
import csv                                                              # noqa: E402
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "out")
CLEAN = ("E1", "F0d", "K2A0", "D4A0", "FTA0", "CS", "VA0", "V0")
DEC = re.compile(r"^\[DECISION\] node=(\d+) src=(\d+) pk=(\d+) up=(\d+) act=(\w+)")
VARS = {"d_ox_obs": (50.0, 21), "own": (1, 2), "rank": (1, 12), "n_elig": (1, 16), "age": (3.0, 21), "o_tx_win": (1, 4),
        "preload": (1, 31), "d_xu": (50.0, 21), "approx_overlap": (1, 2), "approx_overlap_same_pkt": (1, 2)}


def b(var, v):
    w, nb = VARS[var]
    i = int(v // w) if isinstance(w, float) else int(v)
    return max(0, min(i, nb - 1))


def run(job):
    pop, n = job
    _, _, tab, rdf = POPS[pop]; rd = rdf(n)
    D = {}
    for ln in open(f"{rd}/stderr.log", errors="ignore"):
        mm = DEC.match(ln)
        if mm:
            D[(int(mm[1]), int(mm[2]), int(mm[3]))] = (int(mm[4]), mm[5])
    dec, own, mob = load_inputs(rd, n)
    decoded = {(o, tx, s, p) for o, L in dec.items() for (t, tx, s, p, *_) in L}
    dtimes = {o: sorted(t for (t, *_) in L) for o, L in dec.items()}
    otx = {x: sorted(t for (t, *_) in L) for x, L in own.items()}
    xtx = {}
    allt = []
    for x, L in own.items():
        for (t, s, p, f) in L:
            xtx.setdefault((x, s, p), t); allt.append((t, x, s, p))
    allt.sort(); tt = [a[0] for a in allt]

    def pos(node, t):
        mm = mob.get(node, {}); sec = int(t)
        return mm.get(sec) or mm.get(sec - 1)
    pairs = C.defaultdict(lambda: C.defaultdict(lambda: [0] * 5))      # n_all, sil_all, nG, silG, silG_noloss
    node = C.defaultdict(C.Counter)
    hist = {v: [[0, 0] for _ in range(VARS[v][1])] for v in VARS}
    cat_out = C.Counter()
    for r in csv.DictReader(open(tab(n))):
        if r["out"] == "OTHER-UP":
            continue
        o, x, u, s, p, t0 = int(r["o"]), int(r["x"]), int(r["u"]), int(r["s"]), int(r["p"]), float(r["t0"])
        sil = r["out"] == "SILENT"
        c = pairs[(o, x)][r["k1"] + r["k2"] + r["k3"]]; c[0] += 1; c[1] += sil
        d = D.get((x, s, p))
        if d is None or d[0] != u:
            continue                                                    # not genuine (already handled elsewhere / never received)
        act = d[1]
        if act != "FWD":
            cat = "SUP" if act == "SUPPRESS" else ("NOTELIG" if act in ("OUTPIPE", "INELIG") else "OTHERACT")
        else:
            t_tx = xtx.get((x, s, p))
            if t_tx is None:
                cat = "FWD_NOTX"
            else:
                po, px = pos(o, t_tx), pos(x, t_tx)
                if po is None or px is None:
                    cat = "NOPOS"
                elif math.dist(po, px) > R:
                    cat = "OUT"
                elif (o, x, s, p) in decoded:
                    cat = "DEC" if not sil else "DEC_LATE"
                else:
                    cat = "LOST"
                if cat in ("DEC", "LOST"):
                    lost = cat == "LOST"
                    a_x = t_tx + math.dist(po, px) / 1500.0
                    ov = ovs = 0
                    for i in range(bisect.bisect_left(tt, t_tx - 1.0), bisect.bisect_right(tt, t_tx + 1.0)):
                        tj, j, sj, pj = allt[i]
                        if j in (o, x):
                            continue
                        pj_ = pos(j, tj)
                        if pj_ is None:
                            continue
                        dj = math.dist(pj_, po)
                        if dj <= R and abs(tj + dj / 1500.0 - a_x) < 0.010:
                            ov = 1; ovs |= (sj, pj) == (s, p)
                    oself = pos(o, t0); xp = tuple(float(v) for v in r["xpos"].split(":")); fu = tuple(float(v) for v in r["fu"].split(":"))
                    L = dtimes.get(o, []); T = otx.get(o, [])
                    vals = {"d_ox_obs": math.dist(oself, xp) if oself else 0.0, "own": int(r["own"]), "rank": int(r["rank"]),
                            "n_elig": int(r["n_elig"]), "age": float(r["age"]),
                            "o_tx_win": bisect.bisect_right(T, t0 + 8.0) - bisect.bisect_right(T, t0),
                            "preload": bisect.bisect_left(L, t0) - bisect.bisect_left(L, t0 - 8.0), "d_xu": math.dist(xp, fu),
                            "approx_overlap": ov, "approx_overlap_same_pkt": ovs}
                    for v, val in vals.items():
                        hist[v][b(v, val)][int(lost)] += 1
        cat_out[(cat, r["out"])] += 1
        node[x][cat] += 1; node[x]["GEN"] += 1
        c[2] += 1; c[3] += sil; c[4] += sil and cat != "LOST"
    return {"pop": pop, "seed": n, "pairs": [[o, x, dict(cc)] for (o, x), cc in pairs.items()], "node": {x: dict(v) for x, v in node.items()},
            "hist": hist, "cat_out": [[a, bb, v] for (a, bb), v in cat_out.items()]}


def main():
    jobs = [(p, n) for p in CLEAN for n in POPS[p][1]]
    with Pool(6) as pool:
        res = pool.map(run, jobs, chunksize=2)
    with open(f"{OUT}/extract.json", "x") as fh:
        json.dump(res, fh)
    print("runs", len(res))


if __name__ == "__main__":
    main()
