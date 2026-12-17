"""v7 development helpers (DEVELOPMENT ONLY): loaders and per-channel calibrations for the spent validation-7 (T4V) and
validation-8 (T5V) networks, using the frozen Tier 5 code read-only. Results cached in ../out."""
import os, pickle, sys
import numpy as np
sys.dont_write_bytecode = True
H = os.path.expanduser("~/uwsn-runs/stageF_dev")
T5C = f"{H}/phase3_tier5_2026-11-25/code"
sys.path.insert(0, T5C)
import ft5_val as F5                                                             # noqa: E402  (frozen; read only)
assert "phase3_tier5" in F5.V6.M.__file__, F5.V6.M.__file__
OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "out"))
SETS = {
    "T5V": {"extd": f"{H}/phase3_tier5_2026-11-25/val/ext", "val": range(3841, 4041), "comm": range(3801, 3841),
            "conds": list(F5.VALC)},
    "T4V": {"extd": f"{H}/phase3_tier4_2026-11-23/val/ext", "val": range(3501, 3701), "comm": range(3701, 3741),
            "conds": [c for c in F5.VALC if c != "OO75"]},
}


def load(part, c, n):
    return F5.F2V.load(c, n, SETS[part]["extd"], part)


def calibrations(part):
    """per channel, exactly as the frozen evaluation derives them (ft5_val.calibrations), cached."""
    f = f"{OUT}/cal_{part}.pkl"
    if os.path.exists(f):
        return pickle.load(open(f, "rb"))
    seeds = {cl: SETS[part]["comm"] for cl in F5.COMM.values()}
    cal = F5.calibrations(lambda cl, n: load(part, cl, n), seeds)
    pickle.dump(cal, open(f, "wb"))
    return cal
