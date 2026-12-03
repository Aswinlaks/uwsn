#!/usr/bin/env python3
"""Validation-4 run integrity checks (VALIDATION4_PLAN.md, Data): the checks of validation 3 for the standard scenario,
the checks of the scenario test for the noisy channel, and the end-of-simulation completeness check.
- sims: exit codes and files; meta configuration; median sensor speed on three runs per condition; noise-loss records
  present in noisy runs only and no numNodes line; both simulator copies unchanged before/after.
- opps: O1 tables present and not empty.
- complete: end-of-simulation markers (val3_complete_check.check) for every run.
Prints PASS or the list of failures (a failure stops the study before evaluation). Usage: val4_checks.py sims | opps | complete"""
import csv, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
V = f"{ROOT}/val4"
STD = {"CL03": ("0", "0", "0", "0", 0.3), "CL06": ("0", "0", "0", "0", 0.6), "S75": ("0.2", "0.75", "20", "0", 0.3),
       "S30": ("0.2", "0.3", "20", "0", 0.3), "ENV": ("0.2", "0.75", "20", "1", 0.3), "V06": ("0.2", "0.75", "20", "0", 0.6),
       "AF30": ("0.3", "0.75", "30", "0", 0.3)}
NOISE = {"NOISE_CL03": ("0", "0", "0", "0", 0.3), "NOISE_S75": ("0.2", "0.75", "20", "0", 0.3),
         "NOISE_S30": ("0.2", "0.3", "20", "0", 0.3)}
SEEDS = {c: (range(631, 731) if c not in ("CL03", "CL06") else range(631, 681)) for c in STD}
SEEDS.update({"NOISE_S75": range(731, 831), "NOISE_S30": range(731, 831), "NOISE_CL03": range(731, 801)})
SPEED_RUNS = {c: (SEEDS[c][0], SEEDS[c][0] + 24, SEEDS[c][-1]) for c in SEEDS}
FILES = ("stderr.log", "stdout.log", "v1_{n}.tr", "v1_{n}_energy.csv", "v1_{n}_meta.csv", "v1_{n}_mobility.csv",
         "v1_{n}_observed.csv", "v1_{n}_trust.csv")
RUNS = [(c, n) for c in SEEDS for n in SEEDS[c]]


def sims():
    bad = []
    log = open(f"{V}/runs.log").read().splitlines()
    if len([l for l in log if l.endswith("exit=0")]) != len(RUNS) or len(log) != len(RUNS):
        bad.append(f"runs.log: {len([l for l in log if l.endswith('exit=0')])} exit=0 of {len(log)} lines, want {len(RUNS)}")
    for c, n in RUNS:
        rd = f"{V}/sims/{c}/run_{n}"
        for f in FILES:
            if not os.path.exists(f"{rd}/{f.format(n=n)}"):
                bad.append(f"missing {rd}/{f.format(n=n)}")
        if not os.path.exists(f"{rd}/v1_{n}_meta.csv"):
            continue
        af, dp, nm, am, sp = (STD if c in STD else NOISE)[c]
        m = list(csv.reader(open(f"{rd}/v1_{n}_meta.csv"))); m = dict(zip(m[0], m[1]))
        want = {"attacker_fraction": af, "drop_probability": dp, "num_malicious": nm, "attack_mode": am, "run": str(n),
                "priority_scale": "0", "routing": "ns3::AquaSimTrustQVBF", "propagation": "ns3::AquaSimRangePropagation",
                "hop_by_hop": "1", "width": "400", "pact_enabled": "0", "attack_start": "0", "observed_trust_weight": "0",
                "sim_duration": "3000", "num_sources": "10"}
        for k, v in want.items():
            if m.get(k) != v:
                bad.append(f"{c} {n} meta {k}={m.get(k)} want {v}")
        if n in SPEED_RUNS[c]:
            a = np.loadtxt(f"{rd}/v1_{n}_mobility.csv", delimiter=",", skiprows=1, usecols=(5, 6, 7), max_rows=300000)
            s = np.sqrt((a ** 2).sum(1)); med = float(np.median(s[s > 0]))
            if abs(med - sp) > 1e-6:
                bad.append(f"{c} {n} median speed {med} want {sp}")
        txt = open(f"{rd}/stderr.log", errors="replace").read()
        if re.findall(r"^\[SCEN\] numNodes=(\d+)", txt, re.M):
            bad.append(f"{c} {n} unexpected numNodes line")
        if ("[NOISEEVAL]" in txt) != c.startswith("NOISE"):
            bad.append(f"{c} {n} noise records present={'[NOISEEVAL]' in txt}")
    before = open(f"{V}/simulator_md5_before.txt").read()
    os.system(f"md5sum {' '.join(l.split()[1] for l in before.splitlines())} > {V}/simulator_md5_after.txt")
    if open(f"{V}/simulator_md5_after.txt").read() != before:
        bad.append("a simulator copy changed during the batch")
    print("SIMS", "PASS" if not bad else "FAIL", f"({len(RUNS)} runs)"); [print(" ", b) for b in bad[:50]]
    return not bad


def opps():
    bad = [f"{c} {n}" for c, n in RUNS
           if not os.path.exists(f"{V}/opps/O1_{c}_run_{n}.csv") or os.path.getsize(f"{V}/opps/O1_{c}_run_{n}.csv") < 1000]
    print("OPPS", "PASS" if not bad else "FAIL", f"({len(RUNS)} tables)"); [print(" ", b) for b in bad[:50]]
    return not bad


def complete():
    import val3_complete_check as cc
    cc.V = f"{V}/sims"
    out = [b for c, n in RUNS for b in cc.check(c, n)]
    print(f"COMPLETE {'PASS' if not out else 'FAIL'}: {len(RUNS)} runs checked, {len(out)} problems"); [print(" ", b) for b in out[:50]]
    return not out


if __name__ == "__main__":
    sys.exit(0 if {"sims": sims, "opps": opps, "complete": complete}[sys.argv[1]]() else 1)
