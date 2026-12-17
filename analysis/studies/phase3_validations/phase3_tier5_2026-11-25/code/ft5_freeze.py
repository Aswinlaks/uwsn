#!/usr/bin/env python3
"""Writes ../MANIFEST_TIER5_FREEZE.md5 ONCE, only when run as `ft5_freeze.py freeze` (importing this file does
nothing; Tier 4's freeze was triggered once by an import). Contents: the plan, the seed registry and its Tier 4 and
Tier 5 addenda, the Tier 5 code and every project module it imports, the frozen observer emulator and its frozen files,
the frozen values, the development records, and the simulator binary, its libraries and patched sources."""
import glob, hashlib, os, sys
sys.dont_write_bytecode = True


def freeze():
    HERE = os.path.dirname(os.path.abspath(__file__)); T5 = os.path.abspath(os.path.join(HERE, ".."))
    sys.path.insert(0, HERE)
    import ft5_val, dev_onoff_eval                                            # noqa: F401  (pull in every import)
    DEV = os.path.expanduser("~/uwsn-runs/stageF_dev"); MD = f"{DEV}/method_dev_2026-10-28"
    S5 = f"{T5}/simcopy5/ns-3.41"; M1D = f"{DEV}/phase3_m1_dev_2026-11-25"
    M = f"{T5}/MANIFEST_TIER5_FREEZE.md5"; assert not os.path.exists(M), "already frozen"
    P = {f"{T5}/TIER5_PLAN.md", f"{DEV}/PHASE3_SEED_REGISTRY.md", f"{DEV}/PHASE3_SEED_REGISTRY_TIER4_ADDENDUM.md",
         f"{DEV}/PHASE3_SEED_REGISTRY_TIER5_ADDENDUM.md", f"{T5}/patch_onoff.py", f"{T5}/dev_determinism.log",
         f"{T5}/dev/dev_onoff_scores.pkl", f"{T5}/dev/code_test.log", f"{T5}/dev/dryrun.log", f"{T5}/dev/dryrun/tier5_report.txt",
         f"{T5}/dev/dryrun/out/tier5_results.json", f"{MD}/VALIDATION4_FROZEN.json", f"{MD}/out/calib.json"}
    P |= set(glob.glob(f"{HERE}/*.py")) | set(glob.glob(f"{HERE}/*.sh"))
    P |= set(glob.glob(f"{M1D}/code/*.py")) | {f"{M1D}/out/{f}" for f in ("ceiling.pkl", "ceiling_run.log", "m1_dev.pkl", "m1_dev_run2.log",
                                                                             "m1_dev_run1_no_v5_start.pkl", "m1_dev_run1_no_v5_start.log",
                                                                             "m1_robust.pkl", "m1_robust_run.log",
                                                                             "m1_amb_dev.pkl", "m1_amb_dev_run.log", "m1_final_dev_table.pkl",
                                                                             "m1_robust_v6.pkl", "m1_robust_v6_run.log")}
    P |= {m.__file__ for m in list(sys.modules.values()) if getattr(m, "__file__", None) and m.__file__.startswith(DEV)}
    P |= set(glob.glob(f"{DEV}/bpipe_dev/*.py"))
    sys.path.insert(0, f"{DEV}/bpipe_dev")
    import bpipe_common as BC                                                 # the emulator's own frozen files
    P |= set(BC.FROZEN_MD5)
    P |= {f"{S5}/build/scratch/ns3.41-uwsn-trustq-attack-default"} | set(glob.glob(f"{S5}/build/lib/*.so"))
    P |= {f"{S5}/src/aqua-sim-ng/model/{f}" for f in ("aqua-sim-phy-cmn.h", "aqua-sim-phy-cmn.cc", "aqua-sim-routing-trustq-vbf.h",
                                                       "aqua-sim-routing-trustq-vbf.cc")} | {f"{S5}/scratch/uwsn-trustq-attack.cc"}
    P = {p for p in P if "__pycache__" not in p}
    missing = [p for p in P if not os.path.isfile(p)]; assert not missing, missing
    with open(M, "x") as fh:
        for p in sorted(P):
            fh.write(f"{hashlib.md5(open(p, 'rb').read()).hexdigest()}  {p}\n")
    print("manifest:", len(P), "files")


if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "freeze":
    freeze()
