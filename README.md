# Multi-Observer Passive Attribution of Selective Forwarding Attacks in HH-VBF-Based Underwater Acoustic Sensor Networks

Final-year project 23CSE498 · Group 103 · Department of Computer Science and Engineering, Amrita Vishwa Vidyapeetham, Coimbatore.

**Team:** Aswin L, Chethana S Nair, Devika Janardanan, Liya Susan Reji

**Project website:** https://aswinlaks.github.io/uwsn-trust-aware-vbf-docs/

This repository contains the simulation platform and analysis code of the project. It is built on
[ns-3.41](https://www.nsnam.org/) with the Aqua-Sim Next Generation underwater module (included as a git submodule).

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

## Main results

| Study | Result |
|---|---|
| **CCMF** (validations 4 and 5, 1,670 new networks) | Ranked active droppers significantly better than adapted versions of two published underwater trust models (Signori et al., Donegà et al.) in all 22 prespecified combinations of attack condition and observer behaviour: +0.011 to +0.049 AUC with truthful observers and +0.063 to +0.139 with worst-case lying observers. |
| **Sensitivity of CCMF** (19 other values of its five frozen settings; the 1,670 validation networks scored again) | With any tested shrinkage, consistency cut-off, channel-state window or corroboration minimum, CCMF stayed ahead of the best adapted method in all 22 combinations; coarser strata of the expected silence (6, 3 or 1 instead of 18) lost one, truthful observers in the standard condition (Δ = −0.001), and lowered its AUC by 0.011 on average. |
| **Comparison across settings** (1,200 new networks) | With the classic watchdog added, CCMF had the highest AUC in 11 of 12 settings and the highest detection rate at a matched 5 % false-alarm rate in 11; an insider that drops every packet is invisible to every passive method. |
| **A** (confirmatory, 10 held-out networks) | HH-VBF eligibility rules gave a single observer no meaningful gain over generic pipe geometry: ΔAUC = +0.0019, 95 % interval [−0.0234, +0.0321]; a gain of 0.05 or more is ruled out. |
| **B** (prespecified, 210 fresh networks) | Combining all observers of a node through the median beat the max-pair rule in four of five attack conditions (AUC +0.051 to +0.075); in the standard condition, detection rose from 4.8 % to 52.0 % of active droppers. Inconclusive against an adaptive attacker. Honest scores rise with the number of observers, partly because collisions hide genuine forwards. |
| **C** (prespecified, 160 networks) | Adding collision-state evidence to median fusion gave a small further gain (+0.014 to +0.031 AUC); median fusion alone was not shown to outperform an adapted channel-aware comparator. |

All results come from simulation. Studies A–C: [project/RESULTS.md](project/RESULTS.md) and the
[project website](https://aswinlaks.github.io/uwsn-trust-aware-vbf-docs/); CCMF: [analysis/studies/ccmf_method](analysis/studies/ccmf_method/README.md).

## Repository structure

| Path | Content |
|---|---|
| `scratch/uwsn-trustq-attack.cc` | project scenario: 100 nodes, HH-VBF routing, selective-forwarding insiders, meandering-current mobility |
| `src/aqua-sim-ng/` | Aqua-Sim-NG module (git submodule), including the project's `AquaSimTrustQVBF` routing used in HH-VBF mode |
| `analysis/runargs.sh` | wrapper used to run every simulation |
| `analysis/stageE/` | passive observer (`e1/observer.py`, `e1/geom.py`) and early-stage evaluation code |
| `analysis/studies/` | analysis code of Studies A, B and C and of CCMF (development, validations, sensitivity analysis, comparison across settings), copied as run (see its README) |
| `analysis/tools/` | live demonstration, one-command pipeline (`demo/run_pipeline.sh`; see `demo/HOW_TO_RUN.md`), simulation video and figure scripts |
| `project/` | installation guide, reproduction steps, results and limitations |
| `README_NS3.md` | the original ns-3 README |

## Quick start

See [project/INSTALL.md](project/INSTALL.md) for the full installation guide.

```
git clone --recurse-submodules https://github.com/chethana100/uwsn.git
cd uwsn
./ns3 configure --enable-examples --enable-tests
./ns3 build
mkdir -p out/run_41
./ns3 run "uwsn-trustq-attack --tag=v1 --run=41 --routing=trustq --priorityScale=0 --attackerFraction=0.2 --dropProbability=0.75" --cwd=out/run_41
```

This runs one network of the standard attack condition and writes its trace, metadata and logs into `out/run_41`.

## What is not in this repository

Ground truth and labels, raw simulation traces, the emulated opportunity tables, the research paper and the project
report are not published here.

## Licence

ns-3 is distributed under the GNU GPL version 2 (see `LICENSE`). The Aqua-Sim-NG module keeps its own upstream terms.
