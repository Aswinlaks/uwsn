# Validation 3 record: CCMF v3 (v2 with observer consistency filtering)

Executed 2026-10-28/29 under ../VALIDATION3_PLAN.md (freeze manifest ../MANIFEST_VALIDATION3_FREEZE.md5, md5 0a44a2fd).
Single evaluation, 2026-10-29 00:29:46-00:36:20, exit 0. Output: out/val3_results.json; report: out/VALIDATION3_REPORT.txt.

## Execution and integrity
- Two earlier simulation batches were interrupted by WSL crashes (the cause was a full Windows drive). Both were deleted
  without being read by any evaluation code (VALIDATION3_DEVIATIONS.md, D1-D2).
- 600 runs (seeds 531-630 in S75, S30, ENV, V06, AF30; 531-580 in CL03, CL06) ran in one uninterrupted batch within a
  single boot, 2026-10-28 23:56:24 to 2026-10-29 00:15:23, with 600/600 exit 0.
  - val3_checks.py sims: PASS (exit codes, files, meta configuration, median speeds on runs 531/555/580, simulator md5
    before = after).
  - Supplementary completeness check (val3_complete_check.py, written after D2 and before emulation): all 600 runs end
    with the end-of-simulation markers.
- O1 tables were built by the frozen emulator with check_frozen, 600/600 (val3_checks.py opps: PASS; md5 in opps.md5).
  CL03 531 was emulated first on its own, to measure memory under the new WSL memory limit; the other 599 followed in
  one batch.
- Extraction: 600/600, with timing flags equal to the stored BAD flags on every row.
- Before scoring, the evaluator recomputed the E1-derived values and asserted they equal VALIDATION3_FROZEN.json; the
  v2 reproduction gap was 0.0.
- Before the evaluation, all four freeze manifests (validations 1-3, scenario test) and the outputs manifests of
  validations 1-2 and the scenario test were verified unchanged.
- Raw files of earlier studies were compressed losslessly before this batch (../COMPRESSION_NOTE.md). No validation-3
  input or output is involved.
- Orchestration scripts written after the freeze: val3_checks.py, val3_complete_check.py and val3_report.py. Their
  md5s are in runner_scripts.md5, recorded before the evaluation. No deviation affects any computed value.

## Primary results (one-sided, B = 10,000, Holm FWER 0.025 over 15 tests): 13 / 15 supported
| Test | Condition | v3 | Reference | Delta [95%] | p | Holm |
|---|---|---|---|---|---|---|
| W worst-case lying, superiority vs best competitor | S75 | 0.898 | 0.847 (g_CA_n2_k1) | +0.050 [+0.030, +0.063] | 0.0001 | supported |
| | S30 | 0.764 | 0.636 (g_CA_n2_k1) | +0.128 [+0.114, +0.142] | 0.0001 | supported |
| | ENV | 0.682 | 0.574 (g_CA_n2_k1) | +0.108 [+0.088, +0.126] | 0.0001 | supported |
| | V06 | 0.893 | 0.833 (g_CA_n2_k1) | +0.059 [+0.048, +0.072] | 0.0001 | supported |
| | AF30 | 0.824 | 0.754 (DONEGA_n1) | +0.070 [+0.043, +0.096] | 0.0001 | supported |
| K camouflaged lying, superiority | S75 | 0.913 | 0.903 (DONEGA_n1) | +0.010 [+0.001, +0.018] | 0.0137 | not shown |
| | S30 | 0.770 | 0.700 (g_CA_n2_k1) | +0.070 [+0.060, +0.079] | 0.0001 | supported |
| | ENV | 0.691 | 0.636 (g_CA_n1_k1) | +0.055 [+0.041, +0.066] | 0.0001 | supported |
| | V06 | 0.894 | 0.874 (DONEGA_n1) | +0.020 [+0.012, +0.026] | 0.0001 | supported |
| K camouflaged lying, non-inferiority 0.01 | AF30 | 0.892 | 0.886 (DONEGA_n1) | +0.006 [-0.004, +0.016] | 0.0007 | supported |
| T truthful, non-inferiority to v2 (0.005) | S75 | 0.922 | 0.925 (v2) | -0.0024 [-0.0041, -0.0010] | 0.0021 | supported |
| | S30 | 0.799 | 0.800 (v2) | -0.0008 [-0.0038, +0.0021] | 0.0030 | supported |
| | ENV | 0.729 | 0.731 (v2) | -0.0025 [-0.0074, +0.0018] | 0.1440 | not shown |
| | V06 | 0.903 | 0.904 (v2) | -0.0010 [-0.0021, -0.0002] | 0.0001 | supported |
| | AF30 | 0.915 | 0.916 (v2) | -0.0012 [-0.0027, +0.0000] | 0.0001 | supported |

K S75 is the 14th smallest of the 15 p-values. Its Holm threshold is 0.025/2 = 0.0125, so the step-down stops there.

Interpretation as fixed in the plan:
- W, all five conditions: v3 is more robust than every adapted published method to worst-case lying observers.
- K: the same holds for camouflaged lying in S30, ENV and V06. In AF30, v3 is at least as robust within 0.01.
- T, in S75, S30, V06 and AF30: the filter costs no more than 0.005 AUC when observers are truthful.
- Not shown:
  - camouflaged superiority in S75 (estimate +0.010; the unadjusted interval is above 0);
  - the truthful cost bound in ENV (estimate -0.0025; the interval reaches -0.0074).

## Secondary (unadjusted)
- **v3 versus v2 under lying** (each method's worse placement):
  - worst-case: +0.034 (S75), +0.095 (S30), +0.090 (ENV), +0.055 (V06), +0.084 (AF30);
  - camouflaged: +0.011, +0.039, +0.039, +0.018, +0.017.
- **Truthful superiority over the best competitor:**
  - S30 +0.041 [+0.032, +0.050];
  - ENV +0.027 [+0.015, +0.036];
  - V06 +0.008 [+0.001, +0.015] (p 0.011);
  - AF30 +0.007 [-0.000, +0.015] (p 0.030);
  - S75 +0.005 [-0.001, +0.012] (p 0.056).
- **Camouflaged superiority in AF30:** +0.006 (p 0.104, not shown).
- **Observers set aside:**
  - truthful: 5.1-9.8%; clean networks 7.4% and 9.8%;
  - worst-case: 22.9-31.4%;
  - camouflaged: 16.0-20.2%.
- **Detection of all active droppers at the frozen thresholds** (truthful; honest false alarms in brackets):

  | Method | S75 | S30 | ENV | V06 | AF30 |
  |---|---|---|---|---|---|
  | v3 | 73.6% (4.3%) | 14.8% (4.8%) | 16.8% (4.8%) | 62.0% (3.6%) | 73.3% (3.9%) |
  | v2 | 72.7% | 15.2% | 16.8% | 61.7% | 72.7% |
  | R3 | 44.7% | 8.1% | 9.9% | 42.7% | 41.8% |

- **Clean false alarms:** v3 CL03 5.0%, CL06 3.3%; v2 4.7% / 2.9%.
- DONEGA_n1 flags no node in any condition. Its frozen E1 threshold is 1.0, the maximum of its score range (a weighted
  mean of binary opinions), and detection requires a score above the threshold. The AUC comparisons do not use
  thresholds and are unaffected.

## Limits that still apply
- **Simulator:** one simulated scenario family (the new-scenario study tested density and channel noise for v2); development and calibration in the same simulator.
- **Lying policies:** simulated worst-case and camouflaged only. Colluding insiders who vouch for each other without
  accusing honest nodes are not covered here; they are studied in development (../DEV_NOTE_V4.md, Addendum A).
