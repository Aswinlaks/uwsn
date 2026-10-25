#!/usr/bin/env python3
"""Pre-run gate G4: compare the evaluator's dry run (../dryrun) with values recorded in locked development outputs.
Counts must match exactly; AUC / means to 1e-9. Also re-emulates one development run and compares bytes."""
import hashlib, json, os, sys
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEV = os.path.expanduser("~/uwsn-runs/stageF_dev")
sys.path.insert(0, HERE)
import pv                                                               # noqa: E402
R = json.load(open(f"{ROOT}/dryrun/results.json")); D = R["descriptive"]
fails, checks = [], 0


def eq(name, a, b, tol=1e-9):
    global checks
    checks += 1
    ok = (a == b) if isinstance(b, (int, str)) and not isinstance(b, bool) else (a is not None and b is not None and abs(float(a) - float(b)) <= tol)
    if not ok:
        fails.append((name, a, b))


# 1 planning_variability H1 (all-node AUC) and det_all
PV = json.load(open(f"{DEV}/prospective_validation_plan_2026-10-23/out/planning_variability.json"))["H1"]
for arm, cfg in (("VAL", "S75"), ("P030", "S30"), ("ENV", "ENV"), ("V1", "V06"), ("AF30", "AF30")):
    h = R["H1_primary_familyA"][cfg]; p = PV[arm]
    eq(f"H1 {cfg} AUCall_R0", h["AUCall_R0"], p["AUCall_R0"]); eq(f"H1 {cfg} AUCall_R3", h["AUCall_R3"], p["AUCall_R3"])
    eq(f"H1 {cfg} delta", h["delta"], p["delta"]); eq(f"H1 {cfg} active", h["active"], p["active"])
    eq(f"det_all R0 {cfg}", D[cfg]["truthful|R0"]["detected"], p["det_all_R0"]); eq(f"det_all R3 {cfg}", D[cfg]["truthful|R3"]["detected"], p["det_all_R3"])
# 2 validation record (111-130)
V = json.load(open(f"{DEV}/adjusted_fusion_validation_2026-10-23/out/validation_results.json"))
for c in ("truthful", "lying_worst", "lying_camo"):
    for m in ("R3", "full7"):
        s, d = V["results"][c][m], D["S75"][f"{c}|{m}"]
        for k, kk in (("node_auc", "AUC_eligible"), ("detected", "detected"), ("eligible_active", "eligible_active"), ("honest_FA", "honest_FA"), ("honest", "honest")):
            eq(f"VAL {c} {m} {k}", d[kk], s[k])
for m in ("R3", "full7"):
    eq(f"VA0 clean {m}", f"{D['CL03'][f'truthful|{m}']['honest_FA']}/{D['CL03'][f'truthful|{m}']['honest']}", V["clean"][m]["pooled"])
# 3 generalisation record (V1, AF30, ENV, V0)
G = json.load(open(f"{DEV}/generalization_test_2026-10-23/out/generalization_results.json"))
for arm, cfg in (("V1", "V06"), ("AF30", "AF30"), ("ENV", "ENV")):
    for c in ("truthful", "lying_worst", "lying_camo"):
        for m in ("R0", "R3", "BETA", "full7"):
            s, d = G["arms"][arm]["conditions"][c][m], D[cfg][f"{c}|{m}"]
            for k, kk in (("node_auc", "AUC_eligible"), ("detected", "detected"), ("eligible_active", "eligible_active"), ("honest_FA", "honest_FA"), ("honest", "honest")):
                eq(f"{arm} {c} {m} {k}", d[kk], s[k])
    eq(f"{arm} coverage ge3", D[cfg]["coverage"]["ge3_judged"], G["arms"][arm]["coverage"]["active_ge3_judged"])
    eq(f"{arm} coverage ge1", D[cfg]["coverage"]["ge1_judged"], G["arms"][arm]["coverage"]["active_ge1_judged"])
    eq(f"{arm} coverage scored", D[cfg]["coverage"]["with_scored_row"], G["arms"][arm]["coverage"]["active_with_scored_row"])
for m in ("R0", "R3", "BETA", "full7"):
    eq(f"V0 clean {m} FA", D["CL06"][f"truthful|{m}"]["honest_FA"], G["V0_clean"][m]["honest_FA"]); eq(f"V0 clean {m} n", D["CL06"][f"truthful|{m}"]["honest"], G["V0_clean"][m]["honest"])
# 4 stealth record p030
STL = json.load(open(f"{DEV}/stealth_test_2026-10-23/out/stealth_results.json"))["arms"]["p030"]["conditions"]
for c in ("truthful", "lying_worst", "lying_camo"):
    for m in ("R0", "R3", "full7"):
        s, d = STL[c][m], D["S30"][f"{c}|{m}"]
        for k, kk in (("node_auc", "AUC_eligible"), ("detected", "detected"), ("eligible_active", "eligible_active"), ("honest_FA", "honest_FA"), ("honest", "honest")):
            eq(f"P030 {c} {m} {k}", d[kk], s[k])
# 5 H2 / H3 planning per-population means (VA0 -> CL03, V0 -> CL06)
PH = json.load(open(f"{DEV}/prospective_validation_plan_2026-10-23/out/planning_variability.json"))["H2_H3"]
nets = json.load(open(f"{ROOT}/dryrun/per_network.json"))
for cfg, pop in (("CL03", "VA0"), ("CL06", "V0")):
    rho, d3 = [], []
    for r in (x for x in nets if x["cfg"] == cfg):
        L = [(v["R3_orig"], v["G"], v["G0"], v["nj"]) for v in r["gl_nodes"].values() if v["G"] is not None and v["G0"] is not None]
        if len(L) < 4:
            continue
        a, b, c3 = (pv.spear([l[i] for l in L], [l[3] for l in L]) for i in (0, 1, 2))
        if None in (a, b, c3):
            continue
        rho.append(a); d3.append(b - c3)
    eq(f"planning H2 mean {pop}", float(np.mean(rho)), PH["H2_rho_orig"]["per_population_mean"][pop])
    eq(f"planning H3 mean {pop}", float(np.mean(d3)), PH["H3_rhoG_minus_rhoGnoloss"]["per_population_mean"][pop])
    eq(f"evaluator H3 mean {cfg} vs planning", R["H2_H3_primary_familyB_CL03" if cfg == "CL03" else "S6_H2_H3_CL06_secondary"]["H3_mean_rho_drop"]["mean"],
       PH["H3_rhoG_minus_rhoGnoloss"]["per_population_mean"][pop])
# 6 emulator determinism on one development run
sys.path.insert(0, f"{DEV}/bpipe_dev")
import bpipe_emulate as E                                               # noqa: E402
from bpipe_common import check_frozen                                    # noqa: E402
out = f"{ROOT}/dryrun/reemulate_VAL_A1_run_111.csv"
if not os.path.exists(out):
    check_frozen(); E.write(f"{DEV}/adjusted_fusion_validation_2026-10-23/sims/A1/run_111", 111, "O1", out); check_frozen()
md5 = lambda p: hashlib.md5(open(p, "rb").read()).hexdigest()           # noqa: E731
eq("re-emulation byte-identical", md5(out), md5(f"{DEV}/adjusted_fusion_validation_2026-10-23/out/opps/O1_A1_run_111.csv"))
print(f"G4 checks {checks}, failures {len(fails)}")
for f in fails[:40]:
    print("  FAIL", f)
json.dump({"checks": checks, "failures": [list(map(str, f)) for f in fails]}, open(f"{ROOT}/dryrun/gate_G4.json", "x"), indent=1)
