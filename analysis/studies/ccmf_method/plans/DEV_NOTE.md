# Method development note (written 2026-10-28, before any computation)

DEVELOPMENT-ONLY. Purpose: find a passive multi-observer attribution method for HH-VBF that beats the existing rules
and adapted published methods. Nothing in this folder is a claim. The method chosen here is frozen in a separate plan
and tested once on fresh seeds; only that test can support a claim.

## Seeds
- New development seeds: 281-300, all seven conditions (CL03, CL06, S75, S30, ENV, V06, AF30), 140 runs.
- Existing data reused for development (already used, development status): Study C instrumented runs 241-280
  (CL03, S75, S30, ENV) and the instrumented clean runs E1 12-21 (calibration of expectations and thresholds).
- Reserved for the final test, not touched here: seeds 301-340. No file for these seeds is created in this folder.
- Local check before writing this note: no run directory or record for seeds 281 and above exists in ~/uwsn-runs or in
  the repository records.

## Simulator
The instrumented development copy of Study C (logging-only [PHYOBS] patch; binary md5 0a26a6d7, library d33d0918),
same command lines as Study B. O1 opportunity tables are produced by the frozen emulator (bpipe_dev, check_frozen).

## Methods compared
Existing rules (frozen code, reproduced exactly): R0 (max-pair), R3 (median fusion), BETA (count baseline).
Adapted published methods (built from their papers' rules, on the same observer data):
- Signori et al. 2022: CA-max / CA-med (Study C code, unchanged parameters).
- Donega et al. 2026: binary Signori opinions per observer (untrusted iff s >= 0), aggregated as the weighted mean of
  Eq. (3) with each recommender weighted by its own reputation, recommenders deemed untrusted discarded.
- Khalil et al. (guard quorum): an observer accuses a node when its pair score exceeds a clean pair-level threshold;
  node score = number of accusing guards (isolation when it reaches the detection confidence index).
Candidate new methods (ours), all label-free and observer-side:
- SC: expectation conditioned on the observer's own interference state (BAD if an undecodable arrival started in
  (t0, t0+8] s) as well as the O1 stratum; pair score = excess silence over that expectation; median fusion.
- IG: interference-gated, only GOOD-state opportunities scored.
- Z: binomial standardised versions (excess / sd) so that pairs with different opportunity counts are comparable.
- LLR: per-opportunity log-likelihood ratio with state- and stratum-specific expectations.
- observer-centred variants, coverage-extended variants (fewer judged observers), and simple ensembles.

## Metrics (as in Studies B and C)
Node-level AUC_all per attack condition (active droppers vs all non-insider candidates; unjudged nodes lowest),
truthful and under both lying-observer models; detection and honest false alarms at thresholds calibrated on clean
E1 12-21 (nearest-rank 95th percentile); clean false alarms on CL03/CL06 development networks.
For lying, liars report the most damaging state for state-aware methods (SILENT+GOOD about honest nodes, MATCH+BAD
about insiders), which is stricter for our methods than the Study C lie model.

## How the candidate is chosen
Development data are split into two parts: Study C data (241-280) and the new seeds (281-300). A candidate is taken
forward only if it beats R3 and CA-med on mean truthful AUC_all over the attack conditions in BOTH parts, is not worse
than R3 by more than 0.01 under either lying model in any condition, and keeps clean false alarms near 5%. If several
qualify, the simplest one within 0.005 of the best is chosen. If none qualifies, that is reported, and the validated
median fusion (R3) remains the project's method.
