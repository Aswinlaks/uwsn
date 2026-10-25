# Adapted interference-state comparison - results (seeds 241-280, 2026-10-23)

Completed UNDER RECOVERY AMENDMENT 2 after an accidental interruption of the test batch (RECOVERY_RECORD.md), not in
uninterrupted compliance with the original stopping rule. One frozen evaluation (cv.py c525c3db; out/results.json 1628174e).
The comparator (CA) is an ADAPTED interference-state baseline built on Signori et al. (2022) equations - not their published
method (single observer, unreported weights; ours: alpha 0.5, w_c 1, w_mg 1, w_mb 0.5, beta 0.7, our O1 opportunity
evidence, our thresholds). Its channel state is the observer's own undecodable-arrival log in a simulator with zero noise,
deterministic attenuation and collisions as the ONLY loss mechanism (gate V6: 100 % of lost forwards were undecodable
arrivals). That is near-oracle interference knowledge; the advantage of CA here is likely an upper bound. No claim of
novelty or superiority under realistic environmental-channel conditions follows from this study.

Rules: CA-max / CA-med = max / median over judged observer pairs of the CA score; CAb = same with the channel state removed
(all opportunities GOOD); R3 = our median fusion; R0 = max; BETA; full7. Positives = active droppers; negatives = non-insider
candidates; all-node AUC (unjudgeable = lowest score). 40 networks per configuration.

## Primary (truthful; Holm over nine, FWER 0.05; smallest effect of interest 0.02)
| Contrast | Config | AUC a | AUC b | Delta | 95 % CI | p | Holm | Verdict |
|---|---|---|---|---|---|---|---|---|
| C1 CA-med - CAb-med | S75 | 0.7504 | 0.7363 | +0.0141 | [+0.0082, +0.0208] | 0.0002 | rej. | difference (+) * |
| | S30 | 0.7137 | 0.6826 | +0.0310 | [+0.0238, +0.0386] | 0.0002 | rej. | difference (+) |
| | ENV | 0.6919 | 0.6719 | +0.0200 | [+0.0109, +0.0293] | 0.0004 | rej. | difference (+) |
| C2 CA-med - CA-max | S75 | 0.7504 | 0.7299 | +0.0206 | [-0.0148, +0.0549] | 0.2550 | - | inconclusive |
| | S30 | 0.7137 | 0.6518 | +0.0618 | [+0.0364, +0.0863] | 0.0002 | rej. | difference (+) |
| | ENV | 0.6919 | 0.6567 | +0.0352 | [-0.0038, +0.0709] | 0.0720 | - | inconclusive |
| C3 R3 - CA-max | S75 | 0.7335 | 0.7299 | +0.0036 | [-0.0306, +0.0358] | 0.8451 | - | inconclusive |
| | S30 | 0.6823 | 0.6518 | +0.0305 | [-0.0006, +0.0594] | 0.0550 | - | inconclusive |
| | ENV | 0.6681 | 0.6567 | +0.0114 | [-0.0266, +0.0471] | 0.5331 | - | inconclusive |

\* Statistically a difference under the frozen rule, but the point estimate (0.014) is below the smallest effect of interest
and nearly the whole interval lies below 0.02: a detectable but small effect.

## Secondary contrasts (unadjusted, 95 % cluster-bootstrap intervals)
| Contrast | S75 | S30 | ENV |
|---|---|---|---|
| CA-max - CAb-max (truthful) | +0.048 [+0.036, +0.061] | +0.043 [+0.030, +0.056] | +0.027 [+0.014, +0.039] |
| CA-med - R3 (truthful) | +0.017 [+0.008, +0.027] | +0.031 [+0.020, +0.043] | +0.024 [+0.010, +0.038] |
| CA-med - BETA (truthful) | +0.015 [+0.009, +0.022] | +0.031 [+0.024, +0.039] | +0.020 [+0.011, +0.030] |
| R3 - R0 (truthful) | +0.059 [+0.027, +0.089] | +0.079 [+0.044, +0.111] | +0.048 [+0.011, +0.080] |
| C1 worst-case lying | +0.019 [+0.013, +0.025] | +0.040 [+0.032, +0.048] | +0.019 [+0.008, +0.030] |
| C1 camouflaged lying | +0.015 [+0.008, +0.022] | +0.030 [+0.022, +0.039] | +0.013 [+0.004, +0.024] |
| C2 worst-case lying | +0.412 [+0.369, +0.454] | +0.356 [+0.321, +0.395] | +0.322 [+0.270, +0.376] |
| C2 camouflaged lying | +0.053 [+0.020, +0.088] | +0.095 [+0.065, +0.124] | +0.073 [+0.033, +0.113] |
| C3 worst-case lying | +0.390 [+0.349, +0.429] | +0.310 [+0.273, +0.349] | +0.297 [+0.248, +0.348] |
| C3 camouflaged lying | +0.033 [+0.001, +0.063] | +0.055 [+0.021, +0.086] | +0.051 [+0.012, +0.091] |
| CA-max - CAb-max worst-case | -0.041 [-0.066, -0.018] | -0.025 [-0.048, -0.005] | -0.037 [-0.062, -0.016] |
| CA-med - R3 worst-case | +0.022 [+0.013, +0.032] | +0.046 [+0.034, +0.060] | +0.025 [+0.009, +0.042] |

Under worst-case lying every max rule collapses below chance (CA-max all-node AUC 0.27-0.29, R0 0.28-0.30).

## Operating point (truthful; frozen thresholds; eligible = >= 3 judged pairs for median rules)
| Config | Rule | Detected / eligible | Detected / all active | Honest FA (pooled) | Per-network FA max | Networks > 10 % FA |
|---|---|---|---|---|---|---|
| CL03 | R3 / full7 / BETA | - | - | 6.8 % / 4.5 % / 4.9 % | 0.27 / 0.17 / 0.21 | 23 % / 7 % / 12 % |
| | CA-med / CAb-med | - | - | 4.8 % / 4.6 % | 0.21 / 0.21 | 12 % / 10 % |
| S75 | R3 / full7 / BETA | 78 / 80 / 41 of 136 | 0.43 / 0.44 / 0.23 | 5.9 % / 3.2 % / 2.7 % | 0.29 / 0.19 / 0.13 | 17 % / 5 % / 3 % |
| | CA-med / CAb-med | 91 / 40 of 136 | 0.51 / 0.22 | 3.0 % / 2.7 % | 0.10 / 0.13 | 0 % / 3 % |
| S30 | R3 / full7 / BETA | 14 / 14 / 8 of 155 | 0.08 / 0.08 / 0.05 | 6.1 % / 3.3 % / 3.1 % | 0.21 / 0.19 / 0.15 | 17 % / 7 % / 10 % |
| | CA-med / CAb-med | 10 / 8 of 155 | 0.06 / 0.05 | 3.0 % / 3.0 % | 0.10 / 0.15 | 0 % / 10 % |
| ENV | R3 / full7 / BETA | 11 / 7 / 3 of 123 | 0.08 / 0.05 / 0.02 | 5.8 % / 3.4 % / 3.4 % | 0.21 / 0.19 / 0.20 | 23 % / 7 % / 10 % |
| | CA-med / CAb-med | 6 / 3 of 123 | 0.04 / 0.02 | 3.1 % / 3.3 % | 0.15 / 0.20 | 5 % / 10 % |

- CA-max / CAb-max: 0 detections and 0 false alarms in every configuration because their frozen threshold (1.0) equals the
  maximum attainable score (RECOVERY_RECORD.md); no usable operating point under the pre-registered calibration.
- Native published rule (s >= 0), truthful: CA-med honest FA 23-26 %, CA-max 45-49 % in every configuration (CL03 25.8 % /
  48.5 %); not usable as an operating point in this setting.
- Coverage: active droppers with >= 3 judged pairs: S75 136 / 180, S30 155 / 177, ENV 123 / 135.
- Weight sensitivity (descriptive): CA-med all-node AUC stays above CAb-med under all five alternative weightings in every
  configuration (S75 0.745-0.754 vs 0.736; S30 0.707-0.729 vs 0.683; ENV 0.686-0.699 vs 0.672).

## Answers
- Does channel-state information add value beyond fusion? Yes, in this simulator: C1 is Holm-significant in all three
  attack configurations, it holds under both lying models and all weight variants, and CA-med also exceeds R3 and BETA
  (secondary). The gain is small (+0.014 to +0.031 AUC; S75 below the smallest effect of interest). At the operating point it
  raises detection at similar FA (S75 91 vs 40 of 136 eligible; S30 10 vs 8; ENV 6 vs 3).
- Does fusion help within the adapted comparator? Under truthful reports, only S30 shows a difference (+0.062); S75 and ENV
  are inconclusive with positive estimates. Under lying (secondary) the median is much more robust than the max. At the
  operating point the max rules cannot flag at all, so fusion is the only way the comparator produces detections here.
- Our fusion rule vs the comparator's max rule (C3): inconclusive in all three configurations.
- False alarms and variability: CA-med keeps pooled FA near 3 % in attack runs and has the smallest worst-network FA
  (0.10 / 0.10 / 0.15; no attack network above 10 % in S75 and S30). R3 again exceeds its nominal 5 % (5.8-6.8 %) and is the
  most variable rule (worst network 0.21-0.29; 17-23 % of networks above 10 %). In S30 and ENV no rule detects more than
  about 8 % of active droppers (maximum 8.1 %, R3 in ENV).

## Classification
- Newly supported (simulator-specific, adapted comparator): interference-state evidence improves median-fused ranking over
  its channel-blind counterpart (C1, 3 / 3); median fusion beats max aggregation within the comparator in S30 (C2).
- Inconclusive: C2 in S75 and ENV; C3 in S75, S30 and ENV.
- Unsuccessful / negative: the max-aggregated CA rules have no usable operating point under the frozen calibration (a design
  flaw visible at freeze time, not caught); the native s >= 0 rule has 23-49 % honest FA; our R3 does not outperform the
  adapted comparator (C3 inconclusive; CA-med above R3 in the secondary contrast).
- Consistent with earlier evidence (secondary, unadjusted): R3 > R0 in all three configurations, including ENV.

## Performance and method
No method was changed: R0 / R3 / BETA / full7, the CA scoring, all thresholds, hypotheses, criteria and the evaluator are
the frozen versions. Our method's behaviour is unchanged (R3 > R0 again; R3 FA again above nominal). Relative to the new
comparator, our R3 is not better: the best-ranking rule in this simulator is the comparator's median-fused interference-aware
variant (CA-med), i.e. the combination of our fusion step with Signori-style channel-state evidence.
