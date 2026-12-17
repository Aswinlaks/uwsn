# Tier 3 (Phase III): closing the loop — does a response driven by CCMF recover the delivery lost to droppers?

Written 2026-11-22, after the development runs (seeds 2501-2510; development only) and before any validation network
(seeds 2601-3000) has been simulated. Bound with the code, the simulator binary and the frozen values by
MANIFEST_TIER3_FREEZE.md5, and registered on OSF before the run. The evaluation runs once.

## Question
Passive detection is useful only if acting on it helps the network. Using CCMF's flags at T_R = 1500 s, does a simple
local response recover the delivery that the droppers cost, and at what cost, compared with flagging the true insiders
(oracle) and with widening every forward?

## Response (simulator copy `simcopy3`, the same binary as Tier 2; off by default)
From T_R on, an honest forwarder that has a flagged node, heard within the last 60 s, ahead of it inside its forwarding
pipe marks the packet (a one-bit flag). A node that receives a marked packet uses a pipe twice as wide (800 m) when it
decides whether, and after what holding time, to forward that packet. A received mark is never passed on: every
forwarder decides again. Malicious nodes behave as before.

## Design (paired by seed: every arm of a seed simulates the same network)
| Arm | Run | Flags used from T_R |
|---|---|---|
| clean | no insiders (attacker fraction 0) | none |
| none | insiders, no response (run 1) | none |
| ccmf | insiders, response | CCMF v4 (frozen) on run 1's records decided by T_R (t0 + 8 s <= T_R), threshold 3.198 (Tier 1's per-T E1 threshold at 1500 s), truthful observers |
| oracle | insiders, response | every malicious node |
| wide | insiders, every forward marked from T_R | (not targeted) |

Conditions: S75 (20% insiders, p = 0.75), seeds 2601-2800; AF30 (30% insiders, p = 0.75), seeds 2801-3000.
200 networks each, 1,000 simulations per condition. If CCMF flags no node in a network, the ccmf arm of that network equals
the none arm (no response is triggered).

Measures, for packets originated at or after T_R, from the simulator's [DECISION] log:
- delivery: the share of packets that reach the sink;
- transmissions (forwards and origins) per delivered packet;
- mean delay of the delivered packets;
- loss to droppers = delivery(clean) - delivery(none);
- recovery of an arm = (delivery(arm) - delivery(none)) / (delivery(clean) - delivery(none)), as a ratio of pooled totals.
  A recovery above 100% means that the wider pipes also relieved losses that have nothing to do with the attack
  (coverage gaps of this sparse network); it is reported as such, never as more than complete recovery.

## Primary tests
Paired network-cluster percentile bootstrap: B = 10,000, seed 20261124, resampling networks within each condition.
One-sided tests; Holm over the 2 tests at familywise level 0.025.

| Test | Hypothesis | Development estimate (10 networks) |
|---|---|---|
| R1 | S75: delivery(ccmf) > delivery(none) | +3.7 points |
| R2 | AF30: delivery(ccmf) > delivery(none) | (not run in development) |

p = (1 + #{replicates with delivery(ccmf) - delivery(none) <= 0}) / (B + 1), the deliveries pooled over the resampled
networks.

## Secondary and descriptive results (no test claimed)
- Loss to droppers (clean - none), with a 95% interval.
- Recovery of the ccmf and oracle arms, with 95% intervals; ccmf against oracle.
- Transmissions per delivered packet and delay for every arm.
- Flags at T_R: true and false flags per network.
- The wide arm as a reference: in development, widening every forward raised delivery far above the clean network
  (76.7% against 44.5%), so most packets in this sparse network are lost to coverage, not to attacks. This is reported
  as a separate design lever with its cost, never as a result of CCMF.

## Wording fixed now
- Supported test: "acting on CCMF's flags from 1500 s raised delivery after 1500 s from x to y (recovering r of the loss
  caused by the droppers), at a cost of c more transmissions per delivered packet".
- The size of the loss to droppers is always reported next to the recovery.
- Unsupported tests are reported with their estimate and interval; no claim is made for them.

## Integrity checks (all must pass before any result is used)
- K1: every simulation of every arm finished (the end-of-simulation markers of Tier 2's K1).
- K2: in every network, run 1 and every response arm agree exactly on the [DECISION] lines before T_R. The response
  starts at T_R, so the runs must be identical until then.
- K3: in every network, the stored BAD flags of run 1 equal dt <= 8 s; the record times match the extracted rows (the C5
  check of Tier 1).
- K4: every file listed in the freeze manifest is unchanged at the start of the evaluation.
If a check fails, the evaluation stops without results and the failure is recorded.

## Storage
- Run 1 is kept whole: its files over 100 kB are gzip-compressed, with their md5s recorded first.
- For the four other arms, only the measures are needed. Their simulator log is kept compressed. Their position log and
  trace (regenerable exactly from seed and options) are deleted after their md5s and sizes are recorded.

## Outputs
- `val3/out/tier3_results.json` and `tier3_report.txt`;
- `TIER3_RECORD.md` (execution record);
- `MANIFEST_TIER3_OUTPUTS.md5`.
