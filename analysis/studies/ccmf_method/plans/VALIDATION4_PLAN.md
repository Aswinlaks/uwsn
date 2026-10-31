# Validation plan 4: CCMF v4 (v3 with majority-corroborated silences)

Written 2026-10-29, after v4 development (DEV_NOTE_V4.md, Addenda A-B) and BEFORE any simulation with seeds 631-830
exists. Bound with the code (md.py, md2.py, md3.py, md4.py, md5.py, md6.py, fv2.py, fv3.py, fv4.py) and
VALIDATION4_FROZEN.json by MANIFEST_VALIDATION4_FREEZE.md5. The evaluation runs once. Earlier validations are unchanged
and are not part of this test.

## Method under test (v4)
v3 exactly as frozen in VALIDATION3_FROZEN.json, with one step added after the consistency filter.
1. Pair evidence, consistency filter and set-aside observers are computed as in v3, on the observers' reports as
   received.
2. Every SILENT report of an observer o about a packet (X, s, p) received from upstream u is re-examined against the
   reports of the kept observers:
   - It becomes "heard" if both of these hold:
     - at least 2 kept observers other than o reported X forwarding that packet from u;
     - they outnumber the kept observers (o included) that reported the same packet as SILENT in a clear channel
       (GOOD state).
   - Otherwise it is not scored if both of these hold:
     - at least 2 kept observers other than o reported X transmitting the packet from any upstream;
     - they outnumber the kept observers that reported it SILENT in a clear channel.
   - Reports of transmissions from another upstream (OTHER-UP) by lying observers are not used (worst case).
3. v2's two components are recomputed from the re-examined reports and combined over the kept observers, as in v3.

**Thresholds** (nearest-rank 95th percentile, as in v3):
- Standard scenario: v4 over the clean E1 nodes; v4's value is recorded in VALIDATION4_FROZEN.json.
- Noisy channel: for every method, over the nodes of the commissioning networks, as in the scenario test.

## Comparators
- Adapted published methods: g_CA_n1_k1 and g_CA_n2_k1 (Signori et al., coverage-matched adaptation) and DONEGA_n1
  (Donega et al.). The best competitor is their maximum, recomputed in every bootstrap replicate.
- v3 and v2 are compared in the secondary analyses.

## Lying observers (standard scenario; all insiders lie)
- Three models:
  - worst-case and camouflaged, as in validations 2-3;
  - vouch (DEV_NOTE_V4, Addendum A): MATCH on all reports about insiders, the truth about honest nodes.
- Each model has two placements (GOOD or BAD state). For every method the worse placement is used.
- The frozen-code baselines (R3, BETA, KHALIL) cannot face the vouch model and are not used under it.

## Data
- **Standard scenario**, validated simulator copy (binary 0a26a6d7, library d33d0918): 600 runs.
  - seeds 631-730 in S75, S30, ENV, V06 and AF30 (100 each);
  - seeds 631-680 in CL03 and CL06 (50 each).
- **Noisy channel**, scenario copy simcopy2 (NoiseMissProb 0.07 and NoiseCrcProb 0.07, as in the scenario test):
  270 runs.
  - seeds 731-830 in NOISE_S75 and NOISE_S30 (100 each);
  - seeds 731-780 in NOISE_CL03 (50, clean);
  - seeds 781-800 in NOISE_CL03 (20, commissioning).
- **Integrity checks:**
  - the checks of validations 2-3 and the scenario test: exit codes, files, meta configuration, median speeds,
    simulators unchanged;
  - the completeness check (end-of-simulation markers);
  - O1 tables by the frozen emulator.

## Primary hypotheses
One-sided; network-cluster bootstrap within each condition, B = 10,000; Holm over all 22 tests at familywise 0.025.
Each test compares AUC_all(v4) with AUC_all(best competitor).

| Family | Tests | Superiority | Non-inferiority (margin 0.01) |
|---|---|---|---|
| T, truthful | 7 | S75, S30, ENV, V06, NOISE_S75, NOISE_S30 | AF30 |
| W, worst-case lying | 5 | all five standard conditions | — |
| K, camouflaged lying | 5 | all five standard conditions | — |
| V, vouch lying | 5 | S75, S30, ENV, V06 | AF30 |

Non-inferiority is used exactly where the development margin was below 0.01: truthful AF30 (+0.0097) and vouch AF30
(+0.0069).

## Secondary (unadjusted)
- superiority in the two non-inferiority cells;
- v4 versus v3 and v2 in every cell (difference with 95% interval);
- detection and honest false alarms at the thresholds (standard scenario: E1; noisy channel: commissioning);
- clean false alarms (CL03, CL06, and NOISE_CL03 seeds 731-780);
- share of silent reports re-labelled or not scored;
- share of honest observers' silences about insiders re-labelled under vouch lying;
- share of observers set aside.

## Decision fixed now
v4 replaces v3 as the proposed method if both conditions hold:
- both noisy-channel T tests are supported;
- no v4 - v3 point estimate in the standard cells (truthful and the three lying models) is below -0.01.

Otherwise v3 remains the proposed method, and v4 is reported as an extension with its results.

## Interpretation fixed now
- **T supported:** "v4 ranks active droppers better than every adapted published method when observers are truthful"
  in that condition. For the noisy channel the wording is "under the noisy channel"; for AF30 it is "at least as well,
  within 0.01".
- **W, K or V supported:** "v4 is more robust than every adapted published method" to that lying model. For AF30 vouch
  the wording is "at least as robust, within 0.01".
- **Tests not supported** are reported as not shown.
