#!/usr/bin/env python3
"""Stage A (DEVELOPMENT-ONLY, EXPLORATORY): network-normalised node scoring on existing data. See ../STAGE_A_NOTE.md."""
import collections as C, csv, json, math, os, re, statistics as st, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import diag                                              # noqa: E402  validated scorer re-implementation

DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev"); RR = f"{DEV}/research_resume_2026-10-22"
FT = f"{DEV}/fusion_test_2026-10-22"; CS = f"{DEV}/calibration_study_2026-10-22"; SE = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageE")
KV = re.compile(r"(\w+)=(\S+)")
CLEAN = {"E1": (range(12, 22), lambda n: f"{DEV}/bpipe_dev/out/O1/E1_clean_run_{n}.csv"),
         "F0d": (range(2, 12), lambda n: f"{DEV}/bpipe_dev/out/O1/F0d_clean_run_{n}.csv"),
         "K2A0": (range(33, 41), lambda n: f"{RR}/out/k2_opps/O1_A0_run_{n}.csv"),
         "D4A0": (range(51, 61), lambda n: f"{RR}/out/d4_opps/O1_A0_run_{n}.csv"),
         "FTA0": (range(61, 71), lambda n: f"{FT}/out/opps/O1_A0_run_{n}.csv"),
         "CS": (range(71, 111), lambda n: f"{CS}/out/opps/O1_clean_run_{n}.csv")}
ATTACK = {"E2": (range(2, 12), lambda n: f"{DEV}/bpipe_dev/out/O1/E2_p075_run_{n}.csv", lambda n: f"{SE}/E2/p075/run_{n}"),
          "K2A1": (range(33, 41), lambda n: f"{RR}/out/k2_opps/O1_A1_run_{n}.csv", lambda n: f"{DEV}/K2_runs/A1/run_{n}"),
          "D4A1": (range(51, 61), lambda n: f"{RR}/out/d4_opps/O1_A1_run_{n}.csv", lambda n: f"{RR}/sims/A1/run_{n}"),
          "FTA1": (range(61, 71), lambda n: f"{FT}/out/opps/O1_A1_run_{n}.csv", lambda n: f"{FT}/sims/A1/run_{n}")}
VARIANTS = ("global", "D_shift", "Z_robust")


def truth(rd, n):
    m = list(csv.reader(open(f"{rd}/v1_{n}_meta.csv"))); m = dict(zip(m[0], m[1]))
    mal = {int(v) + 1 for v in m["malicious_nodes"].split()} if m["malicious_nodes"] else set()
    drops = C.Counter(int(dict(KV.findall(l))["node"]) for l in open(f"{rd}/stderr.log", errors="ignore")
                      if l.startswith("[DECISION] ") and "act=DROP" in l)
    return mal, {x for x in drops if x in mal}, sum(v for x, v in drops.items() if x in mal)


def variants(nd):
    """label-free per-network normalisation of R3 node scores; returns node -> {variant: value}"""
    S = {x: s["R3_median3"] for x, s in nd.items() if s["R3_median3"] is not None}
    if len(S) < 3:
        return {}
    v = list(S.values()); m = st.median(v); d = 1.4826 * st.median([abs(a - m) for a in v])
    return {x: {"global": s, "D_shift": s - m, "Z_robust": (s - m) / d if d > 0 else 0.0} for x, s in S.items()}


def inventory(path):
    rows = scored = 0
    for r in diag.read_rows(path):
        rows += 1; scored += r["out"] != "OTHER-UP"
    return rows, scored


def nr95(v):
    v = sorted(v); return v[math.ceil(0.95 * len(v)) - 1]


def main():
    q = diag.solve_q("O1")[0]
    rng = np.random.Generator(np.random.PCG64(20261023))
    res = {"banner": "DEVELOPMENT-ONLY / EXPLORATORY Stage A - existing data, previously used"}
    # ---- clean networks
    clean = {}
    inv = C.Counter(); inv_nodes = []
    for g, (seeds, tab) in CLEAN.items():
        for n in seeds:
            sc = diag.pairs("O1", tab(n), q); nd = diag.fuse(sc)
            clean[(g, n)] = variants(nd)
            rows, scored = inventory(tab(n))
            inv["clean_networks"] += 1; inv["clean_opportunity_rows"] += rows; inv["clean_scored_opportunities"] += scored
            inv["clean_judged_pairs"] += sum(1 for p in sc.values() if p["judged"]); inv_nodes.append(len(clean[(g, n)]))
    # thresholds from E1 only
    e1 = [k for k in clean if k[0] == "E1"]
    T = {v: nr95([clean[k][x][v] for k in e1 for x in clean[k]]) for v in VARIANTS}
    res["thresholds_E1_only"] = T
    # A2 between-network share of variance (honest clean R3)
    groups = [np.array([clean[k][x]["global"] for x in clean[k]]) for k in clean if len(clean[k]) >= 2]
    def icc(gs):
        k = len(gs); N = sum(len(g) for g in gs); grand = np.concatenate(gs).mean()
        msb = sum(len(g) * (g.mean() - grand) ** 2 for g in gs) / (k - 1)
        msw = sum(((g - g.mean()) ** 2).sum() for g in gs) / (N - k)
        n0 = (N - sum(len(g) ** 2 for g in gs) / N) / (k - 1)
        s2b = max(0.0, (msb - msw) / n0)
        return s2b / (s2b + msw), msb / msw
    icc_obs, F_obs = icc(groups)
    allv = np.concatenate(groups); sizes = [len(g) for g in groups]; ge = 0
    for _ in range(2000):
        rng.shuffle(allv); parts = np.split(allv, np.cumsum(sizes)[:-1]); ge += icc(parts)[1] >= F_obs
    res["A2_network_level_shift"] = {"ICC_between_network_share": icc_obs, "F_ratio": F_obs, "perm_p": (ge + 1) / 2001,
                                     "networks": len(groups), "nodes": int(sum(sizes))}
    # A3 per-network FA vs network median (non-E1 clean networks)
    test = [k for k in clean if k[0] != "E1" and clean[k]]
    fa_g = [np.mean([clean[k][x]["global"] > T["global"] for x in clean[k]]) for k in test]
    med_g = [st.median([clean[k][x]["global"] for x in clean[k]]) for k in test]
    rk = lambda a: np.argsort(np.argsort(a))                                     # noqa: E731
    res["A3_spearman_FA_vs_network_median"] = float(np.corrcoef(rk(fa_g), rk(med_g))[0, 1])
    # A4 clean FA transfer for each variant
    A4 = {}
    for v in VARIANTS:
        ks = np.array([sum(clean[k][x][v] > T[v] for x in clean[k]) for k in test]); ns = np.array([len(clean[k]) for k in test])
        rates = ks / ns; p = ks.sum() / ns.sum()
        sims = [np.var(rng.binomial(ns, p) / ns, ddof=1) for _ in range(2000)]
        bs = []
        for _ in range(2000):
            i = rng.choice(len(test), size=len(test), replace=True); bs.append(ks[i].sum() / ns[i].sum())
        A4[v] = {"pooled": f"{int(ks.sum())}/{int(ns.sum())}", "pooled_rate": float(p), "pooled_boot95": [float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))],
                 "share_networks_gt_0.05": float((rates > 0.05).mean()), "share_gt_0.10": float((rates > 0.10).mean()), "max": float(rates.max()),
                 "overdispersion_ratio": float(np.var(rates, ddof=1) / np.mean(sims)), "overdisp_P": float((np.array(sims) >= np.var(rates, ddof=1)).mean())}
    res["A4_clean_transfer_78_networks"] = A4
    # ---- attack networks
    A5 = {c: {v: C.Counter() for v in VARIANTS} for c in ("truthful", "lying")}
    for g, (seeds, tab, rd) in ATTACK.items():
        for n in seeds:
            mal, act, drops = truth(rd(n), n)
            sc = diag.pairs("O1", tab(n), q)
            rows, scored = inventory(tab(n))
            inv["attack_networks"] += 1; inv["attack_opportunity_rows"] += rows; inv["attack_scored_opportunities"] += scored
            inv["active_droppers"] += len(act); inv["drop_decisions"] += drops
            for cond, s in (("truthful", sc), ("lying", diag.lie(sc, mal))):
                V = variants(diag.fuse(s))
                for v in VARIANTS:
                    a = A5[cond][v]
                    a["active"] += len(act); a["eligible_active"] += sum(1 for x in act if x in V)
                    a["detected"] += sum(1 for x in act if x in V and V[x][v] > T[v])
                    hon = [x for x in V if x not in mal]
                    a["honest"] += len(hon); a["honest_FA"] += sum(1 for x in hon if V[x][v] > T[v])
    res["A5_attack_38_networks"] = {c: {v: {**dict(a), "det_rate_eligible": a["detected"] / a["eligible_active"],
                                               "det_rate_all": a["detected"] / a["active"], "FA_rate": a["honest_FA"] / a["honest"]}
                                           for v, a in d.items()} for c, d in A5.items()}
    inv["clean_eligible_nodes_per_network_median"] = float(np.median(inv_nodes)); inv["clean_eligible_nodes_total"] = int(sum(inv_nodes))
    res["inventory"] = dict(inv)
    with open(f"{ROOT}/out/stage_a_results.json", "x") as fh:
        json.dump(res, fh, indent=1, default=float)
    print(json.dumps(res, indent=1, default=float))


if __name__ == "__main__":
    main()
