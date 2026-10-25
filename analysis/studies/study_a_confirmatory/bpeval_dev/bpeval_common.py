"""DEVELOPMENT-ONLY / O1-BPIPE SCORER-EVALUATOR PREPARATION - NOT FINAL EVIDENCE.
Shared paths, guards, stage gates and calibration loaders. Inference side: never imports truth.py, e2_evaluate,
bpeval_labels or bpeval_evaluate (checked statically and at run time by bpeval_tests.py)."""
import hashlib, json, os, sys

sys.dont_write_bytecode = True
BANNER = "DEVELOPMENT-ONLY / O1-BPIPE SCORER-EVALUATOR PREPARATION - NOT FINAL EVIDENCE"
REPO = os.path.expanduser("~/ns-allinone-3.41/ns-3.41")
E1CODE = f"{REPO}/analysis/stageE/e1"
E2EVAL = f"{REPO}/analysis/stageE/e2/e2_evaluate.py"
RUNS = os.path.expanduser("~/uwsn-runs")
DEV = f"{RUNS}/stageF_dev"
BPD = f"{DEV}/bpipe_dev"
HERE = f"{DEV}/bpeval_dev"
sys.path.insert(0, E1CODE)

O1_CAL = f"{E1CODE}/e1_calibration_rev4.json"
BP_CAL = f"{BPD}/results/bpipe_calibration_E1.json"
FROZEN_MD5 = {f"{E1CODE}/observer.py": "45d79f770c13f151bddee86b09bf96f6",
              f"{E1CODE}/geom.py": "413d4f60b4efcdb125bf00c65d792e09",
              f"{E1CODE}/calibrate.py": "17b4b39af32b64cbb7eaaeb003216069",
              f"{E1CODE}/calibrate_rev3.py": "03a6ff9cb9b4bcfbc4dd6423b78aaa48",
              f"{E1CODE}/calibrate_rev4.py": "830a3733f378fb04a4680e43d0c60cf6",
              O1_CAL: "0ca88a0e4c8fc56f63e6b44b496b65fd",
              E2EVAL: "e65000be640e4153809ed31a4d5cd647",
              BP_CAL: "b1f9e03b692d9ffcbf789dcb8280460b",
              f"{BPD}/bpipe_emulate.py": None, f"{BPD}/bpipe_common.py": None}   # None: taken from MANIFEST_CODE.md5

POPS = {"E1_clean": tuple(range(12, 22)), "F0d_clean": tuple(range(2, 12)),
        "E2_p075": tuple(range(2, 12)), "E2_p100": tuple(range(2, 12))}
SCORE_ALLOWED_POPS = ("E1_clean",)       # STAGE GATE (2026-10-14 approval): scoring / coverage / abstention on E1 only
N_REF = 14                               # frozen judged rule (E2-4), both methods
MODES = ("O1", "BPIPE")


class GuardFailure(SystemExit):
    pass


def require(cond, msg):
    if not cond:
        raise GuardFailure(f"GUARD FAILED: {msg}")


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def _bpipe_code_md5():
    rec = {}
    for ln in open(f"{BPD}/MANIFEST_CODE.md5"):
        h, _, p = ln.rstrip("\n").partition("  ")
        rec[os.path.join(BPD, p) if not p.startswith("/") else p] = h
    return rec


def check_frozen():
    rec = _bpipe_code_md5()
    for p, m in FROZEN_MD5.items():
        require(md5(p) == (m if m is not None else rec[p]), f"frozen file changed: {p}")


def opp_path(mode, pop, run):
    return f"{BPD}/out/{mode}/{pop}_run_{run}.csv"


def inside(path):
    p = os.path.abspath(path)
    require(p.startswith(HERE + "/"), f"write boundary: {p} must be inside bpeval_dev/")
    require(not os.path.exists(p), f"{p} exists (refusing to overwrite)")
    return p


def load_calibration(mode):
    """O1: frozen rev-4 JSON read as e2_evaluate.frozen_calibration (l.84-92) does; BPIPE: approved E1-only JSON."""
    check_frozen()
    from calibrate import CELLS, name, K1N, K3N
    if mode == "O1":
        cal = json.load(open(O1_CAL))
        require(cal["n_ref"] == N_REF, "frozen O1 n_ref")
        lab = {c: cal["merge_map"][name(c)] for c in CELLS}
        q = {l: cal["strata"][l]["q"] for l in sorted(set(lab.values()))}
        return {"mode": mode, "cells": "K1xK2xK3", "lab": lab, "q": q, "md5": md5(O1_CAL)}
    require(mode == "BPIPE", "mode")
    cal = json.load(open(BP_CAL))
    require(cal["stop"] == [] and not cal["undersized_after_merge"], "B-PIPE calibration has a stop condition")
    bname = lambda c: f"{K1N[c[0]]}|rank-any|{K3N[c[1]]}"
    lab = {(k1, k3): cal["merge_map"][bname((k1, k3))] for k1 in (0, 1) for k3 in (0, 1, 2)}
    q = {l: cal["strata"][l]["q"] for l in sorted(set(lab.values()))}
    return {"mode": mode, "cells": "K1xK3", "lab": lab, "q": q, "md5": md5(BP_CAL)}


def fnum(v):
    return "" if v is None else repr(v)
