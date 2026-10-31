#!/usr/bin/env python3
"""Plain-text report of the comparison-figure study results (reads figstudy/out/figstudy_results.json only).
Usage: fig_report.py [results.json] > figstudy/out/FIGSTUDY_REPORT.txt"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
M = ("v4", "g_CA_n2_k1", "DONEGA_n1", "EAQTE", "WATCHDOG", "g_CA_n1_k1")
SHORT = {"v4": "CCMF", "g_CA_n2_k1": "Sig_n2", "DONEGA_n1": "Donega", "EAQTE": "EAQTE", "WATCHDOG": "Watchdog", "g_CA_n1_k1": "Sig_n1"}
ORDER = ("F_BASE", "F_AF10", "F_AF30", "F_AF40", "F_P25", "F_P50", "F_P100", "F_V015", "F_V06", "F_V12", "F_N70", "F_N140")


def f3(x):
    return f"{x:.3f}"


def main(path):
    R = json.load(open(path)); C = R["configs"]
    print(f"Comparison-figure study | B {R['B']} | networks " + ", ".join(f"{c} {C[c]['networks']}" for c in ORDER if c in C))
    print("thresholds:", {SHORT[m]: round(v, 4) for m, v in R["thresholds"].items()})
    print("tie weights:", {SHORT[m]: round(v, 3) for m, v in R["tie_weights"].items()})
    for title, met in (("AUC_all", "AUC"), ("detection rate (common 5% calibration)", "det"), ("false-alarm rate", "FA"),
                       ("detection at matched 5% false-alarm rate", "det_at_FA5")):
        print(f"\n{title} [95% interval]")
        print(f"  {'setting':8s} " + " ".join(f"{SHORT[m]:>22s}" for m in M))
        for c in ORDER:
            if c not in C:
                continue
            T = C[c]["truthful"]
            print(f"  {c:8s} " + " ".join(f"{f3(T[m][met]):>6s} [{f3(T[m][met + '_r'][0])},{f3(T[m][met + '_r'][1])}]" for m in M))
    print("\nAUC_all: CCMF minus the best published-method variant (descriptive)")
    for c in ORDER:
        if c in C:
            d = C[c]["truthful"]["delta_vs_best"]
            print(f"  {c:8s} best {SHORT[d['best']]:9s} delta {d['delta']:+.4f} [{d['ci95'][0]:+.4f}, {d['ci95'][1]:+.4f}]")
    L = C["F_BASE"]["lying_share"]
    print("\nlying share (F_BASE, worst-case lie, worse placement): AUC_all")
    for s in sorted(L, key=float):
        d = L[s]["delta_vs_best"]
        print(f"  {s:>3s}%  " + "  ".join(f"{SHORT[m]} {f3(L[s][m]['AUC'])}" for m in M)
              + f"  | delta vs best ({SHORT[d['best']]}) {d['delta']:+.4f} [{d['ci95'][0]:+.4f}, {d['ci95'][1]:+.4f}]")
    print("\nactive droppers / honest nodes per setting:", {c: (C[c]["truthful"]["v4"]["active"], C[c]["truthful"]["v4"]["honest"]) for c in ORDER if c in C})


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else f"{ROOT}/figstudy/out/figstudy_results.json")
