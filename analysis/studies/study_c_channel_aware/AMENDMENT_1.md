# Amendment 1 to PLAN_FINAL.md (aa861eec) - user decision 2026-10-23T15:55:32+05:30
Decision (user, via explicit question after the gate report): "Amend V5 and proceed".
Scope: V5's R0 item ("recomputed E1 threshold equals the frozen 0.6944899353472238") is recorded as mis-specified: it compared
two implementations (confirmatory bpeval scorer vs the post-V5 diag / gen re-implementation, 17 ulps apart on the ORIGINAL
uninstrumented data as well), not instrumented vs uninstrumented output. It is replaced by what it was meant to test - the
instrumentation changes no scored quantity - which is already shown: 13/13 re-emulated O1 tables byte-identical, 212/212
per-node values identical, R3 / BETA thresholds identical, and the R0 recomputation equal to the same code's value on the
original tables (0.6944899353472257). Unchanged: every hypothesis, contrast, threshold and criterion; the R0 TEST threshold
stays the frozen 0.6944899353472238 used by every post-V5 study (primary endpoints are threshold-free); A1-A5 already passed.
Code consequence: cv.py calibrate() cross-check for R0 now compares with the same-implementation value 0.6944899353472257
(other frozen thresholds still asserted equal to their frozen values). No other code change.
