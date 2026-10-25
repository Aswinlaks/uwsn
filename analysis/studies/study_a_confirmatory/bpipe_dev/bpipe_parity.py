#!/usr/bin/env python3
"""DEVELOPMENT-ONLY / B-PIPE OFFLINE EMULATOR - NOT FINAL EVIDENCE.
Parity, property and I/O-integrity checks over the 40 existing runs. Label-free: reads only opportunity files
(existing O1 targets and the emulator outputs). No score, AUC, TDR or FA; never imports truth.py.
  P1  O1-mode output byte-identical to the existing O1 opportunity file (targets md5-verified against manifests first)
  P2  every O1 row key is present in the BPIPE output                      (key = o, x, u, s, p, t0)
  P3  shared rows have identical own, age, k1, k3, out, resp_t, ts, rec, fu, xpos
  P4  {BPIPE keys with o1_eligible = 1} == {O1 keys}; every other BPIPE row has alpha > 1.5; o1_eligible == (alpha <= 1.5)
  P5  per pair (o, x) over MATCH + SILENT: n_B >= n_O1 and K_B >= K_O1     (K = number of SILENT rows)
  P6  {pairs with n_O1 >= 14} is a subset of {pairs with n_B >= 14}         (frozen judged rule, E2-4)
  IO  header schema; run column; duplicate keys; ordering (o non-decreasing; BPIPE: X strictly ascending within an
      event); BPIPE rank / n_elig / k2 empty
usage: bpipe_parity.py <outroot> <out_json>      (stops at the first P1 failure)"""
import csv, filecmp, json, os, sys, collections as C
from bpipe_common import *
from observer import COLS
from bpipe_emulate import BCOLS

root, outj = os.path.abspath(sys.argv[1]), os.path.abspath(sys.argv[2])
require(outj.startswith(HERE + "/") and not os.path.exists(outj), "output path")
check_frozen()
SHARED = ("own", "age", "k1", "k3", "out", "resp_t", "ts", "rec", "fu", "xpos")
KEY = ("o", "x", "u", "s", "p", "t0")
res, fails = {}, []


def read(path, cols, run):
    with open(path, newline="") as fh:
        rd = csv.reader(fh)
        hdr = next(rd)
        require(hdr == ["run"] + cols, f"schema {path}")
        rows = [dict(zip(hdr, r)) for r in rd]
    require(all(r["run"] == str(run) for r in rows), f"run column {path}")
    return rows


def pairs(rows):
    acc = C.defaultdict(lambda: [0, 0])
    for r in rows:
        if r["out"] != "OTHER-UP":
            a = acc[(r["o"], r["x"])]; a[0] += 1; a[1] += int(r["out"] == "SILENT")
    return acc


for pop, (_, runs) in POPS.items():
    for run in runs:
        tag = f"{pop}_run_{run}"
        tpath, manifest, mkey = target(pop, run)
        require(md5(tpath) == recorded_md5(manifest, mkey), f"target md5 differs from {manifest}: {tpath}")
        o1p, bpp = out_path(root, "O1", pop, run), out_path(root, "BPIPE", pop, run)
        p1 = filecmp.cmp(o1p, tpath, shallow=False)
        r = {"P1_byte_identical": p1, "target": tpath, "target_md5": md5(tpath), "o1_md5": md5(o1p),
             "bpipe_md5": md5(bpp)}
        if not p1:                                                   # report the first differing line, then stop
            with open(o1p) as a, open(tpath) as b:
                for i, (la, lb) in enumerate(zip(a, b), 1):
                    if la != lb:
                        r["first_diff"] = {"line": i, "emulator": la.rstrip(), "target": lb.rstrip()}
                        break
            res[tag] = r
            fails.append(f"{tag}:P1")
            break
        O = read(tpath, COLS, run)
        B = read(bpp, BCOLS, run)
        kO = [tuple(x[k] for k in KEY) for x in O]
        kB = [tuple(x[k] for k in KEY) for x in B]
        r["rows_O1"], r["rows_BPIPE"] = len(O), len(B)
        r["rows_by_out_O1"] = dict(C.Counter(x["out"] for x in O))
        r["rows_by_out_BPIPE"] = dict(C.Counter(x["out"] for x in B))
        r["dup_keys_O1"], r["dup_keys_BPIPE"] = len(kO) - len(set(kO)), len(kB) - len(set(kB))
        r["IO_o_nondecreasing"] = all(int(a["o"]) <= int(b["o"]) for a, b in zip(O, O[1:])) and \
            all(int(a["o"]) <= int(b["o"]) for a, b in zip(B, B[1:]))
        ev = lambda x: (x["o"], x["u"], x["s"], x["p"], x["t0"], x["own"])
        r["IO_bpipe_x_ascending_within_event"] = all(int(a["x"]) < int(b["x"]) for a, b in zip(B, B[1:])
                                                     if ev(a) == ev(b))
        r["IO_bpipe_rank_fields_empty"] = all(x["rank"] == x["n_elig"] == x["k2"] == "" for x in B)
        r["P4_flag_consistent"] = all(x["o1_eligible"] == str(int(float(x["alpha"]) <= 1.5)) for x in B)
        dO = dict(zip(kO, O))
        dB = dict(zip(kB, B))
        r["P2_superset"] = set(kO) <= set(kB)
        r["P3_shared_equal"] = all(all(dO[k][c] == dB[k][c] for c in SHARED) for k in kO if k in dB)
        elig_B = {k for k, x in dB.items() if x["o1_eligible"] == "1"}
        r["P4_eligible_equals_O1"] = elig_B == set(kO)
        r["P4_extra_rows_alpha_gt_1p5"] = all(float(dB[k]["alpha"]) > 1.5 for k in set(kB) - set(kO))
        r["rows_extra_BPIPE"] = len(set(kB) - set(kO))
        pO, pB = pairs(O), pairs(B)
        r["P5_n_K_dominance"] = all(k in pB and pB[k][0] >= v[0] and pB[k][1] >= v[1] for k, v in pO.items())
        jO = {k for k, v in pO.items() if v[0] >= N_REF}
        jB = {k for k, v in pB.items() if v[0] >= N_REF}
        r["P6_judged_containment"] = jO <= jB
        r["pairs_O1"], r["pairs_BPIPE"] = len(pO), len(pB)
        r["judged_pairs_O1"], r["judged_pairs_BPIPE"], r["judged_only_BPIPE"] = len(jO), len(jB), len(jB - jO)
        for c in ("IO_o_nondecreasing", "IO_bpipe_x_ascending_within_event", "IO_bpipe_rank_fields_empty",
                  "P4_flag_consistent", "P2_superset", "P3_shared_equal", "P4_eligible_equals_O1",
                  "P4_extra_rows_alpha_gt_1p5", "P5_n_K_dominance", "P6_judged_containment"):
            if not r[c]:
                fails.append(f"{tag}:{c}")
        if r["dup_keys_O1"] or r["dup_keys_BPIPE"]:
            fails.append(f"{tag}:duplicate_keys")
        res[tag] = r
        print(tag, "P1", p1, "rows", len(O), len(B), "judged", len(jO), len(jB), "fails so far", len(fails))
    if any(f.endswith(":P1") for f in fails):
        break

require("truth" not in sys.modules, "truth.py imported")
check_frozen()
json.dump({"banner": BANNER, "label_free": True, "runs": res, "failed": fails,
           "all_pass": not fails and len(res) == 40}, open(outj, "x"), indent=1, sort_keys=True)
print("PARITY/PROPERTIES:", "ALL PASS (40 runs)" if (not fails and len(res) == 40) else f"FAIL {fails}")
sys.exit(1 if fails else 0)
