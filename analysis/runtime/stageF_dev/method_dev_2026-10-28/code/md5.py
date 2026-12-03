#!/usr/bin/env python3
"""v4 development, part 2 (DEVELOPMENT-ONLY; see ../DEV_NOTE_V4.md, Addendum A): the vouch lying model and the
target-level check on corroboration claims (v4_c2t). Commands: selftest | evaluate"""
import collections as C, json, os, pickle, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, md3, md4, fv2, fv3, scen                                 # noqa: E402

CUT = fv3.CUT_FROZEN
CUT_T = {}
LIES = md.LIE5 + ("vouch_G", "vouch_B")
STD = ("A", "B", "V", "V2")
METHODS = ("v3", "E_IGwf_CA2", "v4_c2f", "v4_c2t") + md4.COMPS
_LIE_ROWS = md.lie_rows


def lie_rows_ext(net, mode, with_dt=False):
    """md.lie_rows plus the vouch model: liars (all insiders) report MATCH on all their rows about insiders, in the state
    named by the suffix (_G GOOD, _B BAD), and the truth about honest nodes."""
    if not mode.startswith("vouch"):
        return _LIE_ROWS(net, mode, with_dt)
    o, x, bad, y = net["o"], net["x"], net["bad"].copy(), net["y"].copy()
    dt = net["dt"].copy() if "dt" in net else None
    mal = set(net["mal"])
    if mal:
        ins_bad = not mode.endswith("_G")
        m2 = np.isin(o, list(mal)) & np.isin(x, list(mal))
        y[m2] = False; bad[m2] = ins_bad
        if dt is not None:
            dt[m2] = 0.0 if ins_bad else np.inf
    return (bad, y, dt) if with_dt else (bad, y)


md.lie_rows = lie_rows_ext          # every method reads lies through md.lie_rows, so all of them face the same liars
# The frozen-code baselines R0, R3, BETA and KHALIL had their lies applied at extraction and cannot face a new model; this
# placeholder only keeps md.all_scores running. Their values are not recorded (they are not in METHODS).
md.FROZEN_LIE.update({"vouch_G": "lying_worst", "vouch_B": "lying_worst"})


def set_aside(IG, CA):
    """the frozen v3 consistency filter (two rounds)."""
    D = md3.deviation(IG, CA); ex1 = {o for o, d in D.items() if d > CUT}
    D2 = md3.deviation({k: v for k, v in IG.items() if k[0] not in ex1}, {k: v for k, v in CA.items() if k[0] not in ex1})
    return ex1 | {o for o, d in D2.items() if d > CUT}


def pair_gap(IG, CA, excl):
    """per pair of a kept observer: mean over the components of |z_pair - z_node|, node level without excl."""
    IGk = {k: v for k, v in IG.items() if k[0] not in excl}; CAk = {k: v for k, v in CA.items() if k[0] not in excl}
    cn = md3.comp_nodes(IGk, CAk); per = C.defaultdict(list)
    for name, P in (("IGwf_a5", IGk), ("g_CA_n2_k1", CAk)):
        for (o, x), s in P.items():
            per[(o, x)].append(abs(md3.zs(name, s) - cn[name][x]))
    return {k: sum(v) / len(v) for k, v in per.items()}


def corroborate_t(z, y, sources, liars, kmin, allowed=None):
    """md4.corroborate with an optional set of (observer, target) pairs whose claims may be used."""
    ok = (lambda oi, xi: True) if allowed is None else (lambda oi, xi: (oi, xi) in allowed)   # noqa: E731
    match = C.defaultdict(set); tx = C.defaultdict(set)
    o, x, s, p, u = z["o"], z["x"], z["s"], z["p"], z["u"]
    for i in np.nonzero(~y)[0]:
        oi, xi = int(o[i]), int(x[i])
        if oi in sources and ok(oi, xi):
            key = (xi, int(s[i]), int(p[i]))
            match[key + (int(u[i]),)].add(oi); tx[key].add(oi)
    for (oi, xi, si, pi, ui, kind) in z["ev"].tolist():
        if kind == 2 and oi in sources and oi not in liars and ok(oi, xi):
            tx[(xi, si, pi)].add(oi)
    y2 = y.copy(); keep = np.ones(len(y), bool)
    for i in np.nonzero(y)[0]:
        oi = int(o[i]); key = (int(x[i]), int(s[i]), int(p[i]))
        if len(match.get(key + (int(u[i]),), set()) - {oi}) >= kmin:
            y2[i] = False
        elif len(tx.get(key, set()) - {oi}) >= kmin:
            keep[i] = False
    return y2, keep


def e1_gaps(args):
    net, Q = args
    bad, y = md.lie_rows(net, "truthful")
    IG, CA = md4.pair_level_rows(net, bad, y, np.ones(len(y), bool), Q)
    return list(pair_gap(IG, CA, set_aside(IG, CA)).values())


def job(args):
    net, part, lie, Q, tau = args
    R = md2.ensemble(md2.scores_job((net, lie, Q, tau)))
    z = md4.load_sp(net, part)
    bad, y = md.lie_rows(net, lie)
    IG, CA = md4.pair_level_rows(net, bad, y, np.ones(len(y), bool), Q)
    ex2 = set_aside(IG, CA)
    out = {xx: {m: R[xx][m] for m in md4.COMPS + ("E_IGwf_CA2",) if m in R[xx]} for xx in R}
    for xx, s_ in md3.nodes(IG, CA, ex2)[0].items():
        out.setdefault(xx, {})["v3"] = s_
    observers = set(net["o"].tolist()); sources = observers - ex2; mal = set(net["mal"])
    liars = mal if lie != "truthful" else set()
    gap = pair_gap(IG, CA, ex2)
    allowed = {k for k, g in gap.items() if g <= CUT_T["v"]}
    for tag, al in (("c2f", None), ("c2t", allowed)):
        y2, keep = corroborate_t(z, y, sources, liars, 2, al)
        IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
        for xx, s_ in md3.nodes(IG2, CA2, ex2)[0].items():
            out.setdefault(xx, {})[f"v4_{tag}"] = s_
    li = [k for k in gap if k[0] in mal and k[1] in mal]
    dg = {"liars": len(mal & observers), "liars_kept": len((mal & observers) - ex2), "pairs": len(gap),
          "pairs_allowed": len(allowed), "liar_ins_pairs": len(li), "liar_ins_allowed": sum(k in allowed for k in li),
          "honest_pairs": sum(k[0] not in mal for k in gap), "honest_allowed": sum(k[0] not in mal for k in allowed)}
    return out, dg


def _init(altq, tfth, wq, zref, cut_t):
    md.ALTQ.update(altq); md.TFTH.update(tfth); md.WQ.update(wq); md2.ZREF.update(zref)
    if cut_t is not None:
        CUT_T["v"] = cut_t


def worst(res, grp, c, m, model):
    return min(res[f"{grp}|{c}|{model}_G|{m}"], res[f"{grp}|{c}|{model}_B|{m}"])


def evaluate():
    Q, tau, TH = fv2.setup()
    init = (dict(md.ALTQ), dict(md.TFTH), dict(md.WQ), dict(md2.ZREF))
    with Pool(6, initializer=_init, initargs=init + (None,)) as pool:          # CUT_T from clean E1 only
        G = pool.map(e1_gaps, [(n, Q) for n in md.load("E1")], chunksize=1)
    cut_t = float(np.percentile(np.array([g for L in G for g in L]), 90))
    print("CUT_T", cut_t, "from", sum(len(L) for L in G), "clean E1 pairs", flush=True)
    nets = [(n, p) for p in ("A", "B", "V") for n in md.load(p) if n["cfg"] in md.ATT] + \
           [(n, "V2") for n in fv2.load_v2() if n["cfg"] in md.ATT]
    for d in ("scen_dev", "scen_test"):
        for n in scen.load(d):
            if n["att"] != "CL03":
                n["cfg"] = f"{n['scen']}_{n['att']}"; nets.append((n, d.upper()))
    J = [(n, p, lie, Q, tau) for n, p in nets for lie in (LIES if p in STD else ("truthful",))]
    with Pool(6, initializer=_init, initargs=init + (cut_t,)) as pool:
        out = pool.map(job, J, chunksize=1)
    acc = C.defaultdict(lambda: {"P": [], "N": []}); diag = C.defaultdict(C.Counter)
    for (n, p, lie, _, _), (R, dg) in zip(J, out):
        act, mal = set(n["active"]), set(n["mal"]); grp = "STD" if p in STD else "SCEN"
        diag[f"{grp}|{n['cfg']}|{lie}"].update(dg)
        for m in METHODS:
            k = f"{grp}|{n['cfg']}|{lie}|{m}"
            acc[k]["P"] += [R.get(xx, {}).get(m, -np.inf) for xx in act]
            acc[k]["N"] += [R.get(xx, {}).get(m, -np.inf) for xx in n["universe"] if xx not in mal]
    res = {k: md.auc(v["P"], v["N"]) for k, v in acc.items()}
    json.dump({"CUT_T": cut_t, "auc": res, "diag": {k: dict(v) for k, v in diag.items()}},
              open(f"{ROOT}/out/dev5_results.json", "w"), indent=1)
    best = lambda grp, c, f: max(f(grp, c, m) for m in md4.COMPS)                          # noqa: E731
    print("\nAUC_all  truthful / worst-case / camouflaged / vouch (worse placement per method)")
    for m in METHODS:
        row = []
        for c in md.ATT:
            row.append(f"{c}:{res[f'STD|{c}|truthful|{m}']:.3f}/" + "/".join(f"{worst(res, 'STD', c, m, L):.3f}" for L in ("worst", "camo", "vouch")))
        row += [f"{s}_{a}:{res[f'SCEN|{s}_{a}|truthful|{m}']:.3f}" for s in ("NOISE", "DENSE", "SPARSE") for a in ("S75", "S30")]
        print(f"{m:11s} " + " ".join(row))
    print("\nvouch: liars kept by the filter / liars; liar->insider pairs allowed by the target check / such pairs; honest pairs allowed")
    for c in md.ATT:
        for pl in ("vouch_G", "vouch_B"):
            d = diag[f"STD|{c}|{pl}"]
            print(f"  {c:5s} {pl}: kept {d['liars_kept']}/{d['liars']}  liar->insider allowed {d['liar_ins_allowed']}/{d['liar_ins_pairs']}"
                  f"  honest allowed {d['honest_allowed']}/{d['honest_pairs']} = {d['honest_allowed'] / max(1, d['honest_pairs']):.3f}")
    print("\nSelection rule A (DEV_NOTE_V4, Addendum A)")
    for v in ("v4_c2f", "v4_c2t"):
        tr = lambda grp, c, m: res[f"{grp}|{c}|truthful|{m}"]                                  # noqa: E731
        a = {s: (tr("SCEN", f"NOISE_{s}", v) - best("SCEN", f"NOISE_{s}", tr), tr("SCEN", f"NOISE_{s}", "E_IGwf_CA2") - best("SCEN", f"NOISE_{s}", tr)) for s in ("S75", "S30")}
        pa = all(x > y for x, y in a.values())
        b = {c: tr("STD", c, v) - tr("STD", c, "v3") for c in md.ATT}; pb = all(d >= -0.005 for d in b.values())
        cc = {(L, c): worst(res, "STD", c, v, L) - worst(res, "STD", c, "v3", L) for L in ("worst", "camo", "vouch") for c in md.ATT}
        pc = all(d >= -0.01 for d in cc.values())
        print(f"  {v}: (a) {'PASS' if pa else 'FAIL'} " + " ".join(f"NOISE_{s} {x:+.3f} vs v2 {y:+.3f}" for s, (x, y) in a.items()))
        print(f"          (b) {'PASS' if pb else 'FAIL'} min truthful gap to v3 {min(b.values()):+.4f}")
        print(f"          (c) {'PASS' if pc else 'FAIL'} min lying gap to v3 {min(cc.values()):+.4f} at {min(cc, key=cc.get)}")
        print(f"          => {'PASSES' if pa and pb and pc else 'FAILS'}")
    print("\nvouch: margin over the best competitor (worse placement per method)")
    for m in ("v3", "E_IGwf_CA2", "v4_c2f", "v4_c2t"):
        print(f"  {m:11s} " + " ".join(f"{c}:{worst(res, 'STD', c, m, 'vouch') - max(worst(res, 'STD', c, k, 'vouch') for k in md4.COMPS):+.3f}" for c in md.ATT))


def selftest():
    net = {"o": np.array([1, 1, 2, 2, 3]), "x": np.array([2, 3, 1, 3, 2]), "y": np.array([True, True, True, False, True]),
           "bad": np.array([False, True, True, False, False]), "mal": [1, 2]}
    b, y = lie_rows_ext(net, "vouch_G")
    ok = [list(y) == [False, True, False, False, True], list(b) == [False, True, False, False, False]]
    b, y = lie_rows_ext(net, "vouch_B")
    ok += [list(b) == [True, True, True, False, False], list(y) == [False, True, False, False, True]]
    b, y = lie_rows_ext(net, "truthful"); ok += [list(y) == list(net["y"]) and list(b) == list(net["bad"])]
    nets = [(n, "V") for n in md.load("V")[:40:13]] + [(n, "SCEN_TEST") for n in scen.load("scen_test")[:3]]
    for n, p in nets:
        if p == "SCEN_TEST":
            n["cfg"] = f"{n['scen']}_{n['att']}"
        z = md4.load_sp(n, p)
        for lie in ("truthful", "worst_G", "vouch_B"):
            if p == "SCEN_TEST" and lie != "truthful":
                continue
            bad, y = md.lie_rows(n, lie); src = set(n["o"].tolist())
            liars = set(n["mal"]) if lie != "truthful" else set()
            r1 = md4.corroborate(n, z, bad, y, src, n["mal"], lie, 2); r2 = corroborate_t(z, y, src, liars, 2, None)
            ok.append(np.array_equal(r1[0], r2[0]) and np.array_equal(r1[1], r2[1]))
    print("selftest", "PASS" if all(ok) else "FAIL", ok)


if __name__ == "__main__":
    {"selftest": selftest, "evaluate": evaluate}[sys.argv[1]]()
