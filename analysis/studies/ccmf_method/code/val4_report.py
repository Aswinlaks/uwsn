#!/usr/bin/env python3
"""Plain-text report of a validation-4 results file (reads only). Usage: val4_report.py <results.json> [<report.txt>]"""
import json, sys
R = json.load(open(sys.argv[1])); out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))                  # noqa: E731
FAM = {"T": "truthful", "W": "worst-case", "K": "camouflaged", "V": "vouch"}
p(R["banner"], "| networks", R["networks"], "| B", R["B"])
p("decision:", R["decision"])
p("\nPRIMARY (one-sided, Holm FWER 0.025 over", len(R["primary"]), "tests):",
  sum(v["holm_rejected"] for v in R["primary"].values()), "supported")
for k in sorted(R["primary"], key=lambda k: ("TWKV".index(k[0]), k)):
    v = R["primary"][k]
    kind = f"non-inferiority {v['margin']}" if v["margin"] else "superiority"
    p(f"  {k:12s} {FAM[v['family']]:11s} v4 {v['AUC_v4']:.3f} vs best {v['best_comp']} {v['AUC_best_comp']:.3f}: delta {v['delta']:+.3f} "
      f"[{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] ({kind}) p {v['p_one_sided']:.4f} {'SUPPORTED' if v['holm_rejected'] else 'not shown'}")
    p("               " + "  ".join(f"{m} {a:.3f}" for m, a in v["AUCs"].items()))
p("\nSECONDARY (unadjusted)")
for k in sorted(R["secondary"], key=lambda k: ("TWKV".index(k[0]), k)):
    v = R["secondary"][k]
    extra = f" [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]" if "ci95" in v else ""
    pv = f" p(unadj) {v['p_one_sided_unadjusted']:.4f}" if "p_one_sided_unadjusted" in v else ""
    ref = f"  (v4 {v['AUC_v4']:.3f}, ref {v['AUC_ref']:.3f})" if "AUC_ref" in v else ""
    p(f"  {k:28s} delta {v['delta']:+.3f}{extra}{pv}{ref}")
p("\nTHRESHOLDS  E1:", {m: round(t, 4) for m, t in R["thresholds_E1"].items()})
p("            commissioning (noisy channel):", {m: (round(t, 4) if t is not None else None) for m, t in R["thresholds_commissioning"].items()})
p("\nDETECTION / FALSE ALARMS (truthful; standard at E1 thresholds, noisy channel at commissioning thresholds)")
for k in sorted(R["detection_FA"]):
    v = R["detection_FA"][k]
    if "det_all" in v:
        p(f"  {k:24s} detected {v['detected']}/{v['active']} = {v['det_all']:.3f}  honest FA {v['honest_FA']}/{v['honest']} = {v['FA']:.3f}")
    else:
        p(f"  {k:24s} clean FA {v['honest_FA']}/{v['honest']} = " + (f"{v['FA']:.3f}" if v["FA"] is not None else "n/a"))
p("\nCORROBORATION (shares of silent reports)")
for k in sorted(R["corroboration"]):
    v = R["corroboration"][k]
    if v.get("silent"):
        hs = v.get("honest_obs_silent_about_insiders", 0)
        p(f"  {k:22s} re-labelled {v['relabelled'] / v['silent']:.3f}  not scored {v['not_scored'] / v['silent']:.3f}"
          + (f"  honest observers' silences about insiders re-labelled {v['honest_obs_silent_about_insiders_relabelled'] / hs:.3f}" if hs else "")
          + f"  observers set aside {v['set_aside'] / max(1, v['observers']):.3f}")
txt = "\n".join(out); print(txt)
if len(sys.argv) > 2:
    open(sys.argv[2], "x").write(txt + "\n")
