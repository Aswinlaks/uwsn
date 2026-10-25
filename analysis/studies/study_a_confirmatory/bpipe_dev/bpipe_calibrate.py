#!/usr/bin/env python3
"""DEVELOPMENT-ONLY / B-PIPE OFFLINE EMULATOR - NOT FINAL EVIDENCE.
E1-ONLY calibration of the B-PIPE expectation (spec O1_BPIPE_PRE_IMPLEMENTATION_SPEC §C.2 / §C.5):
  rows    : B-PIPE opportunities of the clean E1 runs 12-21 ONLY; MATCH y = 0, SILENT y = 1, OTHER-UP excluded
            (as calibrate.load)
  cells   : K1 (O = U vs O != U) x K3 (age bin); no K2 (B-PIPE has no rank)
  merge   : step (1) of the frozen calibrate.merge_map rule, N_s = 2401: within a K1, if any K3 cell < N_s, collapse K3
  stop    : a merged cell still < N_s (no further merge rule is specified), or a merged q in {0, 1} (as calibrate.py)
  output  : cell counts, merge map, q per merged cell, q_bar, n_ref = ceil(5 / min(q_bar, 1 - q_bar)) REPORTED ONLY
            (the comparison uses the frozen n >= 14 for both methods)
No threshold, no score, no attack data, no labels. Never imports truth.py.
usage: bpipe_calibrate.py <outroot> <out_json>"""
import csv, json, math, os, platform, sys, collections as C
from bpipe_common import *
check_frozen()
from calibrate import K1N, K3N                      # frozen stratum names (calibrate.py md5-verified above)

root, outj = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
require(outj.startswith(HERE + "/") and not os.path.exists(outj), "output path")
pop = CAL_POP
require(pop == "E1_clean", "calibration population must be E1 clean")
CELLS = [(k1, k3) for k1 in (0, 1) for k3 in (0, 1, 2)]
name = lambda l: f"{K1N[l[0]]}|rank-any|{K3N[l[1]]}"

inputs, cnt, rows = {}, C.Counter(), []
for run in POPS[pop][1]:
    p = out_path(root, "BPIPE", pop, run)
    inputs[p] = md5(p)
    with open(p, newline="") as fh:
        for r in csv.DictReader(fh):
            if r["out"] == "OTHER-UP":
                continue
            cell = (int(r["k1"]), int(r["k3"]))
            rows.append((cell, int(r["out"] == "SILENT")))
            cnt[cell] += 1

lab = {c: c for c in CELLS}
for k1 in (0, 1):
    if any(cnt[(k1, k3)] < NS for k3 in (0, 1, 2)):
        for k3 in (0, 1, 2):
            lab[(k1, k3)] = (k1, "*")
tot, sil = C.Counter(), C.Counter()
for cell, y in rows:
    tot[lab[cell]] += 1; sil[lab[cell]] += y
undersized = sorted(name(l) for l in set(lab.values()) if tot[l] < NS)
q = {l: sil[l] / tot[l] for l in tot}
res = {"banner": BANNER, "population": "E1 clean runs 12-21 (all nodes honest); no attack data", "N_s": NS,
       "inputs_md5": inputs, "rows_match_silent": len(rows),
       "cell_counts": {name(c): cnt[c] for c in CELLS}, "merge_map": {name(c): name(lab[c]) for c in CELLS},
       "undersized_after_merge": undersized,
       "strata": {name(l): {"n": tot[l], "silent": sil[l], "q": q[l]} for l in sorted(tot, key=name)},
       "frozen_code_md5": FROZEN_MD5, "python": platform.python_version()}
stop = []
if undersized:
    stop.append("a merged B-PIPE stratum is still < N_s; the specification defines no further merge (STOP)")
if any(v in (0.0, 1.0) for v in q.values()):
    stop.append("a merged stratum has q in {0, 1} (STOP, as calibrate.py)")
if not stop:
    qbar = sum(sil.values()) / sum(tot.values())
    res.update({"q_bar": qbar, "n_ref_reported_only": math.ceil(5 / min(qbar, 1 - qbar)),
                "judged_rule_used": f"n >= {N_REF} (frozen E2-4, both methods)"})
res["stop"] = stop
require("truth" not in sys.modules, "truth.py imported")
check_frozen()
json.dump(res, open(outj, "x"), indent=1, sort_keys=True)
print("B-PIPE E1 calibration:", "STOP " + "; ".join(stop) if stop else "OK",
      "| strata", {k: round(v["q"], 6) for k, v in res["strata"].items()})
sys.exit(2 if stop else 0)
