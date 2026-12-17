# Tier 6 execution record

- Plan TIER6_PLAN.md (md5 52644128), frozen with MANIFEST_TIER6_FREEZE.md5 (md5 9cfcfdf8, 117 files) on 2026-11-26 at
  23:12 (+05:30) and registered on OSF before the run: https://osf.io/wuqbz/ (date registered 2026-11-26T18:09:44Z,
  that is 23:39:44 +05:30; embargo until 2027-12-31, pending the account holder's approval when the run started;
  8 files attached; in OSF's archive ("Archive of OSF Storage") all 8 are md5-identical to the frozen files;
  osf_registration_t6.json). Registration summary REGISTRATION_SUMMARY.txt (md5 5ca23124); seeds in
  PHASE3_SEED_REGISTRY_TIER6_ADDENDUM.md (md5 bfd30ec9).
- Go-ahead: given in writing by the project team on 2026-11-26, before the freeze (answer "Run v7 now" at 21:25; the
  OSF token supplied at 21:45; "ok u keep working").
- Preparation notes (all before the freeze and the registration; no effect on any frozen file or on any result):
  1. Code test (`ft6_val.py test`, spent networks of validation 8): the first attempt stopped in the bootstrap because
     seed 3842 has no active dropper in ENV and CAD75 (2 networks per condition only). The test seeds were changed to
     3841 and 3843; the second attempt passed (K3, K4, K6, K7, K8, K9; 1,280 s; dev/code_test.log).
  2. The code was then changed only to pass v6's already computed decision into v7's credibility step (the same value,
     not recomputed). The dry run exercised that version.
  3. Dry run (`ft6_val.py dryrun`, dry-run seeds 4041-4044 into dev/dryrun; 34 networks): the whole path run ->
     evaluate -> report with the final code; no problems; K1, K3, K4, K6, K7, K8 and K9 held (evaluation 210 s;
     dev/dryrun.log). K2 and K5 are reported but not enforced, and networks without active droppers are left out of
     the bootstrap, in the dry run only. Its numbers are not results.
- Registration (execution note): the OSF API was failing when the plan was frozen (read timeouts and HTTP 500 from
  23:13). The registration script was retried every 3 minutes (a rule written before the outcome: if OSF was still
  down at 00:30, the run would start unregistered and be registered before the evaluation, with the timing stated).
  - Attempt 2 (23:23) created the draft registration (6b087212dc896ee4d2f72d27) and uploaded two files; attempt 3
    uploaded three more; attempt 5 (about 23:40) found all 8 files with OSF-confirmed md5s, filled the form and
    submitted it. That submission returned HTTP 500, but OSF had created the registration (date registered 23:39:44);
    attempts 6-21 were refused with "This draft has already been registered", and the loop ended at 00:30.
  - At 00:32 the registration was found and verified with read-only calls (summary, foreknowledge statement, 8
    attachments, 8 archived files with the frozen md5s) and osf_registration_t6.json was written. The rule above was
    therefore not needed: the plan was registered before any Tier 6 network was simulated.
  - The local copy of the access token was deleted after the verification (00:33).
  - On 2026-11-27 (about 08:05) the account holder reported that no embargo-approval email had arrived (for Tiers 4 and 5
    it had). The likely reason is that the submission request failed (HTTP 500) after OSF had created the registration.
    OSF approves a pending embargo automatically after 48 hours; the registration date and the archived files do not
    depend on the approval.
- Simulations, emulation, extraction and compression: `ft6_val.py run`, as the systemd user service t6-run (the
  simulator wrapper is called through bash, so the read-only freeze cannot remove its execute bit).
  - 2026-11-27T00:35:29 to 10:37:12 (+05:30): 2,760 networks (13 conditions x 200 seeds 4101-4300; 4 commissioning
    channels x 40 seeds 4061-4100), problems 0, exit 0 (val_run.log; val/run_started.txt, val/run_finished.txt).
  - The run took 10 hours instead of about 3 because the laptop entered Windows Modern Standby when its screen turned
    off (Windows system log, Kernel-Power events 506/507: entering at 00:42:58, "Screen Off Request"; mostly suspended
    until 07:52:55 apart from short wakes around 03:15-03:18). The keep-awake request then in use (system required) does
    not prevent Modern Standby; it was replaced at 07:58 by one that also keeps the display on. The simulations were
    only paused: each is a discrete-event simulation fixed by its seed, the run is idempotent, and every network
    passed the completeness checks (problems 0).
  - No analysis ran during the simulations; the only other work was writing this record, preparing the paper's text
    (including a test build of the LaTeX source with placeholder text, a few seconds of CPU) and reading the Windows
    power log. Windows C: had 43 GB free at the start and 26 GB at the end (limit 15 GB).
- Evaluation: `ft6_val.py evaluate`, as the systemd user service t6-eval, 2026-11-27T10:38:19 to 15:06:40 (+05:30),
  16,108 s, exit 0 (val_eval.log); started after a manual md5 check of all 117 manifest files (all identical). During
  the evaluation the only other work was writing the paper's text (including test builds of its LaTeX source with
  placeholder numbers, a few seconds of CPU each); no simulation or other analysis ran.
  - Report: `ft6_val.py report`, 15:07 (tier6_report.txt; console copy val/report.log).
- Checks (all passed): K1 every network complete; K2 largest fading-fate difference 0.0011 (PHYS13) and 0.0022 (PHYS8),
  limit 0.01; K3 asserted in every row and lying model; K4 0.0; K5 117 manifest files verified; K6 asserted in every
  truthful network; K7 asserted wherever v6 kept v5's decision; K8 asserted in every network, lie and mode (v7's
  scoring with v6's discredited set and without the pooled component equals v6); K9 asserted wherever v7's model was
  not confident (its discredited set equals v6's decision).
- Primary tests:
  - Family A, CCMF v7 against the best of six adapted methods (Holm over 46, familywise 0.025): 46 of 46 supported.
    - Lying cells, 33 of 33: all 11 worst-case cells (Delta +0.093 to +0.238), all 11 camouflaged cells (+0.019 to
      +0.142) and all 11 vouching cells (+0.033 to +0.179).
    - Truthful cells, 13 of 13 non-inferior (Delta +0.002 to +0.068). They include the cell that was not supported in
      validation 8: T|PHYS8_S75 +0.0062 [-0.0016, +0.0138], p 0.0001 (best: Watchdog; AUC v7 0.809, Watchdog 0.803, v6
      0.800). The largest p was T|CAD75's: +0.0025 [-0.0079, +0.0122], p 0.0098 (best: Signori_n2).
  - Family B, CCMF v7 non-inferior to CCMF v6, margin 0.01 (Holm over 46, familywise 0.025): 45 of 46 supported, Delta
    -0.0038 (T|CAD75) to +0.0233 (V|CLU75).
    - Not supported: V|PHYS8_S75 -0.0066 [-0.0109, -0.0023], p 0.063 (AUC v7 0.747, v6 0.753). The plan had named this
      cell as the one where family B might fail ("undetected vouchers dilute the pooled component"); the decomposition
      agrees: pooling effect -0.0076 [-0.0113, -0.0041], credibility effect +0.0010 [-0.0012, +0.0035].
- Secondary results (no claim beyond their own families):
  - Superiority of v7 over v6 (reported, not tested): v7 - v6 above 0 in 39 of 46 cells, unadjusted p < 0.025 in 17.
    Below 0 in all four CAD75 cells (-0.0016 to -0.0038), T|NOISE_S30 (-0.0018), K|PHYS13_S30 (-0.0001) and V|PHYS8_S75
    (-0.0066).
  - Superiority p of the 13 truthful family-A cells (reported, not tested): 0.0001 in 11 cells; T|PHYS8_S75 0.062;
    T|CAD75 0.32.
  - Decomposition: the credibility effect is 0 in every truthful cell and largest with vouching on CLU75 (+0.0256
    [+0.0087, +0.0463]; worst-case CLU75 +0.0083 [+0.0008, +0.0193]); smallest K|PHYS8_S75 -0.0051 [-0.0115, -0.0001].
    The pooling effect ranges from -0.0076 (V|PHYS8_S75) to +0.0098 (W|PHYS8_S75; truthful +0.0090); it is negative in
    all four CAD75 cells (-0.0035 to -0.0042), in T|NOISE_S30 (-0.0018) and in W|CLU75, V|CLU75 and V|PHYS13_S30
    (-0.0005 to -0.0024).
  - Compact v7 against the best adapted method (own Holm family): 39 of 46 supported. Not supported: T|NOISE_S75
    -0.0010, T|PHYS8_S75 -0.0098, K|PHYS8_S75 +0.0068 [-0.0054, +0.0187], V|PHYS8_S75 +0.0071 [-0.0086, +0.0187],
    T|CAD75 -0.0004, V|CAD75 +0.0163 [+0.0012, +0.0290] and K|CLU75 +0.0100 [+0.0014, +0.0187].
  - v7 against v5 with vouching observers (own Holm family): 11 of 11 supported, +0.023 (OO75) to +0.349 (CLU75).
  - Oracle (every insider observer discredited, with v7's scoring; descriptive), 33 lying cells: v7 - oracle from
    -0.072 to +0.0003; within 0.005 of the oracle in 24 cells. Gaps over 0.02: W|CLU75 -0.072 [-0.102, -0.045] (v7
    0.802, oracle 0.874), V|PHYS8_S75 -0.055 [-0.066, -0.044], V|CLU75 -0.034 [-0.051, -0.019] (v7 0.840, v6 0.817,
    oracle 0.874; best adapted method Donega 0.661) and K|PHYS8_S75 -0.026 [-0.035, -0.018].
  - Robustness (descriptive; S75, AF30 and CLU75; half-lying insiders and outsider liars): v7 above the best adapted
    method in 12 of 12 cells (+0.024 to +0.097); v7 - v6 from +0.001 to +0.005; v7 - oracle from -0.007 to -0.001.
  - Credibility per network, vouching on CLU75: liars / honest observers discredited v5 4.7 / 3.9, v6 11.3 / 0.6, v7
    11.9 / 0.4 (15.4 observing liars). Vouching on PHYS8_S75: v6 3.8 / 0.5, v7 4.1 / 1.1 (14.3).
  - Reporting bytes per network (median, S75): full 114,592, per-pair counts 5,981, compact 17,121. Detection and false
    alarms, delivery, drops and forwards: tier6_report.txt and val/out/tier6_results.json.
- Deviations from the plan (none in the method, the data, the seeds, the tests or the analysis):
  1. Execution: the registration's final request returned an error although OSF had registered the plan; it was
     verified before the run (see above).
  2. Execution: the simulations were paused for about 7 hours by Windows Modern Standby (see above); every network was
     complete and each simulation is fixed by its seed.
- Outputs: val/out/tier6_results.json, val/out/tier6_scores.pkl, tier6_report.txt, val/report.log, val_run.log,
  val_eval.log, val/run_started.txt, val/run_finished.txt and the two OSF records (osf_draft_t6.json,
  osf_registration_t6.json); md5s in MANIFEST_TIER6_OUTPUTS.md5. In each run folder, files over 100 kB are
  gzip-compressed with their original md5s recorded (RAW_MD5_BEFORE_COMPRESSION.md5); the deleted mobility traces'
  md5s are in DELETED_AFTER_EMULATION.md5, and each compressed observer table (val/opps) has its md5 next to it.
