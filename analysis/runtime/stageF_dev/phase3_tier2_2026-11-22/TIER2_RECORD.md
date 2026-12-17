# Tier 2 execution record

- Plan TIER2_PLAN.md (md5 5899b3eb), frozen with MANIFEST_TIER2_FREEZE.md5 (md5 c74755d5, 68 files) on 2026-11-22 and
  registered on OSF before the run: https://osf.io/9xgmy/ (date registered 2026-11-22T18:26:26Z; embargoed until
  2027-12-31, approved by the account holder; 8 files attached, md5s confirmed by OSF).
- Simulations, emulation, extraction and compression: `ft2_val.py run`, 2026-11-22T23:56:50 to 2026-11-23T00:45:32
  (+05:30), 1,080 networks (200 per condition, 40 per commissioning channel), problems 0. No other analysis ran meanwhile.
- Evaluation, once: `ft2_val.py evaluate`, 2026-11-23T00:45:54 to 00:47:46, exit 0. Report: `ft2_val.py report`.
- Checks: K1 every network complete; K2 largest fading-fate difference 0.0003 (PHYS13) and 0.0016 (PHYS8), limit 0.01;
  K3 asserted in every row and lying model; K4 0.0; K5 68 manifest files verified.
- Primary tests (Holm over 8, familywise 0.025): H1-H6 and H8 supported; H7 (CAD75, truthful) not supported
  (+0.0054 [-0.0063, +0.0141], p 0.211).
- Deviations: none.
- Outputs: val/out/tier2_results.json, tier2_report.txt, val/evaluate.log, val/report.log, stamps; md5s in
  MANIFEST_TIER2_OUTPUTS.md5. Raw simulation files over 100 kB are gzip-compressed with their original md5s recorded in
  each run folder (RAW_MD5_BEFORE_COMPRESSION.md5).
