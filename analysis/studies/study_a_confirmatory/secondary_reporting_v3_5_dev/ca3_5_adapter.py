#!/usr/bin/env python3
"""DEVELOPMENT-ONLY / CONFIRMATORY ADAPTER v3.5 (EXECUTION-CAPABLE; every gate still closed by its individual approvals)
- NOT FINAL EVIDENCE.
v3.5 = v3.4 (secondary_reporting_v3_4_dev/ca3_4_adapter.py, frozen in freeze v2, unchanged) plus ONE guard: the external PRECHECK-REFERENCE
(replay) guard. Whenever scoring / evaluation is approved, at the scoring entry point - after the module-isolation check, while the import
blocker still refuses every scoring / evaluator module, and BEFORE any calibration is loaded - the adapter (1) verifies the pinned reference
record (full md5 of result.json and MANIFEST.md5, the manifest relationship of all three records, provenance, pinned expected values, and the
exact-arithmetic epsilon decision); (2) re-hashes the inputs and recomputes the precheck from this run's own aligned inputs and captured labels
(cw_wiring.stage_precheck); (3) requires exact agreement with the reference: the complete precheck record (incl. the exact rational P string,
equal as a Fraction), the C1 / H / D sizes, the decision and epsilon, plus same seeds, parameters, data class, input hashes and emulation
record. Any missing / altered / malformed / inconsistent reference or any difference -> IntegrityError -> PIPELINE ANOMALY at "the precheck
replay check": no calibration loaded, no scoring, no evaluation, no verdict, no secondary metrics. Scoring with no reference is refused
(fail-closed). After the wiring returns, the run's own precheck must equal the replay; a NOT ESTIMABLE run with scoring approved is checked
against the reference before the secondary report (a mismatch is a PIPELINE ANOMALY). Precheck-only runs are unchanged. run_real() pins the
reference to the approved precheck attempt 2 (D10). The NumPy footprint manifest is the frozen v3.4 one (same path and hash).
v3.4 description follows (unchanged):
v3.4 = v3.3 (execution_enablement_v1_dev/ca3_3_adapter.py, locked, unchanged) plus ONE fix (the label-only precheck PIPELINE ANOMALY of
2026-10-17: the isolated label child could not import numpy, which is installed only in the user site-packages that `python -I` hides).
The label child keeps `-B -I`. Before the label function runs it (1) checks the Python version; (2) re-hashes the pinned numpy 1.23.5
footprint (numpy/, numpy.libs/, numpy-1.23.5.dist-info/; 867 files incl. 22 native libraries; compiled caches excluded) against the
pinned manifest; (3) disables compiled-cache use (sys.pycache_prefix -> an absent directory) so the hashed sources are what runs; (4)
installs a finder that resolves ONLY the top-level name `numpy`, ONLY to the pinned __init__.py - the user site-packages directory is
never put on sys.path, so unrelated user-site packages stay unimportable; (5) imports numpy and checks its version and resolved file.
After the label function returns, any loaded module from the user site-packages other than numpy is refused. Every failure is a
dependency error -> ProviderError -> PIPELINE ANOMALY (never NOT ESTIMABLE). Everything else is unchanged from v3.3; the
execution-capable cp_common is imported from execution_enablement_v1_dev (unchanged).
v3.3 = v3.2 (secondary_reporting_v3_2_dev/ca3_2_adapter.py, locked, unchanged) plus execution enablement v1 only: it imports
the execution-capable cp_common (master switch on) from this folder FIRST - before the wiring, which would otherwise put the
locked disabled copy first on sys.path - and refuses to load if any other cp_common is in use; the label child resolves
cp_common from this folder too; the pin table points at the execution-capable copy; the emulation-integrity gate accepts
records of wrapper v7 (confirm_emulation_v7_exec). Every function, gate, name, path and failure path is unchanged from v3.2.
v3.2 = v3.1 (secondary_reporting_v3_1_dev/ca3_1_adapter.py, locked, unchanged; its sr_secondary_v3_1.py is reused unchanged
from that folder) plus ONE fix (readiness finding F-1): before any opportunity table is opened, verify_emulation_tree()
requires a verified SUCCESSFUL emulation (D07 section 1 names, wrapper v6 format): no EMULATION_ANOMALY_RECORD.json;
exactly the 20 tables + EMULATION_RECORD.json + MANIFEST.md5, all regular files (no symlinks, no extra / missing /
duplicate entries, no path traversal); the manifest is byte-exactly the wrapper's success manifest for the record; the
record binds the simulation plan, batch, per-run provenance records and simulation manifest of the approved seed plan;
only then are the tables hashed (bytes) against the record. Any failure is a PIPELINE ANOMALY at "the emulation
integrity check" (no verdict; secondary INVALID_FOR_INTERPRETATION). Output names and destination are unchanged.
v3.1 = v3 (secondary_reporting_dev/ca3_adapter.py, locked, unchanged) plus D06 and score-consistency protection:
on verdict paths the secondary report reuses the exact per-pair score maps the frozen evaluator received (captured by a
pass-through wrapper at the ce_driver.evaluate call boundary, installed only after the scoring approval and removed
afterwards; arguments and return value untouched; no file changed), which must be unchanged after the evaluation and
equal - pair identities, judged flags, bit-exact r, no duplicated keys - an independent strict rescoring; on NOT
ESTIMABLE paths (the primary never scores) the strict rescoring is the only source. Any mismatch, and any secondary
interval PIPELINE ANOMALY, gives SECONDARY_ERROR with no metrics; a primary PIPELINE ANOMALY gives
INVALID_FOR_INTERPRETATION with the metrics withheld (sr_secondary_v3_1.py).
v3 = v2 (confirm_adapter_v2/ca2_adapter.py, locked, unchanged) plus the D05 secondary report: after the primary analysis,
secondary_report.json (false_alarm + detection_tdr; sr_secondary.py) is computed from the same inputs, labels and
calibrations, with the frozen E1 thresholds, inside its own failure trap so that it can never change the primary outcome
(result.json is produced exactly as in v2); it is written exclusively next to result.json and covered by MANIFEST.md5.
The analysis config schema is still the locked v2 schema.
v2 = v1 (confirm_adapter_dev/ca_adapter.py, locked, unchanged) plus: a finite timeout (LABEL_CHILD_TIMEOUT_S = 60 s) on the
label child, which runs in its own session and is killed as a whole process group on timeout (its output is discarded);
the versioned config schema config_schema_v2.json (md5-pinned; gamma, B, rng_seed, output_dir, opportunity_dir; no
defaults); and opportunity paths from the config's opportunity_dir instead of the locked confirm_pipeline_v1/out/.
Connects the verified wiring (cw_wiring.run_staged) to the existing providers without modifying them:
  opportunity tables  -> real_paths() (config opportunity_dir), strict validation and alignment in the wiring;
  labels              -> cp_label_gate.load_labels_label_only, run in a CHILD process (it imports e2_evaluate, which
                         loads numpy, truth and scoring helpers); only {"malicious", "active"} come back as JSON;
  calibration         -> bpeval_common.load_calibration behind the scoring_evaluation gate, structurally validated and
                         md5-checked against bpeval_common.FROZEN_MD5;
  evaluation          -> ce_driver.evaluate (via the wiring), D02 section 6 outputs checked and re-classified, written
                         exclusively to a new output directory (result.json, statement.txt, MANIFEST.md5).
Every failure after start-up becomes a D02 PIPELINE ANOMALY record with the evidence preserved. run_real() refuses at
the master switch before opening any file. No run setting has a default: all come from the config and must equal the
decision records (D01-D03, frozen E2-8), which are used here only to validate, never to fill in."""
import ast, json, math, os, re, signal, stat, subprocess, sys
from fractions import Fraction

sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__))
DEV = os.path.dirname(HERE)
ENABLEMENT = f"{DEV}/execution_enablement_v1_dev"   # execution enablement v1: the execution-capable cp_common (unchanged)
sys.path.insert(0, ENABLEMENT)
import cp_common as K                       # the EXECUTION-CAPABLE copy (master switch on), imported FIRST; asserted below
if K.__file__ != f"{ENABLEMENT}/cp_common.py":
    raise ImportError(f"adapter v3.5 must use the execution-capable cp_common ({ENABLEMENT}/cp_common.py), not {K.__file__}")
if f"{DEV}/confirm_wiring_dev" not in sys.path:
    sys.path.insert(0, f"{DEV}/confirm_wiring_dev")
import cw_wiring as W                       # verified wiring; puts the referenced stage folders on sys.path
if W.K is not K:                            # every module in this process must share the execution-capable copy
    raise ImportError("the wiring loaded a different cp_common than the execution-capable copy")
import bpeval_common as BC                  # calibration loader and its frozen md5 table (no file access at import)
import ce_core as X                         # standard library only: statements, classify, min_cap
V31 = f"{DEV}/secondary_reporting_v3_1_dev"
sys.path.insert(0, V31)
import sr_secondary_v3_1 as SR              # D05 + D06 secondary report, reused unchanged from the locked v3.1 folder

BANNER = "DEVELOPMENT-ONLY / CONFIRMATORY ADAPTER v3.5 (execution-capable; pinned numpy in the label child; precheck-reference guard) - NOT FINAL EVIDENCE"
ADAPTER_VERSION = "confirm_adapter_v3_5"
# Pinned runtime dependency of the isolated label child (the frozen e2_evaluate / calibrate import numpy).
NUMPY_FOOTPRINT = f"{DEV}/secondary_reporting_v3_4_dev/numpy_1.23.5_footprint.md5"   # frozen with v3.4 (freeze v2)
NUMPY_PIN = {"python": "3.10.12", "site": os.path.expanduser("~/.local/lib/python3.10/site-packages"),
             "roots": ["numpy", "numpy.libs", "numpy-1.23.5.dist-info"], "version": "1.23.5",
             "init": os.path.expanduser("~/.local/lib/python3.10/site-packages/numpy/__init__.py"),
             "footprint_md5": "8465534bd5dcc4cd5f954bc6ac66c511", "files": 867, "pycache_prefix": f"{HERE}/__no_compiled_cache__"}
# The approved reference for the precheck replay guard: label-only precheck attempt 2 (D10 b22ec127; config v5 1fdb9ffd), ESTIMABLE.
PRECHECK_REFERENCE = {"dir": os.path.expanduser("~/uwsn-runs/stageG_confirm_results_v2/precheck_attempt2"),
                      "result_md5": "d6c46f63beb4e8729a9ccbef17732565", "manifest_md5": "8f2110ce14282479bc9b56ed2aa7ee40",
                      "provenance": {"adapter_version": "confirm_adapter_v3_4", "data_class": "CONFIRMATORY", "outcome": "STOPPED_NO_SCORING_EVALUATION_APPROVAL",
                                     "config_md5": "1fdb9ffd608f36cf39f4e9173e71ab1c", "population": "C_p075",
                                     "approval_label_contains": "b22ec1278317ed652dbc6d23931bbc3a"},
                      "expected": {"P_md5": "58f61f28c894cb72da6f2d6b5f09fbde", "C1_size": 1806, "H_size": 1440, "D_size": 366,
                                   "decision": "ESTIMABLE", "epsilon": "1/200"}}
REFERENCE_KEYS = {"dir", "result_md5", "manifest_md5", "provenance", "expected"}
PRECHECK_ONLY_OUTCOMES = ("STOPPED_NO_SCORING_EVALUATION_APPROVAL", "NOT_ESTIMABLE_A", "NOT_ESTIMABLE_B")
LABEL_CHILD_TIMEOUT_S = 60                  # approved 2026-10-17: finite timeout for the label-provider child
SCHEMA_PATH = f"{DEV}/confirm_adapter_v2/config_schema_v2.json"     # locked v2 schema, unchanged
SCHEMA_MD5 = "9ee07084be63c08a3c6d95539754ac98"
SYNTHETIC_NOTE = ("SYNTHETIC TEST OUTPUT - NOT A RESEARCH RESULT. Produced from synthetic fixtures; it says nothing "
                  "about O1, B-PIPE or any real network.")
VERDICTS = ("V1", "V2", "V3", "V4", "V5", "V6")

# D07 output contract (emulation side) and the accepted wrapper version (F-1 emulation-integrity gate)
D07_PATH = f"{DEV}/decision_record_d07_dev/DECISION_RECORD_D07_OUTPUT_CONTRACT_AND_OPTION_A_DEVELOPMENT_ONLY.md"
REC_EMULATION, REC_ANOMALY, REC_MANIFEST = "EMULATION_RECORD.json", "EMULATION_ANOMALY_RECORD.json", "MANIFEST.md5"
SIM_PLAN, SIM_BATCH, SIM_RUN = "SIM_PLAN.json", "SIM_BATCH_RECORD.json", "SIM_RUN_PROVENANCE_run_{n}.json"
ACCEPTED_WRAPPER = "confirm_emulation_v7_exec"
RECORD_KEYS = {"wrapper_version", "data_class", "plan_md5", "simulation_manifest_md5", "outputs_md5", "emulator_stats", "emulator"}
HEX32 = re.compile(r"^[0-9a-f]{32}$")
MAN_LINE = re.compile(r"^([0-9a-f]{32})  ([^\n]+)$")

# Code the adapter relies on, pinned to the md5s recorded in the locked stage manifests.
_E1, _E2 = K.E1CODE, K.E2DIR
PINNED_MD5 = {
    f"{DEV}/confirm_wiring_dev/cw_wiring.py": "3f8a73594da6a081ca291ea140503e39",
    f"{DEV}/confirm_eval_dev/ce_driver.py": "b7fd47a7784fdcddcde35315991ca45a",
    f"{DEV}/confirm_eval_dev/ce_core.py": "366d50bca7c01e65aa9928ea4c8c3190",
    f"{ENABLEMENT}/cp_common.py": "983c044a679ae01e2afbb41e6203d475",           # execution-capable copy (replaces the locked disabled one)
    f"{DEV}/confirm_pipeline_v1/cp_label_gate.py": "cc406bb97a21ff60c9cb878cd8c82f5d",
    f"{DEV}/confirm_pipeline_v1/cp_precheck_run.py": "073b1e0a90a98d5d4b0cc80576453eb5",
    f"{DEV}/precheck_dev/precheck_core.py": "dcb2c3a28712470f0958fca3d71425fb",
    f"{DEV}/bpeval_dev/bpeval_common.py": "c08f0a0c9072160f22b6edf3b870252b",
    f"{DEV}/bpeval_dev/bpeval_validate.py": "49d72bcba62e938d321fbb55b18cc083",
    f"{DEV}/bpeval_dev/bpeval_score.py": "8a9e80d6f1376c0bfc5c8f36b6d9e019",
    f"{_E1}/observer.py": "45d79f770c13f151bddee86b09bf96f6",
    f"{_E1}/geom.py": "413d4f60b4efcdb125bf00c65d792e09",
    f"{_E2}/e2_evaluate.py": "e65000be640e4153809ed31a4d5cd647",
    SCHEMA_PATH: SCHEMA_MD5,
    f"{V31}/sr_secondary_v3_1.py": "09eb15fbcdaa45f645ff967ee5c287ce",
    D07_PATH: "d1ceb0db6d024631b8faa3d17082240d",
    NUMPY_FOOTPRINT: "8465534bd5dcc4cd5f954bc6ac66c511",
    SR.D05_PATH: SR.D05_MD5,
    SR.D06_PATH: SR.D06_MD5,
}

# Decision-record values: used ONLY to validate a config, never as defaults.
DECIDED = {"epsilon": Fraction(1, 200), "gamma": Fraction(1, 10 ** 9), "B": 10000,     # D01
           "delta": Fraction(1, 20), "alpha": Fraction(1, 20),                           # D02
           "population": "C_p075", "seeds": list(range(41, 51))}                         # D03
APPROVAL_FIELDS = tuple(K.GATES.values())

# Parent-process import policy. NEVER: label / evaluation-side modules (labels come from the child process).
# UNTIL_SCORING: scoring, evaluation, numpy and the calibration module, allowed only once scoring is approved.
NEVER_IN_PARENT = frozenset({"truth", "e2_evaluate", "bpeval_labels", "cp_label_gate", "bpeval_evaluate", "bpeval_metrics",
                             "bpeval_coverage", "bpeval_abstention", "cp_bootstrap", "calibrate_rev3", "calibrate_rev4"})
UNTIL_SCORING = frozenset({"bpeval_score", "ce_driver", "numpy", "calibrate"})

# Calibration cell sets, as calibrate.CELLS (O1) and bpeval_common.load_calibration (B-PIPE) build them.
CELLS = {"O1": frozenset((k1, k2, k3) for k1 in (0, 1) for k2 in (0, 1, 2) for k3 in (0, 1, 2)),
         "BPIPE": frozenset((k1, k3) for k1 in (0, 1) for k3 in (0, 1, 2))}
CELLS_NAME = {"O1": "K1xK2xK3", "BPIPE": "K1xK3"}


class IntegrityError(RuntimeError):
    pass


class ProviderError(RuntimeError):
    pass


class ProviderTimeout(ProviderError):
    pass


class CalibrationError(ValueError):
    pass


# ---------------------------------------------------------------- configuration
def frozen_e2_8():
    """(B_BOOT, BOOT_SEED) read by AST from the md5-verified e2_evaluate.py (not imported: it imports truth.py)."""
    p = f"{_E2}/e2_evaluate.py"
    K.require(K.md5(p) == K.FROZEN_MD5[p], "e2_evaluate.py md5")
    for n in ast.parse(open(p).read(), p).body:
        if (isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Tuple)
                and [getattr(t, "id", None) for t in n.targets[0].elts] == ["B_BOOT", "BOOT_SEED"]):
            return tuple(ast.literal_eval(n.value))
    raise K.GuardFailure("GUARD FAILED: frozen E2-8 constants not found")


def _dec(v, name):
    K.require(isinstance(v, str) and v and v == v.strip() and "/" not in v, f"{name} must be a decimal string")
    try:
        return Fraction(v)
    except (ValueError, ZeroDivisionError):
        raise K.GuardFailure(f"GUARD FAILED: {name} is not a decimal: {v!r}")


def _out_rules(path, forbid_dev, name="output_dir"):
    K.require(isinstance(path, str) and os.path.isabs(path) and os.path.normpath(path) == path,
              f"{name} must be a normalised absolute path: {path!r}")
    roots = [K.REPO] + ([DEV] if forbid_dev else [])
    for p in {path, os.path.realpath(os.path.dirname(path))}:
        for r in roots:
            K.require(not (p == r or p.startswith(r + "/")), f"{name} must not be inside {r}")


def load_schema(path=SCHEMA_PATH):
    """The versioned schema, md5-pinned; its approved values must equal the decision records and frozen E2-8."""
    K.require(K.md5(path) == SCHEMA_MD5, f"config schema md5 differs from the pinned {SCHEMA_MD5}")
    sch = json.load(open(path))
    F = sch["fields"]
    K.require(sch["schema_version"] == "confirm_config_v2" and set(K.CONFIG_FIELDS) <= set(F), "schema version / fields")
    b_boot, boot_seed = frozen_e2_8()
    want = {"epsilon": DECIDED["epsilon"], "gamma": DECIDED["gamma"], "delta": DECIDED["delta"], "alpha": DECIDED["alpha"],
            "B": DECIDED["B"], "rng_seed": boot_seed, "population": DECIDED["population"], "seeds": DECIDED["seeds"]}
    got = {k: (Fraction(F[k]["approved"]) if F[k]["kind"] == "decimal" else F[k]["approved"]) for k in want}
    K.require(got == want and DECIDED["B"] == b_boot, f"schema approved values differ from the decision records: {got}")
    K.require({k for k, f in F.items() if f["kind"] == "approval"} == set(APPROVAL_FIELDS), "schema approval fields")
    return sch


def _kind_ok(kind, v, f, name):
    if kind == "const":
        K.require(v == f["value"], f"{name} must be {f['value']!r}")
    elif kind == "approval":
        K.require(v is None or (isinstance(v, str) and v.strip()), f"{name} must be null or a non-empty string")
    elif kind == "string":
        K.require(isinstance(v, str) and v.strip(), f"{name} must be a non-empty string")
    elif kind == "decimal":
        return _dec(v, name)
    elif kind == "int":
        K.require(type(v) is int, f"{name} must be an integer")
    elif kind == "int_list":
        K.require(isinstance(v, list) and all(type(x) is int for x in v), f"{name} must be a list of integers")
    elif kind == "abs_dir":
        _out_rules(v, forbid_dev=True, name=name)
    else:
        raise K.GuardFailure(f"GUARD FAILED: unknown schema kind {kind!r}")
    return v


def validate_config(cfg, schema_path=SCHEMA_PATH):
    """Schema v2, strict and fail-closed: exactly the schema's fields; every non-approval field resolved (non-null);
    kinds checked; approved values matched exactly; output_dir / opportunity_dir distinct and not nested. Approvals are
    only type-checked; the gates decide whether they open. Nothing has a default."""
    F = load_schema(schema_path)["fields"]
    K.require(isinstance(cfg, dict), "config must be a JSON object")
    unknown, missing = sorted(set(cfg) - set(F)), [k for k in F if k not in cfg]
    K.require(not unknown, f"unknown config fields: {unknown}")
    K.require(not missing, f"config fields missing: {missing}")
    unresolved = [k for k, f in F.items() if f["kind"] != "approval" and cfg[k] is None]
    K.require(not unresolved, f"unresolved settings (the config is not executable): {unresolved}")
    val = {k: _kind_ok(f["kind"], cfg[k], f, k) for k, f in F.items()}
    bad = [f"{k} ({f['source']})" for k, f in F.items() if f.get("approved") is not None and val[k] !=
           (Fraction(f["approved"]) if f["kind"] == "decimal" else f["approved"])]
    K.require(not bad, f"config differs from the approved values: {bad}")
    pop = cfg["population"]
    K.require(pop in K.POPULATIONS and cfg["seeds"] == list(K.POPULATIONS[pop]["seeds"]), "population table")
    o, d = cfg["output_dir"], cfg["opportunity_dir"]
    K.require(o != d and not o.startswith(d + "/") and not d.startswith(o + "/"),
              "output_dir and opportunity_dir must be distinct and not nested")
    return {"params": {"epsilon": val["epsilon"], "gamma": cfg["gamma"], "B": cfg["B"], "rng_seed": cfg["rng_seed"],
                       "delta": val["delta"]},
            "approvals": {"label_only_precheck": cfg["approval_label_only_precheck"],
                          "scoring_evaluation": cfg["approval_scoring_evaluation"]},
            "population": pop, "seeds": list(cfg["seeds"]), "output_dir": o, "opportunity_dir": d}


def config_status(cfg, schema_path=SCHEMA_PATH):
    """Report only (never raises on config content): unresolved settings, validation error, gate states."""
    F = load_schema(schema_path)["fields"]
    unresolved = sorted(k for k, f in F.items() if f["kind"] != "approval" and (not isinstance(cfg, dict) or cfg.get(k) is None))
    try:
        validate_config(cfg, schema_path); err = None
    except K.GuardFailure as e:
        err = str(e)
    return {"unresolved": unresolved, "valid": err is None, "error": err, "master_switch": K.REAL_DATA_ENABLED,
            "gates_open": {g: K.gate_ok(cfg if isinstance(cfg, dict) else {}, g) for g in sorted(K.GATE_NEEDS)}}


def real_paths(pop, S, opportunity_dir):
    """Path strings only (nothing is opened): {opportunity_dir}/{O1|BPIPE}/{pop}_run_{n}.csv (same file naming as
    cp_common.confirm_out_path, outside the locked confirm_pipeline_v1/)."""
    K.require(pop in K.POPULATIONS and list(S) == list(K.POPULATIONS[pop]["seeds"]), "population / seed list")
    _out_rules(opportunity_dir, forbid_dev=True, name="opportunity_dir")
    return {s: (f"{opportunity_dir}/O1/{pop}_run_{s}.csv", f"{opportunity_dir}/BPIPE/{pop}_run_{s}.csv") for s in S}


# ---------------------------------------------------------------- labels (child-process transport)
_TAG = "@@CA_LABELS@@"
_CHILD = r'''
import importlib, json, sys
sys.dont_write_bytecode = True
_opened, _record = [], True
def _hook(ev, a):
    if _record and ev == "open" and a and isinstance(a[0], str) and not a[0].endswith((".py", ".pyc")):
        _opened.append(a[0])
sys.addaudithook(_hook)
req = json.loads(sys.stdin.read())
sys.path[:0] = req["path"]
_dep = None
class DependencyError(RuntimeError):
    pass
def _pin_numpy(pin):
    """v3.4: verify and load the pinned numpy BEFORE any label code runs (see the module docstring)."""
    import hashlib, os, importlib.abc, importlib.machinery
    global _record
    if sys.version.split()[0] != pin["python"]:
        raise DependencyError(f"python {sys.version.split()[0]} != pinned {pin['python']}")
    site = pin["site"]
    if os.path.realpath(site) != site or any(os.path.realpath(p) == site for p in sys.path if p):
        raise DependencyError("the user site-packages directory must not be on sys.path")
    if os.path.lexists(pin["pycache_prefix"]):
        raise DependencyError("the compiled-cache prefix must not exist")
    _record = False                                   # footprint reads are integrity hashing of the pinned package, not provenance
    try:
        lines = []
        for top in pin["roots"]:
            base = os.path.join(site, top)
            if not os.path.isdir(base) or os.path.islink(base):
                raise DependencyError(f"pinned numpy root missing or a symlink: {top}")
            for dp, dns, fns in os.walk(base):
                dns[:] = sorted(d for d in dns if d != "__pycache__")
                for f in fns:
                    q = os.path.join(dp, f)
                    if os.path.islink(q):
                        raise DependencyError(f"symlink in the pinned numpy footprint: {os.path.relpath(q, site)}")
                    lines.append((os.path.relpath(q, site), hashlib.md5(open(q, "rb").read()).hexdigest()))
        text = "".join(f"{h}  {r}\n" for r, h in sorted(lines))
        if len(lines) != pin["files"] or hashlib.md5(text.encode()).hexdigest() != pin["footprint_md5"]:
            raise DependencyError(f"numpy footprint differs from the pin ({len(lines)} files)")
    finally:
        _record = True
    sys.pycache_prefix = pin["pycache_prefix"]        # absent: compiled caches are never used; the hashed sources run
    class _PinnedNumpy(importlib.abc.MetaPathFinder):
        def find_spec(self, name, path=None, target=None):
            if name != "numpy":
                return None
            spec = importlib.machinery.PathFinder.find_spec("numpy", [site])
            if spec is None or spec.origin != pin["init"]:
                raise DependencyError("numpy does not resolve to the pinned file")
            return spec
    sys.meta_path.insert(0, _PinnedNumpy())
    try:
        import numpy
    except DependencyError:
        raise
    except Exception as e:
        raise DependencyError(f"pinned numpy failed to import: {type(e).__name__}: {e}")
    if numpy.__version__ != pin["version"] or numpy.__file__ != pin["init"]:
        raise DependencyError(f"numpy {numpy.__version__} at {numpy.__file__} is not the pinned dependency")
    return {"python": pin["python"], "numpy": numpy.__version__, "file": numpy.__file__, "footprint_md5": pin["footprint_md5"], "files": len(lines)}
def _no_unpinned_site_modules(pin):
    import os
    bad = sorted(n for n, m in list(sys.modules.items()) if getattr(m, "__file__", None) and os.path.realpath(m.__file__).startswith(pin["site"] + "/")
                 and not (n == "numpy" or n.startswith("numpy.")))
    if bad:
        raise DependencyError(f"modules loaded from the user site-packages outside the pinned numpy: {bad[:5]}")
try:
    if req.get("numpy_pin") is not None:
        _dep = _pin_numpy(req["numpy_pin"])
    fn = getattr(importlib.import_module(req["module"]), req["func"])
    lab = fn(req["cfg"], req["pop"], req["run"])
    if req.get("numpy_pin") is not None:
        _no_unpinned_site_modules(req["numpy_pin"])
    if not (isinstance(lab, dict) and set(lab) == {"malicious", "active"}):
        raise TypeError("the label loader must return exactly {'malicious', 'active'}")
    env = {"status": "ok", "malicious": sorted(lab["malicious"]), "active": sorted(lab["active"])}
except Exception as e:
    env = {"status": "gate_closed" if type(e).__name__ == "GateClosed" else "error", "error": f"{type(e).__name__}: {e}"}
except SystemExit as e:
    env = {"status": "error", "error": f"{type(e).__name__}: {e}"}
env["opened"] = list(_opened)
env["dependency"] = _dep
env["sensitive_loaded"] = sorted(m for m in ("truth", "e2_evaluate", "numpy") if m in sys.modules)
sys.stdout.write("\n" + "@@CA_LABELS@@" + json.dumps(env) + "\n")
'''


def validate_labels(lab):
    if not (isinstance(lab, dict) and set(lab) == {"malicious", "active"}):
        raise ProviderError("labels must be exactly {'malicious', 'active'}")
    for k in ("malicious", "active"):
        v = lab[k]
        if not isinstance(v, (set, frozenset)) or not all(type(x) is int and x >= 0 for x in v):
            raise ProviderError(f"labels[{k!r}] must be a set of non-negative integers")
    if not lab["active"] <= lab["malicious"]:
        raise ProviderError("active droppers must be malicious (E2-5)")
    return {"malicious": set(lab["malicious"]), "active": set(lab["active"])}


def _parse_envelope(p):
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith(_TAG)]
    if p.returncode != 0 or len(lines) != 1:
        raise ProviderError(f"label child failed (exit {p.returncode}, {len(lines)} envelopes): {p.stderr.strip()[-300:]}")
    try:
        env = json.loads(lines[0][len(_TAG):])
    except ValueError as e:
        raise ProviderError(f"label child envelope is not JSON: {e}")
    if not isinstance(env, dict):
        raise ProviderError("label child envelope is not an object")
    return env


def _kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except ProcessLookupError:
        pass


def _run_child(req, timeout, run):
    """Child in its own session (process group = its pid). On timeout the whole group is SIGKILLed, the child is
    reaped, its pipes are closed unread and ProviderTimeout is raised: no partial output is ever parsed. After a normal
    exit the group is killed as well, so no descendant outlives the call."""
    p = subprocess.Popen([sys.executable, "-B", "-I", "-c", _CHILD], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, start_new_session=True)
    try:
        out, err = p.communicate(json.dumps(req), timeout=timeout)
    except subprocess.TimeoutExpired:
        _kill_group(p.pid)
        p.wait()
        for fh in (p.stdin, p.stdout, p.stderr):
            try:
                fh.close()
            except (OSError, ValueError):
                pass
        raise ProviderTimeout(f"label child for run {run} exceeded the {timeout:g} s timeout; its process group was "
                              "killed and its output discarded")
    _kill_group(p.pid)
    return subprocess.CompletedProcess(p.args, p.returncode, out, err)


def make_label_provider(cfg, pop, *, module, func, path, timeout, numpy_pin=None):
    """provider(run) -> labels, computed in a fresh child process (python -B -I) with a finite timeout (required;
    real_label_provider passes LABEL_CHILD_TIMEOUT_S). The parent receives only the two label sets (plus the child's
    opened-file list and sensitive-module list, kept as provenance)."""
    K.require(type(timeout) in (int, float) and math.isfinite(timeout) and timeout > 0, "timeout must be a finite number > 0")
    base = {"cfg": cfg, "pop": pop, "module": module, "func": func, "path": list(path)}
    if numpy_pin is not None:                                   # v3.4: the child verifies and loads the pinned numpy first
        base["numpy_pin"] = dict(numpy_pin)
    prov = {}

    def provider(run):
        env = _parse_envelope(_run_child(dict(base, run=run), timeout, run))
        prov[run] = {"opened": env.get("opened"), "child_modules": env.get("sensitive_loaded"), "dependency": env.get("dependency")}
        if env.get("status") == "gate_closed":
            raise K.GateClosed(env.get("error"))
        if env.get("status") != "ok":
            raise ProviderError(f"label provider failed: {env.get('error')}")
        for k in ("malicious", "active"):
            v = env.get(k)
            if not (isinstance(v, list) and all(type(x) is int for x in v) and len(set(v)) == len(v)):
                raise ProviderError(f"label child returned an invalid {k!r} list")
        return validate_labels({"malicious": set(env["malicious"]), "active": set(env["active"])})

    provider.provenance, provider.timeout = prov, timeout
    return provider


def real_label_provider(cfg, pop):
    """The approved gated provider, unmodified, in a child process. Refuses here, before any child is started."""
    K.require_gate(cfg, "label_only_precheck")
    K.require(K.md5(NUMPY_FOOTPRINT) == NUMPY_PIN["footprint_md5"], "pinned numpy footprint manifest changed")
    return make_label_provider(cfg, pop, module="cp_label_gate", func="load_labels_label_only", path=[ENABLEMENT, K.HERE],
                               timeout=LABEL_CHILD_TIMEOUT_S, numpy_pin=NUMPY_PIN)


# ---------------------------------------------------------------- calibration
def frozen_cal_md5(mode):
    return BC.FROZEN_MD5[{"O1": BC.O1_CAL, "BPIPE": BC.BP_CAL}[mode]]


def validate_calibration(cal, mode, expected_md5):
    if mode not in CELLS:
        raise CalibrationError(f"mode {mode!r}")
    if not (isinstance(cal, dict) and set(cal) == {"mode", "cells", "lab", "q", "md5"}):
        raise CalibrationError("calibration must have exactly mode, cells, lab, q, md5")
    if cal["mode"] != mode or cal["cells"] != CELLS_NAME[mode]:
        raise CalibrationError(f"calibration mode/cells {cal['mode']!r}/{cal['cells']!r} do not match {mode}")
    lab, q = cal["lab"], cal["q"]
    if not (isinstance(lab, dict) and set(lab) == CELLS[mode] and all(isinstance(v, str) for v in lab.values())):
        raise CalibrationError(f"{mode} calibration does not map exactly the {CELLS_NAME[mode]} cells")
    if not (isinstance(q, dict) and set(q) == set(lab.values())):
        raise CalibrationError(f"{mode} calibration strata do not match the cell labels")
    for k, v in q.items():
        if type(v) not in (int, float) or not math.isfinite(v) or not 0 <= v <= 1:
            raise CalibrationError(f"{mode} stratum {k!r}: q = {v!r} is not a probability")
    if not (isinstance(expected_md5, str) and len(expected_md5) == 32) or cal["md5"] != expected_md5:
        raise CalibrationError(f"{mode} calibration md5 {cal['md5']!r} != frozen {expected_md5!r}")
    return cal


def real_cal_provider(cfg):
    """The existing loader, unmodified, behind the scoring_evaluation gate (checked on every call)."""
    def provider(mode):
        K.require_gate(cfg, "scoring_evaluation")
        return BC.load_calibration(mode)
    return provider


# ---------------------------------------------------------------- execution
class _Blocker:
    """meta_path finder that refuses imports of the named top-level modules (already-loaded modules are checked
    separately through sys.modules)."""
    def __init__(self, names):
        self.names, self.attempts = set(names), []

    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in self.names:
            self.attempts.append(name)
            raise ImportError(f"import of {name!r} blocked by the confirmatory adapter at this stage")
        return None


def verify_pinned(pinned):
    if not (isinstance(pinned, dict) and set(pinned) == set(PINNED_MD5)):
        raise IntegrityError("the pinned code table does not cover exactly the adapter's dependencies")
    bad = [os.path.basename(p) for p, m in sorted(pinned.items()) if K.md5(p) != m]
    if bad:
        raise IntegrityError(f"code differs from the pinned md5: {bad}")
    return {os.path.relpath(p, os.path.dirname(DEV)) if p.startswith(DEV) else os.path.basename(p): m
            for p, m in sorted(pinned.items())}


def _hash_inputs(S, paths, rel):
    return {str(s): {m: {"file": rel(paths[s][i]), "md5": K.md5(paths[s][i])} for i, m in ((0, "O1"), (1, "BPIPE"))}
            for s in S}


def check_d02_outputs(ev, params):
    """D02 section 6 fields present and self-consistent; verdict re-derived from the exact bounds."""
    need = ("outcome", "statement", "dAUC_exact", "dAUC_float", "display", "cross_check", "cross_check_pass", "precheck",
            "cap", "bootstrap", "params", "caveat")
    miss = [k for k in need if k not in ev]
    if miss:
        raise IntegrityError(f"D02 output fields missing: {miss}")
    cc = ev["cross_check"]
    miss = [k for k in ("L_exact", "U_exact", "L_float_of_exact", "U_float_of_exact", "L_frozen_pct", "U_frozen_pct",
                        "abs_diff_L", "abs_diff_U", "tolerance") if k not in cc]
    if miss:
        raise IntegrityError(f"D02 cross-check fields missing: {miss}")
    L, U, d = Fraction(cc["L_exact"]), Fraction(cc["U_exact"]), Fraction(ev["dAUC_exact"])
    disp = ev["display"]
    ok = {"cross_check_pass": ev["cross_check_pass"] is True,
          "verdict_from_exact_bounds": X.classify(L, U, params["delta"]) == ev["outcome"],
          "delta": Fraction(ev["params"]["delta"]) == params["delta"],
          "float_reprs": ev["dAUC_float"] == repr(float(d)) and cc["L_float_of_exact"] == repr(float(L))
          and cc["U_float_of_exact"] == repr(float(U)),
          "display_decimals": all(isinstance(disp.get(k, {}).get("decimals"), int) for k in ("dAUC", "L", "U")),
          "cap_D01": ev["cap"] == X.min_cap(params["epsilon"], params["gamma"], params["B"]),
          "valid_draws_B": ev["bootstrap"]["draws"] - ev["bootstrap"]["discarded"] == params["B"]
          and ev["bootstrap"]["draws"] <= ev["cap"],
          "statement_D02": ev["statement"] == X.STATEMENTS[ev["outcome"]].format(
              E=X.ESTIMAND, d=disp["dAUC"]["text"], L=disp["L"]["text"], U=disp["U"]["text"]),
          "caveat_D02": ev["caveat"] == X.COVERAGE_CAVEAT}
    bad = [k for k, v in ok.items() if not v]
    if bad:
        raise IntegrityError(f"D02 output check failed: {bad}")


def _has(approvals, gate):
    return isinstance(approvals, dict) and isinstance(approvals.get(gate), str) and bool(approvals[gate].strip())


_norm = lambda o: json.loads(json.dumps(o, sort_keys=True, default=str))
_md5t = lambda s: __import__("hashlib").md5(s.encode()).hexdigest()


def verify_precheck_reference(spec):
    """v3.5: static verification of the pinned precheck reference record (no run data). Raises IntegrityError."""
    if not (isinstance(spec, dict) and set(spec) == REFERENCE_KEYS and isinstance(spec["provenance"], dict) and isinstance(spec["expected"], dict)
            and all(isinstance(spec[k], str) and HEX32.match(spec[k]) for k in ("result_md5", "manifest_md5")) and isinstance(spec["dir"], str)
            and os.path.isabs(spec["dir"])):
        raise IntegrityError("precheck reference: malformed reference specification")
    d = spec["dir"]
    names = ["MANIFEST.md5", "result.json", "secondary_report.json", "statement.txt"]
    try:
        st_ = os.lstat(d)
        listing = sorted(os.listdir(d))
        regular = all(stat.S_ISREG(os.lstat(f"{d}/{n}").st_mode) for n in listing)
    except OSError as e:
        raise IntegrityError(f"precheck reference missing or unreadable: {type(e).__name__}")
    if not stat.S_ISDIR(st_.st_mode) or listing != names or not regular:
        raise IntegrityError(f"precheck reference directory is not exactly the D07 analysis records (regular files): {listing[:6]}")
    if K.md5(f"{d}/MANIFEST.md5") != spec["manifest_md5"]:
        raise IntegrityError("precheck reference MANIFEST.md5 differs from its pinned hash")
    if K.md5(f"{d}/result.json") != spec["result_md5"]:
        raise IntegrityError("precheck reference result.json differs from its pinned hash")
    man, seen = open(f"{d}/MANIFEST.md5").read(), {}
    for ln in man.split("\n")[:-1] if man.endswith("\n") else [None]:
        m_ = MAN_LINE.match(ln) if ln is not None else None
        if not m_ or m_.group(2) in seen:
            raise IntegrityError("precheck reference MANIFEST.md5 malformed or duplicated")
        seen[m_.group(2)] = m_.group(1)
    if sorted(seen) != ["result.json", "secondary_report.json", "statement.txt"] or seen["result.json"] != spec["result_md5"] \
            or any(K.md5(f"{d}/{n}") != h for n, h in seen.items()):
        raise IntegrityError("precheck reference MANIFEST.md5 does not bind exactly the three records as found (manifest relationship)")
    try:
        rec = json.loads(open(f"{d}/result.json").read())
        res, pre, pv, ex = rec["result"], rec["result"]["precheck"], spec["provenance"], spec["expected"]
        prov_ok = (rec["adapter_version"] == pv["adapter_version"] and rec["data_class"] == pv["data_class"] and rec["outcome"] == pv["outcome"]
                   and rec["outcome"] in PRECHECK_ONLY_OUTCOMES and res["outcome"] == rec["outcome"] and rec["meta"].get("config_md5") == pv["config_md5"]
                   and rec["meta"].get("population") == pv["population"] and rec["approval_refs"].get("scoring_evaluation") is None
                   and isinstance(rec["approval_refs"].get("label_only_precheck"), str) and pv["approval_label_contains"] in rec["approval_refs"]["label_only_precheck"]
                   and rec["calibration_md5"] == {} and "evaluation" not in res and "scoring" not in res["stages"] and "anomaly" not in rec)
        exp_ok = (_md5t(pre["P"]) == ex["P_md5"] and res["C1_size"] == ex["C1_size"] and res["H_size"] == ex["H_size"] and res["D_size"] == ex["D_size"]
                  and pre["decision"] == ex["decision"] and pre["epsilon"] == ex["epsilon"])
        P, eps = Fraction(pre["P"]), Fraction(pre["epsilon"])
    except (ValueError, KeyError, TypeError, AttributeError, ZeroDivisionError) as e:
        raise IntegrityError(f"precheck reference result.json malformed: {type(e).__name__}: {str(e)[:80]}")
    if not prov_ok:
        raise IntegrityError("precheck reference provenance differs from the pinned provenance")
    if not exp_ok:
        raise IntegrityError("precheck reference values differ from the pinned expected values")
    if pre["decision"] in ("ESTIMABLE", "NOT_ESTIMABLE") and pre["decision"] != ("ESTIMABLE" if P <= eps else "NOT_ESTIMABLE"):
        raise IntegrityError("precheck reference decision is inconsistent with the exact comparison of P and epsilon")
    return {"record": rec, "precheck": _norm(pre), "sizes": (res["C1_size"], res["H_size"], res["D_size"])}


def _replay_compare(ref, pre, C1, H, D, S, params, dc, inputs, emu_integrity):
    """v3.5: exact comparison of the recomputed precheck with the verified reference. Raises IntegrityError on any difference."""
    rec, got = ref["record"], _norm(pre)
    P, eps = Fraction(got["P"]), Fraction(params["epsilon"])
    exact_decision = "ESTIMABLE" if P <= eps else "NOT_ESTIMABLE"
    diffs = [k for k, ok in (
        ("seeds", rec["seeds"] == list(S)), ("params", rec["params"] == {k: str(v) for k, v in params.items()}), ("data_class", rec["data_class"] == dc),
        ("input hashes", rec.get("inputs") == inputs),
        ("emulation record", (rec.get("emulation_integrity") or {}).get("record_md5") == (emu_integrity or {}).get("record_md5")),
        ("P (exact string)", got["P"] == ref["precheck"]["P"]), ("P (Fraction)", P == Fraction(ref["precheck"]["P"])),
        ("C1 size", len(C1) == ref["sizes"][0]), ("H size", len(H) == ref["sizes"][1]), ("D size", len(D) == ref["sizes"][2]),
        ("decision", got["decision"] == ref["precheck"]["decision"]), ("epsilon", Fraction(got["epsilon"]) == eps == Fraction(ref["precheck"]["epsilon"])),
        ("exact epsilon comparison", got["decision"] not in ("ESTIMABLE", "NOT_ESTIMABLE") or got["decision"] == exact_decision),
        ("complete precheck record", got == ref["precheck"])) if not ok]
    if diffs:
        raise IntegrityError(f"precheck replay differs from the pinned reference: {diffs}")
    return {"matched": True, "P_md5": _md5t(got["P"]), "C1_size": len(C1), "H_size": len(H), "D_size": len(D), "decision": got["decision"],
            "epsilon": str(eps), "exact_epsilon_comparison": f"P {'<=' if P <= eps else '>'} {eps} (exact Fraction)",
            "compared": ["seeds", "params", "data_class", "input hashes", "emulation record", "P (exact string and Fraction)", "C1 / H / D sizes",
                         "decision", "epsilon", "complete precheck record"]}


def _new_out_dir(path, data_class):
    _out_rules(path, forbid_dev=(data_class == "CONFIRMATORY"))
    if data_class == "SYNTHETIC":
        K.require(path.startswith(HERE + "/"), "synthetic outputs must stay inside confirm_adapter_dev/")
    K.require(not os.path.lexists(path), f"output_dir exists (refusing to overwrite or reuse): {path}")
    K.require(os.path.isdir(os.path.dirname(path)), "output_dir parent must exist")
    os.mkdir(path)
    return path


def _write(out, name, text):
    p = os.path.join(out, name)
    with open(p, "x") as fh:
        fh.write(text)
    return p


def _statement(rec):
    o = rec["outcome"]
    if o in VERDICTS:
        ev = rec["result"]["evaluation"]
        return "\n".join((ev["statement"], ev["caveat"], ev["secondary_note"]))
    if o in ("NOT_ESTIMABLE_A", "NOT_ESTIMABLE_B"):
        return rec["result"]["statement"]
    if o == "PIPELINE_ANOMALY":
        return rec["statement"]
    return f"STOPPED ({o}): the analysis did not proceed past this point. No research result is reported."


def _lreg(path, what):
    try:
        st_ = os.lstat(path)
    except FileNotFoundError:
        raise IntegrityError(f"{what} missing") from None
    if not stat.S_ISREG(st_.st_mode):
        raise IntegrityError(f"{what} is not a regular file (symlink or special file)")


def _ldir(path, what):
    if not (isinstance(path, str) and os.path.isabs(path) and os.path.normpath(path) == path and os.path.realpath(path) == path):
        raise IntegrityError(f"{what} must be an absolute, normalised path with no symlinked component")
    try:
        st_ = os.lstat(path)
    except FileNotFoundError:
        raise IntegrityError(f"{what} missing") from None
    if not stat.S_ISDIR(st_.st_mode):
        raise IntegrityError(f"{what} is not a directory")


def _json_obj(path, what):
    try:
        obj = json.loads(open(path).read())
    except (ValueError, UnicodeDecodeError) as e:
        raise IntegrityError(f"{what} is malformed ({type(e).__name__})") from None
    if not isinstance(obj, dict):
        raise IntegrityError(f"{what} is not a JSON object")
    return obj


def verify_emulation_tree(emu, sim_root, pop, S, data_class):
    """F-1: a verified SUCCESSFUL emulation, checked before any opportunity table is opened. Order: anomaly record (lstat
    only) -> exact tree via lstat -> manifest -> record -> simulation provenance records -> only then the tables' bytes
    are hashed against the record. Never opens a simulator run file (label-bearing _meta.csv). Raises IntegrityError."""
    _ldir(emu, "emulation directory"); _ldir(sim_root, "simulation root")
    if emu == sim_root or emu.startswith(sim_root + "/") or sim_root.startswith(emu + "/"):
        raise IntegrityError("emulation directory and simulation root must be distinct and not nested")
    if os.path.lexists(f"{emu}/{REC_ANOMALY}"):
        raise IntegrityError(f"{REC_ANOMALY} present: the emulation ended in a PIPELINE ANOMALY; no table is opened")
    tables = [f"{m}/{pop}_run_{s}.csv" for s in S for m in ("O1", "BPIPE")]
    expected = set(tables) | {REC_EMULATION, REC_MANIFEST}
    found = set()
    for dp, dns, fns in os.walk(emu, followlinks=False):
        rdp = os.path.relpath(dp, emu)
        for d in dns:
            rel = os.path.normpath(os.path.join(rdp, d))
            if rel not in ("O1", "BPIPE") or not stat.S_ISDIR(os.lstat(os.path.join(dp, d)).st_mode):
                raise IntegrityError(f"unexpected directory or directory symlink in the emulation tree: {rel}")
        for f in fns:
            rel = os.path.normpath(os.path.join(rdp, f))
            if not stat.S_ISREG(os.lstat(os.path.join(dp, f)).st_mode):
                raise IntegrityError(f"not a regular file (symlink or special file): {rel}")
            found.add(rel)
    if found != expected:
        raise IntegrityError(f"emulation tree is not exactly the successful-emulation contract: missing {sorted(expected - found)[:4]}, "
                             f"unexpected {sorted(found - expected)[:4]}")
    man, seen = open(f"{emu}/{REC_MANIFEST}").read(), set()
    for ln in man.split("\n")[:-1] if man.endswith("\n") else [None]:
        m_ = MAN_LINE.match(ln) if ln is not None else None
        if not m_ or m_.group(2) in seen or m_.group(2) not in expected - {REC_MANIFEST}:
            raise IntegrityError("emulation MANIFEST.md5 malformed, duplicated, unterminated or naming an unexpected path")
        seen.add(m_.group(2))
    if seen != expected - {REC_MANIFEST}:
        raise IntegrityError(f"emulation MANIFEST.md5 does not list exactly the 20 tables and {REC_EMULATION}")
    rec = _json_obj(f"{emu}/{REC_EMULATION}", REC_EMULATION)
    if set(rec) != RECORD_KEYS or rec["wrapper_version"] != ACCEPTED_WRAPPER or rec["data_class"] != data_class:
        raise IntegrityError(f"{REC_EMULATION} is not a {ACCEPTED_WRAPPER} {data_class} success record")
    outs = rec["outputs_md5"]
    if not (isinstance(outs, dict) and set(outs) == set(tables) and all(isinstance(h, str) and HEX32.match(h) for h in outs.values())
            and all(isinstance(rec[k], str) and HEX32.match(rec[k]) for k in ("plan_md5", "simulation_manifest_md5"))):
        raise IntegrityError(f"{REC_EMULATION} does not bind exactly the 20 expected tables and the plan / simulation manifest")
    want = "".join(f"{h}  {p}\n" for p, h in sorted(outs.items())) + f"{K.md5(f'{emu}/{REC_EMULATION}')}  {REC_EMULATION}\n"
    if man != want:
        raise IntegrityError(f"emulation MANIFEST.md5 is not the success manifest of this {REC_EMULATION} (altered record or manifest)")
    for f in [SIM_PLAN, SIM_BATCH, REC_MANIFEST] + [SIM_RUN.format(n=n) for n in S]:
        _lreg(f"{sim_root}/{f}", f"simulation record {f}")
    if K.md5(f"{sim_root}/{SIM_PLAN}") != rec["plan_md5"] or K.md5(f"{sim_root}/{REC_MANIFEST}") != rec["simulation_manifest_md5"]:
        raise IntegrityError(f"{REC_EMULATION} provenance mismatch: plan or simulation manifest differs from the simulation records")
    plan = _json_obj(f"{sim_root}/{SIM_PLAN}", SIM_PLAN)
    runs = plan.get("runs") if isinstance(plan.get("runs"), list) else []
    if not (plan.get("population") == pop and plan.get("seeds") == list(S) and plan.get("simulation_root") == sim_root
            and plan.get("opportunity_dir") == emu and plan.get("data_class") == data_class and plan.get("wrapper_version") == ACCEPTED_WRAPPER
            and [r.get("seed") for r in runs if isinstance(r, dict)] == list(S)
            and all(r.get("emulation_outputs") == {m: f"{emu}/{m}/{pop}_run_{r['seed']}.csv" for m in ("O1", "BPIPE")} for r in runs)):
        raise IntegrityError(f"{SIM_PLAN} does not match the approved seed plan, paths and wrapper for this analysis")
    batch = _json_obj(f"{sim_root}/{SIM_BATCH}", SIM_BATCH)
    if not (batch.get("outcome") == "COMPLETED" and batch.get("seeds_completed") == list(S) and batch.get("plan_md5") == rec["plan_md5"]
            and batch.get("first_failure") is None):
        raise IntegrityError(f"{SIM_BATCH} is not a COMPLETED batch of this plan")
    for n in S:
        prov = _json_obj(f"{sim_root}/{SIM_RUN.format(n=n)}", SIM_RUN.format(n=n))
        if not (prov.get("status") == "COMPLETED" and prov.get("plan_md5") == rec["plan_md5"]):
            raise IntegrityError(f"seed {n}: run provenance is not a COMPLETED record of this plan")
    sman = {}
    for ln in open(f"{sim_root}/{REC_MANIFEST}").read().splitlines():
        m_ = MAN_LINE.match(ln)
        if not m_ or m_.group(2) in sman:
            raise IntegrityError("simulation MANIFEST.md5 malformed")
        sman[m_.group(2)] = m_.group(1)
    for f in [SIM_PLAN, SIM_BATCH] + [SIM_RUN.format(n=n) for n in S]:
        if sman.get(f) != K.md5(f"{sim_root}/{f}"):
            raise IntegrityError(f"simulation record {f} differs from the simulation manifest")
    bad = [t_ for t_ in tables if K.md5(f"{emu}/{t_}") != outs[t_]]      # first table access: bytes only, after every check above
    if bad:
        raise IntegrityError(f"opportunity tables differ from {REC_EMULATION}: {bad[:4]}")
    return {"wrapper_version": rec["wrapper_version"], "record_md5": K.md5(f"{emu}/{REC_EMULATION}"), "manifest_md5": K.md5(f"{emu}/{REC_MANIFEST}"),
            "plan_md5": rec["plan_md5"], "simulation_manifest_md5": rec["simulation_manifest_md5"], "tables": len(tables),
            "checked": "no anomaly record; exact tree (lstat); manifest; record; plan / batch / run provenance / simulation manifest; table bytes"}


def execute(S, paths, label_provider, cal_provider, params, approvals, out_dir, *, meta, pinned, cal_md5, thresholds,
            threshold_provenance, emulation_dir, simulation_root, population, precheck_reference=None):
    """Run the verified wiring with integrity, isolation and D02 output guards; write the record exclusively to the
    new directory out_dir. Refusals before start-up (bad params / meta / output dir) raise and write nothing."""
    W.check_params(params)
    SR.validate_thresholds(thresholds)
    K.require(isinstance(threshold_provenance, dict) and threshold_provenance, "threshold_provenance")
    K.require(isinstance(meta, dict) and meta.get("data_class") in ("SYNTHETIC", "CONFIRMATORY"), "meta.data_class")
    K.require(isinstance(meta.get("path_root"), str) and os.path.isabs(meta["path_root"]), "meta.path_root")
    dc = meta["data_class"]
    K.require(dc != "CONFIRMATORY" or K.REAL_DATA_ENABLED, "CONFIRMATORY outputs need the master switch")
    out = _new_out_dir(out_dir, dc)
    root = meta["path_root"].rstrip("/") + "/"
    rel = lambda t: str(t).replace(root, "")
    rec = {"banner": BANNER, "data_class": dc, "note": SYNTHETIC_NOTE if dc == "SYNTHETIC" else None,
           "meta": {k: v for k, v in meta.items() if k != "path_root"}, "seeds": list(S),
           "params": {k: str(v) for k, v in params.items()},
           "approval_refs": {g: approvals.get(g) if isinstance(approvals, dict) else None
                             for g in ("label_only_precheck", "scoring_evaluation")},
           "adapter_version": ADAPTER_VERSION, "adapter_md5": K.md5(os.path.abspath(__file__)), "calibration_md5": {}}
    if dc == "CONFIRMATORY":
        rec["paths_relative_to"] = meta["path_root"]
    st = {"stage": "the start-up integrity check", "labels": 0, "scoring": False}
    blk = _Blocker(NEVER_IN_PARENT | UNTIL_SCORING)
    pre = sorted(m for m in NEVER_IN_PARENT | UNTIL_SCORING if m in sys.modules)
    rec["isolation"] = {"forbidden_preloaded": pre}

    def newly_loaded():
        return sorted(m for m in NEVER_IN_PARENT | UNTIL_SCORING if m in sys.modules and m not in pre)

    captured_labels, cals = {}, {}
    capt = {"calls": 0, "maps": None, "unchanged_after": None, "error": None, "mod": None, "orig": None}

    def _snap(m):
        return {k: {"r": v["r"], "judged": v["judged"]} for k, v in m.items()}

    def install_capture():
        """Pass-through wrapper at the ce_driver.evaluate call boundary (scoring stage only): records a copy of the score
        maps the frozen evaluator receives; arguments and return value are untouched; its own failures never propagate."""
        import ce_driver, inspect
        orig = ce_driver.evaluate
        sig = inspect.signature(orig)

        def evaluate(*a, **kw):
            snap = None
            try:
                b = sig.bind(*a, **kw).arguments
                sO, sB = b["sO"], b["sB"]
                snap = {"O1": _snap(sO), "BPIPE": _snap(sB)}
            except Exception as e:
                capt["error"] = f"capture: {type(e).__name__}: {e}"
            capt["calls"] += 1
            r = orig(*a, **kw)
            if snap is not None:
                try:
                    capt["maps"] = snap
                    SR.compare_score_maps(snap, {"O1": _snap(sO), "BPIPE": _snap(sB)})
                    capt["unchanged_after"] = True
                except Exception as e:
                    capt["unchanged_after"], capt["error"] = False, f"after evaluation: {type(e).__name__}: {e}"
            return r
        capt["mod"], capt["orig"] = ce_driver, orig
        ce_driver.evaluate = evaluate

    def uninstall_capture():
        if capt["mod"] is not None:
            capt["mod"].evaluate = capt["orig"]
            capt["mod"] = None

    def lp(s):
        st["stage"] = "the label provider"
        lab = validate_labels(label_provider(s))
        captured_labels[s] = lab
        st["labels"] += 1
        if st["labels"] == len(S):
            st["stage"] = "the label-only precheck"
        return lab

    def replay():
        """v3.5 precheck-reference guard (runs once; the import blocker still refuses scoring / evaluator modules)."""
        if st.get("replay"):
            return
        st["stage"] = "the precheck replay check"
        if precheck_reference is None:
            raise IntegrityError("scoring refused: no pinned precheck reference (v3.5 requires one whenever scoring is approved)")
        ref = verify_precheck_reference(precheck_reference)
        if "inputs" not in rec or _hash_inputs(S, paths, rel) != rec["inputs"]:
            raise IntegrityError("opportunity files are not the hashed inputs of this run at the precheck replay")
        if sorted(captured_labels) != sorted(S):
            raise IntegrityError("precheck replay: labels were not captured for every seed")
        pre_, C1_, H_, D_ = W.stage_precheck(S, W.load_aligned(S, paths), captured_labels, params["epsilon"])
        rec["precheck_replay"] = _replay_compare(ref, pre_, C1_, H_, D_, S, params, dc, rec["inputs"], rec.get("emulation_integrity"))
        rec["precheck_replay"]["reference"] = {"dir": rel(precheck_reference["dir"]), "result_md5": precheck_reference["result_md5"],
                                               "manifest_md5": precheck_reference["manifest_md5"]}
        st["replay"] = {"precheck": _norm(pre_), "sizes": (len(C1_), len(H_), len(D_))}

    def cp(mode):
        if not st["scoring"]:
            n = newly_loaded()
            rec["isolation"]["newly_loaded_before_scoring"] = n
            if n or blk.attempts:
                raise IntegrityError(f"before the scoring stage: loaded {n}, blocked imports {blk.attempts}")
            replay()                                       # v3.5: before any calibration is loaded
            blk.names, st["scoring"] = set(NEVER_IN_PARENT), True
            if not st.get("primary_done"):
                install_capture()
        st["stage"] = "the calibration provider"
        cal = validate_calibration(cal_provider(mode), mode, cal_md5(mode))
        rec["calibration_md5"][mode] = cal["md5"]
        cals[mode] = cal
        if mode == "BPIPE":
            st["stage"] = "scoring and evaluation"
        return cal

    def secondary(res):
        """D05 + D06. Never raises: every failure becomes SECONDARY_ERROR with no metrics; the primary is never touched."""
        base = {"record_type": SR.RECORD_TYPE, "decision_records": SR.DECISION_RECORDS, "primary_outcome_unchanged": res["outcome"]}
        if res["outcome"] not in VERDICTS + ("NOT_ESTIMABLE_A", "NOT_ESTIMABLE_B"):
            return dict(base, status="NOT_RUN", reason=f"primary outcome {res['outcome']}: scoring did not run")
        if not _has(approvals, "scoring_evaluation"):
            return dict(base, status="NOT_RUN", reason="no scoring / evaluation approval")
        try:
            for m in ("O1", "BPIPE"):
                if m not in cals:
                    cp(m)                                  # NOT ESTIMABLE paths: calibration not yet loaded
            import bpeval_score
            aligned = W.load_aligned(S, paths)
            fresh = SR.build_score_map(list(S), {m: {s: list(bpeval_score.score(aligned[s][idx], m, cals[m])) for s in S}
                                                 for m, idx in (("O1", 0), ("BPIPE", 1))})
            if res["outcome"] in VERDICTS:
                if capt["error"] or capt["calls"] != 1 or capt["maps"] is None or capt["unchanged_after"] is not True:
                    raise SR.ScoreConsistencyError(f"primary score maps not captured cleanly: calls {capt['calls']}, "
                                                   f"unchanged {capt['unchanged_after']}, error {capt['error']}")
                summary = SR.compare_score_maps(capt["maps"], fresh)
                scores = capt["maps"]
                prov = {"source": "PRIMARY: the exact per-pair score maps passed to the frozen evaluator (ce_driver.evaluate)",
                        "unchanged_after_evaluation": True,
                        "consistency": {"against": "independent strict rescoring of the same inputs (pinned load_aligned + "
                                        "bpeval_score.score; duplicated keys refused)", "rule": "identical pair identities, "
                                        "judged flags and r bit patterns", "result": "EXACT_MATCH", "pairs": summary}}
            else:
                if capt["calls"] != 0:
                    raise SR.ScoreConsistencyError(f"NOT ESTIMABLE path but the evaluator was called {capt['calls']} times")
                scores = fresh
                prov = {"source": "SECONDARY strict scoring of the same inputs (the primary did not score: NOT ESTIMABLE)",
                        "consistency": {"result": "NOT_APPLICABLE", "reason": "no primary scores exist on a NOT ESTIMABLE path"},
                        "pairs": {m: {"pairs": len(fresh[m]), "judged": sum(1 for v in fresh[m].values() if v["judged"])}
                                  for m in SR.METHODS}}
            return SR.secondary_report(list(S), scores, captured_labels, thresholds, epsilon=params["epsilon"], B=params["B"],
                                       cap=X.min_cap(params["epsilon"], params["gamma"], params["B"]), rng_seed=params["rng_seed"],
                                       threshold_provenance=threshold_provenance, primary_outcome=res["outcome"],
                                       score_provenance=prov)
        except SR.SecondaryAnomaly as e:
            return dict(base, status="SECONDARY_ERROR", error_kind="SECONDARY_PIPELINE_ANOMALY", error=rel(str(e)),
                        anomaly={k: e.detail.get(k) for k in ("method", "unit", "draws", "discarded_undefined", "valid", "cap",
                                                              "statement", "cross_check")}, metrics_withheld=True)
        except SR.ScoreConsistencyError as e:
            return dict(base, status="SECONDARY_ERROR", error_kind="SCORE_CONSISTENCY", error=rel(str(e)), metrics_withheld=True)
        except (Exception, K.GuardFailure, BC.GuardFailure) as e:
            return dict(base, status="SECONDARY_ERROR", error_kind="SECONDARY_EXCEPTION", error=rel(f"{type(e).__name__}: {e}"),
                        metrics_withheld=True)

    res = sec = None
    sys.meta_path.insert(0, blk)
    try:
        rec["code_md5"] = verify_pinned(pinned)
        if _has(approvals, "label_only_precheck"):
            st["stage"] = "the emulation integrity check"           # F-1: before ANY opportunity table is opened
            if len(set(S)) != len(S) or paths != {s: (f"{emulation_dir}/O1/{population}_run_{s}.csv",
                                                      f"{emulation_dir}/BPIPE/{population}_run_{s}.csv") for s in S}:
                raise IntegrityError("the opportunity paths are not exactly the D07 tables of the emulation directory")
            rec["emulation_integrity"] = verify_emulation_tree(emulation_dir, simulation_root, population, list(S), dc)
            st["stage"] = "the input integrity check"
            rec["inputs"] = _hash_inputs(S, paths, rel)
            st["stage"] = "input loading and alignment"
        res = W.run_staged(S, paths, lp, cp, params, approvals)
        uninstall_capture()
        st["primary_done"] = True
        if _has(approvals, "scoring_evaluation") and "precheck" in res and res["outcome"] != "PIPELINE_ANOMALY":
            replay()                                       # v3.5: NOT ESTIMABLE paths reach here without the scoring entry
            st["stage"] = "the precheck replay check"
            if _norm(res["precheck"]) != st["replay"]["precheck"] or (res["C1_size"], res["H_size"], res["D_size"]) != st["replay"]["sizes"]:
                raise IntegrityError("the run's own precheck differs from the precheck replay")
        if res["outcome"] in VERDICTS:
            st["stage"] = "the D02 output check"
            check_d02_outputs(res["evaluation"], params)
        elif not st["scoring"]:
            st["stage"] = "the precheck isolation check"
            n = newly_loaded()
            rec["isolation"]["newly_loaded_before_scoring"] = n
            if n or blk.attempts:
                raise IntegrityError(f"precheck-only run: loaded {n}, blocked imports {blk.attempts}")
        sec = secondary(res)                               # isolated: cannot raise, cannot change res
        st["stage"] = "the final integrity check"
        if "inputs" in rec and _hash_inputs(S, paths, rel) != rec["inputs"]:
            raise IntegrityError("opportunity files changed during the run")
        verify_pinned(pinned)
        rec["outcome"], rec["result"] = res["outcome"], res
        if res["outcome"] == "PIPELINE_ANOMALY":
            rec["statement"] = res.get("statement") or res["evaluation"]["statement"]
    except (Exception, K.GuardFailure, BC.GuardFailure) as e:
        chk = rel(f"{type(e).__name__}: {e}")
        rec.update(outcome="PIPELINE_ANOMALY", anomaly={"stage": st["stage"], "check": chk},
                   statement=X.STATEMENTS["PIPELINE_ANOMALY"].format(stage=st["stage"], check=chk))
        if res is not None:
            rec["superseded_result"] = res
    finally:
        uninstall_capture()
        sys.meta_path.remove(blk)
    rec["isolation"]["blocked_imports"] = list(blk.attempts)
    prov = getattr(label_provider, "provenance", None)
    if prov is not None:
        rec["label_provenance"] = {str(s): {"opened": [rel(p) for p in v["opened"] or []], "child_modules": v["child_modules"],
                                            "dependency": v.get("dependency")}
                                   for s, v in sorted(prov.items())}
    body = json.dumps(rec, indent=1, sort_keys=True, default=str) + "\n"
    text = (SYNTHETIC_NOTE + "\n\n" if dc == "SYNTHETIC" else "") + _statement(rec) + "\n"
    if rec["outcome"] == "PIPELINE_ANOMALY":                 # D06 sec. 3-4: a primary anomaly invalidates any secondary result
        sec = {"record_type": SR.RECORD_TYPE, "decision_records": SR.DECISION_RECORDS, "primary_outcome_unchanged": rec["outcome"],
               "status": "INVALID_FOR_INTERPRETATION", "invalid_for_interpretation": True, "metrics_withheld": True,
               "secondary_computed_before_anomaly": bool(sec and sec.get("status") == "COMPLETE"),
               "reason": "primary PIPELINE ANOMALY: any secondary result is invalid for interpretation"}
    elif sec is None:
        sec = {"record_type": SR.RECORD_TYPE, "decision_records": SR.DECISION_RECORDS, "primary_outcome_unchanged": rec["outcome"],
               "status": "NOT_RUN", "reason": f"primary outcome {rec['outcome']}"}
    files = [_write(out, "result.json", body), _write(out, "statement.txt", text),
             _write(out, "secondary_report.json", json.dumps(sec, indent=1, sort_keys=True, default=str) + "\n")]
    _write(out, "MANIFEST.md5", "".join(f"{K.md5(p)}  {os.path.basename(p)}\n" for p in files))
    return rec


def run_real(config_path):
    """Real-data entry point. Refuses at the master switch BEFORE opening any file."""
    if not K.REAL_DATA_ENABLED:
        raise K.GateClosed("GATE CLOSED: master switch off (confirmatory adapter v3.5)")
    pre = sorted(m for m in NEVER_IN_PARENT | UNTIL_SCORING if m in sys.modules)
    K.require(not pre, f"run_real needs a fresh process; already loaded: {pre}")
    cfg = K.load_config(config_path)
    spec = validate_config(cfg)
    K.require_gate(cfg, "label_only_precheck")
    K.check_frozen()
    thresholds, tprov = SR.load_frozen_thresholds()
    pop, S = spec["population"], spec["seeds"]
    return execute(S, real_paths(pop, S, spec["opportunity_dir"]), real_label_provider(cfg, pop), real_cal_provider(cfg), spec["params"],
                   spec["approvals"], spec["output_dir"],
                   meta={"data_class": "CONFIRMATORY", "population": pop, "config_md5": K.md5(config_path),
                         "path_root": K.RUNS},
                   pinned=PINNED_MD5, cal_md5=frozen_cal_md5, thresholds=thresholds, threshold_provenance=tprov,
                   emulation_dir=spec["opportunity_dir"], simulation_root=K.POPULATIONS[pop]["root"], population=pop,
                   precheck_reference=PRECHECK_REFERENCE)


if __name__ == "__main__":
    run_real(sys.argv[1] if len(sys.argv) > 1 else None)
