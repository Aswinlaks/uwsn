#!/usr/bin/env python3
"""Scenario-test run integrity checks (SCENARIO_PLAN.md, Data): exit codes and files; meta configuration; numNodes line
for DENSE / SPARSE only; noise-loss records in NOISE runs only; simulator unchanged. Usage: scen_checks.py sims | opps"""
import csv, os, re, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
V = f"{ROOT}/scen_test"
SCEN = ("NOISE", "DENSE", "SPARSE"); NN = {"NOISE": 100, "DENSE": 140, "SPARSE": 70}
ATT = {"CL03": ("0", "0"), "S75": ("0.2", "0.75"), "S30": ("0.2", "0.3")}
FILES = ("stderr.log", "stdout.log", "v1_{n}.tr", "v1_{n}_energy.csv", "v1_{n}_meta.csv", "v1_{n}_mobility.csv",
         "v1_{n}_observed.csv", "v1_{n}_trust.csv")


def runs():
    for s in SCEN:
        for a in ATT:
            for n in (list(range(461, 511)) + (list(range(511, 531)) if a == "CL03" else [])):
                yield s, a, n


def sims():
    bad = []; log = open(f"{V}/runs.log").read().splitlines()
    if len([l for l in log if l.endswith("exit=0")]) != 510 or len(log) != 510:
        bad.append("runs.log not 510 x exit=0")
    for s, a, n in runs():
        rd = f"{V}/sims/{s}_{a}/run_{n}"
        for f in FILES:
            if not os.path.exists(f"{rd}/{f.format(n=n)}"):
                bad.append(f"missing {rd}/{f.format(n=n)}")
        if not os.path.exists(f"{rd}/v1_{n}_meta.csv"):
            continue
        m = list(csv.reader(open(f"{rd}/v1_{n}_meta.csv"))); m = dict(zip(m[0], m[1]))
        nmal = round(float(ATT[a][0]) * (NN[s] - 1)) if a != "CL03" else 0
        want = {"attacker_fraction": ATT[a][0], "drop_probability": ATT[a][1], "attack_mode": "0", "run": str(n),
                "priority_scale": "0", "routing": "ns3::AquaSimTrustQVBF", "propagation": "ns3::AquaSimRangePropagation",
                "hop_by_hop": "1", "width": "400", "pact_enabled": "0", "observed_trust_weight": "0", "sim_duration": "3000"}
        for k, v in want.items():
            if m.get(k) != v:
                bad.append(f"{s}_{a} {n} meta {k}={m.get(k)} want {v}")
        if int(m["num_malicious"]) != nmal:
            bad.append(f"{s}_{a} {n} num_malicious {m['num_malicious']} want {nmal}")
        txt = open(f"{rd}/stderr.log", errors="replace").read()
        sc = re.findall(r"^\[SCEN\] numNodes=(\d+)", txt, re.M)
        if (s in ("DENSE", "SPARSE") and sc != [str(NN[s])]) or (s == "NOISE" and sc):
            bad.append(f"{s}_{a} {n} numNodes line {sc}")
        has_noise = "[NOISEEVAL]" in txt
        if has_noise != (s == "NOISE"):
            bad.append(f"{s}_{a} {n} noise records present={has_noise}")
    before = open(f"{V}/simulator_md5_before.txt").read()
    os.system(f"md5sum {' '.join(l.split()[1] for l in before.splitlines())} > {V}/simulator_md5_after.txt")
    if open(f"{V}/simulator_md5_after.txt").read() != before:
        bad.append("simulator changed")
    print("SIMS", "PASS" if not bad else "FAIL"); [print(" ", b) for b in bad[:40]]


def opps():
    bad = [f"{s}_{a} {n}" for s, a, n in runs() if not os.path.exists(f"{V}/opps/O1_{s}_{a}_run_{n}.csv")]
    print("OPPS", "PASS" if not bad else "FAIL", len(bad))


if __name__ == "__main__":
    {"sims": sims, "opps": opps}[sys.argv[1]]()
