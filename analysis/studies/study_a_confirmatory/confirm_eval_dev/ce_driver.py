#!/usr/bin/env python3
"""DEVELOPMENT-ONLY / CONFIRMATORY SCORING-EVALUATION DRIVER (synthetic-only stage) - NOT FINAL EVIDENCE.
evaluate() implements D01 + D02 on in-memory inputs. All parameters are required (no defaults). The only test-only
injection points are `rng` (mock generator) and `pct_fn` (perturbed float percentile, to demonstrate the anomaly).
The CLI is gated by confirm_pipeline_v1's 'scoring_evaluation' gate (master switch off) and is fail-closed; there is
no real-data loading code in this stage. Frozen draw_replicate / AUCIndex / pct are AST-extracted (md5-verified)."""
import ast, json, os, sys
from fractions import Fraction
import numpy as np

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, f"{DEV}/confirm_pipeline_v1")
sys.path.insert(0, f"{DEV}/precheck_dev")
import cp_common as K                                              # gates, md5 guards (read-only reference)
from precheck_core import node_universe, design_counts, undefined_probability, decide
import ce_core as X

_E2 = f"{K.E2DIR}/e2_evaluate.py"
K.require(K.md5(_E2) == K.FROZEN_MD5[_E2], "e2_evaluate.py md5")
_t = ast.parse(open(_E2).read(), _E2)
_ns = {"np": np}
exec(compile(ast.Module(body=[n for n in _t.body if isinstance(n, (ast.FunctionDef, ast.ClassDef))
                              and n.name in ("draw_replicate", "AUCIndex", "pct")], type_ignores=[]), _E2, "exec"), _ns)
draw_replicate, AUCIndex, frozen_pct = _ns["draw_replicate"], _ns["AUCIndex"], _ns["pct"]
TOL = 1e-12                                                       # D02 cross-check tolerance (absolute)


class CapExhausted(RuntimeError):
    pass


def _validate(sO, sB, H, D, S):
    for k in H + D:
        for s in (sO, sB):
            if k not in s or s[k].get("judged") != 1 or not isinstance(s[k].get("r"), float):
                raise ValueError(f"pair {k}: missing, unjudged or non-float score")
    if len(set(H) | set(D)) != len(H) + len(D):
        raise ValueError("duplicate pair keys, or a pair in both H and D")


def conditional_bootstrap_exact(sO, sB, H, D, S, B, rng_seed, max_draws, rng=None):
    """The cp_bootstrap rule (discard undefined draws; first B valid; cap) with, for each valid draw, the float
    dAUC* (frozen AUCIndex) and the exact dAUC* = (N_O - N_B) / (2 sD sH) from the integer counts."""
    if not (type(B) is int and B > 0) or not (type(max_draws) is int and max_draws >= B):
        raise ValueError("B must be a positive int and max_draws an int >= B")
    if not H or not D:
        raise ValueError("H and D must be non-empty")
    _validate(sO, sB, H, D, S)
    S = list(S)
    U, _ = node_universe(S, H, D)
    off, tot = {}, 0
    for s in S:
        off[s] = tot; tot += len(U[s])
    gidx = {(s, x): off[s] + i for s in S for i, x in enumerate(U[s])}
    iH = np.array([gidx[(k[0], k[2])] for k in H], dtype=np.int64)
    iD = np.array([gidx[(k[0], k[2])] for k in D], dtype=np.int64)
    idx = {}
    for name, sc in (("O", sO), ("B", sB)):
        rD, rH = np.array([sc[k]["r"] for k in D]), np.array([sc[k]["r"] for k in H])
        order = np.argsort(rH, kind="stable")
        rHs = rH[order]
        idx[name] = (AUCIndex(list(rD), list(rH)), order, np.searchsorted(rHs, rD, "left"), np.searchsorted(rHs, rD, "right"))
    rng = np.random.Generator(np.random.PCG64(rng_seed)) if rng is None else rng
    fl, ex, draws, disc = [], [], 0, 0
    while len(fl) < B:
        if draws >= max_draws:
            raise CapExhausted(f"max_draws={max_draws} reached with {len(fl)} valid replicates ({disc} discarded)")
        _, occ = draw_replicate(rng, S, U)
        draws += 1
        cnt = np.zeros(tot)
        for s, nu in occ:
            if nu is not None:
                cnt[off[s]:off[s] + len(U[s])] += np.bincount(nu, minlength=len(U[s]))
        mD, mH = cnt[iD], cnt[iH]
        vO, vB = idx["O"][0](mD, mH), idx["B"][0](mD, mH)
        if vO is None or vB is None:
            disc += 1
            continue
        mDi, mHi = mD.astype(np.int64), mH.astype(np.int64)
        assert np.array_equal(mDi, mD) and np.array_equal(mHi, mH)
        sD, sH = int(mDi.sum()), int(mHi.sum())
        Ns = {}
        for name in ("O", "B"):
            _, order, lo, hi = idx[name]
            cw = np.concatenate(([0], np.cumsum(mHi[order])))
            Ns[name] = int(np.dot(mDi, 2 * cw[lo] + (cw[hi] - cw[lo])))
        fl.append(vO - vB)
        ex.append(Fraction(Ns["O"] - Ns["B"], 2 * sD * sH))
    return np.array(fl), ex, {"draws": draws, "discarded": disc}


def verdict_from_replicates(ex, fl, delta, pct_fn=None):
    """Exact sort, exact L / U (D02 indices), frozen float percentile cross-check, exact V1-V6."""
    B = len(ex)
    if B != len(fl) or B < 2:
        raise ValueError("replicate arrays must have equal length >= 2")
    xs = sorted(ex)
    L, U = X.exact_percentile(xs, X.Q_LO), X.exact_percentile(xs, X.Q_HI)
    pct = frozen_pct if pct_fn is None else pct_fn
    fL, fU = pct(np.asarray(fl), float(X.Q_LO)), pct(np.asarray(fl), float(X.Q_HI))
    dL, dU = abs(fL - float(L)), abs(fU - float(U))
    rec = {"L_exact": str(L), "U_exact": str(U), "L_float_of_exact": repr(float(L)), "U_float_of_exact": repr(float(U)),
           "L_frozen_pct": repr(fL), "U_frozen_pct": repr(fU), "abs_diff_L": repr(dL), "abs_diff_U": repr(dU), "tolerance": TOL}
    if not (dL <= TOL and dU <= TOL):
        return {"outcome": "PIPELINE_ANOMALY", "statement": X.STATEMENTS["PIPELINE_ANOMALY"].format(
            stage="the interval cross-check", check=f"the frozen float percentile differs from the exact bound by more than {TOL}"),
            "cross_check": rec, "cross_check_pass": False}
    v = X.classify(L, U, delta)
    return {"outcome": v, "L": L, "U": U, "cross_check": rec, "cross_check_pass": True}


def evaluate(S, H, D, sO, sB, *, epsilon, gamma, B, rng_seed, delta, rng=None, pct_fn=None):
    """D01 + D02 on in-memory inputs. epsilon, delta: Fractions; gamma: decimal string. No defaults."""
    if not all(isinstance(v, Fraction) for v in (epsilon, delta)) or not isinstance(gamma, str) or type(rng_seed) is not int:
        raise ValueError("epsilon and delta must be Fractions, gamma a decimal string, rng_seed an int")
    res = {"params": {"epsilon": str(epsilon), "gamma": gamma, "B": B, "rng_seed": rng_seed, "delta": str(delta)},
           "caveat": X.COVERAGE_CAVEAT, "secondary_note": X.SECONDARY_NOTE}
    if not D or not H:
        res.update(outcome="NOT_ESTIMABLE_B", statement=X.STATEMENTS["NOT_ESTIMABLE_B"].format(
            cls="active-dropper" if not D else "honest"))
        return res
    _validate(sO, sB, H, D, S)
    U, cls = node_universe(list(S), H, D)
    P = undefined_probability(design_counts(list(S), U, cls))[0]
    res["precheck"] = {"P_exact": str(P), "P_float": repr(float(P)), "decision": decide(P, epsilon)}
    if res["precheck"]["decision"] != "ESTIMABLE":
        res.update(outcome="NOT_ESTIMABLE_A", statement=X.STATEMENTS["NOT_ESTIMABLE_A"].format(P=f"{float(P):.6g}"))
        return res
    N = X.min_cap(epsilon, gamma, B)
    res["cap"] = N
    try:
        fl, ex, info = conditional_bootstrap_exact(sO, sB, H, D, S, B, rng_seed, N, rng=rng)
    except CapExhausted as e:
        res.update(outcome="PIPELINE_ANOMALY", statement=X.STATEMENTS["PIPELINE_ANOMALY"].format(
            stage="the conditional bootstrap", check=f"the draw cap was reached after a passed precheck ({e})"))
        return res
    res["bootstrap"] = info
    v = verdict_from_replicates(ex, fl, delta, pct_fn)
    res["cross_check"], res["cross_check_pass"] = v["cross_check"], v["cross_check_pass"]
    if v["outcome"] == "PIPELINE_ANOMALY":
        res.update(outcome="PIPELINE_ANOMALY", statement=v["statement"])
        return res
    ones_D, ones_H = [1] * len(D), [1] * len(H)
    dhat = X.exact_auc([sO[k]["r"] for k in D], [sO[k]["r"] for k in H], ones_D, ones_H) - \
        X.exact_auc([sB[k]["r"] for k in D], [sB[k]["r"] for k in H], ones_D, ones_H)
    disp = {k: X.display(val, delta) for k, val in (("dAUC", dhat), ("L", v["L"]), ("U", v["U"]))}
    res.update(outcome=v["outcome"], dAUC_exact=str(dhat), dAUC_float=repr(float(dhat)),
               display={k: {"text": t, "decimals": kk} for k, (t, kk) in disp.items()},
               statement=X.STATEMENTS[v["outcome"]].format(E=X.ESTIMAND, d=disp["dAUC"][0], L=disp["L"][0], U=disp["U"][0]))
    return res


if __name__ == "__main__":
    cfg = K.load_config(sys.argv[1])
    K.require_gate(cfg, "scoring_evaluation")          # master switch off -> GateClosed; no real-data path exists here
    raise SystemExit("real-data evaluation is not implemented in this synthetic-only stage")
