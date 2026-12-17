#!/usr/bin/env python3
"""Writes ../MANIFEST_TIER1_FREEZE.md5 (once): the plan, the Tier 1 code, every project module these scripts import, the
frozen values and validated result files, and every data file the four parts read (extracted rows, observer tables,
per-run meta and trust files and traces of validations 4 and 5, E1 and the commissioning networks)."""
import glob, hashlib, os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ft1_common as F                                                   # noqa: E402
import ft1_ablation, ft1_time, ft1_cost, ft1_theory                      # noqa: E402,F401

RUNS = os.path.expanduser("~/uwsn-runs")
assert not os.path.exists(F.MANIFEST)
paths = {f"{F.ROOT}/TIER1_PLAN.md"} | set(glob.glob(f"{F.ROOT}/code/ft1_*.py"))
paths |= {m.__file__ for m in list(sys.modules.values()) if getattr(m, "__file__", None) and m.__file__.startswith(RUNS)}
for line in open(f"{F.MD}/MANIFEST_SENSITIVITY_FREEZE.md5"):           # frozen values, validated results, extracted rows
    paths.add(line.rstrip("\n").split("  ", 1)[1])
for p, c, n, rd, tab in F.jobs_full() + F.jobs_e1():
    paths.add(tab)
    for pat in ("*_meta.csv", "*_trust.csv", "*.tr.gz", "*.tr"):
        paths |= set(glob.glob(f"{rd}/{pat}"))
    for d, ext in (("ext", "pkl"), ("ext_dt", "npy"), ("ext_sp", "npz")):
        paths.add(f"{F.MD}/out/{d}/{p}_{c}_{n}.{ext}")
paths |= {f"{F.MD}/val4/out/val4_results.json", f"{F.MD}/val5/out/val5_results.json", f"{F.MD}/VALIDATION4_FROZEN.json"}
missing = sorted(p for p in paths if not os.path.isfile(p))
assert not missing, ("missing", missing[:5])
with open(F.MANIFEST, "x") as fh:
    for p in sorted(paths):
        h = hashlib.md5()
        with open(p, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        fh.write(f"{h.hexdigest()}  {p}\n")
print("manifest:", len(paths), "files ->", F.MANIFEST)
