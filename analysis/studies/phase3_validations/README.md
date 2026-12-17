# Phase III: validations 6–9 (CCMF v5, v6 and v7)

This folder holds the Phase III studies of CCMF: the plans, code, simulator changes, records, reports and result files
of validations 6 to 9 and of two related studies (Tiers 1 and 3). The files are **exact copies** of the project
machine's files, in its folder layout under `stageF_dev/`, so each study's manifests can be checked in place. Their
hashes are also listed in [`../ORIGINALS.md5`](../ORIGINALS.md5).

Each study froze its plan, code, simulator binary and frozen values by MD5 hash (`MANIFEST_TIER*_FREEZE.md5`) before any
of its networks was simulated. Validations 6–9 were also registered on the Open Science Framework before their runs
(embargoed until 31 Dec 2027). Each evaluation then ran once.

| Folder | Study | Method tested | Networks (seeds) | Registration | Primary tests supported |
|---|---|---|---|---|---|
| `phase3_tier1_2026-11-22/` | Tier 1: ablation, reporting cost, detection over time and a detectability model, on the networks of validations 4 and 5 | CCMF v4 | no new networks | frozen only | (descriptive) |
| `phase3_tier2_2026-11-22/` (`TIER2_*`) | **Validation 6**: fading channels (PHYS13, PHYS8), channel-aware droppers (CAD75) and clustered insiders (CLU75, descriptive) | CCMF v4, recalibrated per channel | 1,080 (from 1501–1580 and 1601–2400) | osf.io/9xgmy | 7 of 8 |
| `phase3_tier2_2026-11-22/` (`TIER3_*`) | Tier 3: delivery when flagged nodes are avoided | CCMF v4 | 2,000 simulations (2601–3000) | osf.io/9xgmy | 2 of 2 |
| `phase3_tier4_2026-11-23/` | **Validation 7**: twelve conditions, three lying behaviours, six adapted published methods | CCMF v5: observer credibility from contradictions on audited packets | 2,560 (3501–3740) | osf.io/akhwz | 37 of 42 |
| `phase3_tier5_2026-11-25/` | **Validation 8**: as validation 7, plus on-off droppers (OO75) | CCMF v6: joint latent-class credibility model | 2,760 (3801–4040) | osf.io/jyu5q | 45 of 46, and 11 of 11 against v5 |
| `phase3_tier6_2026-11-26/` | **Validation 9**: the 13 conditions of validation 8 | **CCMF v7** (final): stratum-aware credibility and a pooled clear-channel component | 2,760 (4061–4300) | osf.io/wuqbz | 46 of 46, and 45 of 46 non-inferior to v6 |

The six adapted published methods are Signori et al. (two variants), Donegà et al., the watchdog, ATEM and Almutairi et
al. The seeds of every study are in `PHASE3_SEED_REGISTRY.md` and its addenda.

## Validation 9 in short

- CCMF v7 against the best of the six adapted methods, in each of the 46 combinations of condition and observer behaviour:
  - with lying observers (worst-case, camouflaged, vouching), better in all 33 combinations (AUC difference +0.019 to +0.238);
  - with truthful observers, non-inferior (margin 0.01) in all 13 (+0.002 to +0.068).
- Hardest case, clustered insiders with vouching liars: v7 AUC 0.840. An oracle that discredits every insider observer
  reaches 0.874.
- Full record: `phase3_tier6_2026-11-26/TIER6_RECORD.md`. Full report: `tier6_report.txt`.

## Simulator changes

| Change | Validations | Files |
|---|---|---|
| Rayleigh fading channels, channel-aware droppers, clustered insiders (all off by default) | 6 and 7 | `phase3_tier2_2026-11-22/simcopy3/ns-3.41/` |
| On-off droppers (attack mode 4), made by `phase3_tier5_2026-11-25/patch_onoff.py` | 8 and 9 | `phase3_tier5_2026-11-25/simcopy5/ns-3.41/` |

Only the changed source files are included. With every option off, simcopy3 reproduced validation 4's simulator
output byte for byte, apart from three trace-header fields that the routing code never sets. simcopy5 reproduced
simcopy3 in the same way. A readable diff of both steps is in `PHASE3_SIMULATOR_CHANGES.diff`.

## Checking a study's files

```
cd phase3_tier6_2026-11-26 && md5sum -c MANIFEST_TIER6_OUTPUTS.md5
```

Every listed file matches except the per-node score file (`val/out/tier6_scores.pkl`, 56 MB), which is not published.
The freeze manifests list absolute paths on the project machine. Files under `method_dev_2026-10-28`, `bpipe_dev`,
`prospective_validation_2026-10-23` and `ca_comparison_2026-10-23` are in the other study folders of this repository.

## Not included

- simulation outputs, observer tables and ground truth;
- per-node score pickles (`*.pkl`);
- simulator binaries;
- third-party PDFs;
- two development logs of Tier 4 (`dev/determinism*.log`), whose text names a temporary folder of the project machine.

The development folders `phase3_m1_dev_2026-11-25` (CCMF v6) and `phase3_v7_dev_2026-11-26` (CCMF v7) contain only the
files that a freeze manifest lists.

## Running the code

As with the other studies, the code expects the authors' data layout under `~/uwsn-runs/stageF_dev`, so the evaluations
cannot be re-run from this repository alone. The live demonstration does run validation 9's scoring from a checkout. It
uses path-adapted copies of the frozen code in `analysis/runtime/stageF_dev/phase3_*` (see
[`analysis/tools/demo/HOW_TO_RUN.md`](../../tools/demo/HOW_TO_RUN.md)). Python 3.10 with NumPy 1.23.5.
