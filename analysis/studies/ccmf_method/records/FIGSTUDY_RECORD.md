# Comparison-figure study record

Executed 2026-10-29 under ../FIGSTUDY_PLAN.md (freeze manifest MANIFEST_FIGSTUDY_FREEZE.md5, md5 df9cbd3d), with two
recorded deviations:
- D1: a faster function with identical results, made before the evaluation (FIGSTUDY_DEVIATIONS.md, manifest 121cc413);
- D2: four methods are presented, decided during the evaluation before any output existed (FIGSTUDY_DEVIATION_D2.md,
  manifest 09b819a4).

Descriptive study: it makes no confirmatory claim and changes nothing in CCMF v4.

## Execution and integrity
- **Simulations.** 1,200 runs (seeds 1301-1400 in each of 12 configurations), in three batches with the disk watchdog:
  20:28-20:40, 20:57-21:12 and 21:27-21:39. 1,200/1,200 exit 0.
- **Checks on every batch:**
  - fig_checks sims PASS: meta configuration, median speed, numNodes lines, no noise records, both simulator copies
    unchanged;
  - fig_checks complete PASS: end-of-simulation markers;
  - O1 tables by the frozen emulator 1,200/1,200 (opps PASS);
  - extraction 1,200 (timing flags equal to the stored BAD flags on every row).
- **Raw files.** Compressed after each batch's extraction: 4,800 files, read-back 4,800 OK.
- **Before the evaluation:**
  - all freeze manifests and the outputs manifests of validations 1-5 and the scenario test verified;
  - MANIFEST_FIGSTUDY_FREEZE.md5 verified except code/ffig.py (D1), and MANIFEST_FIGSTUDY_D1.md5 verified.
- **Single evaluation.** 21:55:41-22:02:11, exit 0, B = 5,000. The evaluator reproduced the frozen thresholds and tie
  weights (asserted).
  - Result file out/figstudy_results.json, md5 0604fcbb (recorded at finish, file locked).
- **D2 recomputation.** code/fig_supp.py ran 22:04-22:10 and wrote out/figstudy_supp_D2.json. It asserted that every value
  other than the four-method best-competitor difference is identical to the locked result file.
  - Incident: the first attempt (22:03) stopped at its manifest check, which had been run from the wrong directory.
    Nothing was computed. It was re-run from the project root; the first log is kept as
    supp_D2_attempt1_manifest_path_error.log.
- **Post hoc diagnostic.** code/fig_visibility.py was written after the results, to explain the drop-probability-1.0
  setting. It counts the active droppers that ever appear as a candidate in any observer's records
  (out/figstudy_visibility.json).
- **Outputs manifest:** MANIFEST_FIGSTUDY_OUTPUTS.md5.

## Results (truthful observers unless stated; four methods; tables in out/FIGSTUDY_TABLES.md)
- **AUC_all.** CCMF was the highest of the four methods in 11 of 12 settings.
  - Its difference from the best compared variant had a 95% interval above zero in 8 settings: standard, 10/30/40%
    malicious, drop probability 0.25, speeds 0.6 and 1.2 m/s, 140 nodes. The range was +0.008 to +0.071, the largest at
    drop probability 0.25.
  - The interval included zero in 3 settings: drop probability 0.5 (+0.011), speed 0.15 m/s (+0.003), 70 nodes (+0.007).
  - It was below zero at drop probability 1.0 (-0.005), where every method failed (see below).
- **Drop probability 1.0.** All methods had AUC_all 0.071-0.076. An insider that drops every packet never transmits as a
  relay, so observers never learn its position. Only 35 of 469 active droppers (7.5%) ever appeared as a candidate, against
  92.9-99.8% in every other setting. Such a node is a black hole, not a selective forwarder, and passive attribution in
  HH-VBF cannot see it.
- **Detection at the common 5% calibration.** CCMF was the highest in 9 of 12 settings: 71% at the standard attack,
  against 51% for Donega, 34% for the watchdog and 14% for Signori.
  - Not the highest at drop probability 0.5: Donega 37.3% against 37.1%.
  - Not the highest at drop probability 1.0: all methods failed.
  - Not the highest at 1.2 m/s: watchdog 56.1% at 8.3% false alarms and Donega 46.5% at 9.4%, against CCMF 44.1% at 3.4%.
- **Detection at a matched 5% false-alarm rate.** CCMF was the highest in 11 of 12 settings (all but drop probability 1.0),
  by 2 to 27 percentage points.
- **False alarms at the common calibration.**
  - CCMF: 3.1-6.9%, above the 5% calibration target in 7 of 12 settings. The highest was 6.9% at 0.15 m/s.
  - Against speed, CCMF's false alarms fell from 6.9% to 3.4% while Donega's rose from 4.9% to 9.4% and the watchdog's
    from 3.4% to 8.3%.
  - Against density (70/100/140 nodes), CCMF had 3.9/5.6/6.0%, Donega 3.8/5.1/6.2%, the watchdog 3.5/4.1/4.1% and Signori
    3.6/3.2/2.4%. Signori detected only 12-14% of droppers in those settings.
- **Lying insiders** (standard networks, worst-case lie, each method at its worse placement). As the share of insiders that
  lie rose from 0% to 100%:
  - CCMF's AUC_all went from 0.925 to 0.894;
  - the best compared method's went from 0.916 to 0.824;
  - the difference grew from +0.010 to +0.071 [+0.051, +0.085], with intervals above zero at every level.
- **EAQTE adaptation** (computed by the plan, not presented, D2). It was never the best competitor in AUC_all. Its values
  are in out/FIGSTUDY_TABLES.md.

## Limits
- Descriptive; designed after the validations.
- One factor varied at a time from the standard attack, 100 networks per setting.
- Comparators adapted, not reproduced.
- Simulation only.
