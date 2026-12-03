#!/usr/bin/env python3
"""Diagnostic added after the sensitivity results (not part of SENSITIVITY_PLAN.md): why windows of 12 and 16 s gave the
same channel state as 8 s. Counts, over the observers' rows of E1 and of validations 4 and 5, the time from t0 to the
first undecodable arrival at the observer (the stored dt). Writes ../sens/out/sens_dt_gap.json. Reads only."""
import glob, json, os
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
OUT = f"{ROOT}/sens/out/sens_dt_gap.json"
EDGES = [0, 1, 2, 4, 6, 8, 12, 16, 30, 60, float("inf")]
res = {"banner": "diagnostic added after the sensitivity results: time from t0 to the first undecodable arrival", "parts": {}}
for part in ("E1", "V4", "V5"):
    d = np.concatenate([np.load(f) for f in sorted(glob.glob(f"{ROOT}/out/ext_dt/{part}_*.npy"))])
    h = np.histogram(np.where(np.isfinite(d), d, 1e18), bins=EDGES[:-1] + [1e19])[0]
    res["parts"][part] = {"rows": int(d.size), "no_later_arrival": int((~np.isfinite(d)).sum()),
                          "rows_in": {f"({a:g},{b:g}]": int(c) for a, b, c in zip(EDGES[:-1], EDGES[1:], h)},
                          "rows_in_8_16": int(((d > 8) & (d <= 16)).sum()), "rows_in_6_8": int(((d > 6) & (d <= 8)).sum())}
v = [res["parts"][p] for p in ("V4", "V5")]
res["validations_4_5"] = {"rows": sum(x["rows"] for x in v), "rows_in_8_16": sum(x["rows_in_8_16"] for x in v)}
assert not os.path.exists(OUT)
json.dump(res, open(OUT, "x"), indent=1)
print(json.dumps(res["validations_4_5"]), {p: res["parts"][p]["rows_in_8_16"] for p in res["parts"]}); print("written", OUT)
