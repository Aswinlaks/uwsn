#!/usr/bin/env python3
"""Deviation D2 of the comparison-figure study (../FIGSTUDY_DEVIATION_D2.md): recompute the descriptive difference
'CCMF minus the best published-method variant' without EAQTE, with the frozen code (code/ffig.py), the same networks and
the same bootstrap draws, and assert that every other value equals the locked result file.
Writes figstudy/out/figstudy_supp_D2.json. Usage: fig_supp.py (after the main evaluation is locked)"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); sys.dont_write_bytecode = True
import ffig                                                              # noqa: E402

LOCKED = f"{ffig.FDIR}/out/figstudy_results.json"
OUT = f"{ffig.FDIR}/out/figstudy_supp_D2.json"
PUB4 = ("g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1", "WATCHDOG")


def strip(r):
    r = json.loads(json.dumps(r))
    for c in r["configs"].values():
        c["truthful"].pop("delta_vs_best")
        for s in c.get("lying_share", {}).values():
            s.pop("delta_vs_best")
    return r


def main():
    assert os.path.exists(LOCKED) and not os.path.exists(OUT)
    assert ffig.METHODS == ("v4", "g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1", "EAQTE", "WATCHDOG")   # all five still scored
    ffig.PUB = PUB4                          # the only change: the comparator set of delta_vs_best (read at call time)
    ffig.run(ffig.load(), ffig.PART, OUT, check=True, Bn=ffig.B)
    A, B = json.load(open(LOCKED)), json.load(open(OUT))
    assert json.dumps(strip(A), sort_keys=True) == json.dumps(strip(B), sort_keys=True), "values other than the delta differ"
    print("D2: every value other than delta_vs_best is identical to the locked result file")


if __name__ == "__main__":
    main()
