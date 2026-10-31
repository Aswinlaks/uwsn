#!/usr/bin/env python3
"""Markdown tables for the comparison-figure study record, read from the locked result files only:
figstudy_results.json (planned five methods), figstudy_supp_D2.json (four-method differences, deviation D2) and
figstudy_visibility.json (post hoc diagnostic). Usage: fig_record_tables.py > figstudy/out/FIGSTUDY_TABLES.md"""
import json, os
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
O = f"{ROOT}/figstudy/out"
R = json.load(open(f"{O}/figstudy_results.json")); S = json.load(open(f"{O}/figstudy_supp_D2.json"))
V = json.load(open(f"{O}/figstudy_visibility.json"))
ORDER = ("F_BASE", "F_AF10", "F_AF30", "F_AF40", "F_P25", "F_P50", "F_P100", "F_V015", "F_V06", "F_V12", "F_N70", "F_N140")
FOUR = ("v4", "g_CA_n2_k1", "DONEGA_n1", "WATCHDOG"); SH = {"v4": "CCMF", "g_CA_n2_k1": "Signori (n2)", "DONEGA_n1": "Donega",
                                                             "WATCHDOG": "Watchdog", "g_CA_n1_k1": "Signori (n1)", "EAQTE": "EAQTE"}
C, CS = R["configs"], S["configs"]


def d(x):
    return f"{x['delta']:+.4f} [{x['ci95'][0]:+.4f}, {x['ci95'][1]:+.4f}] ({SH[x['best']]})"


print("### AUC_all, truthful observers (four methods; difference against the best of Signori n1/n2, Donega, Watchdog, D2)\n")
print("| Setting | " + " | ".join(SH[m] for m in FOUR) + " | CCMF - best [95%] |"); print("|---" * 6 + "|")
for c in ORDER:
    T = C[c]["truthful"]
    print(f"| {c} | " + " | ".join(f"{T[m]['AUC']:.3f}" for m in FOUR) + f" | {d(CS[c]['truthful']['delta_vs_best'])} |")
for title, met in (("Detection rate (false-alarm rate) at the common 5% calibration", None),
                   ("Detection rate at a matched 5% false-alarm rate", "det_at_FA5")):
    print(f"\n### {title}\n"); print("| Setting | " + " | ".join(SH[m] for m in FOUR) + " |"); print("|---" * 5 + "|")
    for c in ORDER:
        T = C[c]["truthful"]
        cell = (lambda m: f"{100 * T[m]['det']:.1f}% ({100 * T[m]['FA']:.1f}%)") if met is None else (lambda m: f"{100 * T[m][met]:.1f}%")
        print(f"| {c} | " + " | ".join(cell(m) for m in FOUR) + " |")
print("\n### Share of insiders that lie (F_BASE, worst-case lie, worse placement): AUC_all\n")
print("| Liars | " + " | ".join(SH[m] for m in FOUR) + " | CCMF - best [95%] |"); print("|---" * 6 + "|")
L, LS = C["F_BASE"]["lying_share"], CS["F_BASE"]["lying_share"]
for s in sorted(L, key=float):
    print(f"| {s}% | " + " | ".join(f"{L[s][m]['AUC']:.3f}" for m in FOUR) + f" | {d(LS[s]['delta_vs_best'])} |")
print("\n### Planned five-method difference (EAQTE included; not presented, D2)\n")
print("| Setting | CCMF - best of five [95%] |"); print("|---|---|")
for c in ORDER:
    print(f"| {c} | {d(C[c]['truthful']['delta_vs_best'])} |")
print("\n### EAQTE adaptation (computed by the frozen evaluation; not presented, D2): AUC_all / detection (false alarms)\n")
print("| Setting | AUC_all | Detection (FA) | Matched 5% FA |"); print("|---|---|---|---|")
for c in ORDER:
    e = C[c]["truthful"]["EAQTE"]
    print(f"| {c} | {e['AUC']:.3f} | {100 * e['det']:.1f}% ({100 * e['FA']:.1f}%) | {100 * e['det_at_FA5']:.1f}% |")
print("\n### Post hoc diagnostic: active droppers that ever appear as a candidate in any observer's records\n")
print("| Setting | Active droppers | Ever a candidate |"); print("|---|---|---|")
for c in ORDER:
    print(f"| {c} | {V[c]['active_droppers']} | {V[c]['ever_a_candidate']} ({100 * V[c]['ever_a_candidate'] / V[c]['active_droppers']:.1f}%) |")
