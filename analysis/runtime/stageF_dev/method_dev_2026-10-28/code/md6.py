#!/usr/bin/env python3
"""v4 development, part 3 (DEVELOPMENT-ONLY; see ../DEV_NOTE_V4.md, Addendum B): corroboration by packet-level majority
(v4_c2m) and its combination with the target-level check of Addendum A (v4_c2mt). Commands: selftest | evaluate"""
import collections as C, json, os, sys
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)
import md, md2, md3, md4, md5, fv2, scen                                # importing md5 installs the vouch model

CUT_T_A = 1.399788138629156                                             # Addendum A value, recomputed and asserted
METHODS = ("v3", "E_IGwf_CA2", "v4_c2t", "v4_c2m", "v4_c2mt") + md4.COMPS
E0 = frozenset()


def corroborate_m(z, y, bad, sources, liars, kmin, allowed=None):
    """c2f with a packet-level majority. Claims of forwarding re-label a SILENT row only if at least kmin kept observers
    other than the row's observer made them and they outnumber the kept observers (the row's observer included) that
    recorded the same packet as SILENT in GOOD state; the OTHER-UP rule (row not scored) likewise, with all transmission
    evidence against the GOOD-state silences of the packet. With `allowed`, only claims of those (observer, target)
    pairs count; silences are never filtered."""
    ok = (lambda oi, xi: True) if allowed is None else (lambda oi, xi: (oi, xi) in allowed)   # noqa: E731
    match = C.defaultdict(set); tx = C.defaultdict(set); sil = C.defaultdict(set); sil_any = C.defaultdict(set)
    o, x, s, p, u = z["o"], z["x"], z["s"], z["p"], z["u"]
    for i in range(len(y)):
        oi, xi = int(o[i]), int(x[i])
        if oi not in sources:
            continue
        key = (xi, int(s[i]), int(p[i])); ku = key + (int(u[i]),)
        if not y[i]:
            if ok(oi, xi):
                match[ku].add(oi); tx[key].add(oi)
        elif not bad[i]:
            sil[ku].add(oi); sil_any[key].add(oi)
    for (oi, xi, si, pi, ui, kind) in z["ev"].tolist():
        if kind == 2 and oi in sources and oi not in liars and ok(oi, xi):
            tx[(xi, si, pi)].add(oi)
    y2 = y.copy(); keep = np.ones(len(y), bool)
    for i in np.nonzero(y)[0]:
        oi = int(o[i]); key = (int(x[i]), int(s[i]), int(p[i])); ku = key + (int(u[i]),)
        m = len(match.get(ku, E0) - {oi})
        if m >= kmin and m > len(sil.get(ku, E0)):
            y2[i] = False
            continue
        t = len(tx.get(key, E0) - {oi})
        if t >= kmin and t > len(sil_any.get(key, E0)):
            keep[i] = False
    return y2, keep


def job(args):
    net, part, lie, Q, tau = args
    R = md2.ensemble(md2.scores_job((net, lie, Q, tau)))
    z = md4.load_sp(net, part)
    bad, y = md.lie_rows(net, lie)
    IG, CA = md4.pair_level_rows(net, bad, y, np.ones(len(y), bool), Q)
    ex2 = md5.set_aside(IG, CA)
    out = {xx: {m: R[xx][m] for m in md4.COMPS + ("E_IGwf_CA2",) if m in R[xx]} for xx in R}
    for xx, s_ in md3.nodes(IG, CA, ex2)[0].items():
        out.setdefault(xx, {})["v3"] = s_
    observers = set(net["o"].tolist()); sources = observers - ex2; mal = set(net["mal"])
    liars = mal if lie != "truthful" else set()
    allowed = {k for k, g in md5.pair_gap(IG, CA, ex2).items() if g <= md5.CUT_T["v"]}
    ins = np.isin(net["x"], list(mal)) if mal else np.zeros(len(y), bool)
    hon_obs = ~np.isin(net["o"], list(mal)) if mal else np.ones(len(y), bool)
    dg = {}
    for tag, al in (("c2t", allowed), ("c2m", None), ("c2mt", allowed)):
        if tag == "c2t":
            y2, keep = md5.corroborate_t(z, y, sources, liars, 2, al)
        else:
            y2, keep = corroborate_m(z, y, bad, sources, liars, 2, al)
        IG2, CA2 = md4.pair_level_rows(net, bad, y2, keep, Q)
        for xx, s_ in md3.nodes(IG2, CA2, ex2)[0].items():
            out.setdefault(xx, {})[f"v4_{tag}"] = s_
        rel = y & ~y2
        dg[f"{tag}_relabel_honest_obs_about_insiders"] = int((rel & ins & hon_obs).sum())
        dg[f"{tag}_relabel_about_honest"] = int((rel & ~ins).sum())
        dg[f"{tag}_dropped"] = int((~keep).sum())
    dg["silent_honest_obs_about_insiders"] = int((y & ins & hon_obs).sum()); dg["silent_about_honest"] = int((y & ~ins).sum())
    return out, dg


def evaluate():
    Q, tau, TH = fv2.setup()
    init = (dict(md.ALTQ), dict(md.TFTH), dict(md.WQ), dict(md2.ZREF))
    with Pool(6, initializer=md5._init, initargs=init + (None,)) as pool:
        G = pool.map(md5.e1_gaps, [(n, Q) for n in md.load("E1")], chunksize=1)
    cut_t = float(np.percentile(np.array([g for L in G for g in L]), 90))
    assert cut_t == CUT_T_A, (cut_t, CUT_T_A)
    print("CUT_T", cut_t, "(equal to the Addendum A value)", flush=True)
    nets = [(n, p) for p in ("A", "B", "V") for n in md.load(p) if n["cfg"] in md.ATT] + \
           [(n, "V2") for n in fv2.load_v2() if n["cfg"] in md.ATT]
    for d in ("scen_dev", "scen_test"):
        for n in scen.load(d):
            if n["att"] != "CL03":
                n["cfg"] = f"{n['scen']}_{n['att']}"; nets.append((n, d.upper()))
    J = [(n, p, lie, Q, tau) for n, p in nets for lie in (md5.LIES if p in md5.STD else ("truthful",))]
    with Pool(6, initializer=md5._init, initargs=init + (cut_t,)) as pool:
        out = pool.map(job, J, chunksize=1)
    acc = C.defaultdict(lambda: {"P": [], "N": []}); diag = C.defaultdict(C.Counter)
    for (n, p, lie, _, _), (R, dg) in zip(J, out):
        act, mal = set(n["active"]), set(n["mal"]); grp = "STD" if p in md5.STD else "SCEN"
        diag[f"{grp}|{n['cfg']}|{lie}"].update(dg)
        for m in METHODS:
            k = f"{grp}|{n['cfg']}|{lie}|{m}"
            acc[k]["P"] += [R.get(xx, {}).get(m, -np.inf) for xx in act]
            acc[k]["N"] += [R.get(xx, {}).get(m, -np.inf) for xx in n["universe"] if xx not in mal]
    res = {k: md.auc(v["P"], v["N"]) for k, v in acc.items()}
    json.dump({"CUT_T": cut_t, "auc": res, "diag": {k: dict(v) for k, v in diag.items()}},
              open(f"{ROOT}/out/dev6_results.json", "w"), indent=1)
    W = md5.worst; tr = lambda grp, c, m: res[f"{grp}|{c}|truthful|{m}"]                     # noqa: E731
    best = lambda grp, c, f: max(f(grp, c, m) for m in md4.COMPS)                              # noqa: E731
    print("\nAUC_all  truthful / worst-case / camouflaged / vouch (worse placement per method)")
    for m in METHODS:
        row = [f"{c}:{tr('STD', c, m):.3f}/" + "/".join(f"{W(res, 'STD', c, m, L):.3f}" for L in ("worst", "camo", "vouch")) for c in md.ATT]
        row += [f"{s}_{a}:{tr('SCEN', f'{s}_{a}', m):.3f}" for s in ("NOISE", "DENSE", "SPARSE") for a in ("S75", "S30")]
        print(f"{m:11s} " + " ".join(row))
    print("\nSILENT rows of honest observers about insiders re-labelled heard (share), worse vouch placement shown per condition")
    for c in md.ATT:
        parts = []
        for pl in ("vouch_G", "vouch_B"):
            d = diag[f"STD|{c}|{pl}"]; den = max(1, d["silent_honest_obs_about_insiders"])
            parts.append(f"{pl}: " + " ".join(f"{t} {d[f'{t}_relabel_honest_obs_about_insiders'] / den:.3f}" for t in ("c2t", "c2m", "c2mt")))
        print(f"  {c:5s} " + " | ".join(parts))
    print("SILENT rows about honest targets re-labelled heard (share), truthful")
    for g, c in [("STD", c) for c in md.ATT] + [("SCEN", f"NOISE_{a}") for a in ("S75", "S30")]:
        d = diag[f"{g}|{c}|truthful"]; den = max(1, d["silent_about_honest"])
        print(f"  {c:9s} " + " ".join(f"{t} {d[f'{t}_relabel_about_honest'] / den:.3f}" for t in ("c2t", "c2m", "c2mt")))
    print("\nSelection rule B (DEV_NOTE_V4, Addendum B)")
    verdict = {}
    for v in ("v4_c2m", "v4_c2mt"):
        a = {s: (tr("SCEN", f"NOISE_{s}", v) - best("SCEN", f"NOISE_{s}", tr), tr("SCEN", f"NOISE_{s}", "E_IGwf_CA2") - best("SCEN", f"NOISE_{s}", tr)) for s in ("S75", "S30")}
        pa = all(x > y_ for x, y_ in a.values())
        b = {c: tr("STD", c, v) - tr("STD", c, "v3") for c in md.ATT}; pb = all(d >= -0.005 for d in b.values())
        cc = {(L, c): W(res, "STD", c, v, L) - W(res, "STD", c, "v3", L) for L in ("worst", "camo", "vouch") for c in md.ATT}
        pc = all(d >= -0.01 for d in cc.values()); verdict[v] = pa and pb and pc
        print(f"  {v}: (a) {'PASS' if pa else 'FAIL'} " + " ".join(f"NOISE_{s} {x:+.3f} vs v2 {y_:+.3f}" for s, (x, y_) in a.items()))
        print(f"          (b) {'PASS' if pb else 'FAIL'} min truthful gap to v3 {min(b.values()):+.4f} at {min(b, key=b.get)}")
        print(f"          (c) {'PASS' if pc else 'FAIL'} min lying gap to v3 {min(cc.values()):+.4f} at {min(cc, key=cc.get)}")
        print(f"          => {'PASSES' if verdict[v] else 'FAILS'}")
    pick = "v4_c2m" if verdict["v4_c2m"] else ("v4_c2mt" if verdict["v4_c2mt"] else "v3 (no v4)")
    print(f"  Taken forward under rule B: {pick}")
    print("\nmargin over the best competitor (worse placement per method): worst / camouflaged / vouch")
    for m in ("v3", "v4_c2t", "v4_c2m", "v4_c2mt"):
        print(f"  {m:8s} " + " ".join(f"{c}:" + "/".join(f"{W(res, 'STD', c, m, L) - max(W(res, 'STD', c, k, L) for k in md4.COMPS):+.3f}" for L in ("worst", "camo", "vouch")) for c in md.ATT))
    print("  truthful " + " ".join(f"{m}: " + " ".join(f"{c}:{tr(g, c, m) - best(g, c, tr):+.3f}" for g, c in [("STD", c) for c in md.ATT] + [("SCEN", f"NOISE_{a}") for a in ("S75", "S30")]) for m in ("v3", "v4_c2m", "v4_c2mt")))


def selftest():
    ok = []
    # rows: observer, target X, packet (s, p), upstream u, silent?, BAD?
    def run(rows, ev=(), allowed=None, sources=None):
        o, x, s, p, u, y, b = (np.array([r[i] for r in rows]) for i in range(7))
        z = {"o": o, "x": x, "s": s, "p": p, "u": u, "ev": np.array(list(ev), np.int64).reshape(-1, 6)}
        src = set(o.tolist()) if sources is None else sources
        return corroborate_m(z, y.astype(bool), b.astype(bool), src, set(), 2, allowed)
    # noise miss: 3 observers heard X forward, observer 13 (clear channel) did not -> re-labelled heard
    y2, k = run([(10, 5, 1, 1, 2, 0, 0), (11, 5, 1, 1, 2, 0, 0), (12, 5, 1, 1, 2, 0, 0), (13, 5, 1, 1, 2, 1, 0)])
    ok.append(not y2[3] and k.all())
    # vouching: 2 claims of forwarding against 2 clear-channel silences -> silences stay
    y2, k = run([(20, 6, 1, 2, 2, 0, 0), (21, 6, 1, 2, 2, 0, 0), (22, 6, 1, 2, 2, 1, 0), (23, 6, 1, 2, 2, 1, 0)])
    ok.append(y2[2] and y2[3] and k.all())
    # the same with the silences during interference -> they do not contradict, re-labelled heard
    y2, k = run([(20, 6, 1, 2, 2, 0, 0), (21, 6, 1, 2, 2, 0, 0), (22, 6, 1, 2, 2, 1, 1), (23, 6, 1, 2, 2, 1, 1)])
    ok.append(not y2[2] and not y2[3])
    # one claim is not enough
    y2, k = run([(30, 7, 1, 3, 2, 0, 0), (31, 7, 1, 3, 2, 1, 0)])
    ok.append(y2[1] and k.all())
    # other-upstream evidence of 2 observers against 1 clear silence -> row not scored
    y2, k = run([(40, 8, 1, 4, 2, 1, 0), (41, 8, 1, 4, 9, 1, 1), (42, 8, 1, 4, 9, 1, 1)], ev=[(41, 8, 1, 4, 9, 2), (42, 8, 1, 4, 9, 2)])
    ok.append(y2[0] and not k[0])
    # restricted claims: with the claimant pairs not allowed, the noise miss stays silent
    y2, k = run([(10, 5, 1, 1, 2, 0, 0), (11, 5, 1, 1, 2, 0, 0), (12, 5, 1, 1, 2, 0, 0), (13, 5, 1, 1, 2, 1, 0)], allowed={(10, 5)})
    ok.append(y2[3])
    # set-aside observers neither claim nor contradict
    y2, k = run([(10, 5, 1, 1, 2, 0, 0), (11, 5, 1, 1, 2, 0, 0), (12, 5, 1, 1, 2, 0, 0), (13, 5, 1, 1, 2, 1, 0)], sources={10, 13})
    ok.append(y2[3])
    print("selftest", "PASS" if all(ok) else "FAIL", ok)


if __name__ == "__main__":
    {"selftest": selftest, "evaluate": evaluate}[sys.argv[1]]()
