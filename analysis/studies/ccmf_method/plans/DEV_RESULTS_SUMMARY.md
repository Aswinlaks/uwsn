# Development results summary (DEVELOPMENT-ONLY, 2026-10-28)

Data: part A = Study C instrumented runs 241-280 (CL03, S75, S30, ENV); part B = new runs 281-300 (all seven
conditions); calibration = instrumented clean E1 12-21. Full numbers: out/dev_results.json (round files kept).

## Reproduction checks (all exact)
Frozen R0 / R3 / BETA and the Study C channel-aware scores recomputed from our extraction equal Study C's saved
per-network values on all 160 networks under truthful and both lying models (max difference 0). The array
re-implementation of R3 / R0 equals the frozen code on all 310 networks. Frozen E1 thresholds reproduce exactly.

## What was tried (rounds)
1. State-conditioned expectation (SC), clear-channel only (IG), z-scores, log-likelihood ratios, observer centring,
   pooled and trimmed fusion; literature adaptations (Donega weighted mean, Khalil guard quorum).
2. Coverage grid (pair minimum n, observer minimum k) for every family, competitors included.
3. Lower minimums, shrinkage instead of hard minimums, weighted medians.
4. Per-method worst-case lying (liars choose GOOD or BAD placement; the worse is used), trust filtering, partial
   weighting of busy-receiver evidence, ablation of the O1 strata.
5. Busy-window length 0.5-8 s.

## Main findings
- Coverage rules dominate: relaxing n >= 14 / >= 3 observers raises every method. Fair comparisons therefore include
  coverage-matched competitors.
- Best robust candidate: CCMF (s_IG_a5). Mean truthful AUC_all, part A / part B:
  CCMF 0.807 / 0.866; best coverage-matched channel-aware (g_CA_n2_k1) 0.791 / 0.851; R3 0.695 / 0.711;
  CA-med 0.719 / 0.726; Donega coverage-matched 0.763 / 0.823; Khalil coverage-matched 0.568 / 0.631.
- Worst-case lying (per-method worst placement): CCMF 0.690 / 0.746 vs g_CA_n2_k1 0.686 / 0.739, R3 0.611 / 0.625.
- CCMF's advantage over the coverage-matched channel-aware model is in the hard conditions (S30, ENV; development
  bootstrap intervals mostly above zero); in S75, V06, AF30 the two are tied.
- Ablation: rank and own-transmission strata add nothing (flat expectation 0.796 / 0.857), the position-age stratum
  adds about 0.01; the clear-channel restriction and shrinkage carry the gain.
- Window: 2-8 s equivalent, shorter worse; 8 s kept (same window as the outcome and as the comparator's state).
- Trust filtering, weighted medians and partial busy-receiver weighting: no robust gain (weighted medians collapse
  under lying).
- Correction made during development: an earlier lying model placed insider lies only in BAD state, which hid them
  from clear-channel methods; replaced by the per-method worst placement before selection.

## Selection rule (DEV_NOTE.md)
PASS for CCMF in both parts: beats R3 and CA-med on mean truthful AUC_all; never worse than R3 by more than 0.01 under
either lying model in any condition; clean false alarms 5.1% (A, CL03), 6.8% / 3.0% (B, CL03 / CL06).
