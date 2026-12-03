#!/usr/bin/env python3
"""Validation-3 run integrity checks (VALIDATION3_PLAN.md, section Data; same checks as validation 1): every run exits 0 and has its output files;
configuration fields in each run's meta match the condition; median sensor speed 0.3 / 0.6 m/s as specified; simulator
unchanged before/after. Prints PASS or the list of failures (a failure stops the study before evaluation).
Usage: val_checks.py sims | opps"""
import csv, glob, os, re, sys
import numpy as np
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
V = f"{ROOT}/val3"
COND = {"CL03": ("0", "0", "0", "0", 0.3), "CL06": ("0", "0", "0", "0", 0.6), "S75": ("0.2", "0.75", "20", "0", 0.3),
        "S30": ("0.2", "0.3", "20", "0", 0.3), "ENV": ("0.2", "0.75", "20", "1", 0.3), "V06": ("0.2", "0.75", "20", "0", 0.6),
        "AF30": ("0.3", "0.75", "30", "0", 0.3)}
FILES = ("stderr.log", "stdout.log", "v1_{n}.tr", "v1_{n}_energy.csv", "v1_{n}_meta.csv", "v1_{n}_mobility.csv",
         "v1_{n}_observed.csv", "v1_{n}_trust.csv")


def sims():
    bad = []
    log = open(f"{V}/runs.log").read().splitlines()
    ok = [l for l in log if l.endswith("exit=0")]
    if len(ok) != 600 or len(log) != 600:
        bad.append(f"runs.log: {len(ok)} exit=0 of {len(log)} lines")
    for c, (af, dp, nm, am, sp) in COND.items():
        for n in (range(531, 631) if c not in ("CL03", "CL06") else range(531, 581)):
            rd = f"{V}/sims/{c}/run_{n}"
            for f in FILES:
                if not os.path.exists(f"{rd}/{f.format(n=n)}"):
                    bad.append(f"missing {rd}/{f.format(n=n)}")
            if not os.path.exists(f"{rd}/v1_{n}_meta.csv"):
                continue
            m = list(csv.reader(open(f"{rd}/v1_{n}_meta.csv"))); m = dict(zip(m[0], m[1]))
            want = {"attacker_fraction": af, "drop_probability": dp, "num_malicious": nm, "attack_mode": am, "run": str(n),
                    "priority_scale": "0", "routing": "ns3::AquaSimTrustQVBF", "propagation": "ns3::AquaSimRangePropagation",
                    "hop_by_hop": "1", "width": "400", "pact_enabled": "0", "attack_start": "0", "observed_trust_weight": "0",
                    "sim_duration": "3000", "num_sources": "10"}
            for k, v in want.items():
                if m.get(k) != v:
                    bad.append(f"{c} {n} meta {k}={m.get(k)} want {v}")
            if n in (531, 555, 580):                                      # speed check on three runs per condition
                a = np.loadtxt(f"{rd}/v1_{n}_mobility.csv", delimiter=",", skiprows=1, usecols=(5, 6, 7), max_rows=300000)
                s = np.sqrt((a ** 2).sum(1)); med = float(np.median(s[s > 0]))
                if abs(med - sp) > 1e-6:
                    bad.append(f"{c} {n} median speed {med} want {sp}")
    before = open(f"{V}/simulator_md5_before.txt").read()
    os.system(f"md5sum {' '.join(l.split()[1] for l in before.splitlines())} > {V}/simulator_md5_after.txt")
    if open(f"{V}/simulator_md5_after.txt").read() != before:
        bad.append("simulator changed during the batch")
    print("SIMS", "PASS" if not bad else "FAIL"); [print(" ", b) for b in bad[:50]]


def opps():
    bad = []
    for c in COND:
        for n in (range(531, 631) if c not in ("CL03", "CL06") else range(531, 581)):
            p = f"{V}/opps/O1_{c}_run_{n}.csv"
            if not os.path.exists(p) or os.path.getsize(p) < 1000:
                bad.append(f"missing or empty {p}")
    print("OPPS", "PASS" if not bad else "FAIL"); [print(" ", b) for b in bad[:50]]


if __name__ == "__main__":
    {"sims": sims, "opps": opps}[sys.argv[1]]()
