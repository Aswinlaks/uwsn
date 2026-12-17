#!/usr/bin/env python3
"""Writes ../MANIFEST_TIER4_FREEZE.md5 once: the plan, the seed registry and its Tier 4 addendum, the Tier 4 code and
every project module it imports, the frozen observer emulator and its frozen files, the frozen values, the
development records, the two new comparators' papers, and the simulator binary, its libraries and patched sources
(the binary is the one frozen by Tier 3, md5 d8ea4246...)."""
import glob, hashlib, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T4 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import ft4_val, ft4_dev                                                   # noqa: E402,F401  (pull in every import)
DEV = os.path.expanduser("~/uwsn-runs/stageF_dev"); MD = f"{DEV}/method_dev_2026-10-28"
T2 = f"{DEV}/phase3_tier2_2026-11-22"; S3 = f"{T2}/simcopy3/ns-3.41"
M = f"{T4}/MANIFEST_TIER4_FREEZE.md5"; assert not os.path.exists(M)
P = {f"{T4}/TIER4_PLAN.md", f"{DEV}/PHASE3_SEED_REGISTRY.md", f"{DEV}/PHASE3_SEED_REGISTRY_TIER4_ADDENDUM.md",
     f"{T2}/code/runargs_sc3.sh", f"{MD}/VALIDATION4_FROZEN.json", f"{MD}/out/calib.json",
     f"{T4}/dev/dev_results.pkl", f"{T4}/dev/dev_run.log", f"{T4}/dev/determinism.log", f"{T4}/dev/determinism2.log"}
P |= set(glob.glob(f"{HERE}/*.py")) | set(glob.glob(f"{T4}/lit_oa/*/paper.pdf"))
P |= {m.__file__ for m in list(sys.modules.values()) if getattr(m, "__file__", None) and m.__file__.startswith(DEV)}
P |= set(glob.glob(f"{DEV}/bpipe_dev/*.py"))
sys.path.insert(0, f"{DEV}/bpipe_dev")
import bpipe_common as BC                                                 # noqa: E402  (the emulator's own frozen files)
P |= set(BC.FROZEN_MD5)
P |= {f"{S3}/build/scratch/ns3.41-uwsn-trustq-attack-default"} | set(glob.glob(f"{S3}/build/lib/*.so"))
P |= {f"{S3}/src/aqua-sim-ng/model/{f}" for f in ("aqua-sim-phy-cmn.h", "aqua-sim-phy-cmn.cc", "aqua-sim-routing-trustq-vbf.h",
                                                   "aqua-sim-routing-trustq-vbf.cc")} | {f"{S3}/scratch/uwsn-trustq-attack.cc"}
P = {p for p in P if "__pycache__" not in p}
missing = [p for p in P if not os.path.isfile(p)]; assert not missing, missing
with open(M, "x") as fh:
    for p in sorted(P):
        fh.write(f"{hashlib.md5(open(p, 'rb').read()).hexdigest()}  {p}\n")
print("manifest:", len(P), "files")
