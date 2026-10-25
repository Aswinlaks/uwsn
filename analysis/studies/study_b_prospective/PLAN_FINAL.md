# Prospective validation study - FINAL pre-analysis plan (2026-10-23; frozen before any evaluator code or new run)

Based on PROSPECTIVE_VALIDATION_PLAN_DRAFT.md (planning dir, md5 a1265386), approved 2026-10-23 with a pre-run gate.
Hypotheses, conditions, artifacts, thresholds, criteria, multiplicity and uncertainty method are unchanged from the draft;
this file only makes definitions exact and fixes the decisions the draft left open. Scope: this simulator and scenario.

## Decisions fixed now (before any code or run)
- No ENV precision extension: n = 30 networks for every configuration; H1_ENV stays a declared low-power test.
- Seeds 211-240; configurations CL03, CL06, S75, S30, ENV, V06, AF30 exactly as in the draft (commands in section 3 there).
- Output isolation: sims/<config>/run_<seed>/ and opps/O1_<config>_run_<seed>.csv under this workspace only.

## Frozen artifacts (verified by hash in frozen/, CREATED 11:44:39)
FROZEN_MODEL.json 0c72bb80, TRAINING_MODELS.json a590e609 (thresholds R0 0.69449, R3 0.36667, BETA 0.87879, full7
0.43981), gen.py 47727ec3, heldout.py 151e5ecc, diag.py dc2a672e, stage_a.py 92f5b693, stage_a2_if.py 09d12c44,
stage_a3.py 6c2558be, genuine-loss results.json 9e07e841 (q_by_mode), extract.py d4b943ac, analyze.py 87846e83;
bpipe_emulate.py 6564b636, bpipe_common.py 4bf491a0, observer.py 45d79f77, geom.py 413d4f60, calibrate.py 17b4b39a;
simulator runargs aee01473, binary 54e444ed, library 871c50fc.

## Exact definitions
Opportunity table: bpipe_emulate.write(rundir, seed, "O1", path) (frozen O1 causal rule). q: diag.solve_q("O1").
Pairs: diag.pairs (judged n >= 14). Node scores: gen.node_scores (R0 for >= 1 judged observer; R3, BETA, full7 for >= 3).
Insiders: meta malicious_nodes + 1; active droppers: insiders with >= 1 [DECISION] act=DROP (stage_a.truth).
Universe of a network: nodes appearing as candidate X in >= 1 opportunity row (any outcome) plus every active dropper.
H1_c: AUC_all(R3) - AUC_all(R0) pooled over the condition's 30 networks; positives = active droppers; negatives =
non-insider universe nodes; a method's score is -infinity for a node it cannot judge; AUC = Mann-Whitney with average ranks
(ties 1/2). Truthful observers.
H2: CL03 networks; per network rho_n = Spearman (average ranks) of R3 with the number of judged observers over honest
R3-eligible nodes; networks with < 4 such nodes excluded and counted; statistic = mean of rho_n.
H3 (only if H2 rejected): CL03 networks; genuine-loss extraction (frozen extract.run) per run; per node scores in modes orig
(all scored rows, frozen q), G (genuine rows; q_G) and G0 (genuine rows, forwards O never decoded counted as heard; q_G0),
q_G / q_G0 = q_by_mode from results.json 9e07e841 (E1-only); nodes eligible (>= 3 judged) in all three modes; coverage =
judged observers in orig; d_n = Spearman(G, coverage) - Spearman(G0, coverage); networks with < 4 nodes or an undefined
correlation excluded and counted; statistic = mean of d_n. (Identical to genuine_loss analyze.py scores / spear.)
Uncertainty and tests: network-cluster percentile bootstrap, B = 10,000, numpy PCG64(20261111), one generator per family
in a fixed order; for H1 the same resampled networks for both methods; one-sided p = (1 + #{replicate statistic <= 0}) /
(B + 1); 95 % two-sided percentile intervals reported. Family A: Holm over the five H1_c at alpha 0.025 (one-sided).
Family B: H2 at 0.025; if rejected, H3 at 0.025.
Secondary (reported, labelled, not adjusted): S1 H1 statistic under worst-case and camouflaged lying (liars = all
insiders; diag.lie, stage_a2_if.lie_camo); S2 eligible-set AUC full7 - R3 per condition and observer model (S75 truthful:
"replicated" iff one-sided lower bound > 0 at 0.025); S3 BETA vs R3 and vs full7 (eligible-set AUC differences); S4 oracle
gap: AUC of G (genuine-only score, q_G) minus AUC of R3, eligible sets, per attack condition, truthful; S5 genuine-forward
loss rate (LOST / (DEC + LOST)) and its per-network Spearman with coverage (CL03, CL06); S6 H2 and H3 statistics on CL06;
descriptive at frozen thresholds for every condition x observer model x method: detection among eligible and among all
active droppers, honest FA in attack runs, clean FA (CL03, CL06) pooled with bootstrap interval, per-network median / max /
share > 5 % / > 10 %, over-dispersion ratio vs binomial, coverage (active droppers with any scored row, >= 1, >= 3 judged).
Interpretation: rejected -> replicated in this scenario; not rejected with an interval containing effects >= the planning
MDE -> inconclusive; interval excluding them -> evidence against an effect of that size.

## Pre-run verification gate (all must pass before seeds 211+ are touched)
G1 hashes above; G2 configuration commands and output isolation reviewed; G3 evaluator written after this plan and frozen
by md5; G4 dry run on existing development data reproduces, exactly (counts) or to 1e-9 (AUC, means): VAL 111-130 AUC_all
R0 0.700 / R3 0.779 (delta +0.079) and det_all R0 4/102, R3 52/102 (planning_variability.json); eligible-set AUC VAL R3
0.944 / full7 0.973, VA0 clean FA R3 27/397, full7 8/397 (validation record); generalisation V1 / AF30 / ENV truthful
eligible-set AUC, detected and honest FA for R0, R3, BETA, full7 (generalization_results.json); H2 rho per-population means
VA0 0.505, V0 0.413 and H3 means VA0 0.256, V0 0.273 (planning_variability.json); one re-emulated run byte-identical to its
existing opportunity table; G5 code review of -infinity handling, ties, clustering, failed runs, missing data; G6 Holm and
fixed-sequence logic tested on synthetic p-values. Any failure -> stop, report, ask before changing plan or evaluator.

## Execution and failure handling (unchanged from the draft)
Seed non-use check; simulator and manifest integrity before and after; 210 runs; per-run configuration check (meta fields;
median sensor speed 0.3 / 0.6); emulation; ONE evaluation run. Any failed run, mismatch or integrity failure -> stop before
analysis; no re-run, no substitution. Deviations -> DEVIATIONS.md; locked files never edited (errata instead).
