#!/usr/bin/env python3
"""DEVELOPMENT-ONLY / O1-BPIPE SCORER-EVALUATOR PREPARATION - NOT FINAL EVIDENCE.
Inference-side pair scorer (DESIGN_SPEC §2, README §7 Arm A): per pair (run, o, x) over MATCH + SILENT,
n, K = #SILENT, E = sum q_cell (accumulated in file row order, as calibrate_rev4.arm_a_pairs), r = (K - E)/n,
Z = (K - E)/sqrt(sum q(1-q)) (descriptive), judged iff n >= 14. Label-free; never imports truth.py.
STAGE GATE: only populations in SCORE_ALLOWED_POPS (E1 clean) may be scored in this stage.
usage: bpeval_score.py <O1|BPIPE> <pop> <run> <out_csv>"""
import csv, math, os, sys
from bpeval_common import *
from bpeval_validate import read_opps

SCOLS = ["method", "run", "o", "x", "n_rows", "n_match", "n_silent", "n_otherup", "n", "K", "E", "r", "Z", "judged",
         "n_alpha_inelig_rows", "n_alpha_inelig_ms"]


def score(rows, mode, cal):
    acc = {}
    for r in rows:                                               # file order (bit-identical E accumulation)
        a = acc.setdefault((r["o"], r["x"]), [0, 0, 0, 0, 0, 0, 0.0, 0.0, 0, 0])
        a[0] += 1
        ai = int(mode == "BPIPE" and r["o1e"] == 0)
        a[8] += ai
        if r["out"] == "OTHER-UP":
            a[3] += 1
            continue
        cell = (r["k1"], r["k2"], r["k3"]) if mode == "O1" else (r["k1"], r["k3"])
        qs = cal["q"][cal["lab"][cell]]
        y = int(r["out"] == "SILENT")
        a[1] += 1 - y; a[2] += y; a[4] += 1; a[5] += y; a[6] += qs; a[7] += qs * (1 - qs); a[9] += ai
    out = []
    for (o, x) in sorted(acc):
        nr, nm, ns, no, n, K, E, V, air, aim = acc[(o, x)]
        out.append({"method": mode, "o": o, "x": x, "n_rows": nr, "n_match": nm, "n_silent": ns, "n_otherup": no,
                    "n": n, "K": K, "E": E if n else None, "r": (K - E) / n if n else None,
                    "Z": (K - E) / math.sqrt(V) if V > 0 else None, "judged": int(n >= N_REF),
                    "n_alpha_inelig_rows": air if mode == "BPIPE" else None,
                    "n_alpha_inelig_ms": aim if mode == "BPIPE" else None})
    return out


def cell(v):
    return "" if v is None else (repr(v) if isinstance(v, float) else str(v))


def write_scores(pairs, run, path):
    p = inside(path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "x", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(SCOLS)
        for p in pairs:
            w.writerow([p["method"], run] + [cell(p[c]) for c in SCOLS[2:]])


def read_scores(path, mode, run):
    """Validate and read a score file (schema, run, method, unique pair, judged == (n >= 14))."""
    with open(path, newline="") as fh:
        rd = csv.reader(fh)
        require(next(rd) == SCOLS, f"score schema {path}")
        out = {}
        for rec in rd:
            require(len(rec) == len(SCOLS), f"score fields {path}")
            d = dict(zip(SCOLS, rec))
            require(d["method"] == mode and int(d["run"]) == run, f"method/run {path}")
            k = (int(d["o"]), int(d["x"]))
            require(k not in out, f"duplicate pair {k} in {path}")
            n = int(d["n"])
            require(int(d["judged"]) == int(n >= N_REF), f"judged flag {k} in {path}")
            out[k] = {"n": n, "K": int(d["K"]), "n_rows": int(d["n_rows"]), "n_otherup": int(d["n_otherup"]),
                      "r": float(d["r"]) if d["r"] != "" else None, "judged": int(d["judged"]),
                      "n_alpha_inelig_ms": int(d["n_alpha_inelig_ms"]) if d["n_alpha_inelig_ms"] != "" else None}
    return out


if __name__ == "__main__":
    mode, pop, run, outp = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    require(mode in MODES and pop in POPS and run in POPS[pop], "arguments")
    require(pop in SCORE_ALLOWED_POPS, f"STAGE GATE: scoring {pop} is not authorised in this stage")
    check_frozen()
    cal = load_calibration(mode)
    rows = read_opps(opp_path(mode, pop, run), mode, run)
    pairs = score(rows, mode, cal)
    write_scores(pairs, run, outp)
    for m in ("truth", "e2_evaluate", "bpeval_labels", "bpeval_evaluate"):
        require(m not in sys.modules, f"{m} imported by the scorer")
    check_frozen()
    print(mode, pop, run, "rows", len(rows), "pairs", len(pairs), "judged", sum(p["judged"] for p in pairs),
          "| labels imported: False")
