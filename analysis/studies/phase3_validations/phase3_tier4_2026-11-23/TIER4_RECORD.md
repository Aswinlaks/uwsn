# Tier 4 execution record

- Plan TIER4_PLAN.md (md5 bd615753), frozen with MANIFEST_TIER4_FREEZE.md5 (md5 9537de6d, 88 files) on 2026-11-23 at
  11:23 (+05:30) and registered on OSF before the run: https://osf.io/akhwz/ (date registered 2026-11-23T07:32:12Z,
  that is 13:02:12 +05:30; embargoed until 2027-12-31; 8 files attached, md5s confirmed by OSF; archiving finished; at
  the time of writing the embargo was awaiting the account holder's approval).
- Preparation notes (all before the freeze and the registration; no effect on any frozen file or on any result):
  1. While the Tier 4 seed allocation was being written, PHASE3_SEED_REGISTRY.md (part of the frozen Tier 2 and Tier 3
     manifests) was edited by mistake for about two minutes. It was restored byte for byte (md5 e73d0654, as in both
     manifests), both manifests were re-verified with no failures and the file was made read-only. Tier 4's seeds are
     in a separate file, PHASE3_SEED_REGISTRY_TIER4_ADDENDUM.md (md5 1d23a190).
  2. The freeze manifest was written when an import check of the code folder imported code/ft4_freeze.py (which
     writes the manifest when imported), immediately after the final passing test, instead of by a separate command.
     The plan was then re-read against the code; nothing needed changing and the freeze was kept. K5 confirmed that
     every manifest file was unchanged at the start of the evaluation.
  3. One Tier 4 development seed (3401, CAD75) was simulated once, into a scratch folder, to test the run path
     (`ft4_val.py test_run`), as stated in the plan and in the addendum.
- Simulations, emulation, extraction and compression: `ft4_val.py run`, 2026-11-23T13:02:33 to 15:00:12 (+05:30),
  2,560 networks (12 conditions x 200 seeds 3501-3700; 4 commissioning channels x 40 seeds 3701-3740), problems 0. No
  other analysis ran meanwhile; Windows C: had 45 GB free at the end (limit 15 GB).
- Evaluation, once: `ft4_val.py evaluate`, 2026-11-23T15:01:31 to 15:17 (930 s), exit 0. Report: `ft4_val.py report`.
- Checks: K1 every network complete; K2 largest fading-fate difference 0.0007 (PHYS13) and 0.0013 (PHYS8), limit 0.01;
  K3 asserted in every row and lying model; K4 0.0; K5 88 manifest files verified; K6 asserted in every network.
- Primary tests (Holm over 42, familywise 0.025): 37 supported.
  - Lying cells, 26 of 30: all 10 worst-case cells (Delta +0.086 to +0.187), all 10 camouflaged cells (+0.018 to
    +0.124), and the vouching cells of S30, ENV, V06, PHYS13_S75, PHYS13_S30 and PHYS8_S75.
  - Truthful cells, 11 of 12 non-inferior (Delta +0.003 to +0.057).
  - Not supported: V|S75 +0.0159 [+0.0025, +0.0280], p 0.0108; V|AF30 +0.0044 [-0.0151, +0.0210], p 0.358;
    V|CAD75 -0.0007 [-0.0163, +0.0128], p 0.540; T|CAD75 +0.0014 [-0.0096, +0.0094], non-inferiority p 0.0205;
    V|CLU75 -0.1433 [-0.1895, -0.0977], p 1.0 (the limitation named in the plan).
- Secondary results (no claim beyond their own families):
  - v5 against v4: superior in 20 of 30 lying cells and non-inferior in all 12 truthful cells (Holm over 42).
  - Compact v5 against the best adapted method: 31 of 42 supported (23 lying, 8 truthful; own Holm family of 42).
- Deviations from the plan: none.
- Outputs: val/out/tier4_results.json, tier4_report.txt, val_run.log, val_eval.log, val/report.log, val/run_started.txt,
  val/run_finished.txt and the two OSF records; md5s in MANIFEST_TIER4_OUTPUTS.md5. In each run folder, files over
  100 kB are gzip-compressed with their original md5s recorded (RAW_MD5_BEFORE_COMPRESSION.md5); the deleted mobility
  traces' md5s are in DELETED_AFTER_EMULATION.md5, and each compressed observer table has its md5 next to it.
