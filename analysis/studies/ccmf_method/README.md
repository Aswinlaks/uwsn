# CCMF: the method, its validations and the comparison across settings

This folder holds the code and records of the project's method, **Clear-Channel Median Fusion (CCMF)**: its development,
five validations on new networks, a scenario test, a sensitivity analysis of its frozen values and a descriptive comparison
across settings, **copied exactly as they
were run**. As in the other study folders, the only edit in the copies replaces absolute paths that named the authors'
home directory with `~/...`; [`../ORIGINALS.md5`](../ORIGINALS.md5) lists the hash of every original and of its published
copy.

## What CCMF does

For every forward it overhears, a passive observer lists the neighbours that should also have forwarded the packet and
records whether they did (MATCH, SILENT or OTHER-UP), together with the state of its own receiver (GOOD: clear; BAD: an
undecodable arrival). CCMF then:

1. scores each observer–neighbour pair by its **clear-channel excess silence**: silences in GOOD state beyond the rate
   expected for the opportunity's stratum, with an adapted channel-aware pair score as a second component;
2. **fuses** all observers of a node with medians, as robust z-scores;
3. sets aside observers whose reports **disagree with the consensus** (two rounds);
4. re-examines a silence when a **majority of the other kept observers** heard the same forward;
5. flags a node whose score exceeds a threshold fixed on clean calibration networks.

## Contents

| Folder | Content |
|---|---|
| `code/` | development modules (`md.py` to `md6.py`, `md_round*.py`); the evaluator of each validation (`fv.py` to `fv5.py`), of the scenario test (`fsc.py`), of the comparison across settings (`ffig.py`, `fig_*.py`) and of the sensitivity analysis (`fsens.py`, with the diagnostic `sens_dt_diag.py`); run checks (`*_checks.py`), report writers (`*_report.py`) and run wrappers (`runargs_*.sh`); `noise_density.patch`, the simulator patch that adds the noisy-channel and density options |
| `frozen/` | the calibration values frozen before each validation and before the comparison across settings |
| `plans/` | the development notes, in which each variant and its acceptance rule were written down before it was computed, and the plans of the validations, the scenario test and the sensitivity analysis |
| `records/` | execution records of the validations, the scenario test, the comparison across settings and the sensitivity analysis |
| `reports/` | the plain-text report of each evaluation and the tables of the comparison across settings |
| `results/` | the result file of each evaluation; `results/development/` holds the development results |

## Validations

| Study | Version | Networks (seeds) | Primary tests supported |
|---|---|---|---|
| Validation 1 | CCMF v1: clear-channel excess silence, median fusion | 350 (301–350) | 12/12 |
| Validation 2 | v2: information weighting, channel-aware component | 600 (351–450) | 8/8 |
| Scenario test | v2 on noisy, dense and sparse networks | 510 (461–530) | 4/6 |
| Validation 3 | v3: observer consistency filter | 600 (531–630) | 13/15 |
| Validation 4 | v4: majority-corroborated silences (final version) | 870 (631–830) | 17/22 |
| Validation 5 | replication of the six open comparisons of validation 4 | 800 (831–1230) | 6/6 |

Before any network of a validation existed, its plan, evaluator, frozen values and simulation commands were frozen by MD5
hash, and the evaluation then ran once. Across validations 4 and 5, CCMF ranked active droppers significantly better than
the best of the adapted Signori et al. and Donegà et al. methods in all 22 combinations of attack condition and observer
behaviour. The comparison across settings (1,200 networks; seeds 1301–1400 in each of twelve settings) is descriptive:
CCMF had the highest AUC in 11 of the 12 settings, and at drop probability 1.0 every passive method failed.

## Sensitivity analysis

After the validations, a prespecified analysis ([plans/SENSITIVITY_PLAN.md](plans/SENSITIVITY_PLAN.md)) varied each frozen value of
CCMF v4 in turn: the shrinkage λ (a quarter to four times its value), the consistency cut-off τ (80th to 99th percentile), the
channel-state window (2 to 16 s), the strata of the expected silence (18, 6, 3 or 1) and the corroboration minimum (1 to 3). The
values derived from the clean calibration networks were re-derived by the same rules, and the 1,670 networks of validations 4 and 5
were scored again; the frozen configuration reproduced every validated AUC exactly. With any tested shrinkage, cut-off, window or
corroboration minimum, CCMF stayed ahead of the best adapted method in all 22 combinations; coarser strata lost one combination
(truthful observers, standard condition: Δ = −0.001, where the margin at the frozen values was +0.009) and lowered CCMF's AUC by
0.011 on average. Windows longer than 8 s gave the same channel state as 8 s (a diagnostic added after the results,
`code/sens_dt_diag.py`). The analysis scores again networks already used for the validations, so it shows robustness rather than a
new confirmation ([records/SENSITIVITY_RECORD.md](records/SENSITIVITY_RECORD.md)).

## Running the code

As for the other studies, the code expects the authors' data layout under `~/uwsn-runs/stageF_dev/method_dev_2026-10-28`
and this repository at `~/ns-allinone-3.41/ns-3.41`. Raw traces, opportunity tables and ground truth are not published,
so the evaluations cannot be re-run from this repository alone; the simulations can (see
[project/REPRODUCING.md](../../../project/REPRODUCING.md)). Python 3.10 with NumPy 1.23.5.
