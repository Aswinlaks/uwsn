#!/usr/bin/env python3
"""Post hoc diagnostic of the comparison-figure study (written after its results, to explain the drop-probability-1.0
setting): per configuration, how many active droppers ever appear as a candidate in any observer's opportunity rows.
A node that is never a candidate cannot be judged by any passive method. Reads the extracted networks only.
Writes figstudy/out/figstudy_visibility.json."""
import json, os, pickle, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import ffig                                                              # noqa: E402

out = {}
for c in ffig.CFG:
    tot = seen = 0
    for n in ffig.SEEDS:
        net = pickle.load(open(f"{ffig.md.EXT}/{ffig.PART}_{c}_{n}.pkl", "rb"))
        act = set(net["active"]); tot += len(act); seen += len(act & set(net["x"].tolist()))
    out[c] = {"active_droppers": tot, "ever_a_candidate": seen}
p = f"{ffig.FDIR}/out/figstudy_visibility.json"; assert not os.path.exists(p)
json.dump(out, open(p, "x"), indent=1); print(json.dumps(out))
