# Multi-Observer Passive Attribution of Selective Forwarding Attacks in HH-VBF-Based Underwater Acoustic Sensor Networks

Final-year project 23CSE498 · Group 103 · Department of Computer Science and Engineering, Amrita Vishwa Vidyapeetham, Coimbatore.

**Team:** Aswin L, Chethana S Nair, Devika Janardanan, Liya Susan Reji

**Project website:** https://aswinlaks.github.io/uwsn-trust-aware-vbf-docs/

This repository contains the simulation platform and analysis code of the project. It is built on
[ns-3.41](https://www.nsnam.org/) with the Aqua-Sim Next Generation underwater module (included in `src/aqua-sim-ng`).

## What the project studies

In underwater acoustic sensor networks that use **hop-by-hop vector-based forwarding (HH-VBF)**, relays select themselves,
so a neighbour that stays silent may be behaving correctly. A compromised relay that silently drops packets
(**selective forwarding**) is therefore hard to identify. The project measures how well **passive neighbours**, which
only overhear traffic, can attribute such dropping, using simulator ground truth.

**Question:** *Using only what passive neighbours record themselves, without any extra transmission, how accurately can
selective-forwarding insiders be identified in an HH-VBF network, and can a multi-observer method do so better than
published underwater trust models, also when some observers lie?*

The project's answer is **Clear-Channel Median Fusion (CCMF)**: each observer counts a neighbour's silences only when its
own receiver was clear, the evidence of all observers of a node is fused with medians, observers that disagree with the
consensus are set aside, and a silence is re-examined when most other observers of the same packet heard the forward.
Its final version, **CCMF v7** (Phase III), also estimates which observers lie, from the contradictions between their
reports, before fusing them, and adds a pooled clear-channel component to the fusion.

## Main results

| Study | Result |
|---|---|
| **CCMF v5–v7** (validations 6–9, Phase III; 9,160 new networks; plans registered on OSF before the runs) | In validation 9 (2,760 networks, 13 conditions including fading channels, channel-aware, clustered and on-off droppers), the final CCMF v7 ranked active droppers better than the best of six adapted published methods in all 33 combinations with lying observers (+0.019 to +0.238 AUC) and was non-inferior in all 13 with truthful observers (margin 0.01). Hardest case: clustered insiders with vouching liars, AUC 0.840 against 0.874 for an oracle that discredits every insider observer. See [analysis/studies/phase3_validations](analysis/studies/phase3_validations/README.md). |
| **CCMF** (validations 4 and 5, 1,670 new networks) | Ranked active droppers significantly better than adapted versions of two published underwater trust models (Signori et al., Donegà et al.) in all 22 prespecified combinations of attack condition and observer behaviour: +0.011 to +0.049 AUC with truthful observers and +0.063 to +0.139 with worst-case lying observers. |
| **Sensitivity of CCMF** (19 other values of its five frozen settings; the 1,670 validation networks scored again) | With any tested shrinkage, consistency cut-off, channel-state window or corroboration minimum, CCMF stayed ahead of the best adapted method in all 22 combinations; coarser strata of the expected silence (6, 3 or 1 instead of 18) lost one, truthful observers in the standard condition (Δ = −0.001), and lowered its AUC by 0.011 on average. |
| **Comparison across settings** (1,200 new networks) | With the classic watchdog added, CCMF had the highest AUC in 11 of 12 settings and the highest detection rate at a matched 5 % false-alarm rate in 11; an insider that drops every packet is invisible to every passive method. |
| **A** (confirmatory, 10 held-out networks) | HH-VBF eligibility rules gave a single observer no meaningful gain over generic pipe geometry: ΔAUC = +0.0019, 95 % interval [−0.0234, +0.0321]; a gain of 0.05 or more is ruled out. |
| **B** (prespecified, 210 fresh networks) | Combining all observers of a node through the median beat the max-pair rule in four of five attack conditions (AUC +0.051 to +0.075); in the standard condition, detection rose from 4.8 % to 52.0 % of active droppers. Inconclusive against an adaptive attacker. Honest scores rise with the number of observers, partly because collisions hide genuine forwards. |
| **C** (prespecified, 160 networks) | Adding collision-state evidence to median fusion gave a small further gain (+0.014 to +0.031 AUC); median fusion alone was not shown to outperform an adapted channel-aware comparator. |

All results come from simulation. Studies A–C: [project/RESULTS.md](project/RESULTS.md) and the
[project website](https://aswinlaks.github.io/uwsn-trust-aware-vbf-docs/); CCMF v1–v4: [analysis/studies/ccmf_method](analysis/studies/ccmf_method/README.md);
CCMF v5–v7: [analysis/studies/phase3_validations](analysis/studies/phase3_validations/README.md).

## Repository structure

| Path | Content |
|---|---|
| `scratch/uwsn-trustq-attack.cc` | project scenario: 100 nodes, HH-VBF routing, selective-forwarding insiders, meandering-current mobility |
| `src/aqua-sim-ng/` | Aqua-Sim-NG module, including the project's `AquaSimTrustQVBF` routing used in HH-VBF mode and the physical layer's channel-state logging and noise options |
| `analysis/runargs.sh` | wrapper used to run every simulation |
| `analysis/stageE/` | passive observer (`e1/observer.py`, `e1/geom.py`) and early-stage evaluation code |
| `analysis/studies/` | analysis code of Studies A, B and C and of CCMF (development, validations 1–9, sensitivity analysis, comparison across settings), copied as run (see its README) |
| `analysis/tools/` | live demonstration, one-command pipeline (`demo/run_pipeline.sh`; see `demo/HOW_TO_RUN.md`), live dashboard, simulation video and figure scripts |
| `analysis/runtime/` | what the demonstration, the pipeline and the dashboard read at run time: the method code, the frozen values and the clean calibration networks (see its README) |
| `setup.sh` | one-time setup of a checkout: Python packages and the simulator build |
| `archive/early_experiments/` | the first experiments' scripts and result files (September 2026), kept as they were |
| `project/` | installation guide, reproduction steps, results and limitations |
| `README_NS3.md` | the original ns-3 README |

## Quick start

Ubuntu 22.04 (native or WSL2) with `build-essential`, `cmake`, `python3`, `python3-pip` and `git`; see
[project/INSTALL.md](project/INSTALL.md) for the details.

```
git clone https://github.com/Aswinlaks/uwsn.git
cd uwsn
./setup.sh                                   # once: Python packages and the simulator build (about 15-30 minutes)
analysis/tools/demo/run_pipeline.sh          # the whole project: 12 fresh networks, results and graphs (about 1.5 min)
```

The pipeline simulates fresh networks with ns-3, lets every passive observer record what it overheard, scores every
node with CCMF v7 and the six adapted published methods of validation 9 (with that validation's frozen code and
values), then reveals the ground truth and writes the run's results and graphs to `analysis/tools/demo/results/`. The quick demo (`analysis/tools/demo/run_demo.sh`), the live
dashboard (`analysis/tools/demo/live/start_dashboard.sh`) and all the options are described in
[analysis/tools/demo/HOW_TO_RUN.md](analysis/tools/demo/HOW_TO_RUN.md); in VS Code, open `analysis/tools/demo` and use
**Terminal > Run Task**.

One simulation on its own:

```
mkdir -p out/run_41
./ns3 run "uwsn-trustq-attack --tag=v1 --run=41 --routing=trustq --priorityScale=0 --attackerFraction=0.2 --dropProbability=0.75" --cwd=out/run_41
```

## What is not in this repository

Raw simulation traces, ground truth, the opportunity tables and per-node score files of the evaluations, the research
paper and the project report are not published here (the dashboard shows the paper's figures). The demonstration, the
pipeline and the dashboard do not need them: they simulate their own networks and use the frozen code and values, the
locked validation results and the clean calibration networks in `analysis/runtime/`.

## Licence

ns-3 is distributed under the GNU GPL version 2 (see `LICENSE`). The Aqua-Sim-NG module keeps its own upstream terms.
