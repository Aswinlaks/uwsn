# Development note for a possible v3 (written 2026-10-28, after the v2 validation, before computing)

DEVELOPMENT-ONLY. The v1 and v2 validations stand as recorded and are not re-analysed for claims.

## Goal
Close the one gap left by v2 on fresh networks: lying observers with 30% insiders (AF30), where coverage-matched Donega
was more robust (worst-case -0.023, camouflaged -0.016), without losing anything elsewhere.

## Idea
Observer consistency filtering (in the spirit of unfair-rating filtering in reputation systems): a lying observer's
reports disagree systematically with the consensus of the other observers. For every observer, measure its median
disagreement (in the robust-z units of v2) between its pair-level evidence and the node-level v2 scores of the nodes it
judges; observers whose disagreement exceeds a cut-off calibrated on clean E1 networks (where all observers are honest)
are set aside and v2 is recomputed without their reports. Variants: cut-offs at the 95th and 99th percentile of clean
disagreement; a continuous version (iterative-filtering weights).

## Data
Development: parts A (241-280), B (281-300), V (301-350) and V2 (351-450 / 351-400; used by the v2 validation, from now
on development data only). Reserved and untouched for a v3 validation: seeds 531-630 (attack) and 531-580 (clean).

## Selection rule
A v3 is taken forward only if, on pooled development data, it (a) is above coverage-matched Donega under both lying
models in AF30, (b) is not worse than v2 by more than 0.005 in truthful AUC_all in any condition, (c) is not worse than
v2 by more than 0.005 under either lying model in any other condition, and (d) still beats the best competitor in every
truthful condition. Otherwise v2 remains the method and the AF30 lying result is reported as it is.

## Outcome of development (recorded before the v3 validation)
Variants explored: single-round cut-offs at the 90th / 95th / 97.5th / 99th percentile of clean E1 disagreement,
iterative-filtering weights, and two-round filtering at the 90th / 95th percentile. The pair-level re-implementation
reproduces v2 exactly (maximum gap 0.0 on E1 and all development networks).
Chosen: v3 = cf90x2 (two rounds at the 90th-percentile cut-off 1.158972805242053, recorded in VALIDATION3_FROZEN.json). Tie-break
among qualifying variants (not fixed in advance; recorded here): the largest margin over coverage-matched Donega in the
closest comparison (AF30, camouflaged lying). Pooled development AUC_all, S75 / S30 / ENV / V06 / AF30:
truthful 0.919 / 0.780 / 0.726 / 0.899 / 0.921 (v2 0.920 / 0.781 / 0.726 / 0.899 / 0.921);
worst-case 0.890 / 0.745 / 0.688 / 0.882 / 0.826 (v2 0.839 / 0.647 / 0.583 / 0.816 / 0.734; Donega 0.819 / 0.491 / 0.465 /
0.789 / 0.752); camouflaged 0.908 / 0.750 / 0.689 / 0.889 / 0.897 (Donega 0.891 in AF30). Selection rule: PASS (a)-(d);
AF30 camouflaged above Donega in every development part (B +0.015, V +0.008, V2 +0.004).
