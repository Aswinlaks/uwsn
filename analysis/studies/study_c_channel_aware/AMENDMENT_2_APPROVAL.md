# Recovery Amendment 2 - approval and execution rules (2026-10-23T16:26:35+05:30)
Approved by the user: RECOVERY_AMENDMENT_2_PROPOSED.md (md5 aafa7e94), "subject to all the verification safeguards".
User statement: the interruptions were accidental - the first caused by an internet connectivity issue, the second by an
unintended Esc keypress; there was no intention to cancel the study based on its outcomes (none had been seen).
Explicit departure: completing the batch departs from PLAN_FINAL.md's rule "Any failed test run ... -> stop before analysis;
no re-run, no substitution". The study, if completed, is completed UNDER RECOVERY AMENDMENT 2 following an accidental
interruption - not in uninterrupted compliance with the original stopping rule. PLAN_FINAL.md (aa861eec), AMENDMENT_1.md
(d6994050) and STUDY_STOPPED.md (0330353f) are unchanged and remain the historical record.
Replay-identity rule (fixed now, before any recovery run): for stderr.log, stdout.log, v1_<n>_energy.csv and
v1_<n>_mobility.csv each partial file must be a raw byte-for-byte prefix of the recovered file. For v1_<n>.tr, raw
byte-prefix OR - because three uninitialised VBHeader fields (token / ts / range) are known to differ between otherwise
identical runs (D-16; the masking used for gate V1) - every complete line of the partial file must equal the corresponding
recovered line after applying the V1 masking to both; a truncated final fragment of the partial file is excluded from that
comparison and reported. Any failure -> stop before emulation and evaluation; no file is altered.
Configuration check (before emulation): meta fields only (run, attacker fraction, drop probability, attack mode, number of
insiders, routing, hop-by-hop, priority scale, observed-trust weight, propagation) and median sensor speed; no outcome field.
