#!/usr/bin/env python3
"""DEVELOPMENT-ONLY / CONFIRMATORY PIPELINE v1 - gated undefined-replicate precheck (label-only).
precheck_from_counts() is pure: label-free common set C1 from per-pair O1 / B-PIPE MATCH+SILENT counts (judged n >= 14
for both; O1-judged within B-PIPE-judged asserted), E2-6 H / D from labels, U via precheck_core.node_universe over the
FULL seed list, P via precheck_core (exact Fraction), decision via precheck_core.decide (epsilon None -> PENDING).
Outputs only P, abar/bbar/cbar, G, empty-seed count, decision and booleans (no per-seed counts, no scores).
This module never imports a scorer, metrics, evaluator, bootstrap or numpy.
usage (gated): cp_precheck_run.py <config.json> <out_json>"""
import collections as C, json, os, sys
from fractions import Fraction
import cp_common as K

sys.path.insert(0, K.PRECHECK_DIR)
from precheck_core import node_universe, design_counts, undefined_probability, decide

N_REF = 14


def precheck_from_counts(S, counts_O1, counts_B, labels, epsilon):
    """S: full predeclared seed list. counts_*: {run: {(o, x): n_match_plus_silent}}. labels: {run: {malicious, active}}.
    epsilon: None | Fraction | decimal string."""
    if sorted(counts_O1) != sorted(S) or sorted(counts_B) != sorted(S) or sorted(labels) != sorted(S):
        raise ValueError("counts and labels must cover exactly the seed list")
    C1 = []
    for s in S:
        jO = {k for k, n in counts_O1[s].items() if n >= N_REF}
        jB = {k for k, n in counts_B[s].items() if n >= N_REF}
        if not jO <= jB:
            raise ValueError(f"seed {s}: an O1-judged pair is not B-PIPE-judged")
        C1 += [(s, o, x) for (o, x) in sorted(jO & jB)]
    H, D = [], []
    for (s, o, x) in C1:                                                # E2-6
        lab = labels[s]
        if x in lab["malicious"] and x not in lab["active"]:
            continue
        (D if x in lab["active"] else H).append((s, o, x))
    observed_both = bool(H) and bool(D)
    U, cls = node_universe(list(S), H, D)
    counts = design_counts(list(S), U, cls)
    P, a, b, c = undefined_probability(counts)
    decision = decide(P, epsilon) if observed_both else "NOT_ESTIMABLE_OBSERVED_CLASS_MISSING"
    return {"G": len(S), "empty_seeds": sum(1 for n, _ in counts if n == 0), "P": str(P), "P_float": float(P),
            "abar": str(a), "bbar": str(b), "cbar": str(c), "epsilon": None if epsilon is None else str(epsilon),
            "decision": decision, "guards": {"observed_H_and_D_present": observed_both, "C1_label_free": True,
                                             "O1_judged_within_BPIPE_judged": True}}


def counts_from_file(path, mode, run):
    sys.path.insert(0, K.BPEVAL_DIR)
    from bpeval_validate import read_opps                               # strict validation; not a scorer
    acc = C.Counter()
    for r in read_opps(path, mode, run):
        if r["out"] != "OTHER-UP":
            acc[(r["o"], r["x"])] += 1
    return dict(acc)


if __name__ == "__main__":
    cfg = K.load_config(sys.argv[1])
    K.require_gate(cfg, "label_only_precheck")
    K.check_frozen()
    from cp_label_gate import load_labels_label_only
    confirm_out_path = K.confirm_out_path
    pop = cfg["population"]
    S = list(K.POPULATIONS[pop]["seeds"])
    K.require(list(cfg["seeds"]) == S, "config seeds differ from the population table")
    cO = {s: counts_from_file(confirm_out_path("O1", pop, s), "O1", s) for s in S}
    cB = {s: counts_from_file(confirm_out_path("BPIPE", pop, s), "BPIPE", s) for s in S}
    labs = {s: load_labels_label_only(cfg, pop, s) for s in S}
    eps = cfg["epsilon"]
    res = precheck_from_counts(S, cO, cB, labs, None if eps is None else Fraction(str(eps)))
    for m in ("bpeval_score", "bpeval_metrics", "bpeval_evaluate", "cp_bootstrap", "numpy"):
        K.require(m not in sys.modules, f"{m} loaded by the precheck pathway")
    json.dump(dict(res, banner=K.BANNER, population=pop), open(K.inside(sys.argv[2], "results"), "x"), indent=1)
    print(json.dumps({k: res[k] for k in ("G", "P_float", "decision")}))
