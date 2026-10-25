# Pre-run gate record - adapted interference-state comparison (2026-10-23)
Plan PLAN_FINAL.md md5 aa861eec (frozen 12:43:48, before implementation). Instrumented build in an isolated copy
(simcopy/; patch frozen/phy_logging.patch; binary 0a26a6d7, library d33d0918); original simulator untouched
(aee01473 / 54e444ed / 871c50fc); 0 repository files changed. 13 validation re-runs (E1 12-21, S75 211-213), all exit 0.

RESULT: GATE NOT PASSED AS WRITTEN -> test runs NOT started, CA thresholds NOT computed.
- V1 behaviour identity: PASS (13/13: meta, trust, observed, energy, mobility, stdout byte-identical; stderr identical after
  removing [PHYOBS] / [PHYEVAL]; trace identical after masking token / ts / range; raw trace differs only in those fields).
- V2 schema: PASS (0 violations; [PHYOBS] carries node, time, duration, outcome only).
- V3 consistency: PASS (per node OK arrivals = [RXHDR] = 'r' records in all 13 runs; [PHYOBS] / [PHYEVAL] sequences match).
- V5 reproduction: tables PASS (13/13 re-emulated O1 tables byte-identical); per-node R0 / R3 / BETA / full7 of 211-213
  identical (212 values); R3 and BETA thresholds equal exactly; R0 threshold FAIL as written: recomputed
  0.6944899353472257 (0x1.63942f4f6f5abp-1) vs frozen 0.6944899353472238 (0x1.63942f4f6f59ap-1), 1.9e-15.
  Diagnosis: the same recomputation on the ORIGINAL uninstrumented E1 tables gives 0.6944899353472257; the frozen constant is
  the confirmatory bpeval scorer's node threshold, the post-V5 diag / gen re-implementation differs by 17 ulps (floating-point
  path). The check, as specified, compared two implementations, not instrumented vs uninstrumented output; the instrumentation
  changes no scored quantity. No R0 score among 19,420 recorded node scores lies in the 1.9e-15 interval.
- V6 (reported): 19,795 / 19,795 (E1) and 3,439 / 3,439 (211-213) evaluator-defined lost genuine forwards have a matching
  undecodable arrival at the observer -> collisions are the exact loss mechanism.
- Construct validity A1-A5 (computed after V1-V5, rules frozen in advance): ALL PASS - share BAD 0.396 (0.13-0.60 per
  network); P(BAD | lost) 1.000 (by construction); P(BAD | decoded) 0.308 -> delta 0.692 [boot 2.5 % 0.609]; P(SILENT | BAD)
  0.517 vs P(SILENT | GOOD) 0.286 -> +0.231 [0.198]; S75 211-213: P(BAD | insider drop) 0.041 (839 drop opportunities) vs
  P(BAD | lost) 1.000 -> 0.959.
Also established: routing receives an accepted copy 2 x 64 ms after its arrival (collision check + signal-cache hold); this
explains the ~74 ms offset left open in collision_prediction_2026-10-23 (that record is not edited).
