# Tier 5 (Phase III): CCMF v6, one latent class per node for both of its roles, and droppers that switch on and off

Written 2026-11-25, after development on development networks only and before any Tier 5 commissioning or validation
network has been simulated.
- It is bound by MANIFEST_TIER5_FREEZE.md5 to the code, the simulator binary, the frozen observer emulator and the
  frozen values.
- It is registered on OSF before the run. If the registration is not possible, the record says so and the manifest's
  timestamp stands alone.
- The evaluation runs once.

## Questions
- Q1 With lying observers (worst-case, camouflaged, vouching), does CCMF v6 rank active droppers better than the best
  of six adapted published methods? The conditions are those of Tier 4, plus droppers that switch on and off.
- Q2 With truthful observers, is CCMF v6 at least as good as the best of the six (non-inferiority, margin 0.01)?
- Q3 With vouching observers, does v6 rank droppers better than v5? v5 did not win four of the ten vouching cells
  in Tier 4, including the stated limitation of clustered colluders.
- Q4 (secondary and descriptive):
  - v6 against v5 in the other cells;
  - the compact reporting mode;
  - robustness when the joint-class assumption is broken: only half of the insiders lie, or the liars are not
    insiders;
  - how accurately observers are discredited;
  - reporting bytes.

## What CCMF v6 changes in v5 (code/ccmf_v6.py, code/m1_model.py)
Only the credibility step changes, that is, which observers are discredited. The scoring is v5's: v4 exactly as
validated, with the discredited observers removed from every step, and the neutral value 0 for known nodes left
without evidence.

Development finding behind it:
- v5 gives a lying observer one claim rate, whatever the node it reports on.
- A vouching insider lies only about fellow insiders and tells the truth about everyone else, so it produces few
  contradictions. In Tier 4, v5 discredited only 3.7 of about 14.2 vouchers per network.
- On the development networks, discrediting every insider observer (an oracle) would raise vouching AUC_all from 0.350
  to 0.827 with clustered colluders, and from 0.881 to 0.912 on S75.

1. **Events and claims.** As in v5, an observer's claim about node x's opportunity to forward packet (s, p), heard
   from upstream u, is MATCH or a clear-channel SILENT (no undecodable arrival within 8 s). It keeps one claim per
   observer and event. The full mode reads every event (every record is reported anyway). The compact mode reads the
   fixed hash-selected 10% audit.
2. **One latent class per node, for both of its roles.** This follows Dawid and Skene (1979): each source's error
   rates are estimated jointly with the truth.
   - Every node is honest or an insider (prior share pi).
   - Node x forwards on an event with probability r_honest or r_insider, where r_insider <= r_honest - 0.05. The
     insider class is the one that drops.
   - An honest observer claims MATCH with probability 1 - miss if x forwarded, and 1e-4 if it did not. The miss
     rate comes from the channel's commissioning networks, as in v5.
   - An insider observer claims MATCH with probabilities that depend on whether x forwarded and on x's class: four
     estimated rates. This lets a voucher be truthful about honest nodes while lying about insiders.
3. **Fit.** Exact single-flip local search over the labels, on the likelihood with each event's truth summed out. The
   rates are re-estimated by EM between sweeps, and the insider share is capped at 0.4.
   - Starts:
     - all honest;
     - the relays drawing the most clear SILENT claims;
     - per-observer error rates from pairwise disagreements, by weighted least squares (Rezvani et al. 2015);
     - the relays whose events are most often contested;
     - three starts from the two sides of the contested events;
     - v5's own labels (before its gate);
     - the labels of v5's directional model.
   - The highest likelihood wins, so the fit cannot end below the likelihood of v5's own labelling.
4. **Gate, confidence and decision.**
   - The fit is compared with the same model without lying, in which insider claims are tied to the honest rates.
     The gate is 2 x the largest gain over the channel's commissioning networks, derived separately for the full and
     the compact mode.
   - Labelled set = observers labelled insider whose own claims favour the insider model (expected log-likelihood
     ratio > 3).
   - Confidence: the margin is the best fit's log-likelihood minus that of the best fit whose labelled set is
     substantially different (Jaccard similarity < 0.5).
   - v6 discredits its labelled set only if the gate is passed AND the margin is at least AMBIG. Otherwise v6 keeps
     v5's own decision, so v6 equals v5 exactly (check K7).
   - Reason (development): with many colluders, two opposite labellings can explain the claims almost equally well.
     The most extreme case had 22 honest observers labelled, with a margin of 3.0. The data cannot then say which side
     lies.
5. **Fixed now:**
   - drop gap 0.05;
   - honest false MATCH 1e-4;
   - insider-share cap 0.4;
   - log-likelihood-ratio threshold 3;
   - gate factor 2;
   - AMBIG 20 (full mode) and 5 (compact mode), with Jaccard 0.5;
   - audit 10%;
   - clear-channel window 8 s.

   AMBIG was chosen on the development networks. In full mode, the wrong fits had margins 3.0 and 16.3, and 99.7% of
   the correct fits had margins of at least 20. In compact mode the wrong fits had margins 1.3-20.4, and 1% of the
   correct fits had margins below 5.1. v4's values, v5's values and the comparators' values are derived as in Tier 4.

## Comparators
The six adapted methods of Tier 4, unchanged (Signori n1 and n2, Donega, Watchdog, ATEM, Almutairi), all with the
same lied rows. CCMF v4 and v5 are scored as validated.

## Development (development networks only)
Networks: Tier 4's development sets (parts A and B of the method development, the Tier 2 development networks, and
validation 4's noisy networks; 230 networks), and Tier 5 development seeds 3741-3771 (the simulator determinism check,
and 30 on-off networks).
- Records: phase3_m1_dev_2026-11-25/ (ceiling; m1_dev runs 1 and 2; robustness; m1_amb_dev for the confidence rule;
  m1_final_dev_table) and dev/ (determinism, on-off scores, code test).
- Lessons recorded:
  - without v5's labels among the starts, the search sometimes mislabelled many worst-case liars, although the true
    labelling scores far higher (m1_dev run 1, kept);
  - the code test found the near-tie that led to the confidence rule (AF30 seed 281).

Development estimates of the final v6: v6 (full mode) - best adapted method, worse placement
(m1_final_dev_table.py):

| Condition | T | W | K | V | V: v6 - v5 |
|---|---|---|---|---|---|
| S75 | +0.002 | +0.087 | +0.014 | +0.032 | +0.025 |
| S30 | +0.042 | +0.146 | +0.089 | +0.080 | +0.041 |
| ENV | +0.028 | +0.162 | +0.104 | +0.083 | +0.052 |
| V06 | +0.016 | +0.089 | +0.035 | +0.050 | +0.011 |
| AF30 | +0.010 | +0.165 | +0.036 | +0.060 | +0.038 |
| CAD75 | +0.029 | +0.135 | +0.072 | +0.054 | +0.016 |
| CLU75 | +0.018 | +0.319 | +0.014 | +0.178 | +0.405 |
| NOISE_S75 / NOISE_S30 | +0.004 / +0.025 | | | | |
| PHYS13_S75 | +0.007 | +0.076 | +0.049 | +0.026 | +0.044 |
| PHYS13_S30 | +0.051 | +0.178 | +0.138 | +0.123 | +0.053 |
| PHYS8_S75 | +0.002 | +0.182 | +0.047 | +0.073 | +0.031 |
| OO75 (30 networks) | +0.050 | +0.170 | +0.100 | +0.074 | +0.027 |

- v6 was above the best adapted method in 46 of 46 development cells, and at least equal to v5 in 46 of 46: v6 - v5
  ranged from 0.000 to +0.405, and was 0 in the truthful cells.
- Compact v6 was above the best adapted method in 39 of 46. The exceptions are mainly the truthful cells, as with v5's
  compact mode.
- Code test (dev/code_test.log): the scoring and statistics path on 45 development networks; K3, K4, K6 and K7 held.
- Dry run (dev/dryrun.log, dev/dryrun/): the whole path, run -> evaluate -> report, on Tier 5 development seeds
  3772-3775 (2 networks per condition and per commissioning channel). No problems, and every check held (K5 skipped:
  no manifest yet). Its numbers are not results.
- Robustness of the final v6 (full mode, standard channel, 7 conditions; m1_robust_v6): two cases were tested, half
  of the insiders lying, and 15% of the honest observers lying with the insiders truthful. v6 beat the best adapted
  method in 28 of 28 cells. v6 - v5 ranged from -0.005 to +0.133 (half-lying vouchers in clusters).
- Expected limitation: V CLU75 stays below the oracle (development 0.755 against 0.827). Inside a cluster, the only
  independent witnesses are the honest observers at its edge.

## Simulator, conditions, networks and seeds (PHASE3_SEED_REGISTRY_TIER5_ADDENDUM.md)
- Simulator: simcopy5 = simcopy3 + AttackMode 4 (patch_onoff.py), off by default.
- AttackMode 4: an insider drops, with its drop probability, only during its ON phases, which last OnOffDuty x
  OnOffPeriod (0.5 x 600 s). Its phase is fixed by the golden-ratio spacing of its address, and no random number is
  drawn.
- Determinism (dev_determinism.log): development seed 3741 with default options and with AttackMode 3 gave identical
  files in simcopy3 and simcopy5. The trace was compared with the three never-set VBHeader fields masked, as in
  Tier 2.

| Condition | Channel | Attack | Lying models | Networks (seeds) |
|---|---|---|---|---|
| S75, S30, ENV, V06, AF30 | standard | as in Tier 4 | T, W, K, V | 200 each (3841-4040) |
| NOISE_S75, NOISE_S30 | noisy (miss 0.07, CRC 0.07) | as in Tier 4 | T | 200 each (3841-4040) |
| PHYS13_S75, PHYS13_S30, PHYS8_S75 | fading (13 dB, 8 dB) | as in Tier 4 | T, W, K, V | 200 each (3841-4040) |
| CAD75 | standard | channel-aware dropper (mode 3) | T, W, K, V | 200 (3841-4040) |
| CLU75 | standard | clustered insiders | T, W, K, V | 200 (3841-4040) |
| OO75 | standard | on-off dropper (mode 4), drop probability 0.75 while ON | T, W, K, V | 200 (3841-4040) |
| STD_CL, NOISE_CL, PHYS13_CL, PHYS8_CL | each channel | none (commissioning) | T | 40 each (3801-3840) |

T truthful; W worst-case; K camouflaged; V vouching. Each method faces the worse of the two placements (_G, _B) of
each lying model, as in Tier 4.

## Primary tests (Holm; familywise level 0.025 in each family)
Network-cluster percentile bootstrap: B = 10,000, seed 20261126, one set of draws per condition (conditions in the
order of the table above). The best adapted method is recomputed in every replicate.
- **Family A** (46 cells): Delta = AUC_all(v6, full mode) - AUC_all(best of the six adapted methods).
  - 33 lying cells (W, K, V x the 11 attack conditions with lying): superiority,
    p = (1 + #{Delta* <= 0}) / (B + 1).
  - 13 truthful cells: non-inferiority with margin 0.01, p = (1 + #{Delta* <= -0.01}) / (B + 1).
- **Family B** (11 cells): Delta = AUC_all(v6) - AUC_all(v5) in the 11 vouching cells: superiority.

## Secondary and descriptive results (no claim beyond their own family)
- v6 against v5 in the other 35 cells: non-inferiority with margin 0.01 (Holm 0.025).
- Compact v6 against the best adapted method: family A repeated (own Holm family).
- Superiority p-values of the 13 truthful family-A cells (reported, not tested).
- Robustness, descriptive (S75, AF30, CLU75): half-lying insiders and outsider liars, for the worst-case and vouching
  models. Compared: the six adapted methods, v5, v6 and the oracle.
- Credibility: discredited liars and discredited honest observers per network (v5, v6, compact v6).
- Detection and honest false alarms at each method's threshold (nearest-rank 95th percentile on the channel's
  commissioning networks); delivery, drops and forwards; reporting bytes (Tier 1's encodings).
  - The energy share of reporting follows from the bytes by E1's model (phase3_e1_energy_2026-11-25). v6 compact sends
    the same bytes as v5 compact.

## Wording fixed now
- Supported lying cell (family A): "with <lying model> observers on <condition>, CCMF v6 ranked active droppers
  significantly better than the best of six adapted published methods (Delta [95% interval])".
- Supported truthful cell: "with truthful observers on <condition>, CCMF v6 was non-inferior to the best adapted method
  (Delta [95% interval])".
- Supported family-B cell: "with vouching observers on <condition>, CCMF v6 ranked active droppers significantly
  better than CCMF v5 (Delta [95% interval])".
- Unsupported cells are reported with their estimate and interval, and no claim is made for them. V CLU75 is reported
  against the oracle whatever the result.

## Integrity checks (all must pass before any result is used)
- K1-K5 as in Tier 4 (K5 on MANIFEST_TIER5_FREEZE.md5).
- K6: in every truthful network, v5 with nobody discredited equals v4 on every node v4 scores, and gives 0 to the other
  known nodes.
- K7: wherever v6 is not confident (gate not passed, or margin below AMBIG), its discredited set and its scores equal
  v5's exactly.
If a check fails, the evaluation stops without results and the failure is recorded.

## Storage
As in Tier 4:
- the files over 100 kB are gzip-compressed, with md5s recorded;
- the raw mobility trace is deleted after emulation, with the md5 of its compressed file recorded;
- the observer table is gzip-compressed after extraction.
Windows C: must keep at least 15 GB free, and no other analysis runs during the simulations (about 2,760 networks,
about 12 GB).

## Run order and outputs
- Run order: `ft5_val.py run` -> `ft5_val.py evaluate` -> `ft5_val.py report`.
- Outputs: val/out/tier5_results.json, val/out/tier5_scores.pkl, tier5_report.txt, TIER5_RECORD.md (execution
  record) and MANIFEST_TIER5_OUTPUTS.md5.
