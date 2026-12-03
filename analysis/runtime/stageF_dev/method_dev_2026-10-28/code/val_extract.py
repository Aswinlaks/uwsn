#!/usr/bin/env python3
"""Validation extraction runner: calls the sealed md.py functions unchanged (extract_one, extract_dt_one) for part V."""
import os, sys
from multiprocessing import Pool
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import md                                                               # noqa: E402

if __name__ == "__main__":
    J = md.jobs("V")
    assert len(J) == 350 and all(os.path.exists(j[3]) for j in J)
    with Pool(6, initializer=md._init) as pool:
        a = pool.map(md.extract_one, J, chunksize=1)
    with Pool(6) as pool:
        b = pool.map(md.extract_dt_one, J, chunksize=1)
    nets = md.load("V")                                                  # asserts dt <= 8 s equals the stored BAD flags
    print("extracted", len(a), "dt", len(b), "loaded", len(nets))
