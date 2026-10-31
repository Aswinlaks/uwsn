# Comparison-figure study: deviations from the frozen plan and code

## D1 (2026-10-29, before any evaluation of the study's networks): faster, identical implementation of one function
- **What.** `tpr_at` in code/ffig.py (detection rate at a matched 5% false-alarm rate) was re-implemented. The frozen version
  computed the ROC vertices with one comparison pass per distinct score. The new version sorts the scores once and takes
  cumulative counts at the last row of each distinct score. These are the same vertices, read in the same way.
- **Why.** Timed before the evaluation: 32.6 ms per call for the frozen version on 100-network pools, against 0.30 ms for the
  new one. With B = 5,000 replicates, 6 methods and 12 configurations, the frozen version would have needed about 2.6 hours
  for this metric alone.
- **Equivalence, verified before the change was used:**
  - 80,000 random cases with ties, -inf scores and false-alarm levels 0, 0.05, 0.3 and 1: largest absolute difference 0.0;
  - self-test PASS;
  - development dry run (seeds 281-300): result file identical, compared as sorted JSON, to the one produced by the frozen
    version.
- **Not changed:** the plan, every other function, the thresholds and tie weights (FIGSTUDY_FROZEN.json), the seeds and the
  bootstrap settings.
- **Files.** code/ffig.py md5 7a7e0669aa79f13b4adb54169fb37957 (frozen, in MANIFEST_FIGSTUDY_FREEZE.md5) ->
  50b645ff4fda4acb183557e595d092db. MANIFEST_FIGSTUDY_D1.md5 binds the new code/ffig.py and this file. The evaluation checks
  MANIFEST_FIGSTUDY_FREEZE.md5 for every other file, and MANIFEST_FIGSTUDY_D1.md5.
