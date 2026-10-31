#!/usr/bin/env python3
"""Supplementary completeness check for the validation-3 simulations (added after deviation D2, before any emulation or
evaluation; read-only). The frozen val3_checks.py tests that output files exist but not that they are complete, and a
WSL crash can leave files empty or cut off. A run counts as complete when its outputs end with the markers written
only at the end of a simulation: the PHY log's final 'App packets sent' line, the last mobility sample at t = 2999.5 s,
the last energy sample at t = 2990 s, a two-line meta file, and non-empty trace, observed and trust files.
Usage: val3_complete_check.py"""
import os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
V = f"{ROOT}/val3/sims"
RUNS = [(c, n) for c in ("CL03", "CL06", "S75", "S30", "ENV", "V06", "AF30")
        for n in (range(531, 581) if c in ("CL03", "CL06") else range(531, 631))]


def last_line(p):
    with open(p, "rb") as f:
        f.seek(0, 2); size = f.tell(); f.seek(max(0, size - 4096))
        lines = f.read().decode("utf-8", "replace").rstrip("\n").split("\n")
    return lines[-1] if size else ""


def check(c, n):
    d = f"{V}/{c}/run_{n}"; bad = []
    try:
        if not last_line(f"{d}/stderr.log").startswith("App packets sent (correct PDR denominator): "):
            bad.append("stderr.log has no final summary line")
        if not last_line(f"{d}/v1_{n}_mobility.csv").startswith("2999.5,"):
            bad.append("mobility does not reach t = 2999.5 s")
        if not last_line(f"{d}/v1_{n}_energy.csv").startswith("2990,"):
            bad.append("energy does not reach t = 2990 s")
        if len(open(f"{d}/v1_{n}_meta.csv").read().strip().split("\n")) != 2:
            bad.append("meta is not header + one row")
        for f in (f"v1_{n}.tr", f"v1_{n}_observed.csv", f"v1_{n}_trust.csv"):
            if os.path.getsize(f"{d}/{f}") == 0:
                bad.append(f"{f} is empty")
    except OSError as e:
        bad.append(f"unreadable: {e}")
    return [f"{c} run_{n}: {b}" for b in bad]


if __name__ == "__main__":
    out = [b for c, n in RUNS for b in check(c, n)]
    print(f"COMPLETE {'PASS' if not out else 'FAIL'}: {len(RUNS)} runs checked, {len(out)} problems")
    for b in out[:50]:
        print(" ", b)
    sys.exit(0 if not out else 1)
