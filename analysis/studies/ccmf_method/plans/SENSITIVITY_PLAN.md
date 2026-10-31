# Sensitivity analysis: CCMF v4 under other values of its frozen settings

Written 2026-11-01, before any configuration other than the frozen one has been scored on any network of validations 4
or 5. Bound with the code (md.py, md2.py, md3.py, md4.py, md5.py, md6.py, fv2.py, fv3.py, fv4.py, fv5.py, fsens.py), the
frozen values (VALIDATION4_FROZEN.json, out/calib.json) and the result files used by check C2 (val4/out/val4_results.json,
val5/out/val5_results.json) by MANIFEST_SENSITIVITY_FREEZE.md5. The evaluation runs once.

## Question
How much do the validated results of CCMF v4 depend on the values that were frozen before validation 4? The frozen values
remain CCMF's values whatever this analysis finds; nothing is selected or tuned. The analysis is descriptive: it reports
how the results move, and no hypothesis test is claimed.

## Settings and values
One setting is varied at a time; the others keep their frozen values (marked *).

| Setting | Values | Alternatives |
|---|---|---|
| shrinkage: lambda = a / (mean clear-channel expected silence over the E1 rows) | a = 1.25, 2.5, 5*, 10, 20 (lambda = 18.29 at a = 5) | 4 |
| consistency cut-off: tau = p-th percentile of the observer disagreement D over all E1 observers | p = 80, 85, 90*, 95, 97.5, 99 | 5 |
| channel-state window W: an opportunity is BAD if the observer recorded an undecodable arrival in (t0, t0 + W] | W = 2, 4, 6, 8*, 12, 16 s | 5 |
| strata of the expected silence q | 18* (own transmission x holding-time rank 1, 2, 3+ x age of the position information, 3 bins); 6 (own x rank); 3 (rank); 1 (none) | 3 |
| corroboration minimum k (other kept observers; the majority condition is unchanged) | k = 1, 2*, 3 | 2 |

19 alternative values; with the frozen configuration, 20 configurations.
- Only CCMF's own channel state changes with W. The observer's listening window (8 s), which defines MATCH and SILENT for
  every method, and the three comparators are used exactly as validated.
- Coarser strata pool the frozen strata.

## Values re-derived for each configuration
By the frozen rules, on the clean calibration networks E1 (seeds 12-21) only:
- q: the GOOD-state silence rate of each stratum (its overall rate if it has no GOOD row);
- lambda = a / mean of q over the E1 rows;
- the robust-z references of the two components (median and 1.4826 MAD over all E1 nodes);
- tau = p-th percentile of D over all E1 observers;
- the threshold: nearest-rank 95th percentile of v4 over all E1 nodes; for the noisy channel, over all nodes of the
  commissioning networks (NOISE_CL03 seeds 781-800), as in validation 4.

## Data
No new simulation. The extracted rows (out/ext, out/ext_dt, out/ext_sp) of:
- validation 4: seeds 631-830, 870 networks (all its conditions);
- validation 5: seeds 831-1230, 800 networks (S75 and AF30).

The 22 cells of validation 4:
- T (truthful) in S75, S30, ENV, V06, AF30, NOISE_S75 and NOISE_S30;
- W (worst-case), K (camouflaged) and V (vouch) lying in the five standard conditions.

S75 and AF30 pool validations 4 and 5 (500 networks each); the other conditions use validation 4 (100 networks each).
Lying models, placements and the worse-placement rule are as in validations 4 and 5.

These networks were already used for the confirmatory tests at the frozen values. Re-scoring them shows how far the
validated conclusions depend on those values; it is not a new confirmation.

## Measures
For every configuration and cell:
- AUC_all of v4 (for W, K and V the worse placement, as validated);
- delta = AUC(v4) - AUC(best comparator):
  - comparators g_CA_n1_k1 and g_CA_n2_k1 (Signori et al.) and DONEGA_n1 (Donega et al.), unchanged;
  - best comparator = their maximum, recomputed in every bootstrap replicate;
- the 95% network-cluster bootstrap interval of delta:
  - B = 10,000, resampling networks within each condition, seed 20261101;
  - one set of draws per condition, shared by all configurations and methods;
- the change of v4's AUC from the frozen configuration, with its 95% interval from the same draws.

Secondary, for every configuration (truthful observers):
- detection of active droppers and honest false alarms at the configuration's own thresholds (standard conditions: E1;
  noisy channel: commissioning);
- false alarms on the clean networks (CL03 and CL06; NOISE_CL03 seeds 731-780).

## Summaries fixed now
For each setting, over its tested values:
1. the smallest number of the 22 cells in which v4's AUC is above the best comparator's;
2. the smallest number of cells in which the 95% interval of delta lies above zero;
3. the largest fall of v4's AUC from the frozen configuration in any cell, and the mean change over the 22 cells;
4. the smallest delta.

## Wording fixed now
- If, at every tested value of a setting, v4's AUC is above the best comparator's in all 22 cells, the paper says: "at
  every tested value of <setting>, CCMF stayed ahead of the best adapted method in all 22 combinations".
- Otherwise the paper names the values and cells in which it was not.
- The largest fall from the frozen value is reported for every setting, whatever its size.
- The validated results and the frozen values are not changed.

## Integrity checks (all must pass before any result is used)
- C1: the frozen configuration reproduces the frozen calibration (|difference| <= 1e-12): q (out/calib.json, GOOD
  column), lambda, both robust-z references, tau and the v4 threshold (VALIDATION4_FROZEN.json).
- C2: at the frozen configuration, the AUCs of v4 and of the three comparators reproduce (|difference| <= 1e-12):
  - val4_results.json in all 22 cells, on the validation-4 networks alone;
  - val5_results.json in its 8 cells, on the validation-5 networks alone.
- C3: with W = 8 s, BAD from the stored arrival times equals the stored BAD flags in every row, under every lying model.
- C4: the pooled AUC used for the bootstrap equals md.auc of the pooled scores for every configuration, cell, placement
  and method on the full sample (|difference| <= 1e-12).

If a check fails, the evaluation stops without results and the failure is recorded.

## Code test before the freeze
On E1 and on development networks of validation 2 (seeds 351-450, development data for v4):
- C1 and C3;
- the frozen configuration's per-node scores of v4 and of the comparators equal those of fv4.job (|difference| <= 1e-12);
- timing.

The test prints only these checks and timings; no result of any other configuration is looked at.

## Outputs
sens/out/sens_results.json (all measures), sens/sens_report.txt (tables), sens/SENSITIVITY_RECORD.md (execution record).
