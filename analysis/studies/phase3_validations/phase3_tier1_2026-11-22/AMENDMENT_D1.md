# Tier 1 amendment D1 (written 2026-11-22, after the frozen run, before the corrected run)

## What went wrong
Part D of the frozen run read each active dropper's true drop counts from `*_trust.csv` with the wrong key: that file
numbers nodes by index (0-99), while the extracted rows use Aqua-Sim addresses, which are index + 1. Every p_true of the
frozen run therefore belongs to the neighbouring node number, so model M1 (kappa), the "opportunities needed" table
(n_50, n_90) and the reported median p_true are invalid. Model M2 and its predicted detection rates do not use p_true
and are unaffected. No check of the plan covered this mapping. Found by inspection of the report (median p_true 0.00).

## Change (the only one)
`code/ft1_theory_a1.py` is `code/ft1_theory.py` with:
- the trust row of the node with address x read as row x - 1;
- a new check C9: for every active dropper, that row is marked malicious and has at least one drop. If C9 fails, the
  corrected part stops without results.
Outputs go to `out/theory_results_a1.json` and `tier1_report_theory_a1.txt`; the frozen run's outputs are kept unchanged
and are reported as invalid for M1, n_50, n_90 and p_true. Everything else of Part D (data, models, fit condition, wording
rule) is as frozen. The corrected part runs once.
