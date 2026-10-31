# Sensitivity analysis of CCMF v4: execution record

## Freeze
- Plan SENSITIVITY_PLAN.md (md5 48265f5116c39c700d4d706583637681), evaluator code/fsens.py (md5 cd3a6794d7cab658a97b5e5291db57e0) and
  MANIFEST_SENSITIVITY_FREEZE.md5 (md5 3a7a02d6f673b33f36bc463e280efafc; 5,069 files: the plan, the 19 imported modules,
  the frozen values, out/calib.json, the result files used by check C2, the freeze manifests of validations 4 and 5, and the
  extracted rows of E1 and of the 1,670 networks), written 2026-11-01 and made read-only before the evaluation.
- Code test before the freeze (development data only; only checks and timing printed): C1 differences all 0.0; per-node
  scores of v4 and of the three comparators against fv4.job on 14 networks of validation 2 (seeds 351-352, all seven
  conditions, every lying model): 296 comparisons, largest |difference| 0; one network with 7 lying models x 20
  configurations took 9.5 s (while the disk compression of the same night was running; the test changes no result).

## Execution
- One run: started 2026-11-01T00:18:53+05:30, finished 2026-11-01T01:06:55+05:30 (2868 s), exit 0. No simulation and no other analysis
  ran at the same time (the disk compression had finished at 2026-11-01T00:18:07+05:30). The evaluator verified the
  freeze manifest before starting.
- C1 (frozen calibration reproduced): {"q_GOOD": 0.0, "lambda": 0.0, "zref": 0.0, "tau": 0.0, "threshold_v4": 0.0}
- C2 (validated AUCs reproduced): {"max_abs_AUC_difference": 0.0, "AUCs_compared": 120, "commissioning_threshold_difference": 0.0}
- C3: asserted in every row of every network and lying model
- C4 (bootstrap AUC = md.auc): {"max_abs_difference": 0.0}
- Networks per condition: {"S75": 500, "S30": 100, "ENV": 100, "V06": 100, "AF30": 500, "NOISE_S75": 100, "NOISE_S30": 100}; B = 10000, bootstrap seed 20261101.

## Results (descriptive; tables in sens_report.txt, all values in out/sens_results.json)
- Frozen values: CCMF ahead of the best adapted method in 22/22 combinations, 95% interval above zero
  in 22/22 (S75 and AF30 pool validations 4 and 5).
- shrinkage lambda (a): values [1.25, 2.5, 10.0, 20.0] (frozen 5.0); ahead in all 22 at every value: True; fewest ahead 22/22, fewest with interval above zero 19/22; largest fall 0.0187 (a=1.25, T|NOISE_S30); mean change -0.0078 to -0.0004; smallest delta +0.0024.
- consistency cut-off tau (percentile p): values [80.0, 85.0, 95.0, 97.5, 99.0] (frozen 90.0); ahead in all 22 at every value: True; fewest ahead 22/22, fewest with interval above zero 20/22; largest fall 0.0259 (p=80, W|AF30); mean change -0.0061 to +0.0016; smallest delta +0.0047.
- channel-state window W (s): values [2.0, 4.0, 6.0, 12.0, 16.0] (frozen 8.0); ahead in all 22 at every value: True; fewest ahead 22/22, fewest with interval above zero 22/22; largest fall 0.0027 (W=2, W|S30); mean change +0.0000 to +0.0017; smallest delta +0.0088.
- strata of q: values ['6', '3', '1'] (frozen 18); ahead in all 22 at every value: False; fewest ahead 21/22, fewest with interval above zero 19/22; largest fall 0.0262 (strata=6, T|S30); mean change -0.0107 to -0.0105; smallest delta -0.0015.
- corroboration minimum k: values [1, 3] (frozen 2); ahead in all 22 at every value: True; fewest ahead 22/22, fewest with interval above zero 22/22; largest fall 0.0039 (k=3, K|ENV); mean change -0.0010 to +0.0005; smallest delta +0.0079.
- Wording rule of the plan: the shrinkage, the cut-off, the window and the corroboration minimum met it (ahead in all 22 at
  every value). The strata did not: strata=6: not ahead in T|S75 (-0.0013); strata=3: not ahead in T|S75 (-0.0015); strata=1: not ahead in T|S75 (-0.0012).

## Diagnostic added after the results (not in the plan)
- Windows of 12 and 16 s reproduced 8 s to every printed digit. code/sens_dt_diag.py -> out/sens_dt_gap.json: only 47 of the
  27,268,742 rows of validations 4 and 5 (and 0 of the 174,700 E1 rows) have their first undecodable arrival in (8, 16] s after t0:
  undecodable arrivals at an observer come within about 6 s of t0 or more than 16 s later. Windows longer than 8 s
  therefore test almost nothing, and the paper says so.

## Deviations
- None from the plan; the diagnostic above is additional and labelled as such.

## Outputs (MANIFEST_SENSITIVITY_OUTPUTS.md5, all read-only)
- sens/out/sens_results.json, sens/out/sens_dt_gap.json, sens/sens_report.txt, sens/evaluate.log,
  sens/evaluate_started.txt, sens/evaluate_finished.txt, sens/SENSITIVITY_RECORD.md, code/sens_dt_diag.py.
