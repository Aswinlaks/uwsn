#!/usr/bin/env python3
"""Scenario extension (DEVELOPMENT-ONLY check; see ../SCENARIO_DEV_NOTE.md): O1 emulation, extraction and a first look at
the methods in the NOISE / DENSE / SPARSE scenarios, with the frozen clean E1 calibration (transfer).
Commands: emulate <dir> <scen_cfg> <seed> | extract <dir> | evaluate <dir>"""
import collections as C, glob, json, os, sys, statistics as stt
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, fv2                                                     # noqa: E402

SCEN = ("NOISE", "DENSE", "SPARSE"); ATTK = ("S75", "S30")
METHODS = ("E_IGwf_CA2", "s_IG_a5", "IGwf_a5", "g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1", "R3", "CA-med")


def jobs(d):
    out = []
    for rd in sorted(glob.glob(f"{ROOT}/{d}/sims/*/run_*")):
        sc, n = rd.split("/")[-2], int(rd.split("_")[-1])
        out.append((sc, n, rd, f"{ROOT}/{d}/opps/O1_{sc}_run_{n}.csv", d.upper().replace("/", "_")))
    return out


def emulate(d, sc, seed):
    sys.path.insert(0, f"{md.DEV}/bpipe_dev")
    import bpipe_emulate as E
    from bpipe_common import check_frozen
    path = f"{ROOT}/{d}/opps/O1_{sc}_run_{seed}.csv"; os.makedirs(os.path.dirname(path), exist_ok=True); assert not os.path.exists(path)
    check_frozen(); E.write(f"{ROOT}/{d}/sims/{sc}/run_{seed}", seed, "O1", path); check_frozen()
    print("emulated", sc, seed)


def extract(d):
    J = jobs(d); assert all(os.path.exists(j[3]) for j in J)
    with Pool(6, initializer=md._init) as pool:
        a = pool.map(md.extract_one, J, chunksize=1)
    with Pool(6) as pool:
        b = pool.map(md.extract_dt_one, J, chunksize=1)
    print("extracted", len(a), len(b))


def load(d):
    out = []
    for sc, n, rd, tab, part in jobs(d):
        net = md.pickle.load(open(f"{md.EXT}/{part}_{sc}_{n}.pkl", "rb"))
        net["dt"] = np.load(f"{ROOT}/out/ext_dt/{part}_{sc}_{n}.npy")
        assert np.array_equal(net["dt"] <= md.WINDOW, net["bad"])
        net["scen"], net["att"] = sc.split("_")
        out.append(net)
    return out


def evaluate(d):
    Q, tau, TH = fv2.setup()
    nets = load(d)
    J = [(n, lie, Q, tau) for n in nets for lie in (md.LIE5 if n["att"] in ATTK else ("truthful",))]
    with Pool(6, initializer=fv2._init, initargs=(dict(md.ALTQ), dict(md.TFTH), dict(md.WQ))) as pool:
        out = pool.map(md2.scores_job, J, chunksize=1)
    acc = C.defaultdict(lambda: {"P": [], "N": [], "fa": 0, "hon": 0})
    for (n, lie, _, _), R in zip(J, out):
        R = md2.ensemble(R); act, mal = set(n["active"]), set(n["mal"])
        for m in METHODS:
            k = f"{n['scen']}|{n['att']}|{lie}|{m}"; a = acc[k]
            a["P"] += [R.get(x, {}).get(m, -np.inf) for x in act]
            neg = [R.get(x, {}).get(m, -np.inf) for x in n["universe"] if x not in mal]
            a["N"] += neg; a["fa"] += sum(v > TH[m] for v in neg if v != -np.inf); a["hon"] += sum(v != -np.inf for v in neg)
    res = {}
    for k, a in acc.items():
        sc, att, lie, m = k.split("|")
        res[k] = {"AUC_all": md.auc(a["P"], a["N"]) if a["P"] else None, "FA": a["fa"] / a["hon"] if a["hon"] else None,
                  "active": len(a["P"])}
    json.dump(res, open(f"{ROOT}/{d}/scen_results.json", "w"), indent=1, default=float)
    for sc in SCEN:
        print(f"== {sc}")
        for m in METHODS:
            row = []
            for att in ATTK:
                t = res.get(f"{sc}|{att}|truthful|{m}", {}).get("AUC_all")
                w = min(res[f"{sc}|{att}|worst_G|{m}"]["AUC_all"], res[f"{sc}|{att}|worst_B|{m}"]["AUC_all"]) if t is not None else None
                row.append(f"{att} {t:.3f} (lie {w:.3f})" if t is not None else f"{att} -")
            fa = res.get(f"{sc}|CL03|truthful|{m}", {}).get("FA")
            print(f"  {m:12s} " + " | ".join(row) + f" | clean FA {fa:.3f}")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "emulate":
        emulate(sys.argv[2], sys.argv[3], int(sys.argv[4]))
    elif cmd == "extract":
        extract(sys.argv[2])
    elif cmd == "evaluate":
        evaluate(sys.argv[2])
