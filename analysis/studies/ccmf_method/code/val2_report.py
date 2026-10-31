#!/usr/bin/env python3
"""Plain-text report of val2/out/val2_results.json (reads only)."""
import json, sys
R = json.load(open(sys.argv[1])); out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))                  # noqa: E731
p(R["banner"]); p("networks:", R["networks"]); p("B", R["B"], "B2", R["B2"])
p("\nPRIMARY (one-sided, Holm FWER 0.025 over 8 tests)")
for k in sorted(R["primary"]):
    v = R["primary"][k]; ci = v.get("ci95", v.get("ci95_delta"))
    ref = "v1" if k.startswith("H3") else f"best competitor ({v['best_comp']} {v['AUC_best_comp']:.3f})"
    extra = " (non-inferiority, margin 0.01)" if k.startswith("H2") else ""
    p(f"  {k:8s} v2 {v['AUC_v2']:.3f} vs {ref}: delta {v['delta']:+.3f} [{ci[0]:+.3f}, {ci[1]:+.3f}]{extra}  p {v['p_one_sided']:.4f}  "
      f"{'SUPPORTED' if v['holm_rejected'] else 'not shown'}")
p("\n  competitor AUCs per condition:")
for k in sorted(R["primary"]):
    p(f"    {k:8s} " + "  ".join(f"{m} {a:.3f}" for m, a in R["primary"][k]["comp_AUCs"].items()) + f"  | v1 {R['primary'][k]['AUC_v1']:.3f}")
p("\nSECONDARY")
for k in sorted(R["secondary"]):
    v = R["secondary"][k]
    if "superiority" in k:
        p(f"  {k:32s} delta {v['delta']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] p(unadj) {v['p_one_sided_unadjusted']:.4f}")
    else:
        p(f"  {k:32s} v2 {v['AUC_v2']:.3f} ref {v['AUC_ref']:.3f} delta {v['delta']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]")
p("\nLYING (each method's worse placement; best competitor = max of the three adapted methods)")
for k in sorted(R["lying"]):
    v = R["lying"][k]
    p(f"  {k:24s} v2 {v['AUC_v2']:.3f} ref {v['AUC_ref']:.3f} delta {v['delta']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]  "
      + " ".join(f"{m}:{a:.3f}" for m, a in v["per_method"].items()))
p("\nDETECTION at frozen thresholds (truthful)")
for k in sorted(R["detection"]):
    v = R["detection"][k]
    p(f"  {k:22s} {v['detected']}/{v['active']} = {v['det_all']:.3f}  honest FA {v['honest_FA']}/{v['honest_eligible']} = {v['FA']:.3f}")
p("\nCLEAN false alarms")
for k in sorted(R["clean_FA"]):
    v = R["clean_FA"][k]
    p(f"  {k:22s} {v['FA']:.3f} [{v['ci95'][0]:.3f}, {v['ci95'][1]:.3f}] of {v['honest_eligible']}  max {v['net_max']:.3f}  >5%: {v['net_share_gt_0.05']:.2f}")
txt = "\n".join(out); print(txt)
if len(sys.argv) > 2:
    open(sys.argv[2], "x").write(txt + "\n")
