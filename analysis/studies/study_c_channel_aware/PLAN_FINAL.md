# Adapted interference-state comparator vs fusion - FINAL pre-analysis plan (frozen before any implementation)

Approved 2026-10-23 with hard gates. Basis: COMPARISON_DESIGN.md (md5 e0170c90). Scope: this simulator and HH-VBF scenario.
The comparator is an ADAPTED interference-state subjective-logic watchdog ("CA") for a collision-dominated simulator. It is
NOT a reproduction of Signori et al. (IEEE IoT J. 2022) - their varying noise / channel regime does not exist here - and no
claim about the published method's performance follows from this study.

## Resolution of design issue A (published SINR thresholds)
Receiver measurements available in this simulator (read-only inspection): arrival time, transmit duration, decodability
(collision rule), received power Pr = pT / Rayleigh(dist, freq) (deterministic in distance). Noise is a constant 0
(AquaSimConstNoiseGen); the signal-cache "SINR" uses the energy model's constant RX power, not Pr, against a threshold of 0
and never rejects a packet; decodability is decided only by the timing-based collision rule. No measurement comparable to the
SINR of Signori's channel-state procedure (noise-referenced, linked to packet-error probability) exists. => The
published-threshold variant (6.3 / 7 dB hysteresis) is UNAVAILABLE in this setting and is not implemented; no conversion of
received power is attempted. Pr is not logged for the method. This is a recorded deviation from COMPARISON_DESIGN.md.

## Instrumentation (isolated copy only) and logging contract
Source copy under this workspace (src/, scratch/, examples/, utils/, build-support/, contrib/, bindings/, doc/, top-level
build files); configured with the original options (build profile default, compiler /usr/bin/c++, NS3_ASSERT ON, NS3_LOG
ON, examples / tests as originally ON) and built there. The shared repository, its build and runargs.sh are never modified;
a separate wrapper calls the copy's binary. Logging-only additions in aqua-sim-phy-cmn.cc, at the two points where an
arrival's fate is decided: (i) PrevalidateIncomingPkt when the arrival is flagged undecodable on arrival; (ii)
CollisionCheck, where the final flag of an accepted arrival is set. Only already-computed values are printed (no RNG, no
scheduling, no state change). Tags: [PHYOBS] node=<O> t=<arrival start, s, 17 digits> dur=<transmit time, s> res=<OK|UNDEC>
- nothing else (no sender, packet, power, reason). [PHYEVAL] node t res tx=<MAC sender> uid=<packet uid> - evaluator-only,
never read by any method code (enforced by code audit: method code parses only [PHYOBS] and O1 tables).

## Validation gate (all must pass before any test run; failure -> stop and report)
V1 behaviour identity: instrumented re-runs of E1 12-21 (clean) and of S75 seeds 211-213 (prospective-study configuration)
   reproduce every existing output byte for byte (meta, trust, observed, energy, mobility, stdout) except: stderr, which
   must be identical after deleting [PHYOBS] / [PHYEVAL] lines; the ascii trace, compared after masking only the known
   uninitialised VBHeader fields token / ts / range (D-16), which must then be identical.
V2 schema: every [PHYOBS] line matches exactly ^\[PHYOBS\] node=\d+ t=\S+ dur=\S+ res=(OK|UNDEC)$.
V3 consistency: per node, #[PHYOBS] res=OK = #[RXHDR] = #'r' trace records; each arrival appears exactly once.
V5 reproduction: re-emulated O1 tables of the re-runs are byte-identical to the existing tables (E1: bpipe_dev O1 tables;
   211-213: prospective-study opps); R0 / R3 / BETA E1 nearest-rank thresholds recomputed from the re-runs equal the frozen
   values (R0 0.6944899353472238, R3 0.36667318312502617, BETA 0.8787878787878788); per-node R0 / R3 / BETA / full7 of
   211-213 equal the prospective per_network.json values.
V6 (reported, not gating): share of evaluator-defined lost genuine forwards with a matching [PHYEVAL] UNDEC record at O.

## Construct-validity gate (design issue C; rule frozen here, before any gate number is computed)
State of an O1 opportunity (o, x, u, s, p, t0): BAD iff O's [PHYOBS] has >= 1 res=UNDEC record with arrival start in
(t0, t0 + 8 s] (the O1 waiting interval); else GOOD. Labels (evaluator-only): genuine forward = x's [DECISION] for (s, p)
has upstream u and act FWD, x has a 't' record of (s, p), true |O - x| <= 1000 m at that time; LOST = such a forward never
decoded by O ([RXHDR]); DECODED otherwise; insider drop opportunity = scored row whose (x, s, p, u) is an insider DROP.
On the E1 re-runs (10 clean networks, all nodes honest, scored opportunities):
 A1 non-degeneracy: 0.05 <= share BAD <= 0.90 (a near-constant state cannot stratify evidence);
 A2 loss sensitivity: P(BAD | LOST) >= 0.50 (design condition);
 A3 discrimination beyond background: P(BAD | LOST) - P(BAD | DECODED) >= 0.20 and its network-cluster bootstrap 2.5th
    percentile (B = 2,000, PCG64(20261112)) >= 0.10 (a uniformly BAD state would give ~0);
 A4 honest-silence stratification: P(SILENT | BAD) - P(SILENT | GOOD) with bootstrap 2.5th percentile > 0 (otherwise
    state-dependent weighting cannot change honest scores).
On the validation attack networks 211-213 (S75):
 A5 drop separation: P(BAD | LOST, honest candidates) - P(BAD | insider drop opportunity) >= 0.20, requiring >= 100 insider
    drop opportunities in total (fewer -> the gate cannot be supported -> stop). Rationale: a drop creates no arrival at O,
    so a useful proxy must flag drops only at the background rate, whereas lost forwards are themselves undecodable
    arrivals; if drops are BAD nearly as often, the proxy excuses drops as much as losses.
All of A1-A5 must pass. Reported in addition: share BAD for every label class, P(SILENT | GOOD / BAD), per-network spread.
Note (stated in advance): a lost forward is itself an undecodable arrival at O, so A2 is expected to be high by construction;
the informative checks are A1, A3, A4 and A5.

## Scoring (design issue B; exact, fixed before implementation)
Evidence per judged pair (o, x): the frozen O1 scored rows (MATCH = correct behaviour C, SILENT = misbehaviour M; OTHER-UP
excluded); n = c + m >= 14 (identical to R0 / R3 / BETA judging). Counts c_g, c_b, m_g, m_b by state; N_g = c_g + m_g,
N_b = c_b + m_b. Parameters (Signori eq. 4-7; fixed weights unreported in the paper, fixed here a priori): beta = 0.7,
alpha = 0.5, w~_c = 1, w~_mg = 1, w~_mb = 0.5.
 p_mg = m_g / N_g, p_mb = m_b / N_b. w_var (eq. 14): if N_g > 0 and N_b > 0: 2 p_mg / (p_mg + p_mb) if p_mg < p_mb else 1;
 if N_b = 0 (eq. 15): 2 p_mg / (p_mg + 0.5) if p_mg < 0.5 else 1; if N_g = 0 (not defined in the paper; same target-value
 principle): 2 * 0.5 / (0.5 + p_mb) if 0.5 < p_mb else 1.
 w_c = alpha w~_c + (1 - alpha)(1 - w_var); w_mg = alpha w~_mg + (1 - alpha) w_var; w_mb = alpha w~_mb + (1 - alpha) w_var.
 b = w_c (c_g + c_b) / n; d = (w_mg m_g + w_mb m_b) / n; u = 1 - b - d.
 Pair suspicion score s = d + (1 - beta) u - (b + beta u) = d - b + (1 - 2 beta) u; higher = more suspicious; the published
 rule (eq. 7) declares the neighbour untrusted iff s >= 0.
Node scores: CA-max = max of s over judged pairs (eligible with >= 1 judged pair, as R0); CA-med = median of s over judged
pairs (eligible with >= 3, as R3; statistics.median - mean of the two middle values for an even count). CA-blind: identical
equations, evidence, eligibility and parameters with every opportunity labelled GOOD (so N_b = 0 and eq. 15 applies);
the only removed input is the channel state. (Signori use beta = 0 in their always-GOOD scenario; beta = 0.7 is kept so
that only the channel input changes.) Missing evidence: a node with no judged pair (or fewer than 3 for median rules)
scores -infinity in the all-node AUC and is ineligible elsewhere. Ties: average ranks (1/2 credit).
Lying (secondary; liars = all insiders, as before): R0 / R3 / BETA via the frozen diag.lie / lie_camo; CA counts:
worst-case - honest target: c_g = c_b = m_b = 0, m_g = n; insider target: c_g = n, others 0; camouflaged - k = round(0.25 n):
honest target moves min(k, c) correct to M (from c_g first, then c_b) into m_g; insider target moves min(k, m) M to C
(from m_g first, then m_b) into c_g.

## Methods, calibration, configurations
Methods: R0, R3, BETA (frozen code and thresholds); CA-max, CA-med, CAb-max, CAb-med. Thresholds of the four CA rules:
nearest-rank 95th percentile of honest eligible node scores on the instrumented E1 re-runs (truthful), computed once after
the gates pass and frozen before any test run; flag iff score > threshold (as all methods). Native operating point
(secondary): published rule s >= 0 applied to CA-max / CA-med. Sensitivity (secondary, descriptive): w~_mb in
{0, 0.25, 0.75} and alpha in {0, 1} (others fixed), each for CA-max and CA-med.
Test configurations: CL03 (clean), S75, S30, ENV with the prospective-study commands, instrumented binary, seeds 241-280
(40 networks each; 160 runs; absent from local records on 2026-10-23; global non-use not guaranteed); all methods paired on
the same networks. O1 tables from the frozen emulator.

## Primary analysis
Nine contrasts, all-node AUC (positives = active droppers, negatives = non-insider nodes appearing as a candidate in >= 1 O1
row; truthful): C1 CA-med - CAb-med; C2 CA-med - CA-max; C3 R3 - CA-max (C3 changes evidence model AND aggregation); each in
S75, S30, ENV. Network-cluster bootstrap, B = 10,000, PCG64(20261113), paired; two-sided p = min(1, 2 min((1 + #{D* <= 0}) /
(B + 1), (1 + #{D* >= 0}) / (B + 1))); Holm over the nine at FWER 0.05. Smallest effect of interest 0.02: Holm-significant ->
difference in that direction; not significant and 95 % interval within (-0.02, +0.02) -> no meaningful difference; otherwise
inconclusive.
Secondary (unadjusted, 95 % intervals): CA-max - CAb-max; CA-med - R3; CA-med - BETA; R3 - R0; eligible-set AUC; detection
among eligible and all active droppers; honest FA in CL03 and attack runs (pooled with interval, per-network median / max /
share > 5 % / > 10 %, over-dispersion); coverage; native-rule detection and FA; both lying models; weight sensitivity.

## Stopping and reporting
Any V1-V5 or A1-A5 failure -> stop before the 160 test runs, report, ask. Any failed test run, configuration mismatch or
integrity failure -> stop before analysis; no re-run, no substitution. One evaluation run. Integrity before / after: original
simulator md5 (aee01473 / 54e444ed / 871c50fc) unchanged, instrumented binary / library md5 recorded, freeze-v3 and
authoritative manifests, repository files unchanged. Deviations -> DEVIATIONS.md; locked files never edited.
Recorded separately (not part of this test): the signal cache holds an accepted copy for a second transmit time before
delivery, so routing sees a copy 2 x 64 ms after its arrival - this explains the ~74 ms offset left unexplained in
collision_prediction_2026-10-23 (that record is not edited; its rejection rested on backoff and non-specificity).
