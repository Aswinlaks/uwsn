# Tier 6 = validation 9 (Phase III): CCMF v7, CCMF v6 with stratum-aware credibility and a pooled component

Written 2026-11-26, after development on spent networks only (validations 7 and 8) and before any Tier 6 network has
been simulated.
- It is bound by MANIFEST_TIER6_FREEZE.md5 to the code, the simulator binary (Tier 5's simcopy5, unchanged), the frozen
  observer emulator and the frozen values.
- It is registered on OSF before the run. If the registration is not possible, the record says so and the manifest's
  timestamp stands alone.
- The evaluation runs once.

## Questions
- Q1 With lying observers (worst-case, camouflaged, vouching) in the 13 conditions of validation 8, does CCMF v7 rank
  active droppers better than the best of six adapted published methods?
- Q2 With truthful observers, is CCMF v7 at least as good as the best of the six (non-inferiority, margin 0.01)? In
  validation 8, v6 was not shown non-inferior on the 8 dB fading channel (-0.006 [-0.013, +0.002] against the watchdog).
- Q3 Is CCMF v7 at least as good as CCMF v6 in every cell (non-inferiority, margin 0.01)?
- Q4 (secondary and descriptive): how much each change contributes; clustered vouching against the oracle; the compact
  mode; v7 against v5 with vouching observers; robustness lies; reporting bytes.

## What CCMF v7 changes in v6 (code/ccmf_v7.py, code/m1s_model.py)
Two changes; everything else is v6's.
1. **Stratum-aware forwarding in the credibility model.** v6's model gives every honest relay one forwarding rate and
   every insider another. In v7 an event's chance that its candidate x forwarded depends on the event's stratum c (the
   candidate's holding-time rank and position): P(T_e = 1 | z_x) = f_c r_{z_x}, with f_c = (1 - q_c) / (1 - m) the honest
   forwarding rate of stratum c (q_c: v4's clean GOOD-state silence rate; m: the channel's miss rate; clipped to
   [0.02, 0.98]), r_0 = 1 and r_1 <= 0.95 estimated by Newton steps between sweeps. Everything else in the model and its
   fit is v6's (claims, insider confusion rates, exact single-flip search, starts including v5's labels, insider share
   at most 0.4).
   - Reason (development): a vouching insider claims MATCH for every opportunity of a fellow insider, including strata
     in which an honest relay is usually silent for a legitimate reason (a better-placed relay forwarded first). With
     stratum rates those claims are implausible for an honest observer, which breaks the mirror labellings in which the
     honest edge observers of a cluster are labelled as the liars.
   - Gates: 2 x the largest gain of the model over its no-lying version on the channel's clean commissioning networks,
     per mode (v6's rule). Labelled set and confidence rule as in v6 (expected log-likelihood ratio > 3; margin >= 20 in
     the full mode and 5 in the compact mode, Jaccard 0.5).
   - When the new model is not confident (gate not passed, or margin below the threshold), v7 keeps v6's own decision
     (v6's model when it is confident, otherwise v5's). Check K9.
2. **A pooled component in the fusion.** P(x) = sum_i w_i (y_i - q_i) / (sum_i w_i + lambda) over the kept GOOD rows
   about x of every observer that is not set aside, after the credibility step, the consistency filter and
   corroboration; w_i = 1/q_i and lambda are v4's. The node score is the mean of the robust z of three components where
   available: v4's two medians (v4's references) and the pooled component (reference: median and 1.4826 x MAD over
   every node of the channel's 40 clean commissioning networks, scored as in use, per mode). Known nodes without
   admissible evidence score the neutral 0.
   - Reason (development): the median over observers hides weak excess silence that is spread over many observers
     (Tier 1, part D); after the credibility step most liars are removed, and a pooled estimate adds efficiency.
- Check K8: with v6's discredited set and without the pooled component, v7's scoring gives v6's scores exactly.
- No new value was tuned: f_c, lambda, the weights and the reference and gate rules are existing rules of v4, v5 and v6.

## Development (spent networks only; ../phase3_v7_dev_2026-11-26, DEV_FINDINGS.md)
- Clustered vouching, CLU75, 200 networks of validation 8 (AUC_all, worse placement): v6 0.8136; stratum-aware
  credibility 0.8309 (falling back to v5) and 0.8328 (falling back to v6's decision); oracle 0.8767. Liars / honest
  observers discredited per network: v6 9.68 / 0.58, new 10.08 / 0.34.
- The new credibility in every cell (validation 8, 50 networks per cell), falling back to v6's decision, minus v6:
  truthful 0.0000 in all 13 cells (it never overrode); worst-case ENV +0.0044, PHYS8_S75 +0.0048, others within
  +-0.001; camouflaged ENV +0.0029, PHYS13_S30 -0.0047, others within +-0.001; vouching CLU75 +0.0177, PHYS13_S30
  +0.0085, PHYS13_S75 +0.0035, others within +-0.0005. Falling back to v5 instead lost 0.028 with vouching on PHYS8
  (the new model rarely passes its gate there), hence the fallback to v6's decision.
- Hold-out of the new credibility on validation 7 networks (vouching): CLU75: v6 0.8275, new credibility 0.8447 (+0.0172; oracle 0.8784;
  confident in 82% of networks); PHYS8_S75: falling back to v5 0.7192 (-0.0147), falling back to v6's decision 0.7339
  (= v6; confident in 17% of networks).
- The pooled component with v6's discredited set, minus v6: validation 8 networks: truthful 11 of 13 higher (PHYS8_S75
  +0.0087), worst-case 9 of 11, camouflaged 9 of 11, vouching 6 of 11 (-0.0063 to +0.0042); validation 7 networks:
  truthful 10 of 12 higher (PHYS8_S75 +0.0063), worst-case 8 of 10 and camouflaged 8 of 10 (CAD75 -0.005), vouching 5
  of 10 (PHYS8_S75 -0.0151, CAD75 -0.0064, CLU75 -0.0034).
- Both changes together (validation 8, 50 networks per cell), minus v6: truthful 11 of 13 higher (PHYS8_S75 +0.0096;
  AF30 -0.0008, NOISE_S30 -0.0033); worst-case 11 of 11 higher (+0.0008 to +0.0143); camouflaged 10 of 11 (PHYS13_S30
  -0.0010); vouching 8 of 11 higher (CLU75 +0.0158, PHYS13_S30 +0.0106), lower on PHYS8_S75 (-0.0079), S75 (-0.0004)
  and CAD75 (-0.0005).
- Rejected: pooling only in networks where nobody is discredited (worse with vouching observers, where undetected
  vouchers remain: down to -0.0089 on PHYS8_S75 and -0.0077 on CAD75).
- Expected: family A supported in all or nearly all 46 cells, including the truthful 8 dB cell; family B may fail with
  vouching observers on PHYS8_S75, where undetected vouchers dilute the pooled component.

## Comparators
As in validation 8: Signori et al. (two variants), Donega et al., the watchdog, ATEM and Almutairi et al., all with the
same lied rows; CCMF v4, v5 and v6 as validated.

## Simulator, conditions, networks and seeds (PHASE3_SEED_REGISTRY_TIER6_ADDENDUM.md)
- Simulator: Tier 5's simcopy5 and its wrapper, unchanged (the wrapper is called through bash).
- The 13 conditions of validation 8 (S75, S30, ENV, V06, AF30; NOISE_S75, NOISE_S30; PHYS13_S75, PHYS13_S30,
  PHYS8_S75; CAD75; CLU75; OO75) with the same lying models, 200 networks each (seeds 4101-4300).
- Commissioning: STD_CL, NOISE_CL, PHYS13_CL and PHYS8_CL, 40 networks each (seeds 4061-4100).
- Dry run: seeds 4041-4044 (2 networks per condition and per commissioning channel).

## Primary tests (Holm; familywise level 0.025 in each family)
Network-cluster percentile bootstrap: B = 10,000, seed 20261127, one set of draws per condition, in the order above.
The best adapted method is recomputed in every replicate; every method is scored on its worse placement of the lies.
- Family A (46 cells): Delta = AUC_all(v7, full mode) - AUC_all(best of the six adapted methods).
  - 33 lying cells: superiority, p = (1 + #{Delta* <= 0}) / (B + 1).
  - 13 truthful cells: non-inferiority with margin 0.01, p = (1 + #{Delta* <= -0.01}) / (B + 1).
- Family B (46 cells): Delta = AUC_all(v7) - AUC_all(v6): non-inferiority with margin 0.01.

## Secondary and descriptive results (no claim beyond their own family)
- Decomposition in every cell: credibility effect = v7 without the pooled component - v6; pooling effect = v7 - v7
  without the pooled component (with intervals).
- Compact v7 against the best adapted method: family A repeated (own Holm family).
- v7 against v5 in the 11 vouching cells: superiority (own Holm family).
- Superiority p of v7 over v6 in all 46 cells, and of the 13 truthful family-A cells (reported, not tested).
- Oracle: every insider observer discredited, with v7's scoring, in every lying cell; v7 - oracle with intervals.
  (Validation 8's plan promised V CLU75 against the oracle; here the oracle is part of the evaluation itself.)
- Robustness (S75, AF30, CLU75; half of the insiders lying, or 15% of the honest observers lying with truthful
  insiders): the six adapted methods, v5, v6, v7 and the oracle.
- Credibility of v5, v6, v7 and compact v7; detection and honest false alarms at each method's commissioning threshold;
  reporting bytes; delivery, drops and forwards.

## Wording fixed now
- Supported lying cell (family A): "with <lying model> observers on <condition>, CCMF v7 ranked active droppers
  significantly better than the best of six adapted published methods (Delta [95% interval])".
- Supported truthful cell: "with truthful observers on <condition>, CCMF v7 was non-inferior to the best adapted method
  (Delta [95% interval])".
- Supported family-B cell: "with <observers> on <condition>, CCMF v7 was non-inferior to CCMF v6 (Delta [95% interval])".
- Unsupported cells are reported with their estimate and interval, and no claim is made for them.

## Integrity checks (all must pass before any result is used)
- K1-K7 as in validation 8 (K5 on MANIFEST_TIER6_FREEZE.md5).
- K8: in every network, lie and mode, v7's scoring with v6's discredited set and without the pooled component equals v6.
- K9: wherever v7's model is not confident, v7's discredited set equals v6's own decision.
If a check fails, the evaluation stops without results and the failure is recorded.

## Storage
As in validation 8: files over 100 kB gzip-compressed with md5s recorded; the raw mobility trace deleted after emulation
with the md5 of its compressed file recorded; the observer table gzip-compressed after extraction. Windows C: must keep
at least 15 GB free, and no other analysis runs during the simulations (about 2,760 networks, about 13 GB).

## Run order and outputs
- Run order: `ft6_val.py run` -> `ft6_val.py evaluate` -> `ft6_val.py report`, each as a systemd user service (the
  validation 8 evaluation was interrupted once by a power loss). The evaluation is expected to take about 6 hours.
- Outputs: val/out/tier6_results.json, val/out/tier6_scores.pkl, tier6_report.txt, TIER6_RECORD.md (execution
  record) and MANIFEST_TIER6_OUTPUTS.md5.

## Code test and dry run (before the freeze)
- Code test (dev/code_test.log): the scoring and statistics path on 26 spent networks of validation 8 (seeds 3841 and
  3843, which have active droppers in every condition), calibrated on 10 commissioning networks per channel; K3, K4, K6,
  K7, K8 and K9 held (1,280 s). The code was then changed only to pass v6's already computed decision into v7's
  credibility step (the same value, without recomputing it); the dry run exercised that version. A first code test had
  stopped in the bootstrap because seed 3842 has no active dropper in ENV and CAD75 (2 networks per condition only).
- Dry run (dev/dryrun.log, dev/dryrun/): the whole path, run -> evaluate -> report, with the final code on dry-run seeds
  4041-4044 (2 networks per condition and per commissioning channel; 34 networks): no problems; K1, K3, K4, K6, K7, K8
  and K9 held; K2 and K5 reported but not enforced, and networks without active droppers left out of the bootstrap, in
  the dry run only. Its numbers are not results.
