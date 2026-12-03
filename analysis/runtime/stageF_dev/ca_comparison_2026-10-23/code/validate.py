#!/usr/bin/env python3
"""Instrumentation validation gate V1-V3, V5 (+ V6 reported) - see ../PLAN_FINAL.md (md5 aa861eec).
Compares instrumented re-runs (../validation/<E1|S75>/run_<n>) with the existing uninstrumented outputs.
Commands: emulate | check"""
import collections as C, csv, hashlib, json, math, os, re, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
DEV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev"); SE = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageE")
PV = f"{DEV}/prospective_validation_2026-10-23"
RUNS = [("E1", n, f"{SE}/E1/run_{n}", f"{DEV}/bpipe_dev/out/O1/E1_clean_run_{n}.csv") for n in range(12, 22)] + \
       [("S75", n, f"{PV}/sims/S75/run_{n}", f"{PV}/opps/O1_S75_run_{n}.csv") for n in (211, 212, 213)]
OBS = re.compile(r"^\[PHYOBS\] node=\d+ t=\S+ dur=\S+ res=(OK|UNDEC)$")
EVAL = re.compile(r"^\[PHYEVAL\] node=(\d+) t=(\S+) res=(OK|UNDEC) tx=(\d+) uid=(\d+)$")
MASK = re.compile(r"token=\S+ ts=\S+ range=\S+")


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def newdir(pop, n):
    return f"{ROOT}/validation/{pop}/run_{n}"


def emulate():
    sys.path.insert(0, f"{DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    os.makedirs(f"{ROOT}/validation/opps", exist_ok=True)
    for pop, n, _, _ in RUNS:
        path = f"{ROOT}/validation/opps/O1_{pop}_run_{n}.csv"
        assert not os.path.exists(path)
        check_frozen(); E.write(newdir(pop, n), n, "O1", path); check_frozen()
    assert "truth" not in sys.modules
    print("emulated", len(RUNS))


def check():
    res = {"V1": {}, "V2": {}, "V3": {}, "V5": {}, "V6": {}}
    for pop, n, old, oldtab in RUNS:
        new = newdir(pop, n); key = f"{pop}_{n}"
        # V1 byte identity of non-log outputs; stderr after removing new tags; trace after masking token/ts/range
        v1 = {}
        for f in (f"v1_{n}_meta.csv", f"v1_{n}_trust.csv", f"v1_{n}_observed.csv", f"v1_{n}_energy.csv", f"v1_{n}_mobility.csv", "stdout.log"):
            v1[f] = md5(f"{old}/{f}") == md5(f"{new}/{f}")
        olde = open(f"{old}/stderr.log", "rb").read()
        newl = [l for l in open(f"{new}/stderr.log", "rb").read().split(b"\n") if not (l.startswith(b"[PHYOBS]") or l.startswith(b"[PHYEVAL]"))]
        v1["stderr_minus_new_tags"] = b"\n".join(newl) == olde
        ot = MASK.sub("token=X ts=X range=X", open(f"{old}/v1_{n}.tr", errors="replace").read())
        nt = MASK.sub("token=X ts=X range=X", open(f"{new}/v1_{n}.tr", errors="replace").read())
        v1["trace_masked"] = ot == nt
        v1["trace_raw_identical"] = md5(f"{old}/v1_{n}.tr") == md5(f"{new}/v1_{n}.tr")
        res["V1"][key] = v1
        # V2 schema, V3 consistency
        obs = C.Counter(); ev = C.Counter(); bad_schema = 0; nobs = neval = 0
        obs_seq, ev_seq = C.defaultdict(list), C.defaultdict(list)
        for l in open(f"{new}/stderr.log", errors="replace"):
            if l.startswith("[PHYOBS]"):
                nobs += 1; l = l.rstrip("\n")
                if not OBS.match(l):
                    bad_schema += 1; continue
                d = dict(kv.split("=") for kv in l.split()[1:])
                obs[(int(d["node"]), d["res"])] += 1; obs_seq[int(d["node"])].append((d["t"], d["res"]))
            elif l.startswith("[PHYEVAL]"):
                neval += 1; m = EVAL.match(l.rstrip("\n"))
                if m:
                    ev[(int(m[1]), m[3])] += 1; ev_seq[int(m[1])].append((m[2], m[3]))
        rx = C.Counter(int(re.search(r"node=(\d+)", l).group(1)) for l in open(f"{new}/stderr.log", errors="replace") if l.startswith("[RXHDR] "))
        rr = C.Counter(int(m.group(1)) + 1 for m in (re.match(r"^r \S+ /NodeList/(\d+)/", l) for l in open(f"{new}/v1_{n}.tr", errors="replace")) if m)
        nodes = set(rx) | set(rr) | {k[0] for k in obs}
        mism = [x for x in nodes if not (obs[(x, "OK")] == rx[x] == rr[x])]
        res["V2"][key] = {"phyobs_lines": nobs, "schema_violations": bad_schema, "phyeval_lines": neval}
        res["V3"][key] = {"nodes": len(nodes), "nodes_OK_ne_RXHDR_or_r": len(mism), "OK": sum(v for k, v in obs.items() if k[1] == "OK"),
                          "UNDEC": sum(v for k, v in obs.items() if k[1] == "UNDEC"), "RXHDR": sum(rx.values()), "r_records": sum(rr.values()),
                          "phyobs_phyeval_sequence_identical": all(obs_seq[x] == ev_seq[x] for x in set(obs_seq) | set(ev_seq))}
        # V5 re-emulated table identical to the existing one
        res["V5"][key] = {"opps_table_identical": md5(f"{ROOT}/validation/opps/O1_{pop}_run_{n}.csv") == md5(oldtab)}
    # V5 thresholds and per-node scores via the frozen pipeline
    sys.path.insert(0, f"{PV}/frozen")
    import gen                                                          # frozen copy (prospective study)
    diag, TM = gen.diag, json.load(open(f"{PV}/out/TRAINING_MODELS.json"))
    T = TM["thresholds_E1_nearest_rank_95"]; q = diag.solve_q("O1")[0]
    nr95 = lambda v: sorted(v)[math.ceil(0.95 * len(v)) - 1]            # noqa: E731
    sc = {m: [] for m in ("R0", "R3", "BETA")}
    for n in range(12, 22):
        tab = f"{ROOT}/validation/opps/O1_E1_run_{n}.csv"
        V = gen.node_scores(tab, diag.pairs("O1", tab, q), TM)
        for v in V.values():
            for m in sc:
                if v.get(m) is not None:
                    sc[m].append(v[m])
    res["V5"]["thresholds"] = {m: {"recomputed": nr95(sc[m]), "frozen": T[m], "equal": nr95(sc[m]) == T[m]} for m in sc}
    pn = {(r["cfg"], r["seed"]): r for r in json.load(open(f"{PV}/out/per_network.json"))}
    same = True; cnt = 0
    for n in (211, 212, 213):
        tab = f"{ROOT}/validation/opps/O1_S75_run_{n}.csv"
        V = gen.node_scores(tab, diag.pairs("O1", tab, q), TM)
        old = pn[("S75", n)]["conds"]["truthful"]
        for x, v in V.items():
            for m in ("R0", "R3", "BETA", "full7"):
                cnt += 1; same &= old[str(x)][m] == v.get(m)
        same &= set(old) == {str(x) for x in V}
    res["V5"]["S75_211_213_node_scores_identical"] = bool(same); res["V5"]["S75_values_compared"] = cnt
    ok = (all(all(vv for kk, vv in v.items() if kk != "trace_raw_identical") for v in res["V1"].values()) and
          all(v["schema_violations"] == 0 for v in res["V2"].values()) and
          all(v["nodes_OK_ne_RXHDR_or_r"] == 0 and v["phyobs_phyeval_sequence_identical"] for v in res["V3"].values()) and
          all(v["opps_table_identical"] for k, v in res["V5"].items() if isinstance(v, dict) and "opps_table_identical" in v) and
          all(v["equal"] for v in res["V5"]["thresholds"].values()) and res["V5"]["S75_211_213_node_scores_identical"])
    res["GATE_V1_V2_V3_V5_PASS"] = bool(ok)
    with open(f"{ROOT}/validation/validation_results.json", "x") as fh:
        json.dump(res, fh, indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"emulate": emulate, "check": check}[sys.argv[1]]()
