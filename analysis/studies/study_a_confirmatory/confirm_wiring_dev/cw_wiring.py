"""DEVELOPMENT-ONLY / CONFIRMATORY WIRING (synthetic-only stage) - NOT FINAL EVIDENCE.
Connects opportunity tables -> label-free common judged set -> label-only precheck -> (approved) scoring and the
conditional-bootstrap evaluation driver, in the D01/D02 order, fail-closed. Real-data execution is NOT implemented:
run_real() refuses at the master switch before reading any file. Scoring/evaluation modules are imported lazily, only
inside stage_evaluate(), so precheck-only execution never loads them."""
import collections as C, json, os, sys
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.dirname(HERE)
for _p in (f"{DEV}/bpeval_dev", f"{DEV}/precheck_dev", f"{DEV}/confirm_eval_dev", f"{DEV}/confirm_pipeline_v1"):
    if _p not in sys.path:
        sys.path.insert(0, _p)
import cp_common as K                                            # gates (master switch off)
from cp_precheck_run import precheck_from_counts                 # label-only precheck (no score/eval imports)
from bpeval_validate import read_opps, cross_check, ValidationError
from precheck_core import node_universe, design_counts, undefined_probability
import ce_core as X                                              # standard-library statements only

N_REF = 14
PARAMS = ("epsilon", "gamma", "B", "rng_seed", "delta")


class WiringAnomaly(RuntimeError):
    pass


def check_params(params):
    if not isinstance(params, dict) or set(params) != set(PARAMS):
        raise ValueError(f"params must contain exactly {PARAMS} (no defaults)")
    if not (isinstance(params["epsilon"], Fraction) and isinstance(params["delta"], Fraction)
            and isinstance(params["gamma"], str) and type(params["B"]) is int and type(params["rng_seed"]) is int):
        raise ValueError("epsilon/delta Fractions, gamma decimal string, B and rng_seed ints")


def load_aligned(S, paths):
    """paths: {seed: (o1_path, bpipe_path)}. Strict validation and O1/B-PIPE alignment per seed."""
    if len(set(S)) != len(S) or sorted(paths) != sorted(S):
        raise ValueError("paths must cover exactly the (duplicate-free) seed list")
    out = {}
    for s in S:
        rO, rB = read_opps(paths[s][0], "O1", s), read_opps(paths[s][1], "BPIPE", s)
        cross_check(rO, rB)
        out[s] = (rO, rB)
    return out


def pair_counts(rows):
    return dict(C.Counter((r["o"], r["x"]) for r in rows if r["out"] != "OTHER-UP"))


def common_judged_and_classes(S, cO, cB, labels):
    """C1 = pairs judged (n >= 14) by both methods; O1-judged within B-PIPE-judged asserted; E2-6 H / D."""
    C1, H, D = [], [], []
    for s in S:
        jO = {k for k, n in cO[s].items() if n >= N_REF}
        jB = {k for k, n in cB[s].items() if n >= N_REF}
        if not jO <= jB:
            raise ValueError(f"seed {s}: an O1-judged pair is not B-PIPE-judged")
        for (o, x) in sorted(jO & jB):
            C1.append((s, o, x))
            lab = labels[s]
            if x in lab["malicious"] and x not in lab["active"]:
                continue
            (D if x in lab["active"] else H).append((s, o, x))
    return C1, H, D


def stage_precheck(S, aligned, labels, epsilon):
    """Label-only. Passes only S, pair counts, labels and epsilon to the approved precheck; cross-checks P exactly."""
    cO = {s: pair_counts(aligned[s][0]) for s in S}
    cB = {s: pair_counts(aligned[s][1]) for s in S}
    pre = precheck_from_counts(list(S), cO, cB, labels, epsilon)
    C1, H, D = common_judged_and_classes(S, cO, cB, labels)
    U, cls = node_universe(list(S), H, D)
    P2 = undefined_probability(design_counts(list(S), U, cls))[0]
    if Fraction(pre["P"]) != P2:
        raise WiringAnomaly(f"precheck P {pre['P']} != wiring P {P2}")
    return pre, C1, H, D


def stage_evaluate(S, aligned, H, D, cal_O1, cal_B, params, pre):
    import bpeval_score                                           # lazy: scoring stage only
    import ce_driver                                              # lazy: evaluation stage only
    sc = {}
    for mode, idx, cal in (("O1", 0, cal_O1), ("BPIPE", 1, cal_B)):
        sc[mode] = {}
        for s in S:
            for p in bpeval_score.score(aligned[s][idx], mode, cal):
                sc[mode][(s, p["o"], p["x"])] = {"r": p["r"], "judged": p["judged"]}
    res = ce_driver.evaluate(list(S), H, D, sc["O1"], sc["BPIPE"], **params)
    if "precheck" in res and res["precheck"]["P_exact"] != pre["P"]:
        raise WiringAnomaly(f"driver P {res['precheck']['P_exact']} != precheck P {pre['P']}")
    return res


def run_staged(S, paths, label_provider, cal_provider, params, approvals):
    """Fixed order; fail-closed. approvals: {"label_only_precheck": str, "scoring_evaluation": str} (explicit)."""
    log = []
    check_params(params); log.append("params")
    if not (isinstance(approvals, dict) and isinstance(approvals.get("label_only_precheck"), str)
            and approvals["label_only_precheck"].strip()):
        return {"stages": log, "outcome": "STOPPED_NO_LABEL_PRECHECK_APPROVAL"}
    log.append("approval_label_only_precheck")
    aligned = load_aligned(S, paths); log.append("load_align")
    labels = {s: label_provider(s) for s in S}; log.append("labels")
    try:
        pre, C1, H, D = stage_precheck(S, aligned, labels, params["epsilon"])
    except WiringAnomaly as e:
        return {"stages": log, "outcome": "PIPELINE_ANOMALY", "statement": X.STATEMENTS["PIPELINE_ANOMALY"].format(
            stage="the precheck", check=str(e))}
    log.append("precheck")
    out = {"stages": log, "precheck": pre, "C1_size": len(C1), "H_size": len(H), "D_size": len(D)}
    if pre["decision"] == "NOT_ESTIMABLE_OBSERVED_CLASS_MISSING":
        return dict(out, outcome="NOT_ESTIMABLE_B", statement=X.STATEMENTS["NOT_ESTIMABLE_B"].format(
            cls="active-dropper" if not D else "honest"))
    if pre["decision"] == "NOT_ESTIMABLE":
        return dict(out, outcome="NOT_ESTIMABLE_A", statement=X.STATEMENTS["NOT_ESTIMABLE_A"].format(P=f"{pre['P_float']:.6g}"))
    if pre["decision"] != "ESTIMABLE":
        return dict(out, outcome="PIPELINE_ANOMALY", statement=X.STATEMENTS["PIPELINE_ANOMALY"].format(
            stage="the precheck", check=f"unexpected decision {pre['decision']}"))
    if not (isinstance(approvals.get("scoring_evaluation"), str) and approvals["scoring_evaluation"].strip()):
        return dict(out, outcome="STOPPED_NO_SCORING_EVALUATION_APPROVAL")
    log.append("approval_scoring_evaluation")
    cal_O1, cal_B = cal_provider("O1"), cal_provider("BPIPE"); log.append("calibration")
    try:
        res = stage_evaluate(S, aligned, H, D, cal_O1, cal_B, params, pre)
    except WiringAnomaly as e:
        return dict(out, outcome="PIPELINE_ANOMALY", statement=X.STATEMENTS["PIPELINE_ANOMALY"].format(
            stage="the evaluation", check=str(e)))
    log += ["scoring", "evaluate"]
    return dict(out, outcome=res["outcome"], evaluation=res)


def run_real(config_path):
    """Real-data entry point. Refuses at the master switch BEFORE reading any file; no real-data code exists here."""
    if not K.REAL_DATA_ENABLED:
        raise K.GateClosed("GATE CLOSED: master switch off (real-data wiring is not enabled in this stage)")
    cfg = K.load_config(config_path)
    K.require_gate(cfg, "label_only_precheck")
    K.require_gate(cfg, "scoring_evaluation")
    raise NotImplementedError("real-data execution is not authorised in this stage")


def write_result(res, path):
    p = os.path.abspath(path)
    K.require(p.startswith(HERE + "/") and not os.path.exists(p), f"write boundary / refuse to overwrite: {p}")
    with open(p, "x") as fh:
        json.dump(res, fh, indent=1, sort_keys=True, default=str)
    return p
