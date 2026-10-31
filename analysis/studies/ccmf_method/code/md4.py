#!/usr/bin/env python3
"""v4 development (DEVELOPMENT-ONLY; see ../DEV_NOTE_V4.md): cross-observer corroboration on top of v3.
Commands: extract_sp | evaluate"""
import collections as C, glob, json, os, statistics as st, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, md3, fv2, fv3, scen                                     # noqa: E402

SP = f"{ROOT}/out/ext_sp"
COMPS = ("g_CA_n1_k1", "g_CA_n2_k1", "DONEGA_n1")
CUT = fv3.CUT_FROZEN


def all_jobs():
    J = md.jobs("A") + md.jobs("B") + md.jobs("V") + fv2.jobs() + scen.jobs("scen_dev") + scen.jobs("scen_test")
    return J


def extract_sp_one(job):
    cfg, n, rd, tab, part = job
    path = f"{SP}/{part}_{cfg}_{n}.npz"
    if os.path.exists(path):
        return path
    s_, p_, u_, o_, x_ = [], [], [], [], []; ev = []
    for r in md.diag.read_rows(tab):
        o, x, s, p, u, out = int(r["o"]), int(r["x"]), int(r["s"]), int(r["p"]), int(r["u"]), r["out"]
        if out in ("MATCH", "OTHER-UP"):
            ev.append((o, x, s, p, u, 1 if out == "MATCH" else 2))
        if out != "OTHER-UP":
            s_.append(s); p_.append(p); u_.append(u); o_.append(o); x_.append(x)
    os.makedirs(SP, exist_ok=True)
    np.savez(path, s=np.array(s_, np.int32), p=np.array(p_, np.int32), u=np.array(u_, np.int32), o=np.array(o_, np.int32),
             x=np.array(x_, np.int32), ev=np.array(ev, np.int32).reshape(-1, 6))
    return path


def extract_sp():
    with Pool(6) as pool:
        r = pool.map(extract_sp_one, all_jobs(), chunksize=4)
    print("extracted", len(r))


def load_sp(net, part):
    z = np.load(f"{SP}/{part}_{net['cfg']}_{net['seed']}.npz")
    assert np.array_equal(z["o"], net["o"]) and np.array_equal(z["x"], net["x"]), "row order mismatch"
    return z


def corroborate(net, z, bad, y, sources, mal, lie, kmin):
    """Re-label SILENT rows whose packet transmission by X is corroborated by kept observers (other than the row's
    observer): MATCH with the same upstream -> heard (y = 0); any other transmission of that packet -> row not scored."""
    liars = set(mal) if lie != "truthful" else set()
    match = C.defaultdict(set); tx = C.defaultdict(set)
    # scored rows: (possibly lied) MATCH claims of source observers
    o, x, s, p, u = z["o"], z["x"], z["s"], z["p"], z["u"]
    for i in np.nonzero(~y)[0]:
        oi = int(o[i])
        if oi in sources:
            key = (int(x[i]), int(s[i]), int(p[i]))
            match[key + (int(u[i]),)].add(oi); tx[key].add(oi)
    # OTHER-UP evidence: reported truthfully by honest sources; liars report none (worst case)
    for (oi, xi, si, pi, ui, kind) in z["ev"].tolist():
        if kind == 2 and oi in sources and oi not in liars:
            tx[(xi, si, pi)].add(oi)
    y2 = y.copy(); keep = np.ones(len(y), bool)
    for i in np.nonzero(y)[0]:
        oi = int(o[i]); key = (int(x[i]), int(s[i]), int(p[i]))
        if len(match.get(key + (int(u[i]),), set()) - {oi}) >= kmin:
            y2[i] = False
        elif len(tx.get(key, set()) - {oi}) >= kmin:
            keep[i] = False
    return y2, keep


def pair_level_rows(net, bad, y, keep, Q):
    qcs = Q[2]
    o, x, c = net["o"][keep].astype(np.int64), net["x"][keep].astype(np.int64), net["c"][keep].astype(int)
    b, yy = bad[keep], y[keep]
    uk, inv = np.unique(o * 4096 + x, return_inverse=True)
    sm = lambda w: np.bincount(inv, weights=np.asarray(w, float), minlength=len(uk))   # noqa: E731
    G = ~b; yf = yy.astype(float); q = qcs[c, 0]; w = 1.0 / np.clip(q, 1e-3, 1 - 1e-3)
    nG = sm(G); sc = sm((yf - q) * w * G) / (sm(w * G) + md2.SHRINK_W)
    IG = {(int(k // 4096), int(k % 4096)): float(v) for k, v, n in zip(uk.tolist(), sc.tolist(), nG.tolist()) if n >= 1}
    sub = {"o": net["o"][keep], "x": net["x"][keep]}
    CA = {k: sv for k, (sv, nv) in md.ca_pairs_all(sub, (b, yy)).items() if nv >= 2}
    return IG, CA


def job(args):
    net, part, lie, Q, tau = args
    R = md2.ensemble(md2.scores_job((net, lie, Q, tau)))
    z = load_sp(net, part)
    bad, y = md.lie_rows(net, lie)
    keep0 = np.ones(len(y), bool)
    IG, CA = pair_level_rows(net, bad, y, keep0, Q)
    v3n, _, _ = fv3.v3_nodes(IG, CA, CUT)
    D = md3.deviation(IG, CA); ex1 = {oo for oo, d in D.items() if d > CUT}
    D2 = md3.deviation({k: v for k, v in IG.items() if k[0] not in ex1}, {k: v for k, v in CA.items() if k[0] not in ex1})
    ex2 = ex1 | {oo for oo, d in D2.items() if d > CUT}
    observers = set(net["o"].tolist())
    out = {xx: {m: R[xx][m] for m in COMPS + ("E_IGwf_CA2",) if m in R[xx]} for xx in R}
    for xx, s_ in v3n.items():
        out.setdefault(xx, {})["v3"] = s_
    for tag, sources, kmin in (("c1f", observers - ex2, 1), ("c2f", observers - ex2, 2), ("c1any", observers, 1)):
        y2, keep = corroborate(net, z, bad, y, sources, net["mal"], lie, kmin)
        IG2, CA2 = pair_level_rows(net, bad, y2, keep, Q)
        for xx, s_ in md3.nodes(IG2, CA2, ex2)[0].items():
            out.setdefault(xx, {})[f"v4_{tag}"] = s_
    return out


def _init(altq, tfth, wq, zref):
    md.ALTQ.update(altq); md.TFTH.update(tfth); md.WQ.update(wq); md2.ZREF.update(zref)


def evaluate():
    Q, tau, TH = fv2.setup()
    init = (dict(md.ALTQ), dict(md.TFTH), dict(md.WQ), dict(md2.ZREF))
    nets = [(n, p) for p in ("A", "B", "V") for n in md.load(p) if n["cfg"] in md.ATT] + [(n, "V2") for n in fv2.load_v2() if n["cfg"] in md.ATT]
    for d in ("scen_dev", "scen_test"):
        for n in scen.load(d):
            if n["att"] != "CL03":
                n["cfg"] = f"{n['scen']}_{n['att']}"; nets.append((n, d.upper()))
    J = [(n, p, lie, Q, tau) for n, p in nets for lie in (md.LIE5 if p in ("A", "B", "V", "V2") else ("truthful",))]
    with Pool(6, initializer=_init, initargs=init) as pool:
        out = pool.map(job, J, chunksize=1)
    acc = C.defaultdict(lambda: {"P": [], "N": []})
    for (n, p, lie, _, _), R in zip(J, out):
        act, mal = set(n["active"]), set(n["mal"]); grp = "STD" if p in ("A", "B", "V", "V2") else "SCEN"
        for m in ("v3", "E_IGwf_CA2", "v4_c1f", "v4_c2f", "v4_c1any") + COMPS:
            k = f"{grp}|{n['cfg']}|{lie}|{m}"
            acc[k]["P"] += [R.get(xx, {}).get(m, -np.inf) for xx in act]
            acc[k]["N"] += [R.get(xx, {}).get(m, -np.inf) for xx in n["universe"] if xx not in mal]
    res = {k: md.auc(v["P"], v["N"]) for k, v in acc.items()}
    json.dump(res, open(f"{ROOT}/out/dev4_results.json", "w"), indent=1)
    groups = [("STD", c) for c in md.ATT] + [("SCEN", f"{s}_{a}") for s in ("NOISE", "DENSE", "SPARSE") for a in ("S75", "S30")]
    for m in ("v3", "E_IGwf_CA2", "v4_c1f", "v4_c2f", "v4_c1any") + COMPS:
        row = []
        for grp, c in groups:
            t = res[f"{grp}|{c}|truthful|{m}"]
            if grp == "STD":
                w = min(res[f"{grp}|{c}|worst_G|{m}"], res[f"{grp}|{c}|worst_B|{m}"])
                cm = min(res[f"{grp}|{c}|camo_G|{m}"], res[f"{grp}|{c}|camo_B|{m}"])
                row.append(f"{c}:{t:.3f}/{w:.3f}/{cm:.3f}")
            else:
                row.append(f"{c}:{t:.3f}")
        print(f"{m:11s} " + " ".join(row))


if __name__ == "__main__":
    {"extract_sp": extract_sp, "evaluate": evaluate}[sys.argv[1]]()
