#!/usr/bin/env python3
"""Comparison-figure study run integrity checks (FIGSTUDY_PLAN.md): the validation-4 checks with the settings of each
configuration of one batch.
- sims: exit codes and files; meta configuration (attacker fraction, drop probability, number of malicious nodes =
  round(fraction x non-sink nodes)); median sensor speed on three runs per configuration; a numNodes line exactly in
  the density runs; no noise records; both simulator copies unchanged before/after.
- opps: O1 tables present and not empty.
- complete: end-of-simulation markers (val3_complete_check.check) for every run.
Prints PASS or the list of failures (a failure stops the study before evaluation). Usage: fig_checks.py <batch> sims | opps | complete"""
import csv, os, re, sys
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
V = f"{ROOT}/figstudy"
SEEDS = range(1301, 1401)
BATCH = {1: ("F_BASE", "F_AF10", "F_AF30", "F_AF40"), 2: ("F_P25", "F_P50", "F_P100", "F_V015"),
         3: ("F_V06", "F_V12", "F_N70", "F_N140")}
EXPECT = {"F_BASE": (0.2, 0.75, 0.3, 100), "F_AF10": (0.1, 0.75, 0.3, 100), "F_AF30": (0.3, 0.75, 0.3, 100),
          "F_AF40": (0.4, 0.75, 0.3, 100), "F_P25": (0.2, 0.25, 0.3, 100), "F_P50": (0.2, 0.5, 0.3, 100),
          "F_P100": (0.2, 1.0, 0.3, 100), "F_V015": (0.2, 0.75, 0.15, 100), "F_V06": (0.2, 0.75, 0.6, 100),
          "F_V12": (0.2, 0.75, 1.2, 100), "F_N70": (0.2, 0.75, 0.3, 70), "F_N140": (0.2, 0.75, 0.3, 140)}
FILES = ("stderr.log", "stdout.log", "v1_{n}.tr", "v1_{n}_energy.csv", "v1_{n}_meta.csv", "v1_{n}_mobility.csv",
         "v1_{n}_observed.csv", "v1_{n}_trust.csv")


def runs(b):
    return [(c, n) for c in BATCH[b] for n in SEEDS]


def sims(b):
    bad, R = [], runs(b)
    log = open(f"{V}/runs_b{b}.log").read().splitlines()
    if len([l for l in log if l.endswith("exit=0")]) != len(R) or len(log) != len(R):
        bad.append(f"runs_b{b}.log: {len([l for l in log if l.endswith('exit=0')])} exit=0 of {len(log)} lines, want {len(R)}")
    for c, n in R:
        rd = f"{V}/sims/{c}/run_{n}"
        for f in FILES:
            if not os.path.exists(f"{rd}/{f.format(n=n)}"):
                bad.append(f"missing {rd}/{f.format(n=n)}")
        if not os.path.exists(f"{rd}/v1_{n}_meta.csv"):
            continue
        af, dp, sp, nn = EXPECT[c]
        m = list(csv.reader(open(f"{rd}/v1_{n}_meta.csv"))); m = dict(zip(m[0], m[1]))
        want = {"run": str(n), "priority_scale": "0", "routing": "ns3::AquaSimTrustQVBF", "attack_mode": "0",
                "propagation": "ns3::AquaSimRangePropagation", "hop_by_hop": "1", "width": "400", "pact_enabled": "0",
                "attack_start": "0", "observed_trust_weight": "0", "sim_duration": "3000", "num_sources": "10"}
        for k, v in want.items():
            if m.get(k) != v:
                bad.append(f"{c} {n} meta {k}={m.get(k)} want {v}")
        try:
            if abs(float(m["attacker_fraction"]) - af) > 1e-9 or abs(float(m["drop_probability"]) - dp) > 1e-9:
                bad.append(f"{c} {n} meta attack {m['attacker_fraction']}/{m['drop_probability']} want {af}/{dp}")
            if int(m["num_malicious"]) != round(af * (nn - 1)) or len(m["malicious_nodes"].split()) != int(m["num_malicious"]):
                bad.append(f"{c} {n} meta num_malicious {m['num_malicious']} want {round(af * (nn - 1))}")
        except (KeyError, ValueError) as e:
            bad.append(f"{c} {n} meta unreadable {e}")
        if n in (SEEDS[0], SEEDS[0] + 24, SEEDS[-1]):
            a = np.loadtxt(f"{rd}/v1_{n}_mobility.csv", delimiter=",", skiprows=1, usecols=(5, 6, 7), max_rows=300000)
            s = np.sqrt((a ** 2).sum(1)); med = float(np.median(s[s > 0]))
            if abs(med - sp) > 1e-6:
                bad.append(f"{c} {n} median speed {med} want {sp}")
        txt = open(f"{rd}/stderr.log", errors="replace").read()
        nm = re.findall(r"^\[SCEN\] numNodes=(\d+)", txt, re.M)
        if nm != ([] if nn == 100 else [str(nn)]):
            bad.append(f"{c} {n} numNodes lines {nm}")
        if "[NOISEEVAL]" in txt:
            bad.append(f"{c} {n} noise records present")
    before = open(f"{V}/simulator_md5_before.txt").read()
    os.system(f"md5sum {' '.join(l.split()[1] for l in before.splitlines())} > {V}/simulator_md5_after_b{b}.txt")
    if open(f"{V}/simulator_md5_after_b{b}.txt").read() != before:
        bad.append("a simulator copy changed during the batch")
    print("SIMS", "PASS" if not bad else "FAIL", f"(batch {b}, {len(R)} runs)"); [print(" ", x) for x in bad[:50]]
    return not bad


def opps(b):
    bad = [f"{c} {n}" for c, n in runs(b)
           if not os.path.exists(f"{V}/opps/O1_{c}_run_{n}.csv") or os.path.getsize(f"{V}/opps/O1_{c}_run_{n}.csv") < 1000]
    print("OPPS", "PASS" if not bad else "FAIL", f"(batch {b}, {len(runs(b))} tables)"); [print(" ", x) for x in bad[:50]]
    return not bad


def complete(b):
    import val3_complete_check as cc
    cc.V = f"{V}/sims"
    out = [x for c, n in runs(b) for x in cc.check(c, n)]
    print(f"COMPLETE {'PASS' if not out else 'FAIL'}: batch {b}, {len(runs(b))} runs checked, {len(out)} problems"); [print(" ", x) for x in out[:50]]
    return not out


if __name__ == "__main__":
    b = int(sys.argv[1])
    sys.exit(0 if {"sims": sims, "opps": opps, "complete": complete}[sys.argv[2]](b) else 1)
