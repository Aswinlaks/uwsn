# Tier 3 execution record

- Plan TIER3_PLAN.md (md5 d1eabdc0), frozen with MANIFEST_TIER3_FREEZE.md5 (md5 836249d9, 70 files) on 2026-11-22 and
  registered on OSF before the run (https://osf.io/9xgmy/, together with Tier 2).
- Simulations: `ft3_val.py run`, 2026-11-23T00:48:13 to 09:14:39 (+05:30): 400 seeds x 5 arms = 2,000 simulations, 400
  emulations and extractions, problems 0. The laptop slept for about 7 hours during the run (the log's elapsed time jumps
  from 2,860 s to 28,411 s); WSL was suspended and resumed, nothing was restarted, and checks K1 (completeness of every
  run) and K2 (every response run identical to run 1 before T_R) passed afterwards.
- Evaluation, once: `ft3_val.py evaluate`, 2026-11-23T09:14:58, exit 0; report written.
- Results: R1 (S75) delivery gain of the ccmf arm +2.90 points [+2.32, +3.51], p 0.0001; R2 (AF30) +3.86 [+3.25, +4.48],
  p 0.0001; both supported under Holm. Deviations: none.
- Outputs: val3/out/tier3_results.json, tier3_report.txt, logs and stamps; md5s in MANIFEST_TIER3_OUTPUTS.md5.
