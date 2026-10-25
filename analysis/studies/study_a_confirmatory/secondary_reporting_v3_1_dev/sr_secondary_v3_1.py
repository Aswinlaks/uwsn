"""DEVELOPMENT-ONLY / SECONDARY REPORT v3.1 (decision records D05 + D06) - pure computation of the `false_alarm` and
`detection_tdr` sections of secondary_report.json from in-memory scores, labels and thresholds.
v3.1 = secondary_reporting_dev/sr_secondary.py (locked, unchanged) plus D06: an interval PIPELINE ANOMALY raises
SecondaryAnomaly (the whole report becomes SECONDARY_ERROR - no partial metrics); status COMPLETE; the marginal-interval
caveat; the score provenance is recorded; build_score_map / compare_score_maps (strict pair identity, duplicate keys,
bit-exact r) for the adapter's score-consistency protection. Standard library + ce_core; numpy and the
frozen E2-8 draw_replicate / pct are used lazily through the pinned ce_driver (scoring stage only). It never reads files
except in load_frozen_thresholds(), which only the gated real-data entry point calls.
Secondary results are DESCRIPTIVE and never modify the primary verdict."""
import json, math, os, sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.dirname(HERE)
if f"{DEV}/confirm_eval_dev" not in sys.path:
    sys.path.insert(0, f"{DEV}/confirm_eval_dev")
import ce_core as X

D05_FILE = "DECISION_RECORD_D05_SECONDARY_REPORTING_DEVELOPMENT_ONLY.md"
D05_MD5 = "8a71023e29ef13cdef066a9359525ff3"
D05_PATH = f"{DEV}/secondary_reporting_dev/{D05_FILE}"
D06_FILE = "DECISION_RECORD_D06_SECONDARY_REPORT_CONVENTIONS_DEVELOPMENT_ONLY.md"
D06_MD5 = "fe162834b4b288e08d4d65ae3a1a0f12"
D06_PATH = f"{DEV}/decision_record_d06_dev/{D06_FILE}"
DECISION_RECORDS = [{"file": D05_FILE, "md5": D05_MD5}, {"file": D06_FILE, "md5": D06_MD5}]
RECORD_TYPE = "secondary_report_v1_1"
THRESHOLD_RECORD = f"{DEV}/e1_threshold_calibration_dev/run1/E1_FA_THRESHOLDS.json"
THRESHOLD_RECORD_MD5 = "2a8166065e53ef1570febe3eab728624"
CALIBRATION_RECORD_MD5 = "42acdcf8bbbb5555527abadde17d0719"
D05_HEX = {"O1": {"pair": "0x1.0623c4ce61428p-1", "node": "0x1.63942f4f6f59ap-1"},
           "BPIPE": {"pair": "0x1.01f5ba44b6e33p-1", "node": "0x1.1a2505c85d7bfp-1"}}
METHODS, UNITS = ("O1", "BPIPE"), ("pair", "node")
TOL = 1e-12
COVERAGE = "With ten seed clusters, the nominal coverage of this interval has not been established."
ZERO_RISK = "This is not evidence of zero underlying false-alarm risk."
DESCRIPTIVE = "Secondary results are descriptive and do not modify the primary verdict."
MARGINAL = ("Each false-alarm interval is a separate marginal interval; the intervals are not joint and must not be used "
            "for joint comparisons between secondary metrics.")
CONVENTION = ("seed-then-node cluster bootstrap (frozen E2-8 draw_replicate): the G seeds drawn with replacement, then within "
              "each drawn seed its eligible units (the method's honest judged nodes) drawn with replacement; pair-level replicates "
              "weight each honest judged pair by its node's multiplicity; a replicate with no honest unit is UNDEFINED and is "
              "discarded (conditional exclusion, D05 sec. 3) - never filled; the first B valid replicates are kept within the cap; "
              "95 % percentile interval by the D02 sec. 4 exact convention with the frozen float pct cross-check (1e-12); "
              "a fresh numpy PCG64(rng_seed) per method x unit")


class SecondaryInputError(ValueError):
    pass


class SecondaryAnomaly(RuntimeError):
    """An interval ended in a PIPELINE ANOMALY (cap or cross-check): the whole secondary report is withheld (D06 sec. 6.1)."""
    def __init__(self, detail):
        super().__init__(f"{detail['method']} {detail['unit']} false-alarm interval: {detail['statement']}")
        self.detail = detail


class ScoreConsistencyError(RuntimeError):
    pass


def _bits(r):
    if r is None:
        return None
    if type(r) is not float:
        raise ScoreConsistencyError(f"score of type {type(r).__name__} (float or None required)")
    return r.hex()


def build_score_map(S, scored):
    """scored: {method: {seed: [{"o", "x", "r", "judged"}, ...]}} -> {method: {(s, o, x): {"r", "judged"}}}.
    Strict: exactly the methods and seeds, no duplicated pair key (a dict would overwrite it silently)."""
    if not (isinstance(scored, dict) and set(scored) == set(METHODS)):
        raise ScoreConsistencyError("scored records must cover exactly {O1, BPIPE}")
    out = {}
    for m in METHODS:
        if set(scored[m]) != set(S):
            raise ScoreConsistencyError(f"{m}: scored records do not cover exactly the seed list")
        out[m] = {}
        for s in S:
            for p in scored[m][s]:
                key = (s, p["o"], p["x"])
                if key in out[m]:
                    raise ScoreConsistencyError(f"{m}: duplicated pair key {key}")
                _bits(p["r"])
                out[m][key] = {"r": p["r"], "judged": p["judged"]}
    return out


def compare_score_maps(primary, secondary):
    """Exact agreement of pair identities, judged flags and r bit patterns, per method. Raises on any difference."""
    summary = {}
    for m in METHODS:
        a, b = primary.get(m), secondary.get(m)
        if not (isinstance(a, dict) and isinstance(b, dict)):
            raise ScoreConsistencyError(f"{m}: score map missing")
        miss, extra = sorted(set(a) - set(b)), sorted(set(b) - set(a))
        jd = sorted(k for k in set(a) & set(b) if a[k]["judged"] != b[k]["judged"])
        rd = sorted(k for k in set(a) & set(b) if _bits(a[k]["r"]) != _bits(b[k]["r"]))
        if miss or extra or jd or rd:
            raise ScoreConsistencyError(f"{m}: primary/secondary scores differ: {len(miss)} missing {miss[:3]}, {len(extra)} extra "
                                        f"{extra[:3]}, {len(jd)} judged-flag {jd[:3]}, {len(rd)} score {rd[:3]}")
        summary[m] = {"pairs": len(a), "judged": sum(1 for v in a.values() if v["judged"])}
    return summary


def _md5(path):
    import hashlib
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def load_frozen_thresholds(path=THRESHOLD_RECORD):
    """Real-data path only: the locked E1 record, md5-verified, bit patterns equal to D05."""
    if _md5(path) != THRESHOLD_RECORD_MD5:
        raise SecondaryInputError("E1 threshold record md5 differs from D05")
    rec = json.load(open(path))["thresholds"]
    out = {}
    for m in METHODS:
        out[m] = {}
        for u in UNITS:
            t = rec[m][u]
            tau = float.fromhex(D05_HEX[m][u])
            if t["tau_hex"] != D05_HEX[m][u] or float(t["tau_repr"]) != tau:
                raise SecondaryInputError(f"{m} {u} threshold differs from D05")
            out[m][u] = tau
    return out, {"record": os.path.relpath(path, DEV), "md5": THRESHOLD_RECORD_MD5, "calibration_record_md5": CALIBRATION_RECORD_MD5,
                 "decision_record": D05_FILE, "decision_record_md5": D05_MD5,
                 "decision_records": DECISION_RECORDS}


def validate_thresholds(th):
    if not (isinstance(th, dict) and set(th) == set(METHODS) and all(isinstance(th[m], dict) and set(th[m]) == set(UNITS) for m in METHODS)):
        raise SecondaryInputError("thresholds must be exactly {O1, BPIPE} x {pair, node}")
    for m in METHODS:
        for u in UNITS:
            v = th[m][u]
            if type(v) is not float or not math.isfinite(v):
                raise SecondaryInputError(f"threshold {m} {u} must be a finite float")
    return th


def validate_inputs(S, scores, labels):
    if not (isinstance(S, list) and S and all(type(s) is int for s in S) and len(set(S)) == len(S)):
        raise SecondaryInputError("S must be a non-empty list of distinct integer seeds")
    if not (isinstance(scores, dict) and set(scores) == set(METHODS)):
        raise SecondaryInputError("scores must be exactly {O1, BPIPE}")
    for m in METHODS:
        for k, v in scores[m].items():
            if not (isinstance(k, tuple) and len(k) == 3 and k[0] in S):
                raise SecondaryInputError(f"{m}: bad pair key {k!r}")
            if v.get("judged") not in (0, 1):
                raise SecondaryInputError(f"{m} {k}: judged must be 0 or 1")
            if v["judged"] and not (type(v.get("r")) is float and math.isfinite(v["r"])):
                raise SecondaryInputError(f"{m} {k}: a judged pair needs a finite float score")
    if not (isinstance(labels, dict) and set(labels) == set(S)):
        raise SecondaryInputError("labels must cover exactly the seed list")
    for s in S:
        lab = labels[s]
        if not (isinstance(lab, dict) and set(lab) == {"malicious", "active"} and lab["active"] <= lab["malicious"]):
            raise SecondaryInputError(f"seed {s}: labels must be {{malicious, active}} with active within malicious")


def p_undefined(e, G):
    """Exact P(a replicate has no honest unit) = (e/G)^G under G-seed with-replacement resampling."""
    return Fraction(e, G) ** G


def estimable(P, eps):
    return P <= eps


def _rate(k, n):
    return {"k": k, "n": n, "rate_exact": f"{k}/{n}" if n else None, "rate_float": repr(k / n) if n else None}


def _fa_units(S, sc, lab, tau_pair, tau_node):
    hp = sorted(k for k, v in sc.items() if v["judged"] and k[2] not in lab[k[0]]["malicious"])
    node_max = {}
    for k in hp:
        node_max[(k[0], k[2])] = max(sc[k]["r"], node_max.get((k[0], k[2]), sc[k]["r"]))
    pair_flag = {k: sc[k]["r"] > tau_pair for k in hp}
    node_flag = {u: r > tau_node for u, r in node_max.items()}
    U = {s: sorted(x for (s2, x) in node_max if s2 == s) for s in S}
    pair_w = {}                                              # per node: (number of honest judged pairs, flagged)
    for k in hp:
        t, f = pair_w.get((k[0], k[2]), (0, 0))
        pair_w[(k[0], k[2])] = (t + 1, f + int(pair_flag[k]))
    node_w = {u: (1, int(f)) for u, f in node_flag.items()}
    return pair_flag, node_flag, pair_w, node_w, U


def _interval(weights, U, S, *, eps, B, cap, rng_seed, draw, pct):
    G = len(S)
    e = sum(1 for s in S if not U[s])
    P = p_undefined(e, G)
    out = {"method": CONVENTION, "level": "0.95", "seeds_G": G, "e_seeds_without_honest_units": e, "P_undefined_exact": str(P),
           "P_undefined_float": repr(float(P)), "epsilon": str(eps), "B": B, "cap": cap, "generator": f"numpy PCG64({rng_seed}), fresh"}
    if not estimable(P, eps):
        return dict(out, status="NOT_ESTIMABLE", reason=f"P(undefined) = ({e}/{G})^{G} = {float(P):.6g} exceeds epsilon = {eps}",
                    draws=0, discarded_undefined=0)
    if draw is None or pct is None:
        import ce_driver                                     # lazy: numpy + frozen draw_replicate / pct (scoring stage only)
        draw, pct = draw or ce_driver.draw_replicate, pct or ce_driver.frozen_pct
    import numpy as np
    rng = np.random.Generator(np.random.PCG64(rng_seed))
    vals, draws, disc = [], 0, 0
    while len(vals) < B:
        if draws >= cap:
            return dict(out, status="PIPELINE_ANOMALY", draws=draws, discarded_undefined=disc, valid=len(vals),
                        statement=X.STATEMENTS["PIPELINE_ANOMALY"].format(stage="the secondary false-alarm bootstrap",
                                  check=f"the {cap}-draw cap was reached with {len(vals)} valid replicates ({disc} undefined)"))
        _, occ = draw(rng, S, U)
        draws += 1
        num = den = 0
        for s, nu in occ:
            if nu is None:
                continue
            for j in nu:
                t, f = weights[(s, U[s][int(j)])]
                num += f; den += t
        if den == 0:
            disc += 1
            continue
        vals.append(Fraction(num, den))
    xs = sorted(vals)
    L, Uq = X.exact_percentile(xs, X.Q_LO), X.exact_percentile(xs, X.Q_HI)
    fl = [float(v) for v in vals]
    fL, fU = pct(fl, float(X.Q_LO)), pct(fl, float(X.Q_HI))
    gap = max(abs(fL - float(L)), abs(fU - float(Uq)))
    rec = dict(out, draws=draws, discarded_undefined=disc, valid=len(vals), lower_exact=str(L), upper_exact=str(Uq),
               lower_repr=repr(float(L)), upper_repr=repr(float(Uq)), cross_check={"frozen_pct_lower": repr(fL),
               "frozen_pct_upper": repr(fU), "max_abs_gap": repr(gap), "tolerance": TOL})
    if gap > TOL:
        return dict(rec, status="PIPELINE_ANOMALY", statement=X.STATEMENTS["PIPELINE_ANOMALY"].format(
            stage="the secondary false-alarm interval cross-check", check=f"the frozen float percentile differs by more than {TOL}"))
    return dict(rec, status="ESTIMABLE", collapsed=(L == Uq), caveat=COVERAGE)


def secondary_report(S, scores, labels, thresholds, *, epsilon, B, cap, rng_seed, threshold_provenance, primary_outcome,
                     score_provenance, draw=None, pct=None):
    """All inputs in memory. Raises SecondaryInputError on invalid input and SecondaryAnomaly on an interval PIPELINE
    ANOMALY; the caller isolates both (SECONDARY_ERROR). Returns only complete reports."""
    if not (isinstance(score_provenance, dict) and score_provenance):
        raise SecondaryInputError("score_provenance required")
    if not (isinstance(epsilon, Fraction) and type(B) is int and B > 1 and type(cap) is int and cap >= B and type(rng_seed) is int):
        raise SecondaryInputError("epsilon Fraction, B int > 1, cap int >= B, rng_seed int")
    validate_thresholds(thresholds)
    validate_inputs(S, scores, labels)
    fa, dt = {}, {}
    for m in METHODS:
        sc, tp, tn = scores[m], thresholds[m]["pair"], thresholds[m]["node"]
        pair_flag, node_flag, pair_w, node_w, U = _fa_units(S, sc, labels, tp, tn)
        fa[m] = {}
        for unit, flags, w, tau, desc in (("pair", pair_flag, pair_w, tp, "judged honest pair (seed, O, X)"),
                                          ("node", node_flag, node_w, tn, "honest judged node (seed, X); value = max judged-pair r")):
            k = sum(1 for v in flags.values() if v)
            per_seed = [{"seed": s, "k": sum(1 for key, v in flags.items() if key[0] == s and v),
                         "n": sum(1 for key in flags if key[0] == s)} for s in S]
            iv = _interval(w, U, S, eps=epsilon, B=B, cap=cap, rng_seed=rng_seed, draw=draw, pct=pct)
            if iv["status"] == "PIPELINE_ANOMALY":
                raise SecondaryAnomaly(dict(iv, method=m, unit=unit))
            iv["interpretation"] = "marginal"
            if iv["status"] == "ESTIMABLE" and k == 0 and iv.get("collapsed"):
                iv["zero_count_statement"] = ZERO_RISK
            fa[m][unit] = dict(_rate(k, len(flags)), unit=desc, threshold_repr=repr(tau), threshold_hex=tau.hex(),
                               rule="flag iff score > threshold (strict)", per_seed=per_seed, interval=iv)
        act = {(s, x) for s in S for x in labels[s]["active"]}
        det = {(s, x): any(v["judged"] and v["r"] > tn for kk, v in sc.items() if kk[0] == s and kk[2] == x) for (s, x) in act}
        tdr_pairs = {kk: v["r"] > tp for kk, v in sc.items() if v["judged"] and kk[2] in labels[kk[0]]["active"]}
        dt[m] = {
            "node_detection": dict(_rate(sum(det.values()), len(det)), unit="active dropper (seed, X); denominator = all active "
                                   "droppers; unjudged droppers count as missed", threshold_repr=repr(tn), threshold_hex=tn.hex(),
                                   per_seed=[{"seed": s, "k": sum(1 for (s2, x), v in det.items() if s2 == s and v),
                                              "n": sum(1 for (s2, x) in det if s2 == s)} for s in S]),
            "pair_tdr": dict(_rate(sum(tdr_pairs.values()), len(tdr_pairs)), unit="judged active-dropper pair (seed, O, X)",
                             threshold_repr=repr(tp), threshold_hex=tp.hex(),
                             per_seed=[{"seed": s, "k": sum(1 for kk, v in tdr_pairs.items() if kk[0] == s and v),
                                        "n": sum(1 for kk in tdr_pairs if kk[0] == s)} for s in S])}
    return {"record_type": RECORD_TYPE, "status": "COMPLETE", "nature": "SECONDARY, DESCRIPTIVE - does not modify the primary verdict",
            "primary_outcome_unchanged": primary_outcome, "decision_records": DECISION_RECORDS, "score_provenance": score_provenance,
            "metric_order": [f"{m}/{u}" for m in METHODS for u in UNITS],
            "nominal_alpha": "0.05", "label_rule": "E2-5: honest = not in malicious_nodes (inactive-malicious not honest); active = "
            ">= 1 DROP", "thresholds_provenance": threshold_provenance, "resampling_convention": CONVENTION,
            "false_alarm": fa, "detection_tdr": dt,
            "caveats": [COVERAGE, ZERO_RISK + " (applies whenever an observed count is zero and its interval collapses to [0, 0])",
                        "No calibration success / failure test is made; the realised rate does not alter alpha.", MARGINAL,
                        "Node-level detection and pair-level TDR are counts and point estimates only (no intervals).", DESCRIPTIVE]}
