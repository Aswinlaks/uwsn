# Scenario test record: generalisation of CCMF v2

Executed 2026-10-28 under ../SCENARIO_PLAN.md (freeze manifest ../MANIFEST_SCENARIO_FREEZE.md5, md5 624171a7).
Single evaluation 20:08:23-20:10:52, exit 0. Output: out/scen_results.json; report: out/SCENARIO_REPORT.txt.
Deviations: SCENARIO_DEVIATIONS.md (D1 concurrent emulation by two sessions, verified to have no effect: 510/510 tables
identical on rebuild; D2 orchestration scripts).

## Integrity
510 runs (seeds 461-510 in NOISE / DENSE / SPARSE x CL03 / S75 / S30; commissioning seeds 511-530 in each CL03):
scen_checks.py sims PASS (exit codes, files, meta, numNodes lines only in DENSE / SPARSE, noise records only in NOISE,
simulator unchanged). O1 tables verified by rebuild (D1). Extraction 510/510. Frozen v2 values asserted equal.

## Primary results (one-sided, B = 10,000, Holm FWER 0.025 over 6 tests): 4 / 6 supported
| Test | Scenario | v2 | Best competitor | Delta [95%] | p | Holm |
|---|---|---|---|---|---|---|
| G1 S30 superiority | DENSE | 0.748 | 0.699 (g_CA_n2_k1) | +0.049 [+0.035, +0.062] | 0.0001 | supported |
| | SPARSE | 0.816 | 0.782 (g_CA_n2_k1) | +0.034 [+0.021, +0.046] | 0.0001 | supported |
| | NOISE | 0.716 | 0.706 (DONEGA_n1) | +0.010 [-0.010, +0.030] | 0.157 | not shown |
| G2 S75 non-inferiority (0.01) | DENSE | 0.892 | 0.883 (DONEGA_n1) | +0.009 [-0.005, +0.020] | 0.0053 | supported |
| | SPARSE | 0.916 | 0.893 (DONEGA_n1) | +0.022 [+0.009, +0.030] | 0.0001 | supported |
| | NOISE | 0.828 | 0.826 (g_CA_n1_k1) | +0.003 [-0.016, +0.017] | 0.102 | not shown |

## Secondary (unadjusted)
- S75 superiority: SPARSE +0.022 (p 0.0002); DENSE +0.009 (p 0.12); NOISE +0.003 (p 0.49).
- Versus R3 and CA-med: +0.038 to +0.238 in every scenario and condition.
- NOISE S30: the clear-channel methods alone are higher than v2 (IGwf_a5 0.735, v1 0.725) and than every competitor;
  the ensemble's channel-aware half lowers v2 there. NOISE S75: v2 0.828 above IGwf_a5 0.801.
- Lying: v2 above the best competitor in S30 of all three scenarios (both models except NOISE camouflaged, interval
  including 0), in SPARSE S75 camouflaged; no difference shown in DENSE S75 and SPARSE S75 worst-case; below in NOISE S75
  (camouflaged -0.017 [-0.039, -0.001], worst-case -0.021 [-0.045, +0.001]).
- False alarms with the transferred clean-E1 thresholds rise under NOISE (v2 clean 13.5%) and DENSE (8.1%); thresholds
  re-set on 20 clean commissioning networks bring them to 5.9% (NOISE) and 4.2% (DENSE); SPARSE 3.2% transferred, 6.5%
  re-set. Detection with re-set thresholds, v2: NOISE S75 47.7%, DENSE S75 57.5%, SPARSE S75 84.0%.

## Interpretation (fixed in the plan)
v2 beats every adapted published method against stealthy droppers in the dense and sparse networks and is at least as good
(within 0.01) in the standard attack there; in the noisy channel neither claim is shown. Silent misses, which leave no
record at the observer, weaken the clear-channel evidence; in a deployment the decision thresholds need re-setting on
clean commissioning data of the actual channel.
