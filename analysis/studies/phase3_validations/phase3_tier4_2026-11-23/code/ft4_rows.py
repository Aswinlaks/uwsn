#!/usr/bin/env python3
"""Tier 4 DEVELOPMENT: per-row event structure from an O1 observer table (rows in the order of the frozen extraction,
OTHER-UP rows skipped). For each scored row: rank, number of eligible candidates, and the suppression class of a SILENT
row from the observer's own rows of the same upstream transmission (o, u, s, p):
  0 = not silent; 1 = SUP (a better-ranked candidate was heard forwarding it: an expected, benign silence);
  2 = OVER (no better-ranked candidate forwarded it but a worse-ranked one did: the node should have forwarded first);
  3 = NONE (no candidate of this transmission was heard forwarding it)."""
import collections as C, csv, os, sys
import numpy as np


def event_rows(tab):
    R = []
    with open(tab, newline="") as fh:
        for r in csv.DictReader(fh):
            R.append((int(r["o"]), int(r["x"]), int(r["u"]), int(r["s"]), int(r["p"]), float(r["t0"]), int(r["rank"] or 0),
                      int(r["n_elig"] or 0), r["out"]))
    grp = C.defaultdict(list)
    for i, (o, x, u, s, p, t0, rk, ne, out) in enumerate(R):
        grp[(o, u, s, p, t0)].append(i)
    cls = np.zeros(len(R), np.int8)
    for key, I in grp.items():
        fwd = [R[i][6] for i in I if R[i][8] in ("MATCH", "OTHER-UP")]
        for i in I:
            if R[i][8] != "SILENT":
                continue
            rk = R[i][6]
            cls[i] = 1 if any(f < rk for f in fwd) else (2 if fwd else 3)
    keep = np.array([r[8] != "OTHER-UP" for r in R])
    rank = np.array([r[6] for r in R], np.int16); ne = np.array([r[7] for r in R], np.int16)
    t0 = np.array([r[5] for r in R], float)
    return {"cls": cls[keep], "rank": rank[keep], "n_elig": ne[keep], "t0": t0[keep],
            "o": np.array([r[0] for r in R], np.int32)[keep], "x": np.array([r[1] for r in R], np.int32)[keep]}
