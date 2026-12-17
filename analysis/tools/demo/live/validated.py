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
T5, T6 = f"{SF}/phase3_tier5_2026-11-25", f"{SF}/phase3_tier6_2026-11-26"
PAPER_FIGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "paper_figures")       # PNG renders of the final paper's Figs. 1-5 (17 Dec; SOURCE.md5 there)

# (id, title, [(base folder, manifest relative to base)], [(base, file relative to base, label)])
STUDIES = [
    ("t6", "Validation 9 (Phase III, Tier 6): CCMF v7, the final method of the paper, against six adapted published methods "
           "(the main validated result; registered at osf.io/wuqbz)",
     [(T6, "MANIFEST_TIER6_OUTPUTS.md5")],
     [(T6, "TIER6_RECORD.md", "Record"), (T6, "tier6_report.txt", "Full report")]),
    ("t5", "Validation 8 (Phase III, Tier 5): CCMF v6 (one class per node for both roles) and on-off droppers (osf.io/jyu5q)",
     [(T5, "MANIFEST_TIER5_OUTPUTS.md5")],
     [(T5, "TIER5_RECORD.md", "Record"), (T5, "tier5_report.txt", "Full report")]),
    ("v45", "Validations 4 and 5: CCMF v4 against the adapted published methods (the main result of the November review)",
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
    ("t2", "Validation 6 (Phase III, Tier 2): CCMF v4 on fading channels, against a channel-aware dropper and clustered colluders",
     [(T2, "MANIFEST_TIER2_OUTPUTS.md5")],
     [(T2, "TIER2_RECORD.md", "Record"), (T2, "tier2_report.txt", "Full report")]),
    ("t3", "Phase III, Tier 3: closing the loop (CCMF's flags used to route around droppers)",
     [(T2, "MANIFEST_TIER3_OUTPUTS.md5")],
     [(T2, "TIER3_RECORD.md", "Record"), (T2, "tier3_report.txt", "Full report")]),
    ("t4", "Validation 7 (Phase III, Tier 4): CCMF v5 (observer credibility from contradictions) against six adapted methods",
     [(T4, "MANIFEST_TIER4_OUTPUTS.md5")],
     [(T4, "TIER4_RECORD.md", "Record"), (T4, "tier4_report.txt", "Full report")]),
    ("early", "Earlier validations (development history): validations 1-3 and the scenario test",
     [(MD, "val/MANIFEST_VALIDATION_OUTPUTS.md5"), (MD, "val2/MANIFEST_VALIDATION2_OUTPUTS.md5"),
      (MD, "val3/MANIFEST_VALIDATION3_OUTPUTS.md5"), (MD, "scen_test/MANIFEST_SCENARIO_OUTPUTS.md5")],
     [(MD, "val/VALIDATION_RECORD.md", "Validation 1: record"), (MD, "val2/VALIDATION2_RECORD.md", "Validation 2: record"),
      (MD, "val3/VALIDATION3_RECORD.md", "Validation 3: record"), (MD, "scen_test/SCENARIO_RECORD.md", "Scenario test: record")]),
]
ORDER = ["t6", "t5", "t4", "t2", "t3", "v45", "fig", "sens", "t1", "early"]   # validations 9, 8, 7, 6 first
STUDIES = sorted(STUDIES, key=lambda st: ORDER.index(st[0]))
FIG_TITLES = {
    "paper_fig1_opportunity": "Paper Fig. 1: one forwarding event in HH-VBF as a passive observer sees it",
    "paper_fig2_overview": "Paper Fig. 2: overview of CCMF",
    "paper_fig3_val9_compare": "Paper Fig. 3: AUC of CCMF v7 and the existing methods in validation 9",
    "paper_fig4_cmp_panels": "Paper Fig. 4: comparison across settings (CCMF v4, 1,200 networks)",
    "paper_fig5_forest_val4": "Paper Fig. 5: validation 4, CCMF against the best adapted published method",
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


COND_TXT = {"S75": "standard attack (20% insiders, drop probability 0.75)", "S30": "drop probability 0.3",
            "ENV": "environment-masked (adaptive) droppers", "V06": "faster drift (0.6 m/s)", "AF30": "30% insiders",
            "NOISE_S75": "noisy channel", "NOISE_S30": "noisy channel, drop probability 0.3",
            "PHYS13_S75": "fading channel (13 dB at the range edge)", "PHYS13_S30": "fading channel (13 dB), drop probability 0.3",
            "PHYS8_S75": "harsher fading channel (8 dB)", "CAD75": "channel-aware dropper", "CLU75": "clustered insiders",
            "OO75": "on-off dropper"}


def final_summary():
    """the paper's validation 9 tables, formatted from the locked tier6_results.json (nothing recomputed): CCMF v7 minus the
    best adapted method (Table IV) and the detection at the calibrated thresholds in the standard attack (Table V, same rule
    as the paper: each method at its worse placement by detection, Signori at its better variant)."""
    import json
    R = json.load(open(f"{T6}/val/out/tier6_results.json")); A, Bf = R["primary_A_v7_vs_best"], R["primary_B_v7_noninf_v6"]
    fams = [("T", "Truthful"), ("W", "Worst-case liars"), ("K", "Camouflaged liars"), ("V", "Vouching liars")]
    conds = [c for c in COND_TXT if any(f"{f}|{c}" in A for f, _ in fams)]
    L = ["### Validation 9 at a glance",
         f"- CCMF v7 against the best of six adapted published methods: **{sum(v['supported_holm'] for v in A.values())} of {len(A)}** "
         "pre-specified primary tests supported (Holm, familywise 0.025); 2,600 new networks, 200 per condition, evaluated once.",
         f"- CCMF v7 non-inferior to CCMF v6 (margin 0.01): {sum(v['supported_holm'] for v in Bf.values())} of {len(Bf)} "
         "(the one miss, vouching liars on the 8 dB fading channel, was named in the registered plan as the likely one).", "",
         "### CCMF v7 minus the best adapted published method (AUC; paper Table IV)",
         "Each method at its worse placement of the lies; 95% bootstrap interval in brackets; * = supported under Holm's procedure "
         "(truthful: non-inferiority, margin 0.01; lying observers: superiority).", "",
         "| Condition | " + " | ".join(t for _, t in fams) + " |", "|---|" + "---|" * len(fams)]
    for c in conds:
        cells = []
        for f, _ in fams:
            e = A.get(f"{f}|{c}")
            cells.append("-" if not e else f"{e['delta']:+.3f}{'*' if e['supported_holm'] else ''} [{e['ci95'][0]:+.3f}, {e['ci95'][1]:+.3f}]")
        L.append(f"| **{c}**: {COND_TXT[c]} | " + " | ".join(cells) + " |")
    D = R["detection_FA"]["S75"]

    def pick(beh, m):
        best = []
        for o in (["truthful"] if beh == "truthful" else [beh + "_G", beh + "_B"]):
            e = D[o]
            best.append(max(((e[v]["det"], e[v]["FA"]) for v in ("Signori_n1", "Signori_n2")), key=lambda x: x[0]) if m == "SIG"
                        else (e[m]["det"], e[m]["FA"]))
        return min(best, key=lambda x: x[0])
    L += ["", "### Standard attack (S75): active droppers detected (paper Table V)",
          "Detection rate (false-alarm rate on honest nodes) at each method's threshold, set once on 40 clean networks so that 5% "
          "of their honest nodes are flagged; 200 networks.", "",
          "| Method | Truthful | Worst-case | Camouflaged | Vouching |", "|---|---|---|---|---|"]
    for m, name in [("CCMF_v7", "**CCMF v7 (proposed)**"), ("SIG", "Signori et al."), ("Donega", "Donegà et al."), ("Watchdog", "Watchdog"),
                    ("ATEM", "ATEM"), ("Almutairi", "Almutairi et al.")]:
        L.append(f"| {name} | " + " | ".join(f"{100 * d:.1f}% ({100 * fa:.1f}%)" for d, fa in (pick(b, m) for b in ("truthful", "worst", "camo", "vouch"))) + " |")
    o = R["oracle_lying_cells"]
    L += ["", "### The hardest case: clustered insiders",
          f"- CCMF v7's AUC is {R['cells']['W|CLU75']['AUC']['CCMF_v7']:.3f} with worst-case liars and {R['cells']['V|CLU75']['AUC']['CCMF_v7']:.3f} "
          f"with vouching liars. An oracle that discredits every insider observer reaches "
          + (f"{o['W|CLU75']['AUC_oracle']:.3f} with both" if f"{o['W|CLU75']['AUC_oracle']:.3f}" == f"{o['V|CLU75']['AUC_oracle']:.3f}"
             else f"{o['W|CLU75']['AUC_oracle']:.3f} and {o['V|CLU75']['AUC_oracle']:.3f}")
          + f", and the best published method {R['cells']['W|CLU75']['AUC_best_comp']:.3f} and {R['cells']['V|CLU75']['AUC_best_comp']:.3f}."]
    return "\n".join(L)


def collect():
    """(data for the page, {file id: absolute path}); every file is md5-checked here, at the moment it is listed."""
    files, studies = {}, []
    res = f"{T6}/val/out/tier6_results.json"; want = manifest(T6, "MANIFEST_TIER6_OUTPUTS.md5").get(os.path.normpath(res)); got = md5(res)
    files["final0"] = res
    studies.append({"id": "final", "title": "Final results of the paper: CCMF v7 in validation 9 (summary of the locked results)",
                    "files": [{"label": "Summary, formatted from the locked results file (nothing recomputed)", "id": "final0",
                               "path": res.replace(os.path.expanduser("~"), "~"), "md5": got[:8],
                               "status": "verified" if want == got else "CHANGED", "kind": "md",
                               "text": final_summary() if want == got else "The results file differs from its manifest: not shown."}],
                    "manifests": [f"{T6}/MANIFEST_TIER6_OUTPUTS.md5".replace(os.path.expanduser("~"), "~")]})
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
    for p in sorted(glob.glob(f"{PAPER_FIGS}/*.png")) + sorted(glob.glob(f"{FR}/figures/*.png")) + \
            (sorted(glob.glob(f"{rf[-1]}/comparison/*.png")) if rf else []):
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
