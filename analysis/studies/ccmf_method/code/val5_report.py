#!/usr/bin/env python3
"""Plain-text report of a validation-5 results file (reads only). Usage: val5_report.py <results.json> [<report.txt>]"""
import json, sys
R = json.load(open(sys.argv[1])); out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))                  # noqa: E731
FAM = {"T": "truthful", "W": "worst-case", "K": "camouflaged", "V": "vouch"}
p(R["banner"], "| networks", R["networks"], "| B", R["B"])
p("\nPRIMARY (one-sided, Holm FWER 0.025 over", len(R["primary"]), "cells; non-inferiority margin 0.01, then superiority at the same level)")
for k in sorted(R["primary"], key=lambda k: R["primary"][k]["p_primary"]):
    v = R["primary"][k]
    if v["kind"] == "superiority":
        verdict = "SUPERIORITY SUPPORTED" if v["holm_rejected"] else "not shown"
    else:
        verdict = ("SUPERIORITY SUPPORTED" if v.get("superiority_rejected") else "NON-INFERIORITY SUPPORTED (tie within 0.01)") if v["holm_rejected"] else "not shown"
    p(f"  {k:7s} {FAM[v['family']]:11s} {v['kind']:15s} v4 {v['AUC_v4']:.3f} vs best {v['best_comp']} {v['AUC_best_comp']:.3f}: "
      f"delta {v['delta']:+.4f} [{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}]  p_sup {v['p_superiority']:.4f}  p_ni {v['p_noninferiority']:.4f}"
      f"  Holm level {v.get('holm_level', float('nan')):.4f}  {verdict}")
    p("          " + "  ".join(f"{m} {a:.3f}" for m, a in v["AUCs"].items()))
p("\nSECONDARY (unadjusted)")
for k in sorted(R["secondary"]):
    v = R["secondary"][k]
    if "p_superiority" in v:
        p(f"  {k:16s} v4 {v['AUC_v4']:.3f} vs best {v['best_comp']} {v['AUC_best_comp']:.3f}: delta {v['delta']:+.4f} "
          f"[{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}] p_sup {v['p_superiority']:.4f}")
    else:
        p(f"  {k:16s} delta {v['delta']:+.4f} [{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}]  (v4 {v['AUC_v4']:.3f}, v3 {v['AUC_ref']:.3f})")
p("\nDETECTION / FALSE ALARMS at the frozen E1 thresholds (truthful)")
for k in sorted(R["detection_FA"]):
    v = R["detection_FA"][k]
    p(f"  {k:18s} detected {v['detected']}/{v['active']} = {v['det_all']:.3f}  honest FA {v['honest_FA']}/{v['honest']} = {v['FA']:.3f}")
p("\nCOVERAGE CEILING (truthful; descriptive)")
for k in sorted(R["ceiling"]):
    v = R["ceiling"][k]
    p(f"  {k:18s} AUC {v['AUC']:.3f}  ceiling {v['ceiling']:.3f}  gap {v['gap']:.3f}  (droppers judged {v['judged_droppers']:.3f}, honest judged {v['judged_honest']:.3f})")
txt = "\n".join(out); print(txt)
if len(sys.argv) > 2:
    open(sys.argv[2], "x").write(txt + "\n")
