# Tier 2 (Phase III): CCMF on a physical channel and against smarter attackers

Written 2026-11-22, after the development runs (seeds 1401-1410, 10 networks per candidate condition; development only)
and before any commissioning or validation network has been simulated. Bound with the code, the simulator binary, the
frozen observer emulator and the frozen values by MANIFEST_TIER2_FREEZE.md5, and registered on OSF before the run. The
evaluation runs once.

## Questions
- Q1 Physical channel: does CCMF's advantage over the best adapted published method hold when receptions also fail
  because of distance-dependent fading, so that losses are no longer only collisions?
- Q2 Channel-aware dropper: does it hold when droppers drop only while their own receiver has recently recorded an
  undecodable arrival, which targets CCMF's clear-channel rule?
- Q3 Clustered colluders (descriptive stress test): how do all methods fare when colluding liars are placed in clusters,
  so that they often form a local majority among the observers of a packet?

## Simulator (`simcopy3`)
The noisy-channel copy of validation 4 (`simcopy2`) with three additions, all off by default:
- PHYS: inside the 1000 m reception range, an arrival's instantaneous SNR is its mean SNR times an Exp(1) Rayleigh-fading
  gain. Mean SNR(d) = S_ref + TL(1000 m) - TL(d) dB, with TL(d) = 15 log10 d + a(f) d / 1000 and Thorp's a(f) at 25 kHz.
  Below 5 dB the arrival is not detected (no record); below 10 dB it is detected but not decoded (recorded as
  undecodable). Collisions are handled exactly as before. Two channels: PHYS13 (S_ref = 13 dB) and PHYS8 (8 dB).
- CAD: attack mode 3. A malicious node that wins a packet drops it, with its drop probability, only if its own receiver
  recorded an undecodable arrival that started within the last 8 s.
- CLU: the insiders are two groups, each made of the nodes nearest (at t = 0) to one of two randomly chosen insiders.

Checked in development:
- With every addition off, the copy reproduced stored runs of validation 4 (standard and noisy copies) byte for byte,
  except three header fields (token, ts, range) that the routing code never sets and that the ASCII trace prints from
  uninitialised memory. With them masked, the traces were identical too.
- The fading fates followed the model's probabilities in every 200 m distance bin (largest difference 0.0013).

## Conditions, networks and seeds (see PHASE3_SEED_REGISTRY.md)
| Condition | Channel | Attack | Observers | Networks (seeds) |
|---|---|---|---|---|
| PHYS13_S75 | PHYS13 | 20% insiders, p = 0.75 | truthful; worst-case lying | 200 (1601-1800) |
| PHYS13_S30 | PHYS13 | 20% insiders, p = 0.3 | truthful; worst-case lying | 200 (1601-1800) |
| PHYS8_S75 | PHYS8 | 20% insiders, p = 0.75 | truthful; worst-case lying | 200 (1801-2000) |
| CAD75 | standard (collisions only) | 20% insiders, p = 0.75, attack mode 3 | truthful; worst-case lying | 200 (2001-2200) |
| CLU75 | standard | 20% insiders, p = 0.75, clustered | truthful; worst-case; colluding | 200 (2201-2400) |
| PHYS13_CL, PHYS8_CL | PHYS13, PHYS8 | none (commissioning) | truthful | 40 each (1501-1540, 1541-1580) |

Lying models, the two placements and the worse-placement rule are as in validations 4 and 5.

## Methods (all frozen)
- Comparators: the adapted Signori (both variants) and Donega methods as validated, unchanged. They have no calibrated
  values apart from their flagging thresholds, which are set on the commissioning networks.
- CCMF v4, used in two ways:
  - **Standard channel (CAD75, CLU75):** with every value frozen in validation 4, from E1.
  - **Physical channels (primary):** commissioned for the channel. Every value the frozen procedure derives from clean
    networks (q per stratum, lambda = 5 / mean q, both robust-z references, tau = the 90th percentile of D, and the
    threshold = the nearest-rank 95th percentile) is derived by the same rules on that channel's 40 commissioning
    networks instead of E1. In development this was needed on PHYS8 (frozen-from-E1 AUC 0.695 vs commissioned 0.777,
    truthful) and made little difference on PHYS13.
  - The frozen-from-E1 version on the physical channels is reported as a secondary result.
- Pipeline: simulation -> frozen O1 observer emulator (bpipe_emulate, its md5 check) -> frozen extraction -> frozen
  scoring functions (fsens.v4_nodes, fsens.comp_nodes).

## Primary tests
Delta = AUC_all(CCMF) - AUC_all(best adapted method). The best method is the maximum of the three comparators,
recomputed in every bootstrap replicate. Lying cells use the worse placement for every method.

Network-cluster percentile bootstrap: B = 10,000, seed 20261123, one set of draws per condition. One-sided tests; Holm
over the 8 primary tests at familywise level 0.025.

| Test | Cell | Hypothesis | Development estimate |
|---|---|---|---|
| H1 | PHYS13_S75, truthful | non-inferiority (Delta > -0.01) | +0.004 |
| H2 | PHYS13_S75, worst-case | superiority | +0.07 |
| H3 | PHYS13_S30, truthful | superiority | +0.05 |
| H4 | PHYS13_S30, worst-case | superiority | +0.18 |
| H5 | PHYS8_S75, truthful | superiority | +0.025 |
| H6 | PHYS8_S75, worst-case | superiority | +0.14 |
| H7 | CAD75, truthful | superiority | +0.029 |
| H8 | CAD75, worst-case | superiority | +0.11 |

p (superiority) = (1 + #{Delta* <= 0}) / (B + 1). p (non-inferiority) = (1 + #{Delta* <= -0.01}) / (B + 1).

## Secondary and descriptive results (no test claimed)
- CLU75 (Q3): AUC_all of every method and Delta with its 95% interval, for truthful, worst-case and colluding observers.
  In development CCMF failed under colluding clustered liars (0.35 against Donega's 0.58). This is reported whatever the
  validation shows; it is the known limitation "colluders who form a local majority are not defeated".
- On the physical channels, frozen-from-E1 CCMF against commissioned CCMF.
- Detection and honest false alarms at the thresholds (commissioning thresholds on the physical channels, the frozen E1
  thresholds on the standard channel); clean false alarms on the commissioning networks.
- Per network: drops by insiders, delivery ratio, and data transmissions (from the simulator's [DECISION] log).

## Wording fixed now
- Supported tests: "on <channel/attack>, CCMF ranked active droppers significantly better than the best adapted
  published method (Delta [95% interval])", or "was non-inferior" for H1.
- Unsupported tests are reported with their estimate and interval; no claim is made for them.
- CLU75 is described as a stress test with its numbers, never as a validation of CCMF.

## Integrity checks (all must pass before any result is used)
- K1: every simulation finished (exit 0 and the end-of-simulation marker).
- K2: on the commissioning networks, the observed fading fates (not detected / not decoded) differ from the model's
  probabilities by at most 0.01 in every 200 m distance bin.
- K3: in every network, the stored BAD flags equal dt <= 8 s under every lying model.
- K4: the pooled AUC used for the bootstrap equals md.auc of the pooled scores (|difference| <= 1e-12).
- K5: every file listed in the freeze manifest is unchanged at the start of the evaluation.
If a check fails, the evaluation stops without results and the failure is recorded.

## Storage
After a network's observer table and extracted rows are written, its simulation files over 100 kB are gzip-compressed
(lossless) and their md5s before compression are recorded. Nothing is deleted.

## Outputs
- `val/out/tier2_results.json` and `tier2_report.txt`;
- `TIER2_RECORD.md` (execution record);
- `MANIFEST_TIER2_OUTPUTS.md5`.
