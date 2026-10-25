# Deviations (adapted interference-state comparison)
- Design issue A resolved in PLAN_FINAL.md: the published-threshold (6.3 / 7 dB) variant is unavailable in this simulator
  and was not implemented (deviation from COMPARISON_DESIGN.md, recorded before implementation).
- validate.py: a redundant clause in the pass expression was simplified before the script was first run.
- cv.py (scoring code, written before the gate results and never yet applied to any network): a tautological self-test was
  replaced by a real equivalence test, and the expected-silence rates are computed once per worker; all self-tests pass.
- Gate V5 (R0 threshold equality) failed as written; see GATE_RECORD.md. Execution stopped before calibration and test runs.
- AMENDMENT_1 (2026-10-23T15:55:54+05:30): cv.py calibrate() R0 cross-check compares with the same-implementation value 0.6944899353472257 (user-approved); cv.py md5 now c525c3db, frozen before calibration and test runs.
- 2026-10-23T16:05:59+05:30: test batch interrupted by the user (140/160 complete); user decision: stop the study; no analysis (STUDY_STOPPED.md).
- RECOVERY AMENDMENT 2 (approved 2026-10-23T16:26:35+05:30; AMENDMENT_2_APPROVAL.md 173b3844): the 20 missing test runs were re-executed verbatim after the accidental interruption; all recovery checks passed; one emulation / extraction / evaluation followed. The study is completed UNDER RECOVERY AMENDMENT 2, not in uninterrupted compliance with the original stopping rule. Details: RECOVERY_RECORD.md.
- Found after the evaluation (nothing changed): CA-max / CAb-max frozen thresholds equal the maximum attainable score (1.0), so these rules cannot flag at the pre-registered operating point; the plan's "over-dispersion" output is not computed by the frozen cv.py and was not added afterwards.
