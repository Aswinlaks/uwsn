#!/usr/bin/env python3
"""Tier 4 DEVELOPMENT check (development seeds only): the current simulator binary (simcopy3 after Tier 3, every
addition off by default) re-simulates stored Tier 2 development networks; the frozen O1 emulator's observer table of
the new run must equal the stored one byte for byte. Usage: ft4_determinism.py <scratch dir>"""
import filecmp, os, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from ft4_common import T2                                                        # noqa: E402
sys.path.insert(0, f"{T2}/code")
import ft2_dev as F2                                                             # noqa: E402
out = sys.argv[1]; res = []
for c in ("CAD75", "CLU75", "PHYS13_S75"):
    rd = f"{out}/{c}_1401"; tab = f"{out}/O1_{c}_1401.csv"
    if not os.path.exists(f"{rd}/stderr.log"):
        r = subprocess.run(f"{F2.RUN} {rd} --run=1401 --routing=trustq --priorityScale=0{F2.CONDS[c]}", shell=True, capture_output=True, text=True)
        print(r.stdout.strip())
    if not os.path.exists(tab):
        F2._emu((c, 1401, rd, tab, "DET"))
    same = filecmp.cmp(tab, f"{T2}/dev/opps/O1_{c}_run_1401.csv", shallow=False)
    res.append((c, same)); print(c, "observer table identical to the stored Tier 2 development run:", same, flush=True)
assert all(s for _, s in res)
