"""DEVELOPMENT-ONLY / O1-BPIPE SCORER-EVALUATOR PREPARATION - NOT FINAL EVIDENCE.
Strict validation of O1 / B-PIPE opportunity files (DESIGN_SPEC §3). Any violation raises ValidationError;
nothing is corrected, skipped or excluded. Label-free; never imports truth.py."""
import csv, math
from bpeval_common import *
from observer import COLS
from geom import age_bin, rank_bin, WINDOW, STALE, SINK, PRIO

BCOLS = COLS + ["alpha", "o1_eligible"]
SHARED = ("own", "age", "k1", "k3", "out", "resp_t", "ts", "rec", "fu", "xpos")


class ValidationError(Exception):
    pass


def _fail(path, line, msg):
    raise ValidationError(f"{path}:{line}: {msg}")


def _fin(s):
    v = float(s)
    if not math.isfinite(v):
        raise ValueError(f"non-finite value {s!r}")
    return v


def _vec(s):
    parts = s.split(":")
    if len(parts) != 3:
        raise ValueError(f"vector {s!r} does not have 3 components")
    return tuple(_fin(p) for p in parts)


def read_opps(path, mode, run):
    """Return validated rows (dicts with typed fields plus 'raw' strings), in file order."""
    cols = COLS if mode == "O1" else BCOLS
    rows, keys = [], set()
    with open(path, newline="") as fh:
        rd = csv.reader(fh)
        hdr = next(rd, None)
        if hdr != ["run"] + cols:
            _fail(path, 1, f"schema mismatch: {hdr}")
        for ln, rec in enumerate(rd, 2):
            if len(rec) != len(hdr):
                _fail(path, ln, f"{len(rec)} fields, expected {len(hdr)} (missing or extra field)")
            d = dict(zip(hdr, rec))
            try:
                if int(d["run"]) != run:
                    raise ValueError(f"run {d['run']} != {run}")
                o, x, u, s, p, own, k1, k3 = (int(d[c]) for c in ("o", "x", "u", "s", "p", "own", "k1", "k3"))
                t0, age, ts = _fin(d["t0"]), _fin(d["age"]), _fin(d["ts"])
                _vec(d["fu"]); _vec(d["xpos"])
                out = d["out"]
                if out not in ("MATCH", "SILENT", "OTHER-UP"):
                    raise ValueError(f"out {out!r}")
                if own not in (0, 1) or k1 != own:
                    raise ValueError("k1 != own")
                if not (0.0 <= age <= STALE) or k3 != age_bin(age):
                    raise ValueError("age / k3 inconsistent")
                if x in (o, u, SINK, s):
                    raise ValueError("candidate X is O, U, the sink or the source")
                if out == "SILENT":
                    if d["resp_t"] != "" or d["rec"] != "" or ts != t0 + WINDOW:
                        raise ValueError("SILENT row with a response, or ts != t0 + 8")
                else:
                    rt = _fin(d["resp_t"])
                    _vec(d["rec"])
                    if rt > t0 + WINDOW or ts != rt:
                        raise ValueError("causal rule violated: resp_t > t0 + 8, or ts != resp_t")
                if mode == "O1":
                    rank, n_elig, k2 = int(d["rank"]), int(d["n_elig"]), int(d["k2"])
                    if rank < 1 or n_elig < rank or k2 != rank_bin(rank):
                        raise ValueError("O1 rank / n_elig / k2 inconsistent")
                    o1e, alpha = 1, None
                else:
                    if d["rank"] != "" or d["n_elig"] != "" or d["k2"] != "":
                        raise ValueError("B-PIPE rank fields must be empty")
                    alpha = _fin(d["alpha"])
                    if d["o1_eligible"] not in ("0", "1") or int(d["o1_eligible"]) != int(alpha <= PRIO):
                        raise ValueError("o1_eligible inconsistent with alpha")
                    o1e, k2 = int(d["o1_eligible"]), None
            except (ValueError, KeyError) as e:
                _fail(path, ln, str(e))
            key = (o, x, u, s, p, d["t0"])
            if key in keys:
                _fail(path, ln, f"duplicate opportunity key {key}")
            keys.add(key)
            rows.append({"key": key, "o": o, "x": x, "out": out, "k1": k1, "k2": k2, "k3": k3, "o1e": o1e,
                         "raw": {c: d[c] for c in SHARED}})
    return rows


def cross_check(o1_rows, bp_rows):
    """Approved properties: O1 keys within B-PIPE keys; shared fields equal; {o1_eligible = 1} == O1 keys."""
    B = {r["key"]: r for r in bp_rows}
    for r in o1_rows:
        b = B.get(r["key"])
        if b is None:
            raise ValidationError(f"O1 key {r['key']} missing from B-PIPE")
        if b["raw"] != r["raw"]:
            raise ValidationError(f"shared fields differ for {r['key']}")
    if {k for k, b in B.items() if b["o1e"] == 1} != {r["key"] for r in o1_rows}:
        raise ValidationError("B-PIPE o1_eligible = 1 set differs from the O1 key set")
    return True
