#!/usr/bin/env python3
"""Tier 4 DEVELOPMENT check: the current binary re-simulates two stored validation-4 networks (S75 run 631, NOISE_S75
run 731; their results are already reported); the frozen O1 emulator's table must equal the stored one byte for byte.
Usage: ft4_determinism2.py <scratch dir>"""
import filecmp, os, subprocess, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from ft4_common import T2, MDR                                                   # noqa: E402
sys.path.insert(0, f"{T2}/code")
import ft2_dev as F2                                                             # noqa: E402
import ft4_val as FV                                                             # noqa: E402  (condition options)
out = sys.argv[1]; res = []
for c, n in (("S75", 631), ("NOISE_S75", 731)):
    rd = f"{out}/{c}_{n}"; tab = f"{out}/O1_{c}_{n}.csv"
    if not os.path.exists(f"{rd}/stderr.log"):
        r = subprocess.run(f"{F2.RUN} {rd} --run={n} --routing=trustq --priorityScale=0{FV.OPT[c]}", shell=True, capture_output=True, text=True)
        print(r.stdout.strip())
    if not os.path.exists(tab):
        F2._emu((c, n, rd, tab, "DET"))
    same = filecmp.cmp(tab, f"{MDR}/val4/opps/O1_{c}_run_{n}.csv", shallow=False)
    res.append(same); print(c, n, "observer table identical to the stored validation-4 run:", same, flush=True)
assert all(res)
