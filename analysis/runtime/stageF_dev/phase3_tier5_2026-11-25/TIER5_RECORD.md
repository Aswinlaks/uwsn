# Tier 5 execution record

- Plan TIER5_PLAN.md (md5 a106a074), frozen with MANIFEST_TIER5_FREEZE.md5 (md5 7efd0734, 115 files) on 2026-11-25 at
  20:59 (+05:30) and registered on OSF before the run: https://osf.io/jyu5q/ (date registered 2026-11-25T15:30:48Z,
  that is 21:00:48 +05:30; embargoed until 2027-12-31; 8 files attached; in OSF's archive all 8 are md5-identical to
  the frozen files; the embargo was approved by the account holder the same evening, OSF_APPROVAL_CHECK.txt).
  Registration summary REGISTRATION_SUMMARY.txt (md5 4f0ec160); seeds in PHASE3_SEED_REGISTRY_TIER5_ADDENDUM.md
  (md5 7a2b691e).
- Go-ahead: given in writing by the project team on 2026-11-25, before the freeze ("yes u can proceed"; after the OSF
  token had been supplied, "ok done u can proceed").
- Preparation notes (all before the freeze and the registration; no effect on any frozen file or on any result):
  1. The dry run (`ft5_val.py dryrun`, development seeds 3772-3775 into dev/dryrun) found two faults in ft5_val.py
     that the code test could not reach. Both were fixed before the freeze:
     - load() fixed its default folder and part when it was defined, so the dry run's redirected folders were
       ignored; they are now read when it is called;
     - evaluate wrote the scores before val/out existed; it now creates the folder first.
     The dry run also needed the report path and the dry-run flag to be module values that it could redirect. K2 and
     K5 are reported but not enforced in the dry run only (too few networks; no manifest yet).
  2. The final dry run, 2026-11-25T20:54:37 to 20:58:54 (+05:30), passed with no problems (dev/dryrun.log). Its
     numbers are not results.
- Simulations, emulation, extraction and compression: `ft5_val.py run`.
  - Attempt 1, 2026-11-25T21:01:01 to 21:01:06: every one of the 2,760 networks failed at once, before any simulation
    started. The freeze had made every frozen file read-only (mode 444), and that also removed the execute bit of the
    run wrapper code/runargs_sc5.sh. No simulator ran and nothing was written to the run folders. The log is kept as
    val_run_attempt1_failed.log, and val/run_finished.txt keeps its line (problems=2760).
  - The wrapper's execute bit was restored (mode 555; content unchanged, md5 d1eef834, so the manifest still holds).
  - Attempt 2, 2026-11-25T21:01:33 to 23:24:48: 2,760 networks (13 conditions x 200 seeds 3841-4040; 4 commissioning
    channels x 40 seeds 3801-3840), problems 0 (val_run.log).
  - No analysis ran during the simulations. The only other work was deleting old demonstration files (3.88 GB; listed
    in ~/uwsn-runs/CLEANUP_2026-11-25_removed_files.txt), writing one small demonstration animation file and checking
    the OSF approval. Windows C: had 41 GB free at the end (limit 15 GB).
- Evaluation: `ft5_val.py evaluate`.
  - Attempt 1, started 2026-11-25T23:26:45 (+05:30) after a manual md5 check of all 115 manifest files. It was
    interrupted overnight: the laptop ran out of battery, and when the laptop was switched on again on 2026-11-26 the
    WSL Linux instance was restarted (its system journal reports an unclean shutdown), which ended the process. It
    had written nothing to val/out and printed nothing beyond its start line (val_eval_attempt1_interrupted.log), so no
    result was seen.
  - Attempt 2: the same frozen code on the same data, run as a systemd user service so that it no longer depends on
    the editor's session: 2026-11-26T07:06:15 to 09:21:57 (+05:30), 8,141 s, exit 0 (val_eval.log). Every random
    element of the evaluation has a fixed seed (bootstrap 20261126; the fits' search order, seed 0; the robustness
    liars are chosen by a hash), so it gives what attempt 1 would have given.
  - Report: `ft5_val.py report` (tier5_report.txt; console copy val/report.log).
- Checks: K1 every network complete; K2 largest fading-fate difference 0.0008 (PHYS13) and 0.0012 (PHYS8), limit 0.01;
  K3 asserted in every row and lying model; K4 0.0; K5 115 manifest files verified; K6 asserted in every truthful
  network; K7 asserted wherever v6 kept v5's decision.
- Primary tests:
  - Family A, CCMF v6 against the best of six adapted methods (Holm over 46, familywise 0.025): 45 supported.
    - Lying cells, 33 of 33: all 11 worst-case cells (Delta +0.086 to +0.223), all 11 camouflaged cells (+0.022 to
      +0.144) and all 11 vouching cells (+0.038 to +0.139).
    - Truthful cells, 12 of 13 non-inferior (Delta +0.007 to +0.055).
    - Not supported: T|PHYS8_S75 -0.0056 [-0.0133, +0.0018], non-inferiority p 0.123 (best: Watchdog). CCMF v4 and v5
      are also below Watchdog in this cell (AUC 0.797 and 0.799 against 0.804; v6 0.798).
  - Family B, CCMF v6 against CCMF v5 with vouching observers (Holm over 11, familywise 0.025): 11 supported, Delta
    +0.024 (CAD75) to +0.251 (CLU75).
- V CLU75 against the oracle (the plan: "reported against the oracle whatever the result"; descriptive): oracle 0.877,
  v6 0.814 (v6 - oracle -0.063 [-0.089, -0.042]), v5 0.563, best adapted method 0.674 (Donega); 14.8 insider observers
  per network. Computed after the evaluation by post/t5_clu75_oracle.py (oracle = v5's scoring with every insider
  observer discredited, as in development; the evaluation's own bootstrap draws). The script recomputed every method's
  AUC in this cell from the saved scores and matched tier5_results.json exactly (post/clu75_oracle.json).
- Secondary results (no claim beyond their own families):
  - v6 non-inferior to v5 in all 35 other cells (Holm over 35); v6 - v5 from -0.0004 (T|PHYS8_S75) to +0.062
    (W|PHYS8_S75).
  - Compact v6 against the best adapted method: 41 of 46 supported (own Holm family). Not supported: T|NOISE_S75
    -0.013, T|PHYS8_S75 -0.026, K|PHYS8_S75 -0.005 [-0.019, +0.009], T|CAD75 +0.003 [-0.007, +0.009] and K|CLU75
    +0.007 [-0.003, +0.016].
  - Superiority p of the 13 truthful family-A cells (reported, not tested): at most 0.0085 in 11 cells; T|CAD75 0.085;
    T|PHYS8_S75 0.93.
  - Robustness (descriptive; S75, AF30 and CLU75; half-lying insiders and outsider liars): v6 above the best adapted
    method in 12 of 12 cells (+0.020 to +0.091); v6 - v5 from -0.002 to +0.044; v6 - oracle from -0.007 to +0.001.
  - Credibility, detection and false alarms, reporting bytes, delivery, drops and forwards: tier5_report.txt and
    val/out/tier5_results.json.
- Deviations from the plan (none in the method, the data, the seeds, the tests or the analysis):
  1. Execution: simulation attempt 1 failed before any simulation started (the run wrapper's execute bit); see above.
  2. Execution: evaluation attempt 1 was interrupted by the loss of power before it wrote or printed any result; it was
     restarted with the same frozen code and data; see above.
  3. Reporting: the plan says that V CLU75 is reported against the oracle, but the frozen evaluation computes the
     oracle only in the robustness cases. The V CLU75 oracle was therefore computed after the evaluation by a separate
     script (descriptive; no test depends on it).
- Outputs: val/out/tier5_results.json, val/out/tier5_scores.pkl, tier5_report.txt, val/report.log, val_run.log,
  val_run_attempt1_failed.log, val_eval.log, val_eval_attempt1_interrupted.log, val/run_started.txt,
  val/run_finished.txt, post/t5_clu75_oracle.py, post/clu75_oracle.json, post/clu75_oracle.log and the three OSF
  records (osf_draft_t5.json, osf_registration_t5.json, OSF_APPROVAL_CHECK.txt); md5s in MANIFEST_TIER5_OUTPUTS.md5.
  In each run folder, files over 100 kB are gzip-compressed with their original md5s recorded
  (RAW_MD5_BEFORE_COMPRESSION.md5); the deleted mobility traces' md5s are in DELETED_AFTER_EMULATION.md5, and each
  compressed observer table has its md5 next to it.
