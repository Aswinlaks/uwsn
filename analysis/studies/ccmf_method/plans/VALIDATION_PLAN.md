# Validation plan: clear-channel median fusion (CCMF)

Written 2026-10-28, after development (DEV_NOTE.md, DEV_RESULTS_SUMMARY.md) and BEFORE any simulation with the
validation seeds exists. This plan, the code (code/md.py, code/fv.py) and VALIDATION_FROZEN.json are bound by
MANIFEST_VALIDATION_FREEZE.md5. The evaluation runs once.

## Amendment to the development note (before use)
The validation seeds are 301-350 (50 per condition) instead of 301-340, for power on the subtle comparisons. No file
for any seed above 300 existed when this was written.

## Method under test (CCMF; key `s_IG_a5` in code/md.py)
For every O1 opportunity (unchanged frozen emulator), the observer's own receiver state is BAD if one of its own
[PHYOBS] records shows an undecodable arrival starting in (t0, t0 + 8] s, otherwise GOOD. For each observer-neighbour
pair, only GOOD opportunities are used: score = (K_G - E_G) / (n_G + 5), where K_G is the number of SILENT outcomes,
E_G the sum of the expected silence rates of those opportunities (per O1 stratum, GOOD state, from clean E1 12-21), and
5 a fixed shrinkage count. Node score = median over every observer with at least one GOOD opportunity. A node is
flagged when its score exceeds the nearest-rank 95th percentile of honest node scores on clean E1 12-21.
All values derived from E1 are recorded in VALIDATION_FROZEN.json and asserted before evaluation.

## Comparators (same opportunity data and labels)
- R3: the project's validated median fusion (Study B), frozen code and threshold.
- CA-med: the adapted Signori et al. channel-aware trust model exactly as in Study C (pairs with n >= 14, >= 3 observers).
- g_CA_n2_k1: the same Signori model with the coverage rule that was best for it in development (pairs with n >= 2,
  median over >= 1 observer); the strongest channel-aware competitor.
- Secondary: R0, BETA, CA-max, g_CA_n1_k1, Donega et al. (as specified DONEGA; coverage-matched DONEGA_n1), Khalil et
  al. guard quorum (KHALIL; KHALIL_n5), and ablations s_SC_a5 (all opportunities, state-conditioned expectation),
  s_R_a5 (state-free expectation), s_IG_flat_a5 (no O1 strata).

## Data
Seeds 301-350 in CL03, CL06, S75, S30, ENV, V06, AF30 (350 runs), with the instrumented simulator copy (binary md5
0a26a6d7, library d33d0918, verified before and after), the Study B command lines, O1 tables from the frozen emulator.
Integrity: every run exits 0; configuration fields and median sensor speeds as specified; any failure stops the study
before evaluation (no reruns).

## Primary hypotheses (one-sided; network-cluster percentile bootstrap, B = 10,000; Holm, familywise 0.025)
Metric: node-level AUC_all (active droppers vs all non-insider candidates; unjudged nodes lowest), truthful.
- P1 (5 tests): AUC_all(CCMF) > AUC_all(R3) in each of S75, S30, ENV, V06, AF30.
- P2 (5 tests): AUC_all(CCMF) > AUC_all(CA-med) in each condition.
- P3 (2 tests): AUC_all(CCMF) > AUC_all(g_CA_n2_k1) in S30 and ENV (the conditions where development showed an
  advantage).
All 12 tests form one Holm family. p = (1 + #{replicates with delta <= 0}) / (B + 1).

## Secondary (reported in full, no multiplicity adjustment, described as secondary)
- Truthful AUC_all differences vs every comparator (95% intervals, B = 2,000). Versus g_CA_n2_k1 in S75, V06, AF30:
  "difference" if the interval excludes 0, "no meaningful difference" if it lies within +/-0.02, else "inconclusive".
- Lying observers (all insiders): worst-case and camouflaged; liars place their lies about insiders in GOOD or BAD
  state, and each method's AUC_all is the worse of the two placements; differences vs R3, CA-med, g_CA_n2_k1.
- Detection of all active droppers and honest false-alarm rate at the frozen thresholds; coverage (eligible droppers).
- Clean false alarms (CL03, CL06): pooled rate with bootstrap interval, per-network maximum and share above 5%.
- Known before validation: the frozen thresholds of CA-max, DONEGA and DONEGA_n1 equal 1.0 (their highest possible
  score), so under "flag iff score > threshold" they cannot flag any node; their detection and false-alarm rows are a
  calibration artefact and are reported as such. Their AUC results are unaffected.

## Interpretation fixed now
- "CCMF improves on the project's previous method" in a condition iff its P1 test is rejected.
- "CCMF improves on the adapted channel-aware trust model" iff P2 is rejected.
- "CCMF improves on the coverage-matched channel-aware model in the hard conditions" iff P3 is rejected; otherwise the
  result is stated as not shown.
- Results that do not reach significance are reported as such; positive estimates are not evidence of an effect.
- Nothing in this plan changes after the validation data exist.
