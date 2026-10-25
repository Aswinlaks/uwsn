#!/usr/bin/env python3
"""Construct-validity gate A1-A5 (+ V6 reported) exactly as frozen in ../PLAN_FINAL.md (md5 aa861eec).
State of an O1 opportunity: BAD iff O's [PHYOBS] has >= 1 res=UNDEC arrival start in (t0, t0 + 8 s]; else GOOD.
Evaluator labels ([DECISION], 't' records, true positions, [RXHDR], [PHYEVAL], insider list) are used only to measure."""
import bisect, collections as C, csv, json, math, os, re, sys
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
E1CODE = os.path.expanduser("~/ns-allinone-3.41/ns-3.41/analysis/stageE/e1")
sys.path.insert(0, E1CODE)
from observer import load_inputs                                        # noqa: E402  frozen, read-only
from geom import R, WINDOW                                              # noqa: E402
DEC = re.compile(r"^\[DECISION\] node=(\d+) src=(\d+) pk=(\d+) up=(\d+) act=(\w+)")
UNDEC = re.compile(r"^\[PHYOBS\] node=(\d+) t=(\S+) dur=\S+ res=UNDEC$")
EVU = re.compile(r"^\[PHYEVAL\] node=(\d+) t=\S+ res=UNDEC tx=(\d+) uid=(\d+)$")


def undec_times(stderr):
    T = C.defaultdict(list); E = set()
    for l in open(stderr, errors="replace"):
        if l.startswith("[PHYOBS]"):
            m = UNDEC.match(l.rstrip("\n"))
            if m:
                T[int(m[1])].append(float(m[2]))
        elif l.startswith("[PHYEVAL]"):
            m = EVU.match(l.rstrip("\n"))
            if m:
                E.add((int(m[1]), int(m[2]), int(m[3])))
    for k in T:
        T[k].sort()
    return T, E


def bad_state(T, o, t0):
    L = T.get(o, [])
    i = bisect.bisect_right(L, t0)                                      # first arrival start > t0
    return i < len(L) and L[i] <= t0 + WINDOW


def run(pop, n):
    rd = f"{ROOT}/validation/{pop}/run_{n}"; tab = f"{ROOT}/validation/opps/O1_{pop}_run_{n}.csv"
    m = list(csv.reader(open(f"{rd}/v1_{n}_meta.csv"))); m = dict(zip(m[0], m[1]))
    mal = {int(v) + 1 for v in m["malicious_nodes"].split()} if m["malicious_nodes"].strip() else set()
    D = {}
    for l in open(f"{rd}/stderr.log", errors="replace"):
        mm = DEC.match(l)
        if mm:
            D[(int(mm[1]), int(mm[2]), int(mm[3]))] = (int(mm[4]), mm[5])
    T, EV = undec_times(f"{rd}/stderr.log")
    dec, own, mob = load_inputs(rd, n)
    decoded = {(o, tx, s, p) for o, L in dec.items() for (t, tx, s, p, *_) in L}
    xtx = {}
    for x, L in own.items():
        for (t, s, p, f) in L:
            xtx.setdefault((x, s, p), t)
    pos = lambda node, t: mob.get(node, {}).get(int(t)) or mob.get(node, {}).get(int(t) - 1)   # noqa: E731
    c = C.Counter(); v6 = [0, 0]
    for r in csv.DictReader(open(tab)):
        if r["out"] == "OTHER-UP":
            continue
        o, x, u, s, p, t0 = int(r["o"]), int(r["x"]), int(r["u"]), int(r["s"]), int(r["p"]), float(r["t0"])
        bad = bad_state(T, o, t0); sil = r["out"] == "SILENT"; hon = x not in mal
        d = D.get((x, s, p)); cls = "OTHER"
        if d is not None and d[0] == u and d[1] == "DROP" and not hon:
            cls = "DROP"
        elif d is not None and d[0] == u and d[1] == "FWD" and (x, s, p) in xtx:
            po, px = pos(o, xtx[(x, s, p)]), pos(x, xtx[(x, s, p)])
            if po is not None and px is not None and math.dist(po, px) <= R:
                cls = "LOST" if (o, x, s, p) not in decoded else "DECODED"
        if hon:
            c[("hon_all", bad)] += 1; c[("hon_sil", bad)] += sil
        c[(f"{'hon' if hon else 'ins'}_{cls}", bad)] += 1
        if hon and cls == "LOST":
            v6[0] += 1; v6[1] += (o, x, p) in EV
    return {"pop": pop, "seed": n, "counts": {f"{k[0]}|{int(k[1])}": v for k, v in c.items()}, "v6": v6}


def g(cnt, cls, bad):
    return cnt.get(f"{cls}|{bad}", 0)


def rate_bad(nets, cls):
    a = sum(g(r["counts"], cls, 1) for r in nets); b = sum(g(r["counts"], cls, 0) for r in nets)
    return a / (a + b) if a + b else float("nan"), a + b


def sil_rate(nets, bad):
    s = sum(g(r["counts"], "hon_sil", bad) for r in nets); a = sum(g(r["counts"], "hon_all", bad) for r in nets)
    return s / a if a else float("nan")


def main():
    nets_e1 = [run("E1", n) for n in range(12, 22)]
    nets_s75 = [run("S75", n) for n in (211, 212, 213)]
    rng = np.random.Generator(np.random.PCG64(20261112))
    out = {"banner": "construct-validity gate (frozen rule)", "E1": {}, "S75": {}}
    shareBAD, nall = rate_bad(nets_e1, "hon_all")
    pL, nL = rate_bad(nets_e1, "hon_LOST"); pD, nD = rate_bad(nets_e1, "hon_DECODED"); pO, nO = rate_bad(nets_e1, "hon_OTHER")
    dL = pL - pD; dS = sil_rate(nets_e1, 1) - sil_rate(nets_e1, 0)
    bL, bS = [], []
    for _ in range(2000):
        ix = rng.choice(len(nets_e1), size=len(nets_e1), replace=True); ns = [nets_e1[i] for i in ix]
        bL.append(rate_bad(ns, "hon_LOST")[0] - rate_bad(ns, "hon_DECODED")[0]); bS.append(sil_rate(ns, 1) - sil_rate(ns, 0))
    per_net = [rate_bad([r], "hon_all")[0] for r in nets_e1]
    out["E1"] = {"scored_opportunities": nall, "share_BAD": shareBAD, "share_BAD_per_network_min_max": [min(per_net), max(per_net)],
                 "P_BAD_given_LOST": pL, "n_LOST": nL, "P_BAD_given_DECODED": pD, "n_DECODED": nD, "P_BAD_given_other_scored": pO, "n_other": nO,
                 "delta_L": dL, "delta_L_boot2.5": float(np.percentile(bL, 2.5)), "P_SILENT_given_BAD": sil_rate(nets_e1, 1),
                 "P_SILENT_given_GOOD": sil_rate(nets_e1, 0), "delta_S": dS, "delta_S_boot2.5": float(np.percentile(bS, 2.5)),
                 "V6_lost_with_PHYEVAL_UNDEC": f"{sum(r['v6'][1] for r in nets_e1)}/{sum(r['v6'][0] for r in nets_e1)}"}
    pLs, nLs = rate_bad(nets_s75, "hon_LOST"); pDr, nDr = rate_bad(nets_s75, "ins_DROP"); pDs, nDs = rate_bad(nets_s75, "hon_DECODED")
    out["S75"] = {"P_BAD_given_LOST_honest": pLs, "n_LOST": nLs, "P_BAD_given_insider_DROP": pDr, "n_DROP": nDr,
                  "P_BAD_given_DECODED_honest": pDs, "n_DECODED": nDs, "share_BAD_honest": rate_bad(nets_s75, "hon_all")[0],
                  "delta_drop": pLs - pDr, "V6_lost_with_PHYEVAL_UNDEC": f"{sum(r['v6'][1] for r in nets_s75)}/{sum(r['v6'][0] for r in nets_s75)}",
                  "per_seed_n_DROP": {r["seed"]: g(r["counts"], "ins_DROP", 0) + g(r["counts"], "ins_DROP", 1) for r in nets_s75}}
    e, s = out["E1"], out["S75"]
    out["criteria"] = {"A1_0.05<=shareBAD<=0.90": 0.05 <= e["share_BAD"] <= 0.90, "A2_P(BAD|LOST)>=0.50": e["P_BAD_given_LOST"] >= 0.50,
                       "A3_deltaL>=0.20_and_boot2.5>=0.10": e["delta_L"] >= 0.20 and e["delta_L_boot2.5"] >= 0.10,
                       "A4_deltaS_boot2.5>0": e["delta_S_boot2.5"] > 0,
                       "A5_deltaDrop>=0.20_and_nDROP>=100": s["delta_drop"] >= 0.20 and s["n_DROP"] >= 100}
    out["GATE_A_PASS"] = all(out["criteria"].values())
    with open(f"{ROOT}/validation/gate_results.json", "x") as fh:
        json.dump(out, fh, indent=1, default=float)
    print(json.dumps(out, indent=1, default=float))


if __name__ == "__main__":
    main()
