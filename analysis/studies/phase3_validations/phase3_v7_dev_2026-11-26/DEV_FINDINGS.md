# v7 development findings (DEVELOPMENT ONLY; spent networks of validation 8 = T5V)

## 1. Clustered vouching (CLU75), diag_clu.py, 2026-11-26 19:48
AUC_all (worse placement): v5 0.5629, v6 0.8136, M1 labelled set without the confidence rule 0.8220, every observer
M1 labels insider 0.8196, oracle (every insider observer discredited) 0.8767.
- v6 fell back to v5 in 18% of networks. Oracle only where v6 fell back: 0.8475; oracle only where it overrode: 0.8429.
  The gap to the oracle splits about evenly between the fallback networks and partial discrediting (9.7 of 14.8 liars).
- Several networks have WRONG fits with large margins (labelled set mostly honest; margins 30-285): mirror labellings
  when colluders are a local majority. The confidence rule cannot catch them.
- Conclusion: no cheap fix; dropping the confidence rule gains only +0.008. Needs new evidence or a new model (journal).

## 2. A pooled clear-channel component (diag_fusion.py), 2026-11-26 19:44-20:46
H3 = mean of the robust z of v4's two medians and of a pooled component (all kept observers' GOOD rows of x:
sum w (y - q) / (sum w + lambda)), on v6's own rows; reference from each channel's commissioning networks.
v6 reproduced exactly in every network (asserted).
| family | cells H3 > v6 | H3 - v6 range | note |
| truthful (13) | 11 | -0.0026 (NOISE_S30) .. +0.0087 (PHYS8_S75) | PHYS8 truthful 0.7981 -> 0.8068 (watchdog 0.8037) |
| worst (11) | 9 | -0.0016 (CLU75) .. +0.0083 (PHYS8_S75) | |
| camouflaged (11) | 9 | -0.0020 (CLU75) .. +0.0065 (PHYS8_S75) | |
| vouching (11) | 6 | -0.0063 (PHYS8_S75) .. +0.0042 (ENV) | undiscredited vouchers dilute the pooled sum |
Mean gain about +0.002. Pooled alone and H2 (pooled + Signori median) were worse than H3.
- Conclusion: small, mixed gains; it would likely turn the one unsupported cell (T|PHYS8_S75) into a supported
  non-inferiority cell, at a small cost under vouching on fading channels, CAD and CLU. Not clearly worth a new
  version and a new registered validation; decision left to the user.

## 3. Stratum-aware credibility (m1s_model.py; diag_clu2.py, diag_cred_all.py, analyze_v7cand.py), 2026-11-26 21:55-22:57
P(T_e = 1 | z_x) = f_c r_{z_x}, f_c = (1 - q_c) / (1 - m) from the clean values (r_0 = 1), instead of one rate per class.
- CLU75 vouching, 200 validation-8 networks: v6 0.8136; new model, fallback to v5: 0.8309 (10.08 liars / 0.34 honest
  discredited per network; gate passed 79%); its labelled set without the confidence rule 0.8450; fallback to v6's
  decision 0.8328; oracle 0.8767. Its gates are higher than v6's on STD (408 vs 154) and PHYS8 (530 vs 170).
- Every cell, 50 networks each, fallback to v5: vouching PHYS8_S75 -0.0276 (confident in 16% of networks only) ->
  fallback changed to v6's own decision. With it (credC): truthful 0 everywhere; worst ENV +0.0044, PHYS8 +0.0048;
  camouflaged ENV +0.0029, PHYS13_S30 -0.0047; vouching CLU75 +0.0177, PHYS13_S30 +0.0085, PHYS13_S75 +0.0035; all
  other cells within +-0.001.
## 4. The v7 candidate (credC + pooled component), same 50 networks per cell, minus v6
- truthful 11/13 higher (PHYS8_S75 +0.0096; AF30 -0.0008, NOISE_S30 -0.0033); worst 11/11 higher (+0.0008..+0.0143);
  camouflaged 10/11 (PHYS13_S30 -0.0010); vouching 8/11 (CLU75 +0.0158, PHYS13_S30 +0.0106; PHYS8_S75 -0.0079, S75
  -0.0004, CAD75 -0.0005).
- Rejected: pooling only where nobody is discredited (vouching ENV -0.0044, CAD75 -0.0077, PHYS8_S75 -0.0089: those
  are the networks where vouchers went undetected).
- Pooled hold-out (validation 7 networks, v6's set): vouching PHYS8_S75 -0.0151, CAD75 -0.0064, CLU75 -0.0034,
  PHYS13_S30 -0.0033; worst/camouflaged CAD75 about -0.005.
