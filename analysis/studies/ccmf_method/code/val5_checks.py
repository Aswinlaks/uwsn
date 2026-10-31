#!/usr/bin/env python3
"""Validation-5 run integrity checks: the validation-4 checks (val4_checks.py: sims, opps, complete) applied to the
validation-5 runs (S75 and AF30, seeds 831-1230). Usage: val5_checks.py sims | opps | complete"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import val4_checks as b                                                  # noqa: E402
b.V = f"{ROOT}/val5"
b.SEEDS = {"S75": range(831, 1231), "AF30": range(831, 1231)}
b.RUNS = [(c, n) for c in b.SEEDS for n in b.SEEDS[c]]
b.SPEED_RUNS = {c: (b.SEEDS[c][0], b.SEEDS[c][0] + 24, b.SEEDS[c][-1]) for c in b.SEEDS}

if __name__ == "__main__":
    sys.exit(0 if {"sims": b.sims, "opps": b.opps, "complete": b.complete}[sys.argv[1]]() else 1)
