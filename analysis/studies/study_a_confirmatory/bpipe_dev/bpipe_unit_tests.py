#!/usr/bin/env python3
"""DEVELOPMENT-ONLY / B-PIPE OFFLINE EMULATOR - NOT FINAL EVIDENCE.
Synthetic unit tests (hand-built observer-local inputs; no traces, no ground truth, never imports truth.py):
  T1 causal boundary: matching copy before t0 (kept), exactly at t0 + 8 s (kept), just after t0 + 8 s (excluded)
  T2 OTHER-UP and no-copy cases
  T3 eligibility: alpha-only candidate appears in BPIPE only (o1_eligible = 0, alpha > 1.5); out-of-pipe and
     out-of-range candidates appear in neither mode; O1 rank / n_elig / k2 as frozen; BPIPE rank / n_elig / k2 empty
  T4 agreement with the frozen observer.observe() whenever no copy is observed after t0 + 8 s, and the expected,
     single-row difference when the only copy is after t0 + 8 s
usage: bpipe_unit_tests.py <out_json>"""
import json, math, os, sys
from bpipe_common import *
import observer
from bpipe_emulate import observe_mode
from geom import alpha_aquasim, projection, dist, TGT, WINDOW, PRIO, W, R

O, U, S, P = 50, 20, 20, 7
FU = (800.0, 800.0, 0.0)
PO = (1000.0, 1000.0, 0.0)
s2 = math.sqrt(0.5)
UVEC, PERP = (s2, s2, 0.0), (s2, -s2, 0.0)
lin = lambda a, b: tuple(FU[i] + a * UVEC[i] + b * PERP[i] for i in range(3))
XPOS = {30: lin(283.0, 0.0),        # on axis ahead: eligible in both modes
        31: lin(-300.0, 300.0),     # inside pipe, behind U: alpha > 1.5 -> BPIPE only
        32: lin(200.0, 500.0),      # projection 500 > W: excluded in both modes
        33: lin(1100.0, 0.0)}       # 1100 m from f_U > R: excluded in both modes
T0 = 100.0
MOB = {sec: PO for sec in range(0, 400)}


def scenario(copy_t=None, copy_rec=FU):
    """O decodes each X's copy of packet (99, x) at t = 50 (table entries), then U's copy of (S, P) at T0 = 100.
    Optionally X = 30's copy of (S, P) at copy_t whose recovered upstream is copy_rec."""
    dec = [(50.0 + 0.001 * x, x, 99, x, XPOS[x], (0.0, 0.0, 0.0), TGT) for x in XPOS]
    dec.append((T0, U, S, P, FU, (0.0, 0.0, 0.0), TGT))
    if copy_t is not None:
        fx = XPOS[30]
        dec.append((copy_t, 30, S, P, fx, tuple(fx[i] - copy_rec[i] for i in range(3)), TGT))
    dec.sort(key=lambda r: r[0])
    return dec


def rows(opps):
    return {(r["x"]): r for r in opps if r["u"] == U and r["s"] == S and r["p"] == P and r["t0"] == T0}


def run(dec, mode):
    return observe_mode(O, dec, [], MOB, mode)[0]


res, fails = {}, []


def check(name, cond, detail=""):
    res[name] = {"pass": bool(cond), "detail": detail}
    if not cond:
        fails.append(name)


# geometry sanity of the synthetic candidates (frozen geom functions)
for x, pos in XPOS.items():
    res[f"geom_x{x}"] = {"dist_fU": dist(pos, FU), "projection": projection(pos, FU, TGT),
                         "alpha": alpha_aquasim(pos, FU, FU, TGT), "dist_O": dist(PO, pos)}
check("G_x30_eligible", dist(XPOS[30], FU) <= R and projection(XPOS[30], FU, TGT) <= W
      and alpha_aquasim(XPOS[30], FU, FU, TGT) <= PRIO)
check("G_x31_alpha_only", dist(XPOS[31], FU) <= R and projection(XPOS[31], FU, TGT) <= W
      and alpha_aquasim(XPOS[31], FU, FU, TGT) > PRIO)
check("G_x32_out_of_pipe", projection(XPOS[32], FU, TGT) > W)
check("G_x33_out_of_range", dist(XPOS[33], FU) > R)

# T1 causal boundary (X = 30, recovered upstream = f_U -> MATCH when counted)
cases = {"before_t0": (T0 - 1.0, "MATCH", "MATCH"),
         "at_t0_plus_8": (T0 + WINDOW, "MATCH", "MATCH"),
         "just_after_t0_plus_8": (math.nextafter(T0 + WINDOW, math.inf), "SILENT", "MATCH"),
         "well_after_t0_plus_8": (T0 + 20.0, "SILENT", "MATCH")}
for name, (ct, want_causal, want_frozen) in cases.items():
    dec = scenario(ct)
    for mode in ("O1", "BPIPE"):
        r = rows(run(dec, mode))[30]
        check(f"T1_{name}_{mode}", r["out"] == want_causal and
              ((r["resp_t"] == ct) if want_causal != "SILENT" else (r["resp_t"] is None and r["ts"] == T0 + WINDOW)),
              f"out {r['out']} resp_t {r['resp_t']}")
    fr = rows(observer.observe(O, dec, [], MOB)[0])[30]
    check(f"T1_{name}_frozen_unbounded", fr["out"] == want_frozen, f"frozen out {fr['out']}")

# T2 OTHER-UP (recovered upstream 100 m from f_U, within window) and no copy
far = tuple(FU[i] + (100.0 if i == 0 else 0.0) for i in range(3))
for mode in ("O1", "BPIPE"):
    check(f"T2_other_up_{mode}", rows(run(scenario(T0 + 3.0, far), mode))[30]["out"] == "OTHER-UP")
    check(f"T2_no_copy_{mode}", rows(run(scenario(None), mode))[30]["out"] == "SILENT")

# T3 eligibility and rank fields
o1, bp = rows(run(scenario(None), "O1")), rows(run(scenario(None), "BPIPE"))
check("T3_O1_set", set(o1) == {30}, str(sorted(o1)))
check("T3_BPIPE_set", set(bp) == {30, 31}, str(sorted(bp)))
check("T3_O1_rank_fields", o1[30]["rank"] == 1 and o1[30]["n_elig"] == 1 and o1[30]["k2"] == 0)
check("T3_BPIPE_rank_fields_empty", all(bp[x][k] is None for x in bp for k in ("rank", "n_elig", "k2")))
check("T3_BPIPE_flags", bp[30]["o1_eligible"] == 1 and bp[31]["o1_eligible"] == 0 and bp[31]["alpha"] > PRIO)
check("T3_shared_fields_equal", all(o1[30][k] == bp[30][k] for k in
                                    ("o", "x", "u", "s", "p", "t0", "own", "age", "k1", "k3", "out", "resp_t", "ts",
                                     "rec", "fu", "xpos")))

# T4 agreement with frozen observer.observe over ALL rows of each scenario (O1 mode, frozen columns only)
for name, dec in {"no_copy": scenario(None), "before_t0": scenario(T0 - 1.0), "at_t0_plus_8": scenario(T0 + WINDOW),
                  "other_up": scenario(T0 + 3.0, far)}.items():
    a = [{c: r[c] for c in observer.COLS} for r in run(dec, "O1")]
    b = [{c: r[c] for c in observer.COLS} for r in observer.observe(O, dec, [], MOB)[0]]
    check(f"T4_equal_frozen_{name}", a == b, f"{len(a)} vs {len(b)} rows")
dec = scenario(T0 + 20.0)
a = [{c: r[c] for c in observer.COLS} for r in run(dec, "O1")]
b = [{c: r[c] for c in observer.COLS} for r in observer.observe(O, dec, [], MOB)[0]]
diff = [(x, y) for x, y in zip(a, b) if x != y]
check("T4_only_late_copy_row_differs", len(a) == len(b) and len(diff) == 1 and diff[0][0]["x"] == 30
      and diff[0][0]["out"] == "SILENT" and diff[0][1]["out"] == "MATCH", f"{len(diff)} differing rows")

require("truth" not in sys.modules, "truth.py imported")
out = sys.argv[1]
require(os.path.abspath(out).startswith(HERE + "/") and not os.path.exists(out), "output path")
json.dump({"banner": BANNER, "results": res, "failed": fails, "n_checks": sum(1 for v in res.values() if "pass" in v),
           "truth_imported": "truth" in sys.modules}, open(out, "x"), indent=1, sort_keys=True)
print("unit tests:", "PASS" if not fails else f"FAIL {fails}", "| checks", sum(1 for v in res.values() if "pass" in v))
sys.exit(1 if fails else 0)
