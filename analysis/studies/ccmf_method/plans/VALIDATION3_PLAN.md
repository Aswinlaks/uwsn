# Validation plan 3: CCMF v3 (v2 with observer consistency filtering)

Written 2026-10-28, after v3 development (DEV_NOTE_V3.md) and BEFORE any simulation with seeds 531-630 exists.
Bound with code (md.py, md2.py, md3.py, fv2.py, fv3.py) and VALIDATION3_FROZEN.json by MANIFEST_VALIDATION3_FREEZE.md5.
The evaluation runs once. Earlier validations are unchanged and not part of this test.

## Method under test (v3)
v2 exactly as frozen in VALIDATION2_FROZEN.json, computed after setting aside the reports of inconsistent observers:
1. For every observer with at least 2 judged targets, its disagreement = median over its targets of the mean absolute
   robust-z gap between its pair evidence and the node-level value of each v2 component.
2. Observers whose disagreement exceeds 1.158972805242053 (90th percentile of disagreement over all observers of the
   clean E1 networks) are set aside; disagreement is recomputed for the others without them, and those above the same
   cut-off are also set aside (two rounds).
3. v2 is recomputed without the set-aside observers' reports.
Threshold: nearest-rank 95th percentile of v3 over clean E1 honest nodes. All values in VALIDATION3_FROZEN.json.

## Comparators
Coverage-matched adapted published methods g_CA_n1_k1, g_CA_n2_k1 (Signori et al.) and DONEGA_n1 (Donega et al.); "best
competitor" = their maximum, recomputed in every bootstrap replicate. Also v2, v1, R3, CA-med.
Lying observers (all insiders): worst-case and camouflaged; for every method the worse of the two placements of lies about
insiders (GOOD or BAD state) is used, as in validation 2.

## Data
Seeds 531-630 in S75, S30, ENV, V06, AF30 (100 each) and 531-580 in CL03, CL06 (50 each): 600 runs with the validated
simulator copy (binary 0a26a6d7, library d33d0918), validation-2 commands, emulator and integrity checks.

## Primary hypotheses (one-sided; network-cluster bootstrap, B = 10,000; Holm over all 15 tests, familywise 0.025)
- W (5 tests), worst-case lying: AUC_all(v3) > AUC_all(best competitor) in each of S75, S30, ENV, V06, AF30.
- K (5 tests), camouflaged lying: superiority as in W in S75, S30, ENV, V06; in AF30 non-inferiority with margin 0.01
  (development margin there was small).
- T (5 tests), truthful: v3 is not worse than v2 by more than 0.005 (AUC(v3) - AUC(v2) + 0.005 > 0) in each condition.

## Secondary (unadjusted)
Truthful superiority of v3 over the best competitor in each condition; camouflaged superiority in AF30; v3 versus v2 under
lying; detection and honest false alarms at the frozen thresholds; clean false alarms (CL03, CL06); share of observers
set aside (truthful and lying).

## Interpretation fixed now
W rejected: "v3 is more robust than every adapted published method to worst-case lying observers" in that condition;
K rejected: the same for camouflaged lying (AF30: "at least as robust within 0.01"); T rejected: "the filter costs no
more than 0.005 AUC when observers are truthful". Non-rejected tests are reported as not shown.
