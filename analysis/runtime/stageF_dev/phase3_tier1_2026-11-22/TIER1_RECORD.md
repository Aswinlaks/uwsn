# Tier 1 execution record

- Plan: TIER1_PLAN.md (md5 46b92d6a), frozen with the code, imported modules and data by MANIFEST_TIER1_FREEZE.md5
  (md5 4adbb24e, 11,796 files). Code test before the freeze: E1 and validation-2 development networks only.
- One run, by run_all.sh, 2026-11-22; no simulation and no other analysis at the same time. Every part re-verified the
  whole freeze manifest before it ran.

| Part | Started | Finished | Exit | Checks |
|---|---|---|---|---|
| A ablation | 12:03:16 | 12:26:39 | 0 | C1 0.0; C2 0.0 over 120 validated AUCs; C3 asserted in every row; C4 0.0 |
| C detection over time | 12:26:39 | 12:38:00 | 0 | C5 asserted (27,268,742 rows, 20,676,356 records); C6 0.0; C4 0.0 |
| B reporting cost | 12:38:01 | 12:39:35 | 0 | C7 7.6e-15 in 1,670 networks |
| D detectability model | 12:39:36 | 12:40:38 | 0 | C8 6.4e-12 |
| D corrected (AMENDMENT_D1) | 12:43:44 | see out/theory_a1_finished.txt | 0 | C8 6.4e-12; C9 asserted for every active dropper |

## Deviations
1. Part A's report step (formatting only) stopped on a format error: the counts were stored as floats in
   out/ablation_results.json. The table tier1_report_ablation.txt was written afterwards by code_post/report_ablation.py,
   which casts the counts to int and changes no result.
2. Part D read the simulator's true drop counts with the wrong node number (address instead of index = address - 1).
   M1, n_50, n_90 and the median p_true of the frozen run (out/theory_results.json, tier1_report_theory.txt) are invalid;
   M2 and its predicted detection rates are unaffected. Corrected under AMENDMENT_D1.md (written before the corrected
   run; md5s in MANIFEST_TIER1_AMENDMENT_D1.md5), run once: out/theory_results_a1.json, tier1_report_theory_a1.txt.

## Outputs
out/{ablation,time,cost,theory,theory_results_a1}*.json, tier1_report_{ablation,time,cost,theory,theory_a1}.txt, the logs
and start/finish stamps in out/; md5s in MANIFEST_TIER1_OUTPUTS.md5. All read-only.
