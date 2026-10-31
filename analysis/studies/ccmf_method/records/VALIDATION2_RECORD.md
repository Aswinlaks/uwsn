# Validation 2 record: CCMF v2 (clear-channel ensemble)

Executed 2026-10-28 under ../VALIDATION2_PLAN.md (freeze manifest ../MANIFEST_VALIDATION2_FREEZE.md5, md5 654a315c).
Single evaluation, 18:26:29-18:32:30, exit 0. Output: out/val2_results.json; report: out/VALIDATION2_REPORT.txt.

## Execution and integrity
- Freeze verified after extraction (all 51 entries unchanged); validation-1 freeze also unchanged.
- 600 runs (seeds 351-450 in S75, S30, ENV, V06, AF30; 351-400 in CL03, CL06), 17:59:05-18:16:00; val2_checks.py sims:
  PASS (exit codes, files, meta configuration, median speeds on runs 351/375/400, simulator md5 before = after).
- O1 tables: frozen emulator with check_frozen, 600/600 (val2_checks.py opps: PASS). Extraction 600/600, timing flags
  equal to stored BAD flags on every row. Frozen E1 values asserted equal to VALIDATION2_FROZEN.json.
- Orchestration scripts written after the freeze (md5 in runner_scripts.md5): val2_checks.py (validation-1 checks with the
  new seeds and counts), val2_report.py (formatting only). No deviation affecting any computed value.

## Primary results (one-sided, B = 10,000, Holm FWER 0.025 over 8 tests): 8 / 8 supported
| Test | Condition | v2 | Reference | Delta [95%] | p |
|---|---|---|---|---|---|
| H1 superiority vs best competitor | S30 | 0.780 | 0.740 (g_CA_n2_k1) | +0.040 [+0.032, +0.049] | 0.0001 |
| | ENV | 0.704 | 0.674 (g_CA_n2_k1) | +0.030 [+0.020, +0.040] | 0.0001 |
| H2 non-inferiority (margin 0.01) | S75 | 0.920 | 0.910 (DONEGA_n1) | +0.010 [+0.003, +0.017] | 0.0001 |
| | V06 | 0.897 | 0.880 (DONEGA_n1) | +0.017 [+0.010, +0.022] | 0.0001 |
| | AF30 | 0.920 | 0.915 (DONEGA_n1) | +0.005 [-0.001, +0.011] | 0.0001 |
| H3 improvement over v1 | S75 | 0.920 | 0.909 | +0.011 [+0.008, +0.014] | 0.0001 |
| | V06 | 0.897 | 0.880 | +0.016 [+0.012, +0.021] | 0.0001 |
| | AF30 | 0.920 | 0.911 | +0.009 [+0.007, +0.011] | 0.0001 |

## Secondary (unadjusted)
- Superiority over the best competitor in the easy conditions: S75 +0.010 (p 0.0033), V06 +0.017 (p 0.0001), AF30 +0.005
  [-0.001, +0.011] (p 0.061, not shown).
- Versus R3 and CA-med: +0.056 to +0.231 in every condition. The clear-channel component alone (IGwf_a5) is higher than
  v2 in S30 (+0.014) and ENV (+0.011): the ensemble trades a little hard-condition strength for the easy conditions.
- Lying observers (each method's worse placement): v2 better than the best competitor in S30 and ENV (both models, all
  intervals above 0), in V06 worst-case (+0.011 [+0.001, +0.017]); no difference shown in S75 (both) and V06 camouflaged;
  worse than Donega in AF30: worst-case -0.023 [-0.043, -0.003], camouflaged -0.016 [-0.026, -0.006]. v2 better than v1 in
  every condition under both models except ENV worst-case (+0.004, interval includes 0).
- Detection of all active droppers at the frozen thresholds (honest false alarms): v2 S75 68.3% (4.2%), S30 16.3% (5.9%),
  ENV 16.4% (5.0%), V06 59.4% (2.5%), AF30 68.2% (3.2%); R3 41.1%, 9.8%, 9.7%, 43.6%, 41.5%; CA-med 42.3%, 5.4%, 5.9%,
  41.6%, 46.1%.
- Clean false alarms: v2 CL03 5.0% [3.9, 6.3], CL06 3.0% [2.2, 4.0]; R3 4.9% / 5.9%; CA-med 3.2% / 3.9%.

## Limits that still apply
As validation 1: one simulated scenario (collision-only losses, so the clear-channel signal is near-oracle); simulated
lying policies; development and calibration in the same simulator. The new-scenario study addresses the first point.
