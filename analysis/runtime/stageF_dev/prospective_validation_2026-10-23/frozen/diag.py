#!/usr/bin/env python3
"""READ-ONLY diagnosis of false alarms under badmouthing (fusion_test_2026-10-22). Independent re-implementation:
reads only files outside the research-code repository; writes only to this scratchpad folder."""
import collections as C, csv, glob, json, math, os, re, statistics as st, sys
import numpy as np

DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev")
FT = f"{DEV}/fusion_test_2026-10-22"
OUT = os.path.dirname(os.path.abspath(__file__))
KV = re.compile(r"(\w+)=(\S+)")
RULES = ("R0_max", "R1_pooled", "R2_median1", "R3_median3")
MINOBS = {"R0_max": 1, "R1_pooled": 1, "R2_median1": 1, "R3_median3": 3}


def cellkey(mode, row):
    return (int(row["k1"]), int(row["k2"]), int(row["k3"])) if mode == "O1" else (int(row["k1"]), int(row["k3"]))


def read_rows(path):
    with open(path, newline="") as fh:
        for row in csv.DictReader(fh):
            yield row


# ---------------------------------------------------------------- 1. recover q per cell from saved E1 scores
def solve_q(mode):
    sc = {}
    for f in sorted(glob.glob(f"{DEV}/bpeval_dev/scores/{mode}/E1_clean_run_*.csv")):
        for r in read_rows(f):
            if int(r["n"]) > 0:
                sc[(int(r["run"]), int(r["o"]), int(r["x"]))] = float(r["E"])
    counts = C.defaultdict(C.Counter)
    for run in range(12, 22):
        for r in read_rows(f"{DEV}/bpipe_dev/out/{mode}/E1_clean_run_{run}.csv"):
            if r["out"] != "OTHER-UP":
                counts[(run, int(r["o"]), int(r["x"]))][cellkey(mode, r)] += 1
    cells = sorted({c for v in counts.values() for c in v})
    keys = sorted(sc)
    A = np.array([[counts[k][c] for c in cells] for k in keys], float)
    b = np.array([sc[k] for k in keys])
    q, *_ = np.linalg.lstsq(A, b, rcond=None)
    resid = float(np.max(np.abs(A @ q - b)))
    return dict(zip(cells, q.tolist())), resid, len(keys)


# ---------------------------------------------------------------- 2. pair scores, fusion, lie (same definitions)
def pairs(mode, path, q):
    acc = {}
    for r in read_rows(path):
        a = acc.setdefault((int(r["o"]), int(r["x"])), [0, 0, 0.0])
        if r["out"] == "OTHER-UP":
            continue
        a[0] += 1; a[1] += r["out"] == "SILENT"; a[2] += q[cellkey(mode, r)]
    return {k: {"n": n, "K": K, "E": E, "r": (K - E) / n if n else None, "judged": n >= 14} for k, (n, K, E) in acc.items()}


def lie(sc, liars):
    out = {}
    for k, p in sc.items():
        p = dict(p)
        if k[0] in liars and p["n"] > 0:
            p["K"] = p["n"] if k[1] not in liars else 0
            p["r"] = (p["K"] - p["E"]) / p["n"]
        out[k] = p
    return out


def fuse(sc, exclude=frozenset()):
    by = C.defaultdict(list)
    for (o, x), p in sc.items():
        if p["judged"] and o not in exclude:
            by[x].append((o, p))
    res = {}
    for x, lst in by.items():
        ps = [p for _, p in lst]; rs = [p["r"] for p in ps]
        s = {"R0_max": max(rs), "R1_pooled": (sum(p["K"] for p in ps) - sum(p["E"] for p in ps)) / sum(p["n"] for p in ps),
             "R2_median1": st.median(rs), "R3_median3": st.median(rs)}
        res[x] = {r: (s[r] if len(ps) >= MINOBS[r] else None) for r in RULES}
        res[x]["obs"] = lst
    return res


def truth(arm, run):
    rd = f"{FT}/sims/{arm}/run_{run}"
    m = list(csv.reader(open(f"{rd}/v1_{run}_meta.csv"))); m = dict(zip(m[0], m[1]))
    mal = {int(v) + 1 for v in m["malicious_nodes"].split()} if m["malicious_nodes"] else set()
    act = {int(dict(KV.findall(l))["node"]) for l in open(f"{rd}/stderr.log", errors="ignore")
           if l.startswith("[DECISION] ") and "act=DROP" in l} & mal
    return mal, act


def main():
    rep = {"read_only": True, "repo_accessed": False}
    T_rec = json.load(open(f"{FT}/out/thresholds_E1_clean.json"))
    R_rec = json.load(open(f"{FT}/out/fusion_results.json"))
    rep["reproduction"] = {}
    data = {}
    for mode in ("O1", "BPIPE"):
        q, resid, npairs = solve_q(mode)
        # thresholds
        vals = C.defaultdict(list)
        e1nodes = C.defaultdict(list)
        for run in range(12, 22):
            nd = fuse(pairs(mode, f"{DEV}/bpipe_dev/out/{mode}/E1_clean_run_{run}.csv", q))
            for x, s in nd.items():
                for r in RULES:
                    if s[r] is not None:
                        vals[r].append(s[r]); e1nodes[r].append((run, x, s[r]))
        T = {r: sorted(v)[math.ceil(0.95 * len(v)) - 1] for r, v in vals.items()}
        thr_ok = {r: abs(T[r] - T_rec[mode][r]["threshold"]) < 1e-12 and len(vals[r]) == T_rec[mode][r]["eligible_clean_nodes"] for r in RULES}
        # test data
        D = {}
        for run in range(61, 71):
            mal, act = truth("A1", run)
            sc = pairs(mode, f"{FT}/out/opps/{mode}_A1_run_{run}.csv", q)
            D[run] = {"mal": mal, "act": act, "sc": sc, "lie": lie(sc, mal),
                      "clean": fuse(pairs(mode, f"{FT}/out/opps/{mode}_A0_run_{run}.csv", q))}
        # recompute headline counts per rule / condition
        mism = []
        for r in RULES:
            th = T[r]
            c_fa = sum(1 for run in D for x, s in D[run]["clean"].items() if s[r] is not None and s[r] > th)
            c_h = sum(1 for run in D for x, s in D[run]["clean"].items() if s[r] is not None)
            for got, key in ((c_fa, "honest_FA"), (c_h, "honest_eligible")):
                if got != R_rec["methods"][mode]["rules"][r]["clean"][key]:
                    mism.append((r, "clean", key, got))
            for cond in ("attack_no_lie", "attack_lie"):
                fa = h = det = ea = 0
                for run, d in D.items():
                    nd = fuse(d["sc"] if cond == "attack_no_lie" else d["lie"])
                    for x, s in nd.items():
                        if s[r] is None:
                            continue
                        if x in d["act"]:
                            ea += 1; det += s[r] > th
                        elif x not in d["mal"]:
                            h += 1; fa += s[r] > th
                rec = R_rec["methods"][mode]["rules"][r][cond]
                for got, key in ((fa, "honest_FA"), (h, "honest_eligible"), (det, "detected"), (ea, "eligible_active")):
                    if got != rec[key]:
                        mism.append((r, cond, key, got, rec[key]))
        rep["reproduction"][mode] = {"q_solve_max_abs_residual": resid, "pairs_used": npairs, "q_cells": len(q),
                                     "thresholds_match": thr_ok, "count_mismatches": mism}
        data[mode] = (q, T, D, e1nodes)

    # ---------------------------------------------------------------- 3. O1 mechanism diagnostics (primary)
    q, T, D, e1nodes = data["O1"]
    th = T["R3_median3"]
    hon_rows = []
    for run, d in D.items():
        nd_l, nd_t = fuse(d["lie"]), fuse(d["sc"])
        nd_cf = fuse(d["lie"], exclude=frozenset(d["mal"]))        # evaluator-only counterfactual
        for x, s in nd_l.items():
            if x in d["mal"]:
                continue
            obs = s["obs"]; nl = sum(1 for o, _ in obs if o in d["mal"])
            hon_rows.append({"run": run, "x": x, "n_obs": len(obs), "n_liars": nl, "liar_frac": nl / len(obs),
                             "R2_lie": s["R2_median1"], "R3_lie": s["R3_median3"],
                             "R3_truth": nd_t[x]["R3_median3"],
                             "R3_cf": nd_cf[x]["R3_median3"] if x in nd_cf else None,
                             "n_obs_cf": len(nd_cf[x]["obs"]) if x in nd_cf else 0,
                             "honest_obs_r": sorted(p["r"] for o, p in obs if o not in d["mal"]),
                             "liar_obs_r": sorted(p["r"] for o, p in obs if o in d["mal"])})
    elig = [h for h in hon_rows if h["R3_lie"] is not None]
    fa = [h for h in elig if h["R3_lie"] > th]; ok = [h for h in elig if h["R3_lie"] <= th]
    med = lambda v: st.median(v) if v else None                                          # noqa: E731
    pct = lambda v, p: float(np.percentile(v, p)) if v else None                         # noqa: E731
    M = {}
    M["R3_threshold"] = th
    M["honest_R3_eligible"] = len(elig); M["false_alarms_lie"] = len(fa)
    M["FA_group"] = {"n_obs_median": med([h["n_obs"] for h in fa]), "liars_median": med([h["n_liars"] for h in fa]),
                     "liar_frac_median": med([h["liar_frac"] for h in fa]),
                     "share_with_liar_frac_ge_0.5": sum(h["liar_frac"] >= 0.5 for h in fa) / len(fa),
                     "share_with_zero_liars": sum(h["n_liars"] == 0 for h in fa) / len(fa),
                     "flagged_also_when_truthful": sum(1 for h in fa if h["R3_truth"] > th)}
    M["OK_group"] = {"n_obs_median": med([h["n_obs"] for h in ok]), "liars_median": med([h["n_liars"] for h in ok]),
                     "liar_frac_median": med([h["liar_frac"] for h in ok]),
                     "share_with_liar_frac_ge_0.5": sum(h["liar_frac"] >= 0.5 for h in ok) / len(ok),
                     "share_with_zero_liars": sum(h["n_liars"] == 0 for h in ok) / len(ok)}
    # observer-level scores
    M["observer_r"] = {
        "liar_reports_on_honest(all eligible targets)": {"n": sum(len(h["liar_obs_r"]) for h in elig),
            "p5": pct([v for h in elig for v in h["liar_obs_r"]], 5), "median": pct([v for h in elig for v in h["liar_obs_r"]], 50)},
        "honest_reports_FA_targets": {"n": sum(len(h["honest_obs_r"]) for h in fa), "median": pct([v for h in fa for v in h["honest_obs_r"]], 50),
            "p75": pct([v for h in fa for v in h["honest_obs_r"]], 75)},
        "honest_reports_OK_targets": {"n": sum(len(h["honest_obs_r"]) for h in ok), "median": pct([v for h in ok for v in h["honest_obs_r"]], 50),
            "p75": pct([v for h in ok for v in h["honest_obs_r"]], 75)},
        "share_liar_reports_above_threshold": sum(v > th for h in elig for v in h["liar_obs_r"]) / max(1, sum(len(h["liar_obs_r"]) for h in elig))}
    # FA rate by liar fraction band
    bands = [("0", lambda f: f == 0), ("(0,0.25]", lambda f: 0 < f <= 0.25), ("(0.25,0.5)", lambda f: 0.25 < f < 0.5), (">=0.5", lambda f: f >= 0.5)]
    M["FA_by_liar_fraction"] = {b: {"targets": sum(1 for h in elig if fn(h["liar_frac"])), "false_alarms": sum(1 for h in fa if fn(h["liar_frac"]))} for b, fn in bands}
    # score shift: lying vs truthful vs counterfactual for honest eligible
    M["score_shift_lie_minus_truth"] = {"median": med([h["R3_lie"] - h["R3_truth"] for h in elig if h["R3_truth"] is not None]),
                                        "FA_targets_median": med([h["R3_lie"] - h["R3_truth"] for h in fa if h["R3_truth"] is not None])}
    # honest-only median rank position of the lying median
    M["FA_targets_detail"] = sorted([(h["run"], h["x"], h["n_obs"], h["n_liars"], round(h["R3_truth"], 3) if h["R3_truth"] is not None else None,
                                      round(h["R3_lie"], 3), round(h["R3_cf"], 3) if h["R3_cf"] is not None else None, h["n_obs_cf"]) for h in fa])
    # concentration
    M["FA_per_seed"] = dict(sorted(C.Counter(h["run"] for h in fa).items()))
    M["FA_targets_per_seed_eligible"] = dict(sorted(C.Counter(h["run"] for h in elig).items()))
    # three-observer rule: honest nodes eligible under R2 but not R3
    r2only = [h for h in hon_rows if h["R2_lie"] is not None and h["R3_lie"] is None]
    M["R2_only_honest_nodes"] = {"count": len(r2only), "flagged_under_R2_lie": sum(1 for h in r2only if h["R2_lie"] > T["R2_median1"]),
                                 "their_n_obs": [h["n_obs"] for h in r2only], "their_liars": [h["n_liars"] for h in r2only]}
    # ---------------------------------------------------------------- 4. evaluator-only counterfactual
    cf_elig = [h for h in hon_rows if h["R3_cf"] is not None]
    M["counterfactual"] = {
        "definition": "R3 recomputed after removing every report whose observer is a known insider (evaluator knowledge); "
                      "eligibility re-applied (>= 3 remaining judged observers); threshold unchanged",
        "honest_eligible_cf": len(cf_elig), "false_alarms_cf": sum(1 for h in cf_elig if h["R3_cf"] > th),
        "of_the_lying_FAs": {"still_FA": sum(1 for h in fa if h["R3_cf"] is not None and h["R3_cf"] > th),
                             "cleared": sum(1 for h in fa if h["R3_cf"] is not None and h["R3_cf"] <= th),
                             "became_ineligible": sum(1 for h in fa if h["R3_cf"] is None)},
        "new_FAs_not_in_lying": sum(1 for h in cf_elig if h["R3_cf"] > th and not (h["R3_lie"] is not None and h["R3_lie"] > th)),
        "honest_lost_eligibility": sum(1 for h in elig if h["R3_cf"] is None)}
    det = {"lie": [0, 0], "cf": [0, 0], "truth": [0, 0]}
    act_total = 0
    for run, d in D.items():
        act_total += len(d["act"])
        for key, nd in (("lie", fuse(d["lie"])), ("cf", fuse(d["lie"], exclude=frozenset(d["mal"]))), ("truth", fuse(d["sc"]))):
            for x in d["act"]:
                if x in nd and nd[x]["R3_median3"] is not None:
                    det[key][1] += 1; det[key][0] += nd[x]["R3_median3"] > th
    M["counterfactual"]["active_droppers_detected/eligible"] = {k: f"{v[0]}/{v[1]} (of {act_total})" for k, v in det.items()}
    # ---------------------------------------------------------------- 5. clean-run false alarms (R3, O1)
    cl = [(run, x, s["R3_median3"]) for run, d in D.items() for x, s in d["clean"].items() if s["R3_median3"] is not None]
    e1 = [v for _, _, v in e1nodes["R3_median3"]]
    n1 = len(e1); idx = math.ceil(0.95 * n1) - 1
    from math import comb
    p_cal = sum(1 for v in e1 if v > th) / n1
    k_obs = sum(1 for _, _, v in cl if v > th); n2 = len(cl)
    tail = sum(comb(n2, k) * p_cal ** k * (1 - p_cal) ** (n2 - k) for k in range(k_obs, n2 + 1))
    M["clean"] = {"E1_eligible_nodes": n1, "nearest_rank_index": idx, "E1_exceedances(strictly >)": sum(1 for v in e1 if v > th),
                  "E1_exceedance_rate": p_cal, "ties_at_threshold_E1": sum(1 for v in e1 if v == th),
                  "test_nodes": n2, "test_FA": k_obs, "test_FA_rate": k_obs / n2,
                  "binomial_P(X>=obs | p=E1 rate, independent nodes)": tail,
                  "test_FA_per_seed": dict(sorted(C.Counter(r for r, _, v in cl if v > th).items())),
                  "E1_exceed_per_seed": dict(sorted(C.Counter(r for r, _, v in e1nodes["R3_median3"] if v > th).items())),
                  "E1_score_p50_p95": [pct(e1, 50), pct(e1, 95)], "test_score_p50_p95": [pct([v for *_, v in cl], 50), pct([v for *_, v in cl], 95)],
                  "test_ties_at_threshold": sum(1 for *_, v in cl if v == th)}
    rep["O1_mechanism"] = M
    with open(f"{OUT}/diag_results.json", "x") as fh:
        json.dump(rep, fh, indent=1, sort_keys=True, default=str)
    print(json.dumps(rep, indent=1, default=str))


if __name__ == "__main__":
    main()
