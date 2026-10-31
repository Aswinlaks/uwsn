# Scenario test plan (generalisation of CCMF v2)

Written 2026-10-28, after the scenario development check (scen_dev/, seeds 451-460) and BEFORE any run with seeds
461-530 exists. Bound with code/fsc.py, code/scen.py, code/md.py, code/md2.py, code/fv2.py, code/runargs_sc2.sh,
code/noise_density.patch, VALIDATION2_FROZEN.json and the simcopy2 binaries by MANIFEST_SCENARIO_FREEZE.md5.
The evaluation runs once.

## Simulator and identity
simcopy2 (binary md5 f9587bd4, library a2550feb): the validated copy plus code/noise_density.patch. Identity check done
before this plan: with default options it reproduced six existing runs (seed 281; CL03, S75, S30, ENV, V06, AF30) with
every output file identical (trace identical after masking the known uninitialised header fields).

## Scenarios (levels fixed in SCENARIO_DEV_NOTE.md)
- NOISE: NoiseMissProb 0.07 and NoiseCrcProb 0.07 (development: about 12% of arrivals lost to noise; silent misses are
  not in the observer's records, decode failures are).
- DENSE: 140 nodes; SPARSE: 70 nodes (same volume, sources and attacker fraction).
Attack conditions in each: CL03 (clean), S75 (standard), S30 (stealthy).

## Data
Test: seeds 461-510 (50 per scenario and condition; 450 runs). Commissioning (clean, for the secondary re-set
thresholds only): seeds 511-530 in each scenario's CL03 (60 runs). Same wrapper, emulator and checks as before.

## Methods
v2 (E_IGwf_CA2) with every value frozen in VALIDATION2_FROZEN.json (clean E1 calibration; no re-tuning); competitors as
in validation 2: g_CA_n1_k1, g_CA_n2_k1, DONEGA_n1 ("best competitor" = their maximum, recomputed per replicate); also v1,
IGwf_a5, R3, CA-med.

## Primary hypotheses (one-sided; network-cluster bootstrap, B = 10,000; Holm over 6 tests, familywise 0.025)
- G1 (3 tests): AUC_all(v2) > AUC_all(best competitor) in S30 of NOISE, DENSE and SPARSE.
- G2 (3 tests): AUC_all(v2) - AUC_all(best competitor) + 0.01 > 0 in S75 of NOISE, DENSE and SPARSE (non-inferiority).

## Secondary (unadjusted)
Superiority in S75; v2 versus v1, IGwf and each competitor; lying observers (worse placement per method); detection and
honest false alarms at the frozen E1 thresholds (transfer); and with thresholds re-set per scenario and method on the 20
commissioning networks (nearest-rank 95th percentile of honest node scores), false alarms on the 50 clean test networks
and detection on the attack networks. Known before the test: under NOISE the transferred thresholds give inflated clean
false alarms (development: 12% for v2), which is why the commissioning analysis is included.

## Interpretation fixed now
G1 rejected in a scenario: "v2 beats every adapted published method against stealthy droppers in that scenario".
G2 rejected: "v2 is at least as good as the best adapted published method (within 0.01) in the standard attack there".
Non-rejected tests are reported as not shown. Nothing here changes after the test data exist.
