# Validation record: clear-channel median fusion (CCMF)

Executed 2026-10-28 under ../VALIDATION_PLAN.md (freeze manifest ../MANIFEST_VALIDATION_FREEZE.md5, md5 8a6d6280),
after the user's go-ahead. Single evaluation. Full output: out/val_results.json; plain-text report:
out/VALIDATION_REPORT.txt.

## Execution and integrity
- Freeze verified before simulation and again after extraction: all 50 manifest entries unchanged.
- Simulations: 350 runs (seeds 301-350 x CL03, CL06, S75, S30, ENV, V06, AF30), 17:16:59-17:28:12; all exit 0; all output
  files present; meta configuration fields as specified in every run; median sensor speed 0.3 / 0.6 m/s on runs 301, 325
  and 350 of every condition; instrumented simulator md5 identical before and after (val_checks.py sims: PASS).
- O1 tables: frozen emulator with check_frozen on every run; 350/350 written (val_checks.py opps: PASS).
- Extraction: sealed md.py functions via val_extract.py; 350/350; the stored BAD flags equal the recomputed
  8-second timing flags on every row (assert in md.load).
- Evaluation: fv.py evaluate once, 17:35:41-17:37:41, exit 0; frozen E1 values asserted equal to VALIDATION_FROZEN.json.

## Deviations (none affects any computed value)
1. The evaluator writes to val/out but does not create it; the empty directory was created before the single run.
2. Orchestration scripts written after the freeze, calling sealed code unchanged (md5 in runner_scripts.md5):
   val_checks.py (the plan's integrity checks; the speed check reads three runs per condition, not all 50),
   val_extract.py (extraction runner), val_report.py (formatting only).

## Primary results (one-sided, B = 10,000, Holm FWER 0.025 over 12 tests): 12 / 12 supported
| Test | Condition | CCMF | Comparator | Delta [95%] | p |
|---|---|---|---|---|---|
| P1 vs R3 | S75 | 0.898 | 0.748 | +0.150 [+0.113, +0.190] | 0.0001 |
| | S30 | 0.767 | 0.664 | +0.104 [+0.070, +0.138] | 0.0001 |
| | ENV | 0.744 | 0.679 | +0.066 [+0.035, +0.099] | 0.0001 |
| | V06 | 0.891 | 0.690 | +0.201 [+0.162, +0.241] | 0.0001 |
| | AF30 | 0.902 | 0.750 | +0.152 [+0.121, +0.183] | 0.0001 |
| P2 vs CA-med | S75 | 0.898 | 0.762 | +0.136 [+0.096, +0.177] | 0.0001 |
| | S30 | 0.767 | 0.688 | +0.079 [+0.042, +0.117] | 0.0001 |
| | ENV | 0.744 | 0.682 | +0.062 [+0.030, +0.096] | 0.0003 |
| | V06 | 0.891 | 0.699 | +0.191 [+0.150, +0.233] | 0.0001 |
| | AF30 | 0.902 | 0.762 | +0.140 [+0.107, +0.174] | 0.0001 |
| P3 vs g_CA_n2_k1 | S30 | 0.767 | 0.735 | +0.032 [+0.010, +0.052] | 0.0035 |
| | ENV | 0.744 | 0.704 | +0.040 [+0.018, +0.061] | 0.0005 |

Interpretation (fixed in the plan): CCMF improves on the project's previous method and on the adapted channel-aware
trust model as specified in Study C in every attack condition, and on the coverage-matched channel-aware model in the
two hard conditions (stealthy p = 0.3 and adaptive ENV).

## Secondary results (unadjusted)
- Versus the coverage-matched channel-aware model in the easy conditions: S75 +0.006 [-0.016, +0.028], V06 -0.007
  [-0.021, +0.005], AF30 +0.006 [-0.012, +0.027]; all "inconclusive" under the +/-0.02 rule (no difference shown).
- Versus coverage-matched Donega (DONEGA_n1): ENV +0.067, S30 +0.110 (intervals above 0); S75 +0.005 and V06 -0.003
  (intervals include 0); AF30 -0.014 [-0.030, -0.000], i.e. Donega slightly ahead with 30% insiders.
- Versus Khalil guard quorum (both variants): +0.15 to +0.35 in every condition.
- Ablations: the O1 position-age stratum helps (flat expectation lower by 0.014-0.030, all intervals above 0); using
  busy-receiver opportunities with a state-conditioned expectation (s_SC_a5) is close: S75 -0.010, AF30 -0.006, V06
  -0.004 (intervals include 0), ENV +0.021 [+0.004, +0.036], S30 +0.014 [-0.001, +0.028].
- Lying observers: better than R3 in every condition and model; better than CA-med except ENV worst +0.018 and S30 worst
  +0.034 (intervals include 0); versus the coverage-matched channel-aware model: ENV worst +0.025 [+0.000, +0.050],
  S30 and S75 no difference shown, AF30 -0.007 / -0.016 (include 0), V06 worse: worst -0.030 [-0.054, -0.009], camouflaged
  -0.025 [-0.042, -0.010].
- Detection of all active droppers at the frozen thresholds (honest false-alarm rate): CCMF S75 66.0% (4.5%), S30 20.4%
  (5.5%), ENV 24.4% (5.0%), V06 52.6% (2.7%), AF30 62.4% (4.0%); R3 47.1% (5.8%), 15.3% (7.5%), 15.2% (7.5%), 46.5%
  (4.8%), 44.6% (4.9%); CA-med 51.2% (3.6%), 6.0% (3.9%), 6.6% (4.3%), 44.1% (2.8%), 54.3% (3.2%).
- Clean false alarms: CCMF CL03 5.5% [3.9, 7.2], CL06 4.0% [2.8, 5.2]; R3 8.8% / 7.2%; CA-med 4.5% / 3.1%;
  coverage-matched channel-aware 2.8% / 1.9%. DONEGA_n1 cannot flag (threshold 1.0, noted in the plan).

## Limits that still apply
One simulated scenario; collisions are the only loss mechanism, so the clear-channel signal is close to an oracle here;
development and calibration data are from the same simulator; lying observers follow simulated policies only.
