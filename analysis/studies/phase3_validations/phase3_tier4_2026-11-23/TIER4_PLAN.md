# Tier 4 (Phase III): CCMF v5, observer credibility from contradictions, against six adapted published methods

Written 2026-11-23, after development on existing networks only and before any Tier 4 commissioning or validation
network has been simulated. Bound with the code, the simulator binary, the frozen observer emulator and the frozen
values by MANIFEST_TIER4_FREEZE.md5, and registered on OSF before the run (if the registration is not possible, the
record says so and the manifest's timestamp stands alone). The evaluation runs once.

## Questions
- Q1 With lying observers (worst-case, camouflaged, vouching), does CCMF v5 rank active droppers better than the best
  of six adapted published methods, on the standard, noisy and fading channels, against the channel-aware dropper and
  with clustered colluders?
- Q2 With truthful observers, is CCMF v5 at least as good as the best of the six (non-inferiority, margin 0.01)?
- Q3 (secondary) How much does v5 gain over the validated v4, and what does the compact reporting mode cost in
  accuracy and save in reporting bytes?
- Q4 (descriptive) How accurately does the credibility step separate lying from honest observers?

## What CCMF v5 adds to the validated v4 (code/ccmf_v5.py, code/ft4_cred.py)
Development finding behind it: on audited opportunities, two honest observers whose own channel was clear (no
undecodable arrival within 8 s, v4's rule) almost never disagree about whether a node forwarded a packet. On the
development networks the honest disagreement rate was 0.0005 on the standard channel, 0.06 and 0.11 on the fading
channels and 0.07 on the noisy channel, while lying observers disagreed with honest ones on 0.79 (worst-case), 0.30
(camouflaged) and 0.17 (vouching) of shared opportunities.
1. Audit: every observer reports its claims (MATCH or SILENT, with its channel state) for the packets of a fixed
   hash-selected 10% of all packets (the same packets for every observer).
2. Contradiction counts: for each pair of observers, the audited opportunities they share with a MATCH or a
   clear-channel SILENT claim each, and how many of them they contradict on.
3. Credibility: a two-class model (honest, liar); honest-honest pairs contradict at the channel's honest rate eps,
   honest-liar pairs at rho, liar-liar pairs at lam (rho and lam estimated), liar share at most 0.4. Labels are found
   by single-flip local search on the exact likelihood from several starts (excess contradictions, conflict ratio,
   all honest, and a directional truth model in which an honest observer can miss a transmission at the channel's
   miss rate but never hears one that did not happen). Observers labelled liar are discredited only if the fit
   gains more than the channel's gate over the all-honest model.
4. Scoring: v4 exactly as validated, with the discredited observers' reports removed from every step (pair
   evidence, consistency filter, corroboration sources, fusion). A node that appears in at least one observer's
   rows but keeps no admissible evidence scores the neutral value 0 (a typical clean node). With nobody
   discredited, v5 equals v4 except for that neutral rule (check K6).
Values fixed by rules now and derived on each channel's 40 commissioning networks: eps (pooled contradiction rate of
all observer pairs, all opportunities), the honest miss rate, and the gate (2 x the largest fit gain over the
commissioning networks). Audit share 10%, clear-channel window 8 s, liar share cap 0.4 and gate factor 2 are fixed.
On the standard and noisy channels the v4 values are the frozen E1 values of validation 4; on the fading channels
they are commissioned by Tier 2's rules (q per stratum, lambda, both robust-z references, tau, threshold).
Two reporting modes: full (every opportunity reported, as v4; primary) and compact (per-pair counts plus the audit;
corroboration on audited packets only; secondary).

## Comparators (all with the same lied rows; higher score = more suspicious)
- Signori et al. (2022), two variants (n1, n2), and Donega et al. (2026), as validated (fsens.comp_nodes).
- Watchdog (Marti et al. 2000), as adapted in the comparison across settings (pooled failure rate).
- ATEM, Liu et al., Sensors 24 (2024) 2880 (code/ft4_comp.py): subjective-logic communication trust on clear-channel
  opportunities (data and energy trust are not exercised by a dropper and are taken as full), recommendations
  weighted by the recommender's own trust, fuzzy-closeness filter (theta = 95th percentile of the deviations on the
  channel's commissioning networks) and inverse-deviation weights; score 1 - indirect trust.
- Almutairi, Carpent and Furnell, Future Internet 16 (2024) 346 (code/ft4_comp.py): the same direct trust, MAD
  outlier test plus deviation test (dh = 0.1), belief weighting by the recommender's trust, violations and the
  exponential penalty (vh = 2); score 1 - indirect trust.
Every choice the two new papers leave open is marked [choice] in the code. Their equations were checked on toy inputs
(ft4_comp.py selftest).

## Simulator, conditions, networks and seeds (PHASE3_SEED_REGISTRY_TIER4_ADDENDUM.md)
Simulator: simcopy3 as left by Tier 3 (every addition off by default). Re-simulations of three Tier 2 development
networks (CAD75, CLU75, PHYS13_S75, seed 1401) and two validation-4 networks (S75 631, NOISE_S75 731) reproduced
their stored observer tables byte for byte (dev/determinism.log, dev/determinism2.log).

| Condition | Channel | Attack | Lying models | Networks (seeds) |
|---|---|---|---|---|
| S75, S30, ENV, V06, AF30 | standard | as validation 4 | T, W, K, V | 200 each (3501-3700) |
| NOISE_S75, NOISE_S30 | noisy (miss 0.07, CRC 0.07) | as validation 4 | T | 200 each (3501-3700) |
| PHYS13_S75, PHYS13_S30, PHYS8_S75 | fading (13 dB, 8 dB) | as Tier 2 | T, W, K, V | 200 each (3501-3700) |
| CAD75 | standard | channel-aware dropper (mode 3) | T, W, K, V | 200 (3501-3700) |
| CLU75 | standard | clustered insiders | T, W, K, V | 200 (3501-3700) |
| STD_CL, NOISE_CL, PHYS13_CL, PHYS8_CL | each channel | none (commissioning) | T | 40 each (3701-3740) |

T truthful; W worst-case (worst_G, worst_B); K camouflaged (camo_G, camo_B); V vouching (vouch_G, vouch_B). As in
validations 4-5 and Tier 2, each method faces the worse of the two placements of each lying model.

## Development (existing networks only; one Tier 4 development seed, 3401, was simulated to test the run path)
Networks: parts A and B of the method development (300), the Tier 2 development networks (70), validation 4's
noisy networks (270) and E1. Candidates tried and dropped because they did not help on these networks: a
busy-channel excess-silence component (lower in every cell), suppression classes, a witness test, iterative peeling,
mean / trimmed / upper-quartile / Hodges-Lehmann fusion, an accuser-share component and clipping of implausible
praise. A mean-field fit of the credibility model sometimes converged to a wrong labelling; the exact local search
fixed it. Development estimates (worse placement), v5 - best adapted method:

| Cell | Est. | Cell | Est. | Cell | Est. |
|---|---|---|---|---|---|
| T S75 | +0.002 | W S75 | +0.086 | K S75 | +0.014 |
| V S75 | +0.007 | T S30 | +0.042 | W S30 | +0.145 |
| K S30 | +0.084 | V S30 | +0.039 | T ENV | +0.028 |
| W ENV | +0.156 | K ENV | +0.094 | V ENV | +0.031 |
| T V06 | +0.016 | W V06 | +0.089 | K V06 | +0.034 |
| V V06 | +0.038 | T AF30 | +0.010 | W AF30 | +0.148 |
| K AF30 | +0.028 | V AF30 | +0.022 | T NOISE_S75 | +0.004 |
| T NOISE_S30 | +0.025 | T PHYS13_S75 | +0.007 | W PHYS13_S75 | +0.076 |
| K PHYS13_S75 | +0.038 | V PHYS13_S75 | -0.017 | T PHYS13_S30 | +0.051 |
| W PHYS13_S30 | +0.170 | K PHYS13_S30 | +0.117 | V PHYS13_S30 | +0.070 |
| T PHYS8_S75 | +0.002 | W PHYS8_S75 | +0.134 | K PHYS8_S75 | +0.031 |
| V PHYS8_S75 | +0.042 | T CAD75 | +0.029 | W CAD75 | +0.130 |
| K CAD75 | +0.066 | V CAD75 | +0.038 | T CLU75 | +0.018 |
| W CLU75 | +0.270 | K CLU75 | +0.008 | V CLU75 | -0.227 |

Known limitation, expected to remain: colluders that are a local majority and only vouch for each other (V CLU75).
Their lies are confined to the insiders they cover, where honest observers are outnumbered.

## Primary tests (one Holm family of 42, familywise level 0.025)
Delta = AUC_all(CCMF v5, full mode) - AUC_all(best of the six adapted methods); the best method is recomputed in
every bootstrap replicate. Network-cluster percentile bootstrap: B = 10,000, seed 20261124, one set of draws per
condition (conditions in the order of the table above).
- 30 lying cells (W, K, V x the 10 attack conditions with lying): superiority, p = (1 + #{Delta* <= 0}) / (B + 1).
- 12 truthful cells: non-inferiority with margin 0.01, p = (1 + #{Delta* <= -0.01}) / (B + 1).

## Secondary and descriptive results (no claim beyond their own family)
- v5 against v4 in every cell: superiority in the lying cells, non-inferiority (0.01) in the truthful cells; one Holm
  family of 42 at 0.025.
- Compact v5 against the best adapted method: the primary tests repeated (own Holm family of 42).
- Superiority p-values of the 12 truthful primary cells (reported, not tested).
- Reporting bytes per network (Tier 1's encodings): full records, per-pair counts (what the comparators need) and
  compact (counts + audit).
- Credibility: discredited liars and discredited honest observers per network, by condition and lying model.
- Detection and honest false alarms at each method's threshold (nearest-rank 95th percentile of its scores on the
  channel's commissioning networks); delivery, drops and forwards per network.

## Wording fixed now
- Supported lying cell: "with <lying model> observers on <condition>, CCMF v5 ranked active droppers significantly
  better than the best of six adapted published methods (Delta [95% interval])".
- Supported truthful cell: "with truthful observers on <condition>, CCMF v5 was non-inferior to the best adapted
  method (Delta [95% interval])".
- Unsupported cells are reported with their estimate and interval; no claim is made for them. V CLU75 is reported as
  the limitation it is whatever the result.

## Integrity checks (all must pass before any result is used)
- K1: every simulation finished (exit 0 and the end-of-simulation markers, checked before emulation).
- K2: on the fading-channel commissioning networks, the observed fading fates differ from the model's probabilities
  by at most 0.01 in every 200 m distance bin.
- K3: in every network, the stored BAD flags equal dt <= 8 s under every lying model.
- K4: the pooled AUC used for the bootstrap equals md.auc of the pooled scores (|difference| <= 1e-12).
- K5: every file in MANIFEST_TIER4_FREEZE.md5 is unchanged at the start of the evaluation.
- K6: in every network, v5 with nobody discredited equals v4 on every node v4 scores, and gives 0 to the other known
  nodes (truthful rows).
If a check fails, the evaluation stops without results and the failure is recorded.

## Storage
After a network's observer table and extracted rows are written, its files over 100 kB are gzip-compressed with
their md5s recorded (RAW_MD5_BEFORE_COMPRESSION.md5). The raw mobility trace, which only the emulator reads and which
the seed and the frozen binary reproduce, is then deleted, with the md5 of its compressed file recorded
(DELETED_AFTER_EMULATION.md5). The observer table is gzip-compressed after extraction, its md5 kept next to it.
Nothing else is deleted. Windows C: must keep at least 15 GB free; no other analysis
runs during the simulations.

## Run order and outputs
`ft4_val.py run` -> `ft4_val.py evaluate` -> `ft4_val.py report`. Outputs: val/out/tier4_results.json,
tier4_report.txt, TIER4_RECORD.md (execution record) and MANIFEST_TIER4_OUTPUTS.md5.
