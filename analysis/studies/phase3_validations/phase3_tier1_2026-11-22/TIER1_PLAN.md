# Tier 1 (Phase III): ablation, reporting cost, detection over time and a detectability model of CCMF v4

Written 2026-11-22. None of these four analyses has been run on any network of validations 4 or 5; only the frozen
configuration of CCMF v4 and the three adapted comparators have been scored on them (in the validations and in the
sensitivity analysis). Bound with the code (`code/ft1_*.py`), the imported validated functions, the frozen values and the
data by `MANIFEST_TIER1_FREEZE.md5`. Each part runs once.

All four parts are descriptive. The networks were already used for the confirmatory tests, so no hypothesis test is
claimed and nothing is selected or tuned: CCMF's frozen values and the validated results stay as they are.

## Data (no new simulation)
- Validation 4 (seeds 631-830, 870 networks) and validation 5 (seeds 831-1230, 800 networks):
  - the extracted rows (`method_dev_2026-10-28/out/ext`, `ext_dt`, `ext_sp`);
  - the observer tables (`val4/opps`, `val5/opps`), which give every record's time t0;
  - the per-run files `*_meta.csv` (data packets sent), `*_trust.csv` (the simulator's true drop and forward counts)
    and the trace (`*.tr.gz`, data transmissions).
- The clean calibration networks E1 (seeds 12-21) for every re-derived value, and the commissioning networks
  (NOISE_CL03, seeds 781-800) for the noisy-channel thresholds, as in validation 4.
- The 22 cells of validation 4: truthful observers (T) in S75, S30, ENV, V06, AF30, NOISE_S75 and NOISE_S30; worst-case
  (W), camouflaged (K) and colluding (V) lying in the five standard conditions. S75 and AF30 pool validations 4 and 5
  (500 networks each); the other conditions use validation 4 (100 networks each).
- Lying models, placements and the worse-placement rule are as validated.

## Part A: ablation (same networks, one step changed at a time)
Question: how much does each step of CCMF contribute?

| Variant | Change from v4 (everything else frozen) |
|---|---|
| A0 | none: v4 as frozen |
| A1 no channel state | every opportunity is treated as GOOD (both components, filter and corroboration); q of a stratum = its silence rate over all E1 rows |
| A2 no clear-channel component | the Signori-type pair score only |
| A3 no Signori-type component | the clear-channel component only |
| A4 mean fusion | the mean instead of the median over a node's observers (node values, the node value in D, and the robust-z references) |
| A5 no information weighting | w_i = 1; shrinkage lambda = 5 (a pseudo-count of a = 5 opportunities, the frozen a) |
| A6 no shrinkage | lambda = 0 |
| A7 no consistency filter | no observer is set aside |
| A8 no corroboration | the corroboration step is skipped (the structure of v3) |

Re-derived for every variant by the frozen rules, on E1 only:
- q (A1 only);
- lambda (A1: a / mean q = 5 / mean q; A5: 5; A6: 0; otherwise frozen);
- the robust-z references: median and 1.4826 MAD of the node values of each component over all E1 nodes (A4: node means);
- tau: the 90th percentile of D over all E1 observers;
- the threshold: the nearest-rank 95th percentile of the variant's node scores on E1; for the noisy channel, over all
  nodes of the commissioning networks.

Measures, per variant and cell (W, K and V at the worse placement):
- AUC_all;
- Delta_v = AUC(variant) - AUC(A0), with a 95% network-cluster bootstrap interval;
- delta = AUC(variant) - AUC(best comparator), with its interval. The best comparator is the maximum of g_CA_n1_k1 and
  g_CA_n2_k1 (Signori et al.) and DONEGA_n1 (Donega et al.), recomputed in every replicate.
- Bootstrap: B = 10,000, resampling networks within each condition, seed 20261122. One set of draws per condition,
  shared by all variants and methods.
- Secondary (truthful observers): detection of active droppers and honest false alarms at the variant's own
  thresholds; false alarms on the clean networks (CL03, CL06; NOISE_CL03 seeds 731-780).

Summaries fixed now, per variant:
- the number of the 22 cells in which A0's AUC is above the variant's;
- the number in which the interval of Delta_v lies below zero;
- the mean of Delta_v over the 22 cells, and the largest loss with its cell;
- the number of cells in which the variant is still above the best comparator.

Wording fixed now:
- "Removing <step> lowered CCMF's AUC_all in k of the 22 combinations (mean change m; largest loss l in <cell>)".
- A step whose removal changes no cell's AUC by more than 0.005 is reported as having "contributed little on these
  networks". Every variant is reported.

## Part B: reporting cost
Question: how much must the observers send to the fusion point, compared with the data traffic, and how much do the
parts of CCMF need?

Per network (truthful records of every V4 and V5 network), counted from the extracted rows:
- the scored records (MATCH or SILENT) and the OTHER-UP records;
- the observers that report;
- the observer-candidate pairs, and the non-zero (stratum, channel state) cells of each pair.

Report sizes under fixed encodings (node identifiers 1 byte, packet sequence number 2 bytes, counts 2 bytes):
- R_full (every record; what v4 and its corroboration step read): 6 bytes per record (candidate, source, sequence
  number, upstream node, outcome and state), plus 3 bytes per reporting observer.
- R_count (per-pair counts; enough for both components, the consistency filter and the fusion, that is everything except
  corroboration, and for the adapted comparators): per pair, 2 bytes of header plus 5 bytes per non-zero
  (stratum, state) cell (cell 1 byte, opportunities 2 bytes, silences 2 bytes), plus 3 bytes per reporting observer.

Denominators:
- the data packets sent (`app_packets_sent`);
- the data bytes transmitted: the PHY transmissions in the trace times the 80-byte packet size.

Summaries fixed now, per condition: median, 10th and 90th percentile, over networks, of
- R_full and R_count in bytes;
- the bytes per data packet sent;
- the ratio to the data bytes transmitted.

## Part C: detection over time
Question: how soon are the droppers ranked and flagged?

- For T = 300, 600, ..., 3000 s, keep only the records decided by time T (t0 + 8 s <= T): the scored rows and the
  OTHER-UP records that corroboration reads.
- Record times come from the observer tables. The rows of each table, with OTHER-UP rows skipped, must be the extracted
  rows (check C5).
- v4 and the three comparators are scored on the kept records with the frozen functions and values.
- Cells: truthful observers in the 7 conditions, and worst-case lying in the 5 standard conditions. Worst-case lies are
  made row by row, so cutting them in time is well defined. Camouflaged and colluding lies depend on whole-run counts and
  are not included.
- Thresholds:
  - (i) the frozen thresholds;
  - (ii) per-T thresholds by the frozen rule: the nearest-rank 95th percentile on E1 cut at T; for the noisy channel,
    on the commissioning networks cut at T.
- Positives and negatives are those of the whole run, as validated: active droppers, and non-insider candidate nodes. A
  node not yet judged at T gets the lowest score.

Measures:
- AUC_all(T) of v4 and of the best comparator, and their difference, with 95% bootstrap intervals (as in Part A, seed
  20261122);
- detection and honest false alarms at both kinds of threshold;
- for every active dropper (truthful observers), the first T at which v4 flags it (per-T thresholds), summarised as the
  cumulative share of active droppers flagged by each T and the median first-flag time of those flagged by 3000 s.

Wording fixed now: "by T s, CCMF reached x of its final AUC_all (y of the AUC it ends with); half of the droppers it
flags by the end were flagged by T_50 s".

## Part D: a simple detectability model
Question: why are the stealthy and adaptive droppers hard to detect, and how many clear-channel opportunities does a
dropper need before CCMF can flag it?

Per active dropper (truthful observers, all networks of Part A), from the rows and the simulator's counts:
- n_G: its GOOD-state opportunities, over all observers;
- e: its unweighted clear-channel excess silence, sum over GOOD rows of (y - q), divided by n_G;
- p_true: its true drop share, dropped / (dropped + forwarded) from `*_trust.csv`;
- flagged: v4 above the frozen threshold.

Models, fitted on S75 only (truthful observers, validations 4 and 5):
- M1 (excess grows with the drop share): e = kappa * p_true, least squares through the origin;
- M2 (detectability): P(flag) = Phi(a * e * sqrt(n_G) + b), probit, maximum likelihood.

Predictions, with no refitting:
- for each other truthful condition, the predicted detection rate (mean of the M2 probabilities), against the observed
  share flagged with its 95% Wilson interval;
- with M1 and M2 combined, the GOOD opportunities needed for a 50% and a 90% chance of being flagged:
  n_50(p) = (-b / (a kappa p))^2 and n_90(p) = ((1.2816 - b) / (a kappa p))^2, for p = 0.25, 0.3, 0.5, 0.75 and 1.0,
  next to the observed median n_G of the droppers in each condition.

The model is a simplification (it ignores weighting, shrinkage, fusion, the filter and corroboration). Its predictions
are reported whatever they are, and are called accurate only if every predicted rate lies inside the observed 95%
interval.

## Integrity checks (each must pass before its part's results are used)
- C1: A0's re-derived values reproduce the frozen calibration (|difference| <= 1e-12): q, lambda, both robust-z
  references, tau and the v4 threshold.
- C2: A0 and the comparators reproduce the validated AUCs (|difference| <= 1e-12): `val4_results.json` in all 22 cells
  on the V4 networks, `val5_results.json` in its 8 cells on the V5 networks, and the commissioning threshold.
- C3: the stored BAD flags equal dt <= 8 s in every row under every lying model.
- C4: the pooled AUC used for the bootstrap equals md.auc of the pooled scores (|difference| <= 1e-12).
- C5: in every network, the observer-table rows match the extracted rows in observer, candidate, source, packet and
  upstream node, and the MATCH and OTHER-UP records match the stored corroboration records, in order.
- C6: with T = 3008 s (every record kept), v4's and the comparators' node scores equal the whole-run scores
  (|difference| <= 1e-12), with the frozen thresholds.
- C7: in every network, both components computed from the R_count counts equal those computed from the rows
  (|difference| <= 1e-12).
- C8: the per-dropper n_G and sum (y - q) of Part D equal those recomputed from the clear-channel component's pair sums,
  with w = 1 and lambda = 0 (|difference| <= 1e-9).

If a check fails, that part stops without results and the failure is recorded.

## Code test before the freeze
On E1 and on development networks of validation 2 (seeds 351-450, development data for v4), and on no network of
validations 4 or 5: checks C1, C3, C5, C6, C7 and C8, the scoring of every variant on a few networks, and the timing.
The test prints only checks and timings.

## Outputs
- `out/ablation_results.json`, `out/cost_results.json`, `out/time_results.json`, `out/theory_results.json`;
- `tier1_report.txt` (tables);
- `TIER1_RECORD.md` (execution record);
- `MANIFEST_TIER1_OUTPUTS.md5`.
