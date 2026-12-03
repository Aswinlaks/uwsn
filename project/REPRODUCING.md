# Reproducing the studies

Running the steps again produces new outputs with the same frozen code. It is a replication, not a recreation of the
recorded outputs, whose MD5 hashes are listed on the project website (Artifact provenance).

## Simulator identity used by the authors

| Component | MD5 |
|---|---|
| `scratch/uwsn-trustq-attack.cc` | `aeb769cfd7ce0b69d374681187a245d9` |
| scenario binary (`build/scratch/ns3.41-uwsn-trustq-attack-default`) | `54e444ed2ade8baf1c5fc3f54be5ad36` |
| Aqua-Sim-NG library (`build/lib/libns3.41-aqua-sim-ng-default.so`) | `871c50fc90cc613513ce25211cc8e450` |
| `analysis/runargs.sh` | `aee014733175e4b673a75a37dfd6db32` |

Binary and library hashes depend on the compiler and machine, so a rebuild elsewhere will differ.

The scenario and the physical layer in this repository are the later versions that the demonstration, the pipeline and
the Phase III validations used: `scratch/uwsn-trustq-attack.cc` (md5 `1662c659c1b179e20f0e1928fefaf9fc`) adds the
options `--numNodes`, `--numSources` and `--packetRate`, and `src/aqua-sim-ng/model/aqua-sim-phy-cmn.cc` includes the
logging-only channel-state patch below and two noise options (`NoiseMissProb`, `NoiseCrcProb`). Every new option
defaults to the earlier value, and at the defaults the outputs are identical. The version with md5
`aeb769cfd7ce0b69d374681187a245d9` is in this repository's history (commit `822535e`).

## Conditions

Every run uses `--routing=trustq --priorityScale=0` plus the condition's options:

| Condition | Meaning | Extra options |
|---|---|---|
| S75 | 20 % insiders, drop probability 0.75 (standard) | `--attackerFraction=0.2 --dropProbability=0.75` |
| S30 | 20 % insiders, drop probability 0.3 (stealthy) | `--attackerFraction=0.2 --dropProbability=0.3` |
| ENV | S75, but insiders drop only when their neighbourhood is thinner than usual | S75 options plus `--ns3::AquaSimTrustQVBF::AttackMode=1` |
| V06 | S75 with a faster current (0.6 m/s) | S75 options plus `--ns3::McmMobilityModel::VelocityScale=0.6` |
| AF30 | 30 % insiders, drop probability 0.75 | `--attackerFraction=0.3 --dropProbability=0.75` |
| CL03 | clean network (no insiders) | none |
| CL06 | clean network, 0.6 m/s | `--ns3::McmMobilityModel::VelocityScale=0.6` |

## Seeds

| Use | Seeds (`--run`) | Conditions |
|---|---|---|
| Calibration of expected silence rates and thresholds | 12–21 | clean |
| Study A (confirmatory) | 41–50 | S75 |
| Study B (prospective validation) | 211–240 | CL03, CL06, S75, S30, ENV, V06, AF30 |
| Study C (channel-aware comparison) | 241–280 | CL03, S75, S30, ENV |

Study C used a separate build with a logging-only patch of the physical layer
(`analysis/studies/study_c_channel_aware/frozen/phy_logging.patch`) that records undecodable arrivals; 13 validation
re-runs confirmed that it leaves every other output byte-identical.

## Analysis

1. **Opportunity tables.** Each observer's records are turned into opportunity tables by the offline emulator
   (`analysis/studies/study_a_confirmatory/bpipe_dev/bpipe_emulate.py`, using `analysis/stageE/e1/observer.py`).
2. **Scores and evaluation.** Each study's frozen evaluator computes pair scores, node rules and the statistics
   (`analysis/studies/<study>/`). Each evaluation was run exactly once on its study's data.

The analysis code expects the authors' data layout (simulation outputs under a single data root, set with the
environment variable `UWSN_RUNS`, default `~/uwsn-runs`). Raw traces, ground truth and the opportunity tables are not
published, so the analysis cannot be re-run from this repository alone; the simulations can.
