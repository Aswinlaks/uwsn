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

**Problem statement:** *Does HH-VBF-specific eligibility help a passive observer attribute selective forwarding,
compared with generic pipe geometry?*

## Main results

| Study | Result |
|---|---|
| **A** (confirmatory, 10 held-out networks) | HH-VBF eligibility rules gave a single observer no meaningful gain over generic pipe geometry: ΔAUC = +0.0019, 95 % interval [−0.0234, +0.0321]; a gain of 0.05 or more is ruled out. |
| **B** (prespecified, 210 fresh networks) | Combining all observers of a node through the median beat the max-pair rule in four of five attack conditions (AUC +0.051 to +0.075); in the standard condition, detection rose from 4.8 % to 52.0 % of active droppers. Inconclusive against an adaptive attacker. Honest scores rise with the number of observers, partly because collisions hide genuine forwards. |
| **C** (prespecified, 160 networks) | Adding collision-state evidence to median fusion gave a small further gain (+0.014 to +0.031 AUC); median fusion alone was not shown to outperform an adapted channel-aware comparator. |

All results come from one simulated scenario. Details, figures and limitations: [project/RESULTS.md](project/RESULTS.md)
and the [project website](https://aswinlaks.github.io/uwsn-trust-aware-vbf-docs/).

## Repository structure

| Path | Content |
|---|---|
| `scratch/uwsn-trustq-attack.cc` | project scenario: 100 nodes, HH-VBF routing, selective-forwarding insiders, meandering-current mobility |
| `src/aqua-sim-ng/` | Aqua-Sim-NG module (git submodule), including the project's `AquaSimTrustQVBF` routing used in HH-VBF mode |
| `analysis/runargs.sh` | wrapper used to run every simulation |
| `analysis/stageE/` | passive observer (`e1/observer.py`, `e1/geom.py`) and early-stage evaluation code |
| `analysis/studies/` | analysis code of Studies A, B and C, copied as run (see its README) |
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

Ground truth and labels, raw simulation traces, the emulated opportunity tables and the research paper are not
published here.

## Licence

ns-3 is distributed under the GNU GPL version 2 (see `LICENSE`). The Aqua-Sim-NG module keeps its own upstream terms.
