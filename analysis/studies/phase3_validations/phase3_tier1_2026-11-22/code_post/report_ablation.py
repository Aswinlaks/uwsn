#!/usr/bin/env python3
"""Formatting only (written after the frozen run): the frozen ft1_ablation.py report step stopped on a format error
(counts stored as floats in ablation_results.json). Same table, with the counts cast to int. Reads the results; changes nothing."""
import json, os, sys
P = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
R = json.load(open(f"{P}/out/ablation_results.json")); L = []
L.append("TIER 1 PART A: ABLATION OF CCMF v4 (descriptive; networks of validations 4 and 5)")
L.append(f"checks: C1 {max(R['checks']['C1'].values()):.1e}  C2 max |dAUC| {R['checks']['C2']['max_abs_AUC_difference']:.1e} "
         f"({int(R['checks']['C2']['AUCs_compared'])} AUCs)  C4 {R['checks']['C4']['max_abs_difference']:.1e}")
L.append("")
L.append(f"{'variant':32s} {'v4 above':>8s} {'CI<0':>5s} {'CI>0':>5s} {'mean D':>8s} {'largest loss (cell)':>28s} {'>best':>6s}")
for name, p in R["per_variant"].items():
    L.append(f"{name:32s} {int(p['cells_v4_above']):>8d} {int(p['cells_ci_below_zero']):>5d} {int(p['cells_ci_above_zero']):>5d} "
             f"{p['mean_Delta']:>+8.4f} {p['largest_loss']:>+9.4f} ({p['largest_loss_cell']:>14s}) {int(p['cells_above_best_comparator']):>6d}"
             + ("  [contributed little]" if p["contributed_little"] and name != "A0_v4" else ""))
L.append("")
names = [v["name"] for v in R["variants"]]
L.append("AUC_all by cell (best comparator last):")
L.append(f"{'cell':12s} " + " ".join(f"{n.split('_')[0]:>6s}" for n in names) + f" {'best':>6s}")
for cell, e in R["cells"].items():
    L.append(f"{cell:12s} " + " ".join(f"{e['variants'][n]['AUC']:6.3f}" for n in names) + f" {e['AUC_best_comp']:6.3f}")
L.append("")
L.append("truthful detection (honest false alarms) at each variant's thresholds, S75; clean CL03 false alarms:")
for n in names:
    d = R["detection_FA"][n]["S75"]
    L.append(f"  {n:32s} {d['det_all'] * 100:5.1f}%  ({d['FA'] * 100:4.1f}%)   clean CL03 FA {R['detection_FA'][n]['CL03']['FA'] * 100:4.1f}%")
txt = "\n".join(L) + "\n"
open(f"{P}/tier1_report_ablation.txt", "x").write(txt); print(txt)
