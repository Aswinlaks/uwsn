#!/usr/bin/env python3
"""Writes ../MANIFEST_TIER2_FREEZE.md5 once: the plan, the Tier 2 code and every project module it imports, the frozen
observer emulator, the frozen values, the seed registry, and the simulator binary, its libraries and its patched sources."""
import glob, hashlib, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T2 = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import ft3_val                                                            # noqa: E402,F401
DEV = os.path.expanduser("~/uwsn-runs/stageF_dev"); MD = f"{DEV}/method_dev_2026-10-28"; S3 = f"{T2}/simcopy3/ns-3.41"
M = f"{T2}/MANIFEST_TIER3_FREEZE.md5"; assert not os.path.exists(M)
P = {f"{T2}/TIER3_PLAN.md", f"{HERE}/ft3_val.py", f"{HERE}/ft3_freeze.py", f"{T2}/../phase3_tier1_2026-11-22/out/time_results.json", f"{DEV}/PHASE3_SEED_REGISTRY.md", f"{HERE}/ft2_val.py", f"{HERE}/ft2_dev.py", 
     f"{HERE}/runargs_sc3.sh", f"{MD}/VALIDATION4_FROZEN.json", f"{MD}/out/calib.json"}
P |= {m.__file__ for m in list(sys.modules.values()) if getattr(m, "__file__", None) and m.__file__.startswith(DEV)}
P |= set(glob.glob(f"{DEV}/bpipe_dev/*.py"))
import bpipe_common as BC                                                 # the emulator's own frozen files (observer, geometry)
P |= set(BC.FROZEN_MD5)
P |= {f"{S3}/build/scratch/ns3.41-uwsn-trustq-attack-default"} | set(glob.glob(f"{S3}/build/lib/*.so"))
P |= {f"{S3}/src/aqua-sim-ng/model/{f}" for f in ("aqua-sim-phy-cmn.h", "aqua-sim-phy-cmn.cc", "aqua-sim-routing-trustq-vbf.h",
                                                   "aqua-sim-routing-trustq-vbf.cc")} | {f"{S3}/scratch/uwsn-trustq-attack.cc"}
missing = [p for p in P if not os.path.isfile(p)]; assert not missing, missing
with open(M, "x") as fh:
    for p in sorted(P):
        fh.write(f"{hashlib.md5(open(p, 'rb').read()).hexdigest()}  {p}\n")
print("manifest:", len(P), "files")
