# Development note for a possible CCMF v2 (written 2026-10-28, after the v1 validation, before computing)

DEVELOPMENT-ONLY. The v1 validation (val/VALIDATION_RECORD.md) stands as recorded and is not re-analysed for claims.

## Goal
Try to close the three gaps left by v1: (1) the easy conditions (S75, V06, AF30), where v1 tied the coverage-matched
channel-aware model and coverage-matched Donega; (2) lying observers in V06, where the coverage-matched channel-aware
model was more robust; (3) the single-scenario limit (handled separately by new scenarios, not by tuning).

## Data
Development data now: part A (241-280), part B (281-300) and part V (301-350; used by the v1 validation, from now on
development data only). Reserved and untouched: seeds 351-400 for a v2 validation in the standard scenario, and seeds
401-500 for new scenarios.

## Candidates (all label-free, E1-calibrated as v1)
Ensembles of v1 with methods that are stronger in the easy conditions (state-conditioned all-opportunity score,
coverage-matched channel-aware), combined through robust z-scores from clean E1 honest nodes; clear-channel
log-likelihood scoring; vote rules that limit very small pairs (pair minimum 2, capped weights); two-pass trust
filtering; partial weighting of busy-receiver evidence.

## Selection rule
A v2 is taken forward only if, on the development data, it (a) beats v1 on mean truthful AUC_all over the five attack
conditions, (b) is not worse than v1 by more than 0.005 in S30 or ENV, (c) beats the coverage-matched channel-aware
model and coverage-matched Donega in each easy condition on pooled development data, and (d) is at least as robust as
v1 under worst-case lying in every condition. Otherwise v1 remains the method, and the gaps are reported as they are.

## Amendment (before any use of these seeds)
Seed reservation changed for power: the v2 validation uses seeds 351-450 in the five attack conditions (100 each) and
351-400 in CL03 / CL06 (50 each). New-scenario work uses seeds 451 and above. No file for any seed above 350 exists.

## Outcome of development (recorded before the v2 validation)
v2 = E_IGwf_CA2: robust-z ensemble of IGwf_a5 (clear-channel, information-weighted excess silence, fixed shrinkage
18.2914, median over observers) and g_CA_n2_k1 (Signori pair scores, pairs with >= 2 opportunities, median over
observers). Pooled development AUC_all S75 / S30 / ENV / V06 / AF30: 0.921 / 0.782 / 0.747 / 0.903 / 0.922 (v1 0.906 /
0.777 / 0.750 / 0.888 / 0.910). Selection rule: PASS on (a)-(d). Trust-filtered variants failed (d) narrowly (ENV) and were
not taken. Remaining known gap on development data: worst-case lying in AF30 versus coverage-matched Donega (0.736 vs
0.747) and camouflaged lying in AF30 (0.877 vs 0.891).
