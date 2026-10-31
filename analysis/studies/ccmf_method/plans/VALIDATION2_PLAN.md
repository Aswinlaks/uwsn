# Validation plan 2: CCMF v2 (clear-channel ensemble)

Written 2026-10-28, after v2 development (DEV_NOTE_V2.md) and BEFORE any simulation with seeds above 350 exists.
Bound with code (code/md.py, code/md2.py, code/fv2.py) and VALIDATION2_FROZEN.json by MANIFEST_VALIDATION2_FREEZE.md5.
The evaluation runs once. The v1 validation (val/) is unchanged and is not part of this test.

## Method under test (v2; key E_IGwf_CA2 in code/md2.py)
Two node scores from the same O1 opportunities and observer-side records, combined:
1. IGwf: for each observer-neighbour pair, clear-channel opportunities only (GOOD: no undecodable arrival at the
   observer in (t0, t0 + 8] s); score = sum over them of w (y - q) / (sum of w + 18.2914), with y = 1 for SILENT, q the
   clean clear-channel silence rate of the opportunity's O1 stratum (E1 12-21), w = 1 / q; node score = median over every
   observer with at least one clear-channel opportunity.
2. Coverage-matched channel-aware score: Signori et al. pair score (Study C parameters) over pairs with >= 2
   opportunities; node score = median over observers.
Each score is converted to a robust z-score with the median and 1.4826 x MAD of clean E1 honest node scores; v2 = mean of
the available z-scores. Threshold: nearest-rank 95th percentile of v2 over clean E1 honest nodes. All E1-derived values
are in VALIDATION2_FROZEN.json and asserted before evaluation.

## Comparators
v1 (CCMF, s_IG_a5, validated), the adapted published methods with the coverage rules that were best for them in
development: g_CA_n1_k1 and g_CA_n2_k1 (Signori et al.), DONEGA_n1 (Donega et al.); also R3 and CA-med.
"Best competitor" in a condition = the maximum AUC_all of g_CA_n1_k1, g_CA_n2_k1 and DONEGA_n1, recomputed in every
bootstrap replicate (this favours the competitors).

## Data
Seeds 351-450 in S75, S30, ENV, V06, AF30 (100 each) and 351-400 in CL03, CL06 (50 each): 600 runs, same simulator copy,
commands, emulator and integrity checks as validation 1. Any failed check stops the study before evaluation.

## Primary hypotheses (one-sided; network-cluster bootstrap, B = 10,000; Holm over all 8 tests, familywise 0.025)
Metric: AUC_all, truthful.
- H1 (2 tests): v2 > best competitor in S30 and ENV.
- H2 (3 tests): v2 is not worse than the best competitor by more than 0.01 in S75, V06 and AF30
  (non-inferiority: AUC(v2) - AUC(best) + 0.01 > 0).
- H3 (3 tests): v2 > v1 in S75, V06 and AF30.

## Secondary (unadjusted, reported in full)
Superiority of v2 over the best competitor in S75, V06, AF30; v2 versus each comparator (95% intervals, B = 2,000);
lying observers (worst-case and camouflaged, each method's worse placement) for v2, v1 and the competitors; detection
and honest false alarms at the frozen thresholds; clean false alarms (CL03, CL06). Known before validation: the
DONEGA_n1 threshold is 1.0, so its detection rows are a calibration artefact.

## Interpretation fixed now
- "v2 is better than every adapted published method" in S30 / ENV iff H1 is rejected there.
- "v2 is at least as good as the best adapted published method (within 0.01)" in S75 / V06 / AF30 iff H2 is rejected.
- "v2 improves on v1" in S75 / V06 / AF30 iff H3 is rejected.
- Non-rejected tests are reported as not shown. Nothing here changes after the validation data exist.
