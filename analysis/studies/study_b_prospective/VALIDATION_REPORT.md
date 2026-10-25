# Prospective validation study - results report (2026-10-23)

Status labels: PROSPECTIVE (pre-registered: PLAN_FINAL.md md5 14b3f0c4; gate GATE_RECORD.md 41698240; evaluator pv.py
5a2f94d0 frozen before any new run). Fresh seeds 211-240 (absent from local records; global non-use not guaranteed).
Scope: this simulator / HH-VBF scenario and the tested conditions only. The frozen V5 result is separate and unchanged;
earlier post-V5 findings remain exploratory - this study tests them anew, it does not convert them.

## Execution
210 simulations (7 configurations x 30 seeds), all exit 0; configurations verified per run (meta fields, attack mode,
insider fraction, median sensor speed 0.3 / 0.6 exact); simulator identity aee01473 / 54e444ed / 871c50fc unchanged;
freeze-v3 and authoritative manifests OK before and after; 0 repository files changed; 210/210 emulated; ONE evaluation
run (B = 10,000 network-cluster bootstrap, all replicates valid). Missingness: no active dropper in seed 211 (S75, S30,
ENV) and seed 224 (ENV) - kept (honest nodes only, as pre-specified); no network excluded from H2 / H3.
Active droppers: S75 125, S30 119, ENV 99, V06 171, AF30 210 (insiders 600 / 900).

## Primary results
| Hypothesis | Estimate [95 %] | One-sided p | Decision |
|---|---|---|---|
| H1 S75: AUC_all R3 - R0 (0.654 -> 0.727) | +0.072 [+0.021, +0.113] | 0.0059 | REPLICATED (Holm) |
| H1 S30 (0.612 -> 0.680) | +0.068 [+0.024, +0.104] | 0.0020 | REPLICATED |
| H1 ENV (0.649 -> 0.675) | +0.026 [-0.029, +0.072] | 0.153 | NOT REJECTED - inconclusive (pre-declared low power; interval includes 0 and effects >= MDE 0.053) |
| H1 V06 (0.631 -> 0.682) | +0.051 [+0.024, +0.076] | 0.0002 | REPLICATED |
| H1 AF30 (0.673 -> 0.748) | +0.075 [+0.040, +0.104] | 0.0002 | REPLICATED |
| H2 CL03: mean per-network Spearman(R3, judged observers) | +0.416 [+0.320, +0.502] (28/30 networks > 0) | 0.0001 | REPLICATED |
| H3 CL03: drop in that correlation with oracle hearing | +0.274 [+0.198, +0.352] (26/30 > 0) | 0.0001 | REPLICATED |
Holm (Family A, alpha 0.025): p-values 0.0002, 0.0002, 0.0020, 0.0059 pass their steps; ENV 0.153 fails the last step.
Family B fixed sequence: H2 rejected -> H3 tested -> rejected. Planning effects were +0.079 / +0.070 / +0.028 / +0.065 /
+0.069 (H1), +0.42 (H2), +0.20 (H3): the fresh estimates are close to them.

## Secondary results (pre-specified, not adjusted)
- S6 (CL06, 0.6 m/s): H2 +0.407 [+0.353, +0.461]; H3 +0.241 [+0.173, +0.311] - same pattern.
- S1 fusion vs max under lying (AUC_all): worst-case +0.32 to +0.43 in all five conditions (max rule collapses: AUC
  0.17-0.28, honest FA 35-52 %); camouflaged +0.06 to +0.12 (all intervals > 0; ENV lower bound +0.004).
- S2 full7 vs R3 (eligible-set AUC): S75 +0.004 [-0.011, +0.020] -> NOT replicated (development held-out estimate was
  +0.028); S30 +0.019 [-0.015, +0.053]; ENV -0.032 [-0.073, +0.008]; V06 -0.015 [-0.031, +0.001]; AF30 +0.005
  [-0.008, +0.019]; under lying in ENV full7 is worse (-0.053 [-0.090, -0.016] worst-case; -0.048 [-0.087, -0.010] camouflaged).
- S3 BETA vs R3: -0.006 to +0.003 truthful (all intervals include 0); full7 vs BETA all intervals include 0 except ENV
  worst-case (-0.054 [-0.107, -0.004]).
- S4 oracle gap (genuine-opportunity score G vs R3, truthful): S75 +0.034 [0.021, 0.049] (AUC 0.985), S30 +0.100
  [0.065, 0.140], ENV +0.077 [0.037, 0.120], V06 +0.024 [0.011, 0.038], AF30 +0.028 [0.014, 0.042].
- S5 genuine-forward loss rate (honest): 17.2-21.7 % in every configuration; per-network Spearman with coverage +0.38 to
  +0.43, positive in 28-29 of 30 networks.

## Detection, false alarms, coverage (truthful; frozen thresholds; full tables in out/summary_print.txt)
| Config | R0 det (elig / all active) | R3 det | BETA det | full7 det | Honest FA R0 / R3 / BETA / full7 |
|---|---|---|---|---|---|
| S75 | 6/99 (4.8 %) | 65/93 (52.0 %) | 32/93 (25.6 %) | 54/93 (43.2 %) | 4.6 / 5.6 / 4.2 / 4.2 % |
| S30 | 9/108 (7.6 %) | 14/106 (11.8 %) | 4/106 (3.4 %) | 6/106 (5.0 %) | 4.2 / 6.1 / 4.0 / 4.9 % |
| ENV | 6/95 (6.1 %) | 11/92 (11.1 %) | 7/92 (7.1 %) | 4/92 (4.0 %) | 3.9 / 5.6 / 3.6 / 4.2 % |
| V06 | 4/125 (2.3 %) | 79/116 (46.2 %) | 45/116 (26.3 %) | 65/116 (38.0 %) | 2.0 / 3.6 / 3.1 / 3.3 % |
| AF30 | 10/167 (4.8 %) | 98/159 (46.7 %) | 50/159 (23.8 %) | 98/159 (46.7 %) | 4.2 / 4.2 / 3.2 / 3.9 % |
| CL03 clean | - | - | - | - | 4.9 / 5.7 [4.1, 7.4] / 3.3 / 3.7 % |
| CL06 clean | - | - | - | - | 1.8 / 5.5 [3.6, 7.7] / 2.8 / 3.3 % |
Per-network clean FA (R3): CL03 median 5.3 %, max 17.6 %, 53 % of networks > 5 %, 13 % > 10 %; CL06 max 22.2 %.
Worst-case lying honest FA: R3 7.9-16.6 %, full7 6.3-18.0 %, BETA 6.1-12.2 %, R0 34.8-51.6 %.
Coverage (active droppers with >= 3 / >= 1 judged observers; any scored row): S75 93 / 99 / 118 of 125; S30 106 / 108 /
117 of 119; ENV 92 / 95 / 99 of 99; V06 116 / 125 / 162 of 171; AF30 159 / 167 / 198 of 210.

## Performance by condition (relative to the comparator named)
Fusion (R3) vs max (R0): improved in S75, S30, V06, AF30 (replicated); ENV point estimate improved but inconclusive.
full7 vs R3: unchanged in S75, S30, AF30 (not replicated); worse on point estimates in ENV and V06 (significantly worse in
ENV under lying); lower clean FA (3.7 vs 5.7 %, 3.3 vs 5.5 %) but fewer detections.
Method: unchanged (frozen R0 / R3 / BETA / full7 and thresholds; nothing refitted).
What is now prospectively replicated (in this scenario): H1 (four conditions), H2, H3. Still exploratory: everything else
in the post-V5 record, including full7's development gains, which did not replicate.
