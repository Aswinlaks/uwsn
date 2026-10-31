# Validation 5 record: targeted confirmatory replication for CCMF v4

Executed 2026-10-29 under ../VALIDATION5_PLAN.md (freeze manifest ../MANIFEST_VALIDATION5_FREEZE.md5, md5 122c99a7,
which also binds every file of the validation-4 freeze). Single evaluation, 13:23:43-13:39:11, exit 0. Output:
out/val5_results.json; report: out/VALIDATION5_REPORT.txt.

## Execution and integrity
- **Simulations.** 800 runs (seeds 831-1230 in S75 and AF30) in one uninterrupted batch within a single boot,
  12:33:30-13:05:27, 800/800 exit 0. The disk watchdog read the Windows drive through /mnt/c (after the laptop's sleep,
  Windows interop calls timed out) and never acted.
- **Checks** (validation-4 checks applied to these runs):
  - val5_checks.py sims: PASS;
  - val5_checks.py complete: PASS, 800/800 runs with end-of-simulation markers;
  - O1 tables by the frozen emulator, 800/800 (opps: PASS; md5 in opps.md5);
  - extraction 800/800, with timing flags equal to the stored BAD flags on every row.
- **Assertions made by the evaluator:** the frozen validation-4 values were reproduced exactly; for every network and
  lying condition, v4's v3 step reproduced the validated v3.
- **Manifests:** before the evaluation, all six freeze manifests and the outputs manifests of validations 1-4 and the
  scenario test verified unchanged.
  - The freeze manifests list some files by paths relative to the project root, so they must be checked from there.
    One check run from another directory reported those files as missing; re-run from the root, it verified fully.
    No file was affected.
- No deviation from the plan.

## Primary results (one-sided, B = 10,000, Holm FWER 0.025 over 6 cells): 6 / 6 supported, all at superiority
| Cell | v4 | Best competitor | Delta [95%] | Test | Outcome |
|---|---|---|---|---|---|
| truthful S75 | 0.932 | 0.921 (DONEGA_n1) | +0.0110 [+0.0072, +0.0147] | non-inferiority, then superiority | superiority supported |
| truthful AF30 | 0.925 | 0.912 (DONEGA_n1) | +0.0126 [+0.0087, +0.0165] | non-inferiority, then superiority | superiority supported |
| camouflaged S75 | 0.924 | 0.903 (DONEGA_n1) | +0.0205 [+0.0158, +0.0251] | superiority | supported |
| camouflaged AF30 | 0.905 | 0.886 (DONEGA_n1) | +0.0190 [+0.0140, +0.0241] | superiority | supported |
| vouch S75 | 0.906 | 0.890 (g_CA_n1_k1) | +0.0154 [+0.0097, +0.0209] | superiority | supported |
| vouch AF30 | 0.848 | 0.834 (g_CA_n1_k1) | +0.0135 [+0.0068, +0.0197] | non-inferiority, then superiority | superiority supported |

- All primary p-values were 0.0001, the smallest possible with B = 10,000.
- The fixed-sequence superiority p-values in the three non-inferiority cells were 0.0001, 0.0001 and 0.0008 (vouch AF30,
  Holm level 0.025).

**Interpretation as fixed in the plan:** in all six cells, v4 ranks active droppers better than every adapted published
method.

This includes the two cells where validation 4 showed no superiority (truthful S75: -0.001; vouch AF30: +0.004). The
best competitor's truthful S75 AUC varied across seed sets: 0.909 (development), 0.910 (validation 2), about 0.917
(validation 3), 0.929 (validation 4), 0.921 here. With 100 networks per condition this variation was enough to hide a
difference of about 0.01. Both validations are reported as run.

## Secondary (unadjusted)
- **Worst-case lying** (replication of validation 4's W family): S75 +0.068 [+0.061, +0.075]; AF30 +0.092 [+0.077,
  +0.106].
- **v4 versus v3:**
  - truthful: +0.0064 (S75), +0.0050 (AF30);
  - worst-case: +0.0076 / +0.0070;
  - camouflaged: +0.0094 / +0.0119;
  - vouch: S75 +0.0039, AF30 -0.0027 [-0.0047, -0.0008]. As in validation 4, vouch AF30 is the one cell where v4 is
    slightly below v3.
- **Detection at the frozen E1 thresholds** (truthful; honest false alarms in brackets):
  - v4: S75 71.8% (4.4%), AF30 71.4% (4.0%);
  - v3: 70.1% (5.1%), 69.8% (4.6%);
  - R3: 45.0% (5.1%), 44.0% (4.0%);
  - g_CA_n2_k1: 15.3% (2.8%), 15.0% (2.7%);
  - DONEGA_n1 flags no node (threshold 1.0, the top of its range).
- **Coverage ceiling** (descriptive): v4 reaches 0.932 of a reachable 0.966 in S75 and 0.925 of 0.957 in AF30. The
  remaining gap is in the ranking of judged nodes, not in coverage. The published methods' gaps are 0.043-0.055.

## Limits that still apply
As in validation 4: simulation only; adapted comparators; simulated lying policies; v4 chosen among six variants on
development data. This replication covers S75 and AF30 only.
