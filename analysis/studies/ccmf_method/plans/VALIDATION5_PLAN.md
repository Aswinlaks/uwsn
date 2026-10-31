# Validation plan 5: targeted confirmatory replication for CCMF v4

Written 2026-10-29, after validation 4 (val4/VALIDATION4_RECORD.md) and BEFORE any simulation with seeds 831-1230
exists. The method is v4 exactly as frozen for validation 4 (VALIDATION4_FROZEN.json and the code bound by
MANIFEST_VALIDATION4_FREEZE.md5, md5 1dc0479a). This plan adds only data and hypotheses (code/fv5.py), bound by
MANIFEST_VALIDATION5_FREEZE.md5. The evaluation runs once. Validation 4's claims stand as recorded; this replication
adds evidence for the six cells below only.

## Why
In the two easiest conditions, validation 4 left six cells without a supported superiority claim:

| Cell | Validation 4 estimate [95%] | Validation 4 outcome |
|---|---|---|
| camouflaged S75 | +0.011 [+0.002, +0.020] | superiority not shown |
| camouflaged AF30 | +0.011 [+0.001, +0.019] | superiority not shown |
| vouch S75 | +0.009 [-0.003, +0.020] | superiority not shown |
| truthful S75 | -0.001 [-0.009, +0.006] | superiority not shown |
| truthful AF30 | +0.003 | non-inferiority supported; superiority not tested |
| vouch AF30 | +0.004 [-0.019, +0.021] | non-inferiority not shown |

With 100 networks per condition, the intervals were too wide for differences of this size. The best competitor's
truthful S75 AUC also varied across seed sets (0.909 development, 0.910 validation 2, about 0.917 validation 3,
0.929 validation 4). This replication uses 400 fresh networks per condition, which halves the interval widths.

## Data
- Validated simulator copy (binary 0a26a6d7, library d33d0918), with validation-2 commands.
- Seeds 831-1230 in S75 and AF30 (400 each): 800 runs.
- Integrity: the validation-4 checks (sims, completeness, O1 tables).

## Primary hypotheses
One-sided; network-cluster bootstrap within each condition, B = 10,000; Holm over the six cells at familywise
0.025. Each test compares AUC_all(v4) with AUC_all(best competitor), where the best competitor is the maximum of
g_CA_n1_k1, g_CA_n2_k1 and DONEGA_n1 in every replicate, and each method's worse lie placement is used.

- **Superiority:** camouflaged S75, camouflaged AF30, vouch S75.
- **Non-inferiority (margin 0.01):** truthful S75, truthful AF30, vouch AF30. Where non-inferiority is supported,
  superiority is then tested at the same Holm level (fixed sequence within the cell).

## Secondary (unadjusted)
- worst-case lying in S75 and AF30 (replication of validation 4's W family);
- v4 versus v3 in every cell;
- detection and false alarms at the frozen thresholds (truthful);
- coverage ceiling: each method's AUC_all against the highest AUC_all reachable with its coverage (descriptive).

## Interpretation fixed now
- **Superiority supported:** "v4 ranks active droppers better than every adapted published method" in that cell
  (under that lying model).
- **Non-inferiority supported, superiority not:** "v4 is at least as good as the best adapted published method, within
  0.01"; reported as a tie.
- **Neither supported:** not shown.
