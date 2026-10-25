# Pre-run verification gate - record (2026-10-23T11:53:39+05:30)
Plan PLAN_FINAL.md md5 14b3f0c4 (frozen 11:45:16, before any evaluator code).
G1 PASS - all frozen artifacts verified by hash (frozen/: models, thresholds, scoring code, genuine-loss q_by_mode and code;
   emulator 6564b636 / 4bf491a0; observer 45d79f77, geom 413d4f60, calibrate 17b4b39a; simulator aee01473 / 54e444ed / 871c50fc).
G2 PASS - configurations as in the plan; every flag previously exercised and verified (meta fields; speed in mobility log);
   outputs isolated under this workspace (sims/<CONFIG>/run_<seed>, opps/O1_<CONFIG>_run_<seed>.csv); write-once ("x") outputs.
G3 PASS - evaluator code/pv.py written after the plan; frozen now (md5 5a2f94d0); gate script
   code/gate_check.py (efc753b2).
G4 PASS - dry run on 140 existing development networks (CL03=VA0 111-130, S75=VAL 111-130, S30=P030 131-150, ENV 191-210,
   V06=V1 151-170, AF30 171-190, CL06=V0 151-170): 311/311 checks reproduce recorded values (counts exact, AUC / means
   <= 1e-9): planning H1 all-node AUC and detections, validation record (3 observer models x R3/full7, clean FA 27/397,
   8/397), generalisation record (3 arms x 3 observer models x 4 methods; coverage; V0 clean FA), stealth p030 record,
   planning H2 / H3 population means, and byte-identical re-emulation of VAL A1 run 111.
G5 PASS (review) - unjudgeable nodes get -inf for that method only and stay in the denominators (selftest + H1
   reproduction); AUC uses average ranks (ties 1/2); clustering unit = network, methods paired within a replicate;
   replicates with an empty class are dropped and counted (valid_replicates); failed runs stop the study before
   extraction (handled outside the evaluator, per plan); excluded networks counted for H2 / H3.
G6 PASS - selftest: AUC with ties / -inf, Holm step-down (rejection and stopping cases, 3 and 5 tests), one-sided bootstrap p,
   Spearman edge cases; fixed-sequence H2 -> H3 implemented as written in evaluate().
Gate result: PASS -> the study may proceed to the seed non-use check and the 210 runs.
