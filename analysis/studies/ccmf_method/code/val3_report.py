#!/usr/bin/env python3
"""Plain-text report of val3/out/val3_results.json (reads only)."""
import json, sys
R = json.load(open(sys.argv[1])); out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))                  # noqa: E731
p(R["banner"], "| networks", R["networks"], "| B", R["B"], "B2", R["B2"], "| v2 reproduction gap", R["max_v2_reproduction_gap"])
p("observers set aside:", {k: round(v, 3) for k, v in sorted(R["set_aside_share"].items())})
p("\nPRIMARY (one-sided, Holm FWER 0.025 over 15 tests)")
for k in sorted(R["primary"], key=lambda k: (k[0], k)):
    v = R["primary"][k]
    if k.startswith("T"):
        p(f"  {k:7s} truthful v3 {v['AUC_v3']:.3f} vs v2 {v['AUC_v2']:.3f}: delta {v['delta']:+.4f} [{v['ci95'][0]:+.4f}, {v['ci95'][1]:+.4f}] "
          f"(non-inferiority 0.005) p {v['p_one_sided']:.4f} {'SUPPORTED' if v['holm_rejected'] else 'not shown'}")
    else:
        kind = "non-inferiority 0.01" if v["margin"] else "superiority"
        p(f"  {k:7s} {v['family']:5s} v3 {v['AUC_v3']:.3f} vs best {v['best_comp']} {v['AUC_best_comp']:.3f}: delta {v['delta']:+.3f} "
          f"[{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] ({kind}) p {v['p_one_sided']:.4f} {'SUPPORTED' if v['holm_rejected'] else 'not shown'}")
        p("          " + "  ".join(f"{m} {a:.3f}" for m, a in v["AUCs"].items()))
p("\nSECONDARY")
for k in sorted(R["secondary"]):
    v = R["secondary"][k]
    extra = f" [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]" if "ci95" in v else ""
    pv = f" p(unadj) {v['p_one_sided_unadjusted']:.4f}" if "p_one_sided_unadjusted" in v else ""
    p(f"  {k:34s} delta {v['delta']:+.3f}{extra}{pv}" + (f"  (v3 {v['AUC_v3']:.3f}, v2 {v['AUC_v2']:.3f})" if "AUC_v2" in v else ""))
p("\nDETECTION / FALSE ALARMS at frozen thresholds (truthful)")
for k in sorted(R["detection_FA"]):
    v = R["detection_FA"][k]
    if "det_all" in v:
        p(f"  {k:20s} detected {v['detected']}/{v['active']} = {v['det_all']:.3f}  honest FA {v['honest_FA']}/{v['honest']} = {v['FA']:.3f}")
    else:
        p(f"  {k:20s} clean FA {v['honest_FA']}/{v['honest']} = {v['FA']:.3f}")
txt = "\n".join(out); print(txt)
if len(sys.argv) > 2:
    open(sys.argv[2], "x").write(txt + "\n")
