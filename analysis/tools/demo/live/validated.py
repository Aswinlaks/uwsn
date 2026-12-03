#!/usr/bin/env python3
"""The locked validated results for the dashboard's "Validated results" tab.

Each study's record (RECORD.md) and report (written by its evaluation code) are shown exactly as stored. Before a file is
shown, its md5 is compared with the study's outputs manifest (MANIFEST_*_OUTPUTS.md5, written when the study ended); the
page marks each file "verified" or "CHANGED". Nothing here is recomputed, and nothing is written.
Also listed: the figures of the paper and the report (figures/) and the comparison-across-settings figures that
../make_report_figures.sh redrew from the stored results (results/report_figures_*), which that script checked against
the printed copies."""
import glob, hashlib, os

SF = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev")
MD, T1, T2, T4 = f"{SF}/method_dev_2026-10-28", f"{SF}/phase3_tier1_2026-11-22", f"{SF}/phase3_tier2_2026-11-22", f"{SF}/phase3_tier4_2026-11-23"
FR = f"{SF}/final_review_2026-11-10"

# (id, title, [(base folder, manifest relative to base)], [(base, file relative to base, label)])
STUDIES = [
    ("v45", "Validations 4 and 5: CCMF v4 against the adapted published methods (the main validated result)",
     [(MD, "val4/MANIFEST_VALIDATION4_OUTPUTS.md5"), (MD, "val5/MANIFEST_VALIDATION5_OUTPUTS.md5")],
     [(MD, "val4/VALIDATION4_RECORD.md", "Validation 4: record"), (MD, "val4/out/VALIDATION4_REPORT.txt", "Validation 4: full report"),
      (MD, "val5/VALIDATION5_RECORD.md", "Validation 5 (replication): record"), (MD, "val5/out/VALIDATION5_REPORT.txt", "Validation 5: full report")]),
    ("fig", "Comparison across settings (more malicious nodes, drop probability, speed, density, lying observers)",
     [(MD, "figstudy/MANIFEST_FIGSTUDY_OUTPUTS.md5")],
     [(MD, "figstudy/FIGSTUDY_RECORD.md", "Record"), (MD, "figstudy/out/FIGSTUDY_REPORT.txt", "Full report")]),
    ("sens", "Sensitivity analysis of CCMF's frozen values",
     [(MD, "sens/MANIFEST_SENSITIVITY_OUTPUTS.md5")],
     [(MD, "sens/SENSITIVITY_RECORD.md", "Record"), (MD, "sens/sens_report.txt", "Full report")]),
    ("t1", "Phase III, Tier 1: ablation, reporting cost, detection over time, detectability model",
     [(T1, "MANIFEST_TIER1_OUTPUTS.md5")],
     [(T1, "TIER1_RECORD.md", "Record"), (T1, "tier1_report_ablation.txt", "Ablation"), (T1, "tier1_report_cost.txt", "Reporting cost"),
      (T1, "tier1_report_time.txt", "Detection over time"), (T1, "tier1_report_theory_a1.txt", "Detectability model (amended run)")]),
    ("t2", "Phase III, Tier 2: physical channel with fading, channel-aware dropper, clustered colluders",
     [(T2, "MANIFEST_TIER2_OUTPUTS.md5")],
     [(T2, "TIER2_RECORD.md", "Record"), (T2, "tier2_report.txt", "Full report")]),
    ("t3", "Phase III, Tier 3: closing the loop (CCMF's flags used to route around droppers)",
     [(T2, "MANIFEST_TIER3_OUTPUTS.md5")],
     [(T2, "TIER3_RECORD.md", "Record"), (T2, "tier3_report.txt", "Full report")]),
    ("t4", "Phase III, Tier 4: CCMF v5 (observer credibility from contradictions) against six adapted methods",
     [(T4, "MANIFEST_TIER4_OUTPUTS.md5")],
     [(T4, "TIER4_RECORD.md", "Record"), (T4, "tier4_report.txt", "Full report")]),
    ("early", "Earlier validations (development history): validations 1-3 and the scenario test",
     [(MD, "val/MANIFEST_VALIDATION_OUTPUTS.md5"), (MD, "val2/MANIFEST_VALIDATION2_OUTPUTS.md5"),
      (MD, "val3/MANIFEST_VALIDATION3_OUTPUTS.md5"), (MD, "scen_test/MANIFEST_SCENARIO_OUTPUTS.md5")],
     [(MD, "val/VALIDATION_RECORD.md", "Validation 1: record"), (MD, "val2/VALIDATION2_RECORD.md", "Validation 2: record"),
      (MD, "val3/VALIDATION3_RECORD.md", "Validation 3: record"), (MD, "scen_test/SCENARIO_RECORD.md", "Scenario test: record")]),
]
FIG_TITLES = {
    "fig_auc_by_condition": "AUC of every method in every validated condition",
    "fig_forest_val4": "Validation 4: CCMF minus the best adapted method, with 95% intervals",
    "fig_sens": "Sensitivity analysis of the frozen values",
    "fig_noise": "Noisy channel",
    "fig_collusion_dev": "Lying observers (development)",
    "fig_opportunity": "What an observer records (opportunity sketch)",
    "fig_cmp_panels": "Comparison across settings: all panels",
    "fig_cmp_malicious": "Detection against the share of malicious nodes",
    "fig_cmp_droprate": "Detection against the drop probability",
    "fig_cmp_speed": "Detection against the drift speed",
    "fig_cmp_density": "Detection against the number of nodes",
    "fig_cmp_lying": "Detection with lying observers",
    "fig_cmp_matched": "Detection at a matched 5% false-alarm rate",
}


def md5(path):
    return hashlib.md5(open(path, "rb").read()).hexdigest()


def manifest(base, rel):
    out = {}
    if not os.path.exists(f"{base}/{rel}"):                            # a study whose records are not in this checkout
        return out
    for line in open(f"{base}/{rel}"):
        if line.strip():
            h, p = line.split(None, 1); out[os.path.normpath(os.path.join(base, p.strip()))] = h
    return out


def collect():
    """(data for the page, {file id: absolute path}); every file is md5-checked here, at the moment it is listed."""
    files, studies = {}, []
    for sid, title, mans, items in STUDIES:
        known = {}
        for base, rel in mans:
            known.update(manifest(base, rel))
        rows = []
        for base, rel, label in items:
            p = os.path.normpath(f"{base}/{rel}")
            if not os.path.exists(p):
                rows.append({"label": label, "path": p, "status": "missing"}); continue
            want = known.get(p); got = md5(p)
            fid = f"{sid}{len(files)}"; files[fid] = p
            rows.append({"label": label, "id": fid, "path": p.replace(os.path.expanduser("~"), "~"), "md5": got[:8],
                         "status": "verified" if want == got else ("CHANGED" if want else "not in the manifest"),
                         "kind": "md" if p.endswith(".md") else "txt", "text": open(p, errors="replace").read()})
        studies.append({"id": sid, "title": title, "files": rows,
                        "manifests": [f"{b}/{m}".replace(os.path.expanduser("~"), "~") for b, m in mans]})
    figs = []
    rf = sorted(glob.glob(f"{FR}/demo/results/report_figures_*"))
    for p in sorted(glob.glob(f"{FR}/figures/*.png")) + (sorted(glob.glob(f"{rf[-1]}/comparison/*.png")) if rf else []):
        k = os.path.splitext(os.path.basename(p))[0]
        fid = f"f{len(files)}"; files[fid] = p
        figs.append({"id": fid, "name": k, "title": FIG_TITLES.get(k, k.replace("_", " ")),
                     "source": os.path.dirname(p).replace(os.path.expanduser("~"), "~")})
    return {"studies": studies, "figures": figs}, files


if __name__ == "__main__":
    d, f = collect()
    for s in d["studies"]:
        print(s["id"], [(r["label"], r["status"]) for r in s["files"]])
    print(len(d["figures"]), "figures")
