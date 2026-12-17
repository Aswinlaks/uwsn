# CCMF v7 development (DEVELOPMENT ONLY), started 2026-11-26 19:30 IST

User's instruction (2026-11-26): "proceed with improving the results and addressing the existing limitations so that the
paper is suitable for publication".

Targets (limitations of CCMF v6 in validation 8 = Tier 5, osf.io/jyu5q):
1. V|CLU75: v6 0.814 vs oracle 0.877 (clustered vouching colluders).
2. T|PHYS8_S75: v6 0.798 vs Watchdog 0.804 (truthful, 8 dB fading), not shown non-inferior.
3. Compact mode: 41/46 (misses T|NOISE_S75, T|PHYS8_S75, K|PHYS8_S75, T|CAD75, K|CLU75).

Data: ONLY networks already spent by their own registered validations:
- DEV-A (tuning): validation 7 = Tier 4 validation networks (T4V, seeds 3501-3740), 12 conditions + 4 commissioning.
- DEV-B (hold-out check): validation 8 = Tier 5 validation networks (T5V, seeds 3801-4040), 13 conditions + 4 comm.
- Tier 5 on-off development networks (T5D 3742-3771).
No new network is simulated here. Any v7 claim must come from a NEW registered validation (validation 9) on fresh
seeds from the reserve (4041-4999), with its own plan, freeze and OSF registration.
Frozen folders are read only; nothing is written outside this folder.
