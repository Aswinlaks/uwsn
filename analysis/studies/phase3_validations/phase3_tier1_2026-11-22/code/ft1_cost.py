#!/usr/bin/env python3
"""Tier 1 Part B (../TIER1_PLAN.md): reporting cost. Per network (truthful records), the size of what the observers must
send to the fusion point under fixed encodings: R_full (every record; what v4 and its corroboration step read) and
R_count (per-pair counts per stratum and channel state; enough for both components, the filter, the fusion and the
adapted comparators). Check C7: both components computed from the counts equal those computed from the rows.
Commands: test | evaluate | report"""
import glob, gzip, json, os, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ft1_common import md, md4, fsens, ROOT, OUT, TOL, PROCS, CONDS, jobs_full, jobs_dev, check_manifest, set_frozen  # noqa: E402

RES = f"{OUT}/cost_results.json"
REC, OBS_HDR, PAIR_HDR, CELL = 6, 3, 2, 5                               # bytes (see the plan)
PKT = 80                                                                 # data packet size, bytes


def counts(net, bad, y):
    """per (observer, candidate, stratum, state) cell: opportunities and silences."""
    key = (((net["o"].astype(np.int64) * 4096 + net["x"]) * 64 + net["c"]) * 2 + bad.astype(np.int64))
    uk, inv = np.unique(key, return_inverse=True)
    n = np.bincount(inv, minlength=len(uk)); s = np.bincount(inv, weights=y.astype(float), minlength=len(uk)).astype(np.int64)
    return uk, n, s


def from_counts(uk, n, s):
    """synthetic rows that carry exactly the counts (the order of rows is lost)."""
    b = (uk % 2).astype(bool); c = (uk // 2) % 64; x = (uk // 128) % 4096; o = uk // (128 * 4096)
    rep = lambda a: np.repeat(a, n)                                       # noqa: E731
    y = np.concatenate([np.r_[np.ones(si, bool), np.zeros(ni - si, bool)] for ni, si in zip(n.tolist(), s.tolist())]) if len(n) else np.zeros(0, bool)
    return {"o": rep(o).astype(np.int32), "x": rep(x).astype(np.int32), "c": rep(c).astype(np.int8)}, rep(b), y


def data_tx(rd):
    tr = glob.glob(f"{rd}/*.tr.gz") + glob.glob(f"{rd}/*.tr")
    assert len(tr) == 1, ("trace", rd, tr)
    op = gzip.open if tr[0].endswith(".gz") else open
    with op(tr[0], "rt", errors="replace") as fh:
        return sum(1 for line in fh if line.startswith("t "))


def sent(rd):
    m = glob.glob(f"{rd}/*_meta.csv"); assert len(m) == 1, ("meta", rd)
    with open(m[0]) as fh:
        hd = fh.readline().rstrip("\n").split(","); v = fh.readline().rstrip("\n").split(",")
    return int(v[hd.index("app_packets_sent")])


def net_job(job):
    part, cfg, seed, rd, tab = job
    set_frozen(); Q = md.qarrays()
    net = fsens.load_net(part, cfg, seed); z = md4.load_sp(net, part)
    bad, y = md.lie_rows(net, "truthful")
    ev = z["ev"]; other = ev[ev[:, 5] == 2] if len(ev) else ev
    uk, n, s = counts(net, bad, y)
    pairs = np.unique(uk // 128)
    obs_scored = np.unique(net["o"]); obs_any = np.unique(np.concatenate([net["o"], other[:, 0]]) if len(other) else net["o"])
    IG, CA = md4.pair_level_rows(net, bad, y, np.ones(len(y), bool), Q)  # C7: components from counts = from rows
    ns, bs, ys = from_counts(uk, n, s)
    IGc, CAc = md4.pair_level_rows(ns, bs, ys, np.ones(len(ys), bool), Q)
    assert IG.keys() == IGc.keys() and CA.keys() == CAc.keys(), ("C7 failed: pairs", job[:3])
    c7 = max([abs(IG[k] - IGc[k]) for k in IG] + [abs(CA[k] - CAc[k]) for k in CA] + [0.0])
    r = {"rows": int(len(y)), "match": int((~y).sum()), "silent": int(y.sum()), "other_up": int(len(other)),
         "observers_scored": int(len(obs_scored)), "observers_any": int(len(obs_any)), "pairs": int(len(pairs)), "cells": int(len(uk)),
         "packets_sent": sent(rd), "data_tx": data_tx(rd)}
    r["R_full"] = REC * (r["rows"] + r["other_up"]) + OBS_HDR * r["observers_any"]
    r["R_count"] = PAIR_HDR * r["pairs"] + CELL * r["cells"] + OBS_HDR * r["observers_scored"]
    return part, cfg, seed, r, c7


def q(v, p):
    return float(np.percentile(np.asarray(v, float), p))


def evaluate():
    assert not os.path.exists(RES)
    nman = check_manifest(); t0 = time.time()
    with Pool(PROCS) as pool:
        res = pool.map(net_job, jobs_full(), chunksize=4)
    c7 = max(r[4] for r in res); assert c7 <= TOL, ("C7 failed", c7)
    per = {f"{p}|{c}|{n}": r for p, c, n, r, _ in res}
    summ = {}
    for c in CONDS + ("CL03", "CL06", "NOISE_CL03"):
        L = [r for p, cc, n, r, _ in res if cc == c]
        if not L:
            continue
        e = {"networks": len(L)}
        for k in ("rows", "other_up", "pairs", "cells", "packets_sent", "data_tx", "R_full", "R_count"):
            v = [r[k] for r in L]; e[k] = {"median": q(v, 50), "p10": q(v, 10), "p90": q(v, 90)}
        for k in ("R_full", "R_count"):
            v = [r[k] / r["packets_sent"] for r in L]; e[f"{k}_per_packet_sent"] = {"median": q(v, 50), "p10": q(v, 10), "p90": q(v, 90)}
            v = [r[k] / (r["data_tx"] * PKT) for r in L]; e[f"{k}_ratio_to_data_bytes"] = {"median": q(v, 50), "p10": q(v, 10), "p90": q(v, 90)}
        v = [r["R_count"] / r["R_full"] for r in L]; e["R_count_over_R_full"] = {"median": q(v, 50), "p10": q(v, 10), "p90": q(v, 90)}
        summ[c] = e
    out = {"banner": "Tier 1 Part B: reporting cost (TIER1_PLAN.md)", "encoding_bytes": {"record": REC, "observer_header": OBS_HDR,
           "pair_header": PAIR_HDR, "count_cell": CELL, "data_packet": PKT}, "manifest_files_verified": nman,
           "checks": {"C7": {"max_abs_difference": c7, "networks": len(res)}}, "timing_s": time.time() - t0,
           "summary": summ, "per_network": per}
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(RES, "x"), indent=1, default=float)
    print("written", RES, f"({time.time() - t0:.0f} s)")


def report():
    R = json.load(open(RES)); L = ["TIER 1 PART B: REPORTING COST (descriptive; truthful records of validations 4 and 5)",
                                  f"check C7 (components from counts = from rows): {R['checks']['C7']['max_abs_difference']:.1e} "
                                  f"in {R['checks']['C7']['networks']} networks", "",
                                  f"{'cond':11s} {'nets':>5s} {'records':>8s} {'R_full kB':>10s} {'R_count kB':>11s} {'full/pkt':>9s} "
                                  f"{'count/pkt':>10s} {'full/data':>10s} {'count/data':>11s}"]
    for c, e in R["summary"].items():
        L.append(f"{c:11s} {e['networks']:>5d} {e['rows']['median'] + e['other_up']['median']:>8.0f} {e['R_full']['median'] / 1e3:>10.1f} "
                 f"{e['R_count']['median'] / 1e3:>11.1f} {e['R_full_per_packet_sent']['median']:>8.1f}B {e['R_count_per_packet_sent']['median']:>9.1f}B "
                 f"{e['R_full_ratio_to_data_bytes']['median'] * 100:>9.1f}% {e['R_count_ratio_to_data_bytes']['median'] * 100:>10.1f}%")
    txt = "\n".join(L) + "\n"
    open(f"{ROOT}/tier1_report_cost.txt", "x").write(txt); print(txt)


def test():
    J = [j for j in jobs_dev(per_cond=2) if os.path.exists(j[4])]; t0 = time.time(); c7 = 0.0
    for j in J:
        r = net_job(j); c7 = max(c7, r[4])
    print(f"{len(J)} development networks: C7 max |difference| {c7:.1e}; trace, meta and counts read; {time.time() - t0:.1f} s")
    assert c7 <= TOL


if __name__ == "__main__":
    {"test": test, "evaluate": evaluate, "report": report}[sys.argv[1]]()
