#!/usr/bin/env python3
"""Plain-text report of val/out/val_results.json (reads only; no computation beyond formatting)."""
import json, sys
R = json.load(open(sys.argv[1])); out = []
p = lambda *a: out.append(" ".join(str(x) for x in a))                  # noqa: E731
p(R["banner"]); p("networks per condition:", R["networks"]); p("B primary", R["B_primary"], "B secondary", R["B_secondary"])
p("\nPRIMARY (one-sided, Holm FWER 0.025 over all 12 tests)")
for k in sorted(R["primary"], key=lambda k: (k.split("|")[0], k.split("|")[1])):
    v = R["primary"][k]
    p(f"  {k:9s} vs {v['ref']:11s} CCMF {v['AUC_CCMF']:.3f}  ref {v['AUC_ref']:.3f}  delta {v['delta']:+.3f}  "
      f"95% [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]  p {v['p_one_sided']:.4f}  {'REJECTED (supported)' if v['holm_rejected'] else 'not rejected'}")
p("\nSECONDARY truthful AUC_all differences (CCMF - comparator; 95% interval)")
for k in sorted(R["secondary_truthful"]):
    v = R["secondary_truthful"][k]
    p(f"  {k:22s} CCMF {v['AUC_CCMF']:.3f} ref {v['AUC_ref']:.3f} delta {v['delta']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}] {v.get('class', '')}")
p("\nSECONDARY lying observers (worse of GOOD/BAD placement per method)")
for k in sorted(R["secondary_lying"]):
    v = R["secondary_lying"][k]
    p(f"  {k:24s} CCMF {v['AUC_CCMF']:.3f} ref {v['AUC_ref']:.3f} delta {v['delta']:+.3f} [{v['ci95'][0]:+.3f}, {v['ci95'][1]:+.3f}]")
p("\nDETECTION at frozen thresholds (all active droppers) and honest false alarms (truthful)")
for k in sorted(R["detection"]):
    v = R["detection"][k]
    p(f"  {k:22s} detected {v['detected']}/{v['active']} = {v['det_all']:.3f}  eligible {v['eligible_active']}  "
      f"honest FA {v['honest_FA']}/{v['honest_eligible']} = {v['FA']:.3f}")
p("\nCLEAN false alarms (pooled, 95% bootstrap interval; per-network max; share of networks > 5%)")
for k in sorted(R["clean_FA"]):
    v = R["clean_FA"][k]
    p(f"  {k:20s} {v['FA']:.3f} [{v['ci95'][0]:.3f}, {v['ci95'][1]:.3f}] of {v['honest_eligible']}  max {v['net_max']:.3f}  >5%: {v['net_share_gt_0.05']:.2f}")
txt = "\n".join(out); print(txt)
if len(sys.argv) > 2:
    open(sys.argv[2], "x").write(txt + "\n")
