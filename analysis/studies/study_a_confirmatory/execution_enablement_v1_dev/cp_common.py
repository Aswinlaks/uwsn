"""DEVELOPMENT-ONLY / CONFIRMATORY PIPELINE v1 - EXECUTION-CAPABLE COPY (execution enablement v1) - NOT FINAL EVIDENCE.
Copy of confirm_pipeline_v1/cp_common.py (locked, unchanged) with ONE change: the master switch REAL_DATA_ENABLED = True.
Every real-data path still needs its own individual approval fields (all null in the configurations), so every gate stays
closed until a separately approved approval configuration exists. Paths, population table, gates, config loader and
frozen table are unchanged. Every real-data entry point must call require_gate().
Four separate gates; each needs its own approval reference; a label approval never opens scoring or evaluation."""
import hashlib, json, os, sys

sys.dont_write_bytecode = True
BANNER = "DEVELOPMENT-ONLY / CONFIRMATORY PIPELINE v1 (execution-capable copy, enablement v1) - NOT FINAL EVIDENCE"
REPO = os.path.expanduser("~/ns-allinone-3.41/ns-3.41")
E1CODE = f"{REPO}/analysis/stageE/e1"
E2DIR = f"{REPO}/analysis/stageE/e2"
RUNS = os.path.expanduser("~/uwsn-runs")
DEV = f"{RUNS}/stageF_dev"
HERE = f"{DEV}/confirm_pipeline_v1"
BPIPE_DIR, BPEVAL_DIR, PRECHECK_DIR = f"{DEV}/bpipe_dev", f"{DEV}/bpeval_dev", f"{DEV}/precheck_dev"

REAL_DATA_ENABLED = True           # MASTER SWITCH ON (enablement v1, authorised 2026-10-17); individual approvals still required.

FROZEN_MD5 = {f"{E2DIR}/e2_evaluate.py": "e65000be640e4153809ed31a4d5cd647",
              f"{E1CODE}/observer.py": "45d79f770c13f151bddee86b09bf96f6",
              f"{PRECHECK_DIR}/precheck_core.py": "dcb2c3a28712470f0958fca3d71425fb",
              f"{BPIPE_DIR}/bpipe_emulate.py": "6564b6368fe1c78f69da7fc567b42933",
              f"{BPIPE_DIR}/bpipe_common.py": "4bf491a01910a2435688c97e131f5fdd",
              f"{BPEVAL_DIR}/bpeval_validate.py": "49d72bcba62e938d321fbb55b18cc083",
              f"{BPEVAL_DIR}/bpeval_common.py": "c08f0a0c9072160f22b6edf3b870252b"}

# Confirmatory population (primary p = 0.75). The run root does not exist; nothing is simulated by this pipeline.
POPULATIONS = {"C_p075": {"root": f"{RUNS}/stageG_confirm/p075", "seeds": tuple(range(41, 51)), "drop_probability": 0.75,
                          "command_template": "analysis/runargs.sh {root}/run_{n} --run={n} --routing=trustq "
                                              "--priorityScale=0 --attackerFraction=0.2 --dropProbability=0.75"}}

GATES = {"seed_provenance": "approval_seed_provenance",
         "emulation_real_data": "approval_emulation_real_data",
         "label_only_precheck": "approval_label_only_precheck",
         "scoring_evaluation": "approval_scoring_evaluation"}
GATE_NEEDS = {"emulation_real_data": ("seed_provenance", "emulation_real_data"),
              "label_only_precheck": ("seed_provenance", "label_only_precheck"),
              "scoring_evaluation": ("seed_provenance", "scoring_evaluation")}
CONFIG_FIELDS = ("config_version", "approval_seed_provenance", "approval_emulation_real_data",
                 "approval_label_only_precheck", "approval_scoring_evaluation", "population", "seeds",
                 "epsilon", "alpha", "delta", "verdict_wording_ref")


class GateClosed(PermissionError):
    pass


class GuardFailure(SystemExit):
    pass


def require(cond, msg):
    if not cond:
        raise GuardFailure(f"GUARD FAILED: {msg}")


def md5(path):
    h = hashlib.md5()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def check_frozen():
    for p, m in FROZEN_MD5.items():
        require(md5(p) == m, f"frozen dependency changed: {p}")


def load_config(path):
    """Fail-closed loader: the file must be a config (config_version set, all fields present); proposed-defaults
    documents and templates are not configs. Values are NOT validated as approved here; gates do that."""
    cfg = json.load(open(path))
    require(isinstance(cfg, dict) and not cfg.get("proposed_defaults"), "not a config (proposed defaults are not loadable)")
    missing = [k for k in CONFIG_FIELDS if k not in cfg]
    require(not missing, f"config fields missing: {missing}")
    require(cfg["config_version"] == "confirm_pipeline_v1", "config_version must be 'confirm_pipeline_v1'")
    return cfg


def gate_ok(cfg, gate, enabled=None):
    """True iff the master switch is on and every approval this gate needs is a non-empty string."""
    enabled = REAL_DATA_ENABLED if enabled is None else enabled
    if not enabled or gate not in GATE_NEEDS:
        return False
    return all(isinstance(cfg.get(GATES[g]), str) and cfg.get(GATES[g]).strip() for g in GATE_NEEDS[gate])


def require_gate(cfg, gate, enabled=None):
    if not gate_ok(cfg or {}, gate, enabled):
        raise GateClosed(f"GATE CLOSED: '{gate}' (master switch {'on' if (REAL_DATA_ENABLED if enabled is None else enabled) else 'off'}"
                         f"; needs approvals {[GATES[g] for g in GATE_NEEDS.get(gate, ())]})")


def confirm_out_path(mode, pop, run):
    return f"{HERE}/out/{mode}/{pop}_run_{run}.csv"


def inside(path, sub=""):
    p = os.path.abspath(path)
    require(p.startswith(os.path.join(HERE, sub).rstrip("/") + "/"), f"write boundary: {p}")
    require(not os.path.exists(p), f"{p} exists (refusing to overwrite)")
    return p
