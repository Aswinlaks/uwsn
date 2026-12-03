#!/usr/bin/env python3
"""Re-emulate one scenario-test O1 table into scen_test_verify/ (frozen emulator, check_frozen) for checksum comparison."""
import os, sys
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/bpipe_dev"))
import bpipe_emulate as E                                               # noqa: E402
from bpipe_common import check_frozen                                   # noqa: E402
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sc, seed = sys.argv[1], int(sys.argv[2])
out = f"{ROOT}/scen_test_verify/opps/O1_{sc}_run_{seed}.csv"; os.makedirs(os.path.dirname(out), exist_ok=True)
assert not os.path.exists(out)
check_frozen(); E.write(f"{ROOT}/scen_test/sims/{sc}/run_{seed}", seed, "O1", out); check_frozen()
print("verified-emulated", sc, seed)
