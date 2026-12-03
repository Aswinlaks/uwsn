# Validation 4 record: CCMF v4 (v3 with majority-corroborated silences)

Executed 2026-10-29 under ../VALIDATION4_PLAN.md (freeze manifest ../MANIFEST_VALIDATION4_FREEZE.md5, md5 1dc0479a).
Single evaluation, 01:47:24-01:59:15, exit 0. Output: out/val4_results.json; report: out/VALIDATION4_REPORT.txt.

## Execution and integrity
- **Simulations.** 870 runs in one uninterrupted batch within a single boot, 01:06:38-01:30:09, 870/870 exit 0. The
  batch ran under a disk watchdog, which never acted.
  - Standard scenario, validated simulator copy: seeds 631-730 in S75, S30, ENV, V06, AF30; 631-680 in CL03, CL06.
  - Noisy channel, simcopy2 (md5 identical to the scenario-test freeze): seeds 731-830 in NOISE_S75, NOISE_S30;
    731-780 clean and 781-800 commissioning in NOISE_CL03.
- **val4_checks.py sims: PASS.** It covers exit codes, files, meta configuration, median speeds on three runs per
  condition, noise records present in noisy runs only, and both simulator copies unchanged.
- **val4_checks.py complete: PASS.** All 870 runs carry the end-of-simulation markers.
- **O1 tables:** built by the frozen emulator with check_frozen, 870/870 in one batch (val4_checks.py opps: PASS; md5
  in opps.md5).
- **Extraction:** 870/870 networks, with timing flags equal to the stored BAD flags on every row, plus the corroboration
  data of every network.
- **Assertions made by the evaluator:**
  - the E1-derived values and thresholds equal VALIDATION4_FROZEN.json, including every validation-3 threshold;
  - for every network and lying condition, the two evidence builders agree, and v4's v3 step reproduces the validated
    v3 exactly.
- **Manifests:** before the evaluation, all five freeze manifests (validations 1-4, scenario test) and the outputs
  manifests of validations 1-3 and the scenario test were verified unchanged.
- **Runner scripts:** val4_checks.py, val4_report.py and val3_complete_check.py, with md5 in runner_scripts.md5,
  recorded before the simulations.
- No deviation from the plan.

## Primary results (one-sided, B = 10,000, Holm FWER 0.025 over 22 tests): 17 / 22 supported
| Test | Condition | v4 | Best competitor | Delta [95%] | p | Holm |
|---|---|---|---|---|---|---|
| T truthful, superiority | S75 | 0.928 | 0.929 (DONEGA_n1) | -0.001 [-0.009, +0.006] | 0.5749 | not shown |
| | S30 | 0.817 | 0.768 (g_CA_n2_k1) | +0.049 [+0.037, +0.061] | 0.0001 | supported |
| | ENV | 0.763 | 0.726 (g_CA_n2_k1) | +0.037 [+0.023, +0.048] | 0.0001 | supported |
| | V06 | 0.919 | 0.904 (DONEGA_n1) | +0.015 [+0.009, +0.021] | 0.0001 | supported |
| | NOISE_S75 | 0.870 | 0.841 (g_CA_n1_k1) | +0.030 [+0.017, +0.038] | 0.0001 | supported |
| | NOISE_S30 | 0.736 | 0.710 (DONEGA_n1) | +0.026 [+0.011, +0.041] | 0.0004 | supported |
| T truthful, non-inferiority 0.01 | AF30 | 0.926 | 0.923 (DONEGA_n1) | +0.003 [-0.004, +0.010] | 0.0006 | supported |
| W worst-case lying, superiority | S75 | 0.905 | 0.842 (DONEGA_n1) | +0.063 [+0.045, +0.077] | 0.0001 | supported |
| | S30 | 0.780 | 0.641 (g_CA_n2_k1) | +0.139 [+0.119, +0.159] | 0.0001 | supported |
| | ENV | 0.708 | 0.586 (g_CA_n2_k1) | +0.122 [+0.102, +0.140] | 0.0001 | supported |
| | V06 | 0.903 | 0.826 (g_CA_n2_k1) | +0.076 [+0.065, +0.088] | 0.0001 | supported |
| | AF30 | 0.827 | 0.753 (DONEGA_n1) | +0.075 [+0.050, +0.099] | 0.0001 | supported |
| K camouflaged lying, superiority | S75 | 0.920 | 0.909 (DONEGA_n1) | +0.011 [+0.002, +0.020] | 0.0120 | not shown |
| | S30 | 0.794 | 0.709 (g_CA_n2_k1) | +0.085 [+0.070, +0.099] | 0.0001 | supported |
| | ENV | 0.734 | 0.656 (g_CA_n2_k1) | +0.078 [+0.062, +0.091] | 0.0001 | supported |
| | V06 | 0.912 | 0.883 (DONEGA_n1) | +0.029 [+0.021, +0.037] | 0.0001 | supported |
| | AF30 | 0.908 | 0.897 (DONEGA_n1) | +0.011 [+0.001, +0.019] | 0.0132 | not shown |
| V vouch lying, superiority | S75 | 0.899 | 0.889 (g_CA_n2_k1) | +0.009 [-0.003, +0.020] | 0.0737 | not shown |
| | S30 | 0.776 | 0.729 (g_CA_n2_k1) | +0.046 [+0.034, +0.059] | 0.0001 | supported |
| | ENV | 0.700 | 0.674 (g_CA_n2_k1) | +0.026 [+0.009, +0.042] | 0.0015 | supported |
| | V06 | 0.888 | 0.871 (g_CA_n2_k1) | +0.017 [+0.006, +0.025] | 0.0008 | supported |
| V vouch lying, non-inferiority 0.01 | AF30 | 0.843 | 0.838 (DONEGA_n1) | +0.004 [-0.019, +0.021] | 0.1108 | not shown |

The Holm step-down stops at the 18th smallest p-value (K S75, 0.0120, threshold 0.025/5 = 0.005).

**Interpretation as fixed in the plan:**
- **Truthful observers:** v4 ranks active droppers better than every adapted published method in S30, ENV and V06,
  and under the noisy channel in both attack settings. In AF30 it is at least as good, within 0.01.
- **Worst-case lying:** v4 is more robust than every adapted published method in all five conditions.
- **Camouflaged lying:** the same holds in S30, ENV and V06.
- **Vouching (colluding) liars:** the same holds in S30, ENV and V06.
- **Not shown:**
  - truthful superiority in S75 (v4 0.928 against Donega 0.929: a tie);
  - camouflaged superiority in S75 and AF30 (both +0.011, with unadjusted intervals above 0);
  - vouch superiority in S75 (+0.009, interval includes 0);
  - vouch non-inferiority in AF30 (+0.004 [-0.019, +0.021]).

## Decision fixed in the plan: v4 replaces v3 as the proposed method
Both noisy-channel T tests are supported. The smallest v4 - v3 point estimate in the standard cells is -0.0046 (vouch,
AF30), which is above -0.01.

## Secondary (unadjusted)
- **v4 versus v3:**
  - truthful: +0.006 (S75), +0.015 (S30), +0.011 (ENV), +0.008 (V06), +0.005 (AF30); noisy channel +0.023 (S75),
    +0.037 (S30); every interval is above 0;
  - worst-case: +0.005 to +0.016; camouflaged: +0.009 to +0.024; every interval is above 0;
  - vouch: S30 +0.010 [+0.006, +0.015], S75 +0.002, V06 +0.003, ENV -0.002 [-0.009, +0.004], and AF30 -0.005
    [-0.009, -0.001]. AF30 is the only cell where v4 is below v3 with an interval below 0.
- **v4 versus v2:** above in every cell except vouch AF30 (-0.007 [-0.021, +0.005]); equal to three decimals in vouch
  ENV and S75.
- **Superiority in the non-inferiority cells:** truthful AF30 +0.003 (p 0.197); vouch AF30 +0.004 (p 0.378). Neither
  is shown.
- **Detection of all active droppers at the thresholds** (truthful; honest false alarms in brackets).

  | Method | S75 | S30 | ENV | V06 | AF30 |
  |---|---|---|---|---|---|
  | v4 | 69.1% (3.5%) | 16.2% (5.0%) | 15.9% (4.5%) | 58.8% (2.5%) | 71.0% (3.9%) |
  | v3 | 68.2% (4.1%) | 17.8% (5.5%) | 17.5% (5.1%) | 57.6% (2.9%) | 69.4% (4.2%) |
  | R3 | 40.6% | 9.7% | 9.2% | 40.7% | 40.7% |

  Standard scenario at the E1 thresholds. v4 has fewer false alarms everywhere, and slightly lower detection in S30
  and ENV at the same thresholds.

  | Method | NOISE_S75 | NOISE_S30 |
  |---|---|---|
  | v4 | 46.3% (4.0%) | 8.3% (4.4%) |
  | v3 | 43.9% (4.5%) | 11.4% (5.6%) |
  | CA-med | 49.5% (4.2%) | 7.9% (4.8%) |

  Noisy channel at the commissioning thresholds.
- **Clean false alarms:**
  - v4: CL03 4.5%, CL06 3.1%, NOISE_CL03 3.8%;
  - v3: 4.5% / 3.8% / 6.2%;
  - g_CA_n1_k1: 2.4% / 2.9% / 5.1%.
- **DONEGA_n1** flags no node: its threshold is 1.0, the maximum of its score range, as in validation 3.
- **Corroboration:**
  - with truthful observers, 17-29% of silent reports are re-labelled heard and 5-13% are not scored;
  - under vouch lying, the share of honest observers' silences about insiders that is re-labelled rises from
    2.0-14.3% (truthful) to 3.8-18.6%;
  - observers set aside: truthful 4.6-8.7%, worst-case 22-33%, camouflaged 16-20%, vouch 8-14%.

## Limits that still apply
- **Development:** v4 was chosen among six corroboration variants on development data. The claims above rest only on
  this single fresh evaluation.
- **Simulator:** one simulator family, with collision-only losses plus the noise model of the scenario copy.
- **Lying:** simulated lying policies; liars lie about outcomes of opportunities they really had, and do not
  invent opportunities.
- **Colluders:** the vouch model does not cover colluders who form a local majority among the observers of a packet.
