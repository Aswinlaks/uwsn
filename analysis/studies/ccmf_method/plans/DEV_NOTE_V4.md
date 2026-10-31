# Development note for a possible v4 (written 2026-10-28, while the v3 validation runs, before computing)

DEVELOPMENT-ONLY. Earlier validations stand as recorded.

## Goal
Close the noisy-channel gap of the scenario test (NOISE: v2 vs best competitor S30 +0.010 n.s., S75 +0.003 n.s.).
Silent misses (an arrival not detected at all) leave no record at the observer, so a neighbour's genuine forward can look
like a drop even when the observer's receiver state is clear.

## Idea: cross-observer corroboration
Each opportunity concerns one packet (s, m) and one candidate X. If another observer recorded X transmitting that same
packet (MATCH or OTHER-UP), X did not drop it, whatever this observer heard. A SILENT outcome corroborated in this way is
re-labelled with the corroborating observer's outcome (MATCH counts as heard; OTHER-UP is not scored). To limit lying,
only observers kept by the v3 consistency filter may corroborate (the filter is computed first on uncorroborated
evidence); variants: corroboration from any one kept observer, or from at least two.

## Data
Development: standard-scenario parts A, B, V, V2 (lying robustness and no-loss checks) and the scenario data NOISE /
DENSE / SPARSE from scen_dev (451-460) and scen_test (461-530; used by the scenario test, from now on development data).
Reserved for a v4 validation: standard-scenario seeds 631-730 (attack) / 631-680 (clean) and NOISE seeds 731-830 (attack)
/ 731-780 (clean) / 781-800 (commissioning, clean).

## Selection rule
A v4 is taken forward only if, on development data, it (a) beats the best competitor in NOISE S30 and S75 (truthful) by a
margin larger than v2's, (b) is not worse than v3 by more than 0.005 in truthful AUC_all in any standard condition, and
(c) is not worse than v3 by more than 0.01 under either lying model in any standard condition. Otherwise v3 remains the
method and the noisy-channel result is reported as it is.

## Addendum A (2026-10-28, after the selection above and BEFORE any computation with the vouch model)
Result of the selection rule (out/dev4.log, out/dev4_results.json): v4_c2f satisfies (a)-(c). Its NOISE margins over the
best competitor are +0.032 (S75) and +0.052 (S30), against v2's +0.008 and +0.012. Its truthful AUC_all is above v3's in
every standard condition, and under lying it is at most 0.002 below v3. v4_c1f fails (c) (S75 worst-case 0.847 against
0.890) and v4_c1any fails (c).

Before c2f is taken forward: corroboration lets one observer's claims change another observer's evidence. The
worst-case and camouflaged models do not exercise this attack surface, because in both the liars also accuse honest nodes
and so expose themselves to the consistency filter. New lying model "vouch" (placements _G and _B as before; the worse
placement is used for every method): liars (all insiders) report MATCH on all their rows about insiders and the truth
about honest nodes. Because the filter takes the median over an observer's targets, such liars are not set aside when
insiders are a minority of their targets.

Candidate defence v4_c2t: as c2f, but a source observer's claims about target X are used only if its own pair evidence
about X agrees with the node-level evidence about X. The mean over the two components of |z_pair(o,X) - z_node(X)| (node
level computed without the set-aside observers) must not exceed CUT_T. CUT_T is the 90th percentile (numpy, linear, as
for the filter cut-off) of this pair-level gap over the kept observers' pairs of the clean E1 networks (truthful). A pair
without pair-level evidence is not used for corroboration.

Development evaluation (code/md5.py): the same data as above; every method under truthful, worst-case, camouflaged and
vouch lying.
Selection rule A: a variant passes if it satisfies (a) and (b) above and, under each of the three lying models, is not
worse than v3 by more than 0.01 in any standard condition. If c2t passes, it is taken forward (it closes the vouching
route by construction). Otherwise c2f is taken forward if it passes. Otherwise v3 remains the method. Whatever the
outcome, the vouch results of all methods are reported, and the vouch model is part of any v4 validation.

## Result of Addendum A (2026-10-29; out/dev5.log, out/dev5_results.json)
- CUT_T = 1.399788138629156: the 90th percentile over 2,332 clean E1 pairs.
- Under vouch lying the filter kept 70-77% of the liars, as expected, and c2f collapsed.
- c2t blocked most liar-to-insider claims where insiders drop often but far fewer where they drop rarely; blocked
  shares by condition are in the table below.

AUC_all under vouch lying (each method's worse placement):

| Method | S75 | S30 | ENV | V06 | AF30 |
|---|---|---|---|---|---|
| v3 | 0.892 | 0.748 | 0.682 | 0.869 | 0.854 |
| c2f | 0.819 | 0.656 | 0.595 | 0.738 | 0.748 |
| c2t | 0.897 | 0.718 | 0.667 | 0.876 | 0.854 |

- c2f is 0.049-0.116 below the best competitor in every condition.
- c2t is above the best competitor everywhere (+0.009 to +0.022), but below v3 in S30 (-0.030) and ENV (-0.015).
- Both variants fail selection rule A (c). By the rule, v3 remains the method.
- Under vouch lying, v3 is above the best competitor in every condition (+0.010 to +0.043).

Liar-to-insider claims blocked by c2t's target check:

| S75 | V06 | AF30 | S30 | ENV |
|---|---|---|---|---|
| 92-94% | 94-95% | 80-82% | 48-83% | 39-51% |

## Addendum B (2026-10-29, after the result above and BEFORE any computation of the variants below)
**Why c2t is not enough.** When insiders drop rarely (S30, ENV), a vouching liar's evidence about an insider is close to
the consensus, so the target-level check lets its claims through. The common weakness of c2f and c2t: two claims of
forwarding override a silence however many other observers recorded the same packet as not forwarded.

**Candidate c2m (packet-level majority).** As c2f, with two majority conditions:
- A SILENT row of observer o about packet (X, s, p) from upstream u is re-labelled heard only if both:
  - at least 2 kept observers other than o recorded X forwarding it from u (MATCH); and
  - they outnumber the kept observers, o included, that recorded the same packet as SILENT in GOOD state.
  A clear-channel silence contradicts a claim of forwarding; a silence during interference does not.
- The OTHER-UP rule (row not scored) applies the same majority condition, using all transmission evidence against the
  GOOD-state silences for (X, s, p).

**Candidate c2mt.** c2m with the claims (not the silences) restricted to the pairs allowed by the target-level check of
Addendum A, with the same CUT_T.

**Evaluation.** The same data and lying models as Addendum A (truthful, worst-case, camouflaged, vouch); code/md6.py.

**Selection rule B.** As rule A:
- If c2m passes, it is taken forward (it is the simpler variant).
- Otherwise c2mt is taken forward if it passes.
- Otherwise v3 remains the method, and the noisy-channel result stands as reported.

This is the last development iteration on this data. Whatever the result, no further corroboration variant is developed
on it, and every variant tried (c1f, c2f, c1any, c2t, c2m, c2mt) is reported.

## Result of Addendum B (2026-10-29; out/dev6.log, out/dev6_results.json)
- CUT_T reproduced exactly.
- Under vouch lying, c2m re-labels 5-18% of honest observers' silences about insiders as heard.
- v4_c2m passes selection rule B:
  - (a) NOISE margins over the best competitor: +0.029 (S75) and +0.046 (S30), against v2's +0.008 and +0.012;
  - (b) truthful AUC_all above v3 in every standard condition (smallest gain +0.0051, AF30);
  - (c) under each lying model, never more than 0.0026 below v3 (vouch, AF30).
- Margins of c2m over the best competitor on development data:
  - worst-case +0.071 to +0.146;
  - camouflaged +0.018 to +0.095;
  - vouch +0.007 to +0.056;
  - truthful +0.010 to +0.056.
- v4_c2mt also passes. By rule B, c2m is taken forward.
- The development data were used to choose among six variants, so these margins are optimistic. Any claim rests on the
  fresh validation (seeds reserved above).
