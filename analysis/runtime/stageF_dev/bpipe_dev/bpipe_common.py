"""DEVELOPMENT-ONLY / B-PIPE OFFLINE EMULATOR - NOT FINAL EVIDENCE.
Shared paths, guards and population table for the B-PIPE development artifact (approved 2026-10-14).
Observer-side safe: imports only the frozen observer.py / geom.py (never truth.py)."""
import hashlib, os, sys

sys.dont_write_bytecode = True
BANNER = "DEVELOPMENT-ONLY / B-PIPE OFFLINE EMULATOR - NOT FINAL EVIDENCE"
REPO = os.environ.get("UWSN_ROOT") or "/home/aswinlaks/ns-allinone-3.41/ns-3.41"   # the checkout (set by the run scripts)
E1CODE = f"{REPO}/analysis/stageE/e1"
RUNS = (os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"))
DEV = f"{RUNS}/stageF_dev"
HERE = f"{DEV}/bpipe_dev"
sys.path.insert(0, E1CODE)

FROZEN_MD5 = {f"{E1CODE}/observer.py": "45d79f770c13f151bddee86b09bf96f6",
              f"{E1CODE}/geom.py": "413d4f60b4efcdb125bf00c65d792e09",
              f"{E1CODE}/calibrate.py": "17b4b39af32b64cbb7eaaeb003216069",
              f"{E1CODE}/calibrate_rev4.py": "830a3733f378fb04a4680e43d0c60cf6"}

POPS = {"E1_clean": (f"{RUNS}/stageE/E1", tuple(range(12, 22))),
        "F0d_clean": (f"{DEV}/F0d_clean", tuple(range(2, 12))),
        "E2_p075": (f"{RUNS}/stageE/E2/p075", tuple(range(2, 12))),
        "E2_p100": (f"{RUNS}/stageE/E2/p100", tuple(range(2, 12)))}
CAL_POP = "E1_clean"                     # the ONLY population calibration may read
N_REF = 14                               # frozen judged rule (E2-4), used for both methods
NS = 2401                                # frozen stratum minimum size (calibrate.py l.12)


def rundir(pop, run):
    return f"{POPS[pop][0]}/run_{run}"


def target(pop, run):
    """Existing O1 opportunity file (parity target) and the manifest that records its md5."""
    if pop == "F0d_clean":
        return (f"{DEV}/results/F3_A2_baseline_Tinf/F0d_run_{run}_opportunities.csv", f"{DEV}/F3_A2_OUTPUTS.md5",
                f"results/F3_A2_baseline_Tinf/F0d_run_{run}_opportunities.csv")
    p = f"{POPS[pop][0]}/run_{run}/e1_opportunities.csv"
    return p, f"{DEV}/INPUTS.md5", p


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


class GuardFailure(SystemExit):
    pass


def require(cond, msg):
    if not cond:
        raise GuardFailure(f"GUARD FAILED: {msg}")


def check_frozen():
    for p, m in FROZEN_MD5.items():
        require(md5(p) == m, f"frozen file changed: {p}")


def recorded_md5(manifest, key):
    for ln in open(manifest):
        h, _, name = ln.rstrip("\n").partition("  ")
        if name.strip() == key:
            return h
    raise GuardFailure(f"GUARD FAILED: {key} not recorded in {manifest}")


def out_path(root, mode, pop, run):
    require(os.path.abspath(root).startswith(HERE + "/"), "write boundary: outputs must stay inside bpipe_dev/")
    return f"{root}/{mode}/{pop}_run_{run}.csv"
