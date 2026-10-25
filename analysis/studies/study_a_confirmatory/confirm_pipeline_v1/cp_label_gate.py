"""DEVELOPMENT-ONLY / CONFIRMATORY PIPELINE v1 - narrow LABEL-ONLY gate for the precheck.
load_labels_label_only() requires: master switch on + approval_seed_provenance + approval_label_only_precheck.
It returns ONLY {"malicious": set, "active": set} for one confirmatory run. It cannot load scores, and its approval
does not satisfy the scoring_evaluation gate. The frozen e2_evaluate (which imports truth.py) is imported lazily,
only after the gate has passed; truth.py is never imported directly."""
import os, sys
import cp_common as K


def load_labels_label_only(cfg, pop, run, enabled=None):
    K.require_gate(cfg, "label_only_precheck", enabled)                 # refuses before any import or file access
    K.require(pop in K.POPULATIONS and run in K.POPULATIONS[pop]["seeds"], "population / run not in the table")
    K.check_frozen()
    sys.path.insert(0, K.E2DIR)
    import e2_evaluate                                                    # lazy; evaluation-side labels only
    gt = e2_evaluate.ground_truth(f"{K.POPULATIONS[pop]['root']}/run_{run}", run)
    return {"malicious": set(gt["malicious"]), "active": set(gt["active"])}
