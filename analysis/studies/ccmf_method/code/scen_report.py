#!/usr/bin/env python3
"""Plain-text report of scen_test/out/scen_results.json (reads only)."""
import json, sys
R = json.load(open(sys.argv[1])); out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))                  # noqa: E731
p(R["banner"], "| B", R["B"], "B2", R["B2"])
p("\nPRIMARY (one-sided, Holm FWER 0.025 over 6 tests)")
for k in sorted(R["primary"]):
    v = R["primary"][k]
    kind = "superiority (S30)" if k.startswith("G1") else "non-inferiority 0.01 (S75)"
    p(f"  {k:10s} {kind:28s} v2 {v['AUC_v2']:.3f} vs best {v['best_comp']} {v['AUC_best_comp']:.3f}: delta {v['delta']:+.3f} "
      f"[{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] p {v['p_one_sided']:.4f} {'SUPPORTED' if v['holm_rejected'] else 'not shown'}  (n={v['networks']})")
    p("             all AUCs: " + "  ".join(f"{m} {a:.3f}" for m, a in v["AUCs"].items()))
p("\nSECONDARY")
for k in sorted(R["secondary"]):
    v = R["secondary"][k]
    if "ci95" in v:
        p(f"  {k:30s} delta {v['delta']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]")
    else:
        p(f"  {k:30s} delta {v['delta']:+.3f} p(unadj) {v['p_one_sided_unadjusted']:.4f}")
p("\nLYING (worse placement per method)")
for k in sorted(R["lying"]):
    v = R["lying"][k]
    p(f"  {k:18s} v2 {v['AUC_v2']:.3f} best comp {v['AUC_best_comp']:.3f} delta {v['delta']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]  "
      + " ".join(f"{m}:{a:.3f}" for m, a in v["per_method"].items()))
p("\nDETECTION / FALSE ALARMS (E1 = frozen transfer thresholds; comm = re-set on 20 clean commissioning networks)")
for k in sorted(R["detection_FA"]):
    v = R["detection_FA"][k]
    if "det_all" in v:
        p(f"  {k:34s} detected {v['detected']}/{v['active']} = {v['det_all']:.3f}  honest FA {v['honest_FA']}/{v['honest']} = {v['FA']:.3f}")
    else:
        p(f"  {k:34s} clean FA {v['honest_FA']}/{v['honest']} = {v['FA']:.3f}")
txt = "\n".join(out); print(txt)
if len(sys.argv) > 2:
    open(sys.argv[2], "x").write(txt + "\n")
