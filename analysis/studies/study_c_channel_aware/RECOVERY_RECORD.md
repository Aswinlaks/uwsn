# Recovery record - Recovery Amendment 2 executed (2026-10-23)

STATUS: the adapted interference-state comparison was COMPLETED UNDER RECOVERY AMENDMENT 2 after an accidental interruption
of the pre-registered test batch. It was NOT completed in uninterrupted compliance with PLAN_FINAL.md's stopping rule
("Any failed test run ... -> stop before analysis; no re-run, no substitution"); the departure is explicit in
AMENDMENT_2_APPROVAL.md (173b3844) and RECOVERY_AMENDMENT_2_PROPOSED.md (aafa7e94). PLAN_FINAL.md (aa861eec),
AMENDMENT_1.md (d6994050), GATE_RECORD.md (cbadf4a5) and STUDY_STOPPED.md (0330353f) are unchanged.
The comparator is an ADAPTED interference-state baseline; it is not Signori et al.'s published method.

## Execution (in order)
1. Preservation: the six partial directories (CL03 / S75 / S30 / ENV run_276; CL03 / S75 run_277) were moved, not deleted,
   to sims_interrupted/; all 30 files verified against recovery_partial_outputs.md5 (e112def9) after the move
   (recovery_partial_verification.txt: 30/30 OK; re-verified after recovery: OK); locked read-only. No partial directory
   remains at an evaluator path.
2. Pre-checks passed (simulators + wrapper = sims/simulator_md5_before.txt, freeze-v3 and authoritative manifests OK,
   0 repository files changed, no simulator running).
3. Recovery runs: sims/commands_recovery.txt (4d64eb9a) = the 20 missing lines of sims/commands.txt (c17c4ab6), verbatim.
   Run detached (setsid / nohup), 6 in parallel: started 2026-10-23T16:27:05+05:30, finished 16:27:53, xargs_exit=0;
   sims/runs_recovery.log (33dbb4d6): 20 / 20 exit=0.
4. Replay identity (rule fixed before the runs in AMENDMENT_2_APPROVAL.md) - recovery_replay_identity.json (40d88cd9):
   PASS, 30 / 30 files. stderr, stdout, energy, mobility: raw byte prefix in all 24 cases. Trace (.tr): raw prefix false in
   all 6 (expected: uninitialised token / ts / range fields), every complete line identical after V1 masking in all 6
   (137,375 / 137,460 / 134,852 / 129,090 / 30,577 / 10,316 lines); truncated tail excluded: 0 bytes in all 6 (each
   partial trace ended on a line boundary).
5. Batch check on all 160 runs - recovery_batch_check.json (58fe6763): PASS. 160 / 160 (configuration, seed) pairs logged
   exactly once with exit=0 (140 runs.log + 20 runs_recovery.log); every run has exactly the 8-file output set;
   0 configuration mismatches (run, attacker fraction, drop probability, attack mode, number of insiders, routing,
   hop-by-hop, priority scale, observed-trust weight, propagation); median sensor speed 0.3 m/s in all 160 (max deviation
   0.0); cv.py c525c3db, CA_THRESHOLDS.json 7af38157, TRAINING_MODELS a590e609, FROZEN_MODEL 0c72bb80, plan / amendment /
   gate / stop records, validation and gate result files, prospective-study frozen code: unchanged.
   Checks used code/recovery_checks.py (aebdb5a3); no outcome field was read.
6. Post-run integrity: original simulator (aee01473 / 54e444ed / 871c50fc), instrumented build (0a26a6d7 / d33d0918) and
   wrapper (c7fb2e55) identical to batch start; freeze-v3 and authoritative manifests OK; 0 repository files newer than the
   workspace; 0 files in the 140 original run directories modified after recovery start; workspace MANIFEST.md5 45 / 45 OK.
   All 160 run directories then locked read-only.
7. Emulation (frozen emulator via cv.py emulate, detached): 16:36:06-16:38:15, 160 / 160 "emulated", 0 other log lines,
   xargs_exit=0; table set exactly the planned 160; locked; MANIFEST_OPPS.md5 (2907ef0a) written before any scoring.
8. ONE extraction (16:38:38-16:39:35, 160 networks, exit 0) and ONE evaluation (to 16:43:27, exit 0) with the frozen
   evaluator cv.py (c525c3db) and frozen thresholds; out/per_network.json (ba739bc3), out/results.json (1628174e), locked.
   No interim look, no seed replacement, no exclusion; networks without active droppers kept (CL03: 40; ENV: 1), contributing
   honest negatives only, as in the frozen code.

## Notes found after the evaluation (recorded, nothing changed)
- CA-max and CAb-max frozen thresholds equal 1.0, the maximum attainable score (s = d - b - 0.4u = 1 for a judged pair whose
  observations are all misses in GOOD state). With the pre-registered rule "flag iff score > threshold" these two rules
  can never flag. This was already visible in frozen/CA_THRESHOLDS.json at freeze time and was not raised then. Their
  operating-point rows (0 detections, 0 false alarms everywhere) are therefore uninformative; their AUC contrasts are
  rank-based and unaffected.
- PLAN_FINAL.md lists "over-dispersion" among secondary false-alarm outputs; the frozen cv.py does not compute an explicit
  over-dispersion statistic (it reports per-network median / max / share > 5 % / > 10 % and cluster-bootstrap intervals).
  No statistic was added after the results were seen.
- DEVIATIONS.md was appended (append-only) after MANIFEST.md5; its earlier version (in MANIFEST.md5) is an exact byte
  prefix of the current file. MANIFEST_FINAL.md5 records the final state; MANIFEST.md5 is not overwritten.

Results: COMPARISON_REPORT.md.
