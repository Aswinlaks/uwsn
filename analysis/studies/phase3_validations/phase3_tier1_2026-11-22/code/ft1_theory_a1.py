#!/usr/bin/env python3
"""Tier 1 Part D (../TIER1_PLAN.md): a simple detectability model. Per active dropper (truthful observers): n_G (GOOD
opportunities over all observers), e (unweighted clear-channel excess silence), p_true (dropped / (dropped + forwarded),
from the simulator's *_trust.csv) and whether frozen v4 flags it. M1: e = kappa p_true; M2: P(flag) = Phi(a e sqrt(n_G) + b);
both fitted on S75 only, then used without refitting to predict the other conditions. Check C8: n_G and sum(y - q) agree
with the clear-channel component's pair sums (w = 1, lambda = 0). Commands: test | evaluate | report"""
import collections as C, csv, glob, json, math, os, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ft1_common import (md, md2, md4, fsens, ROOT, OUT, PROCS, CONDS, FROZEN, jobs_full, jobs_dev, check_manifest,  # noqa: E402
                        set_frozen, wilson)
import ft1_ablation as AB                                                # noqa: E402  (pair_rows with w = 1)

RES = f"{OUT}/theory_results_a1.json"   # amendment D1
PS = (0.25, 0.3, 0.5, 0.75, 1.0)
Z90 = 1.2815515655446004
erf = np.vectorize(math.erf)


def Phi(z):
    return 0.5 * (1.0 + erf(np.asarray(z, float) / math.sqrt(2.0)))


def phi(z):
    z = np.asarray(z, float); return np.exp(-0.5 * z * z) / math.sqrt(2.0 * math.pi)


def probit(u, yb):
    """maximum likelihood by Fisher scoring; returns (a, b) of P(y = 1) = Phi(a u + b)."""
    X = np.column_stack([u, np.ones_like(u)]); beta = np.zeros(2)
    for _ in range(200):
        eta = X @ beta; p = np.clip(Phi(eta), 1e-12, 1 - 1e-12); d = phi(eta)
        g = X.T @ ((yb - p) * d / (p * (1 - p))); H = X.T @ (X * (d * d / (p * (1 - p)))[:, None])
        step = np.linalg.solve(H, g); beta = beta + step
        if np.abs(step).max() < 1e-12:
            break
    return float(beta[0]), float(beta[1])


def trust(rd):
    f = glob.glob(f"{rd}/*_trust.csv"); assert len(f) == 1, ("trust", rd)
    return {int(r["node_id"]): (int(r["times_dropped"]), int(r["times_forwarded"]), r["is_malicious"] == "1") for r in csv.DictReader(open(f[0]))}


def net_job(job):
    part, cfg, seed, rd, tab = job
    set_frozen(); Q = md.qarrays()
    net = fsens.load_net(part, cfg, seed); z = md4.load_sp(net, part); bad, y = md.lie_rows(net, "truthful")
    v4 = fsens.v4_nodes(net, z, bad, y, "truthful", Q, 2); T = trust(rd)
    q = Q[2][net["c"].astype(int), 0]; G = ~bad; ex = (y.astype(float) - q)
    md2.SHRINK_W = 0.0                                                   # C8: pair sums of the component with w = 1, lambda = 0
    IG, _ = AB.pair_rows(net, bad, y, np.ones(len(y), bool), Q, {"weight": False})
    set_frozen()
    out, c8 = [], 0.0
    for x in net["active"]:
        m = (net["x"] == x) & G; nG = int(m.sum()); sx = float(ex[m].sum())
        po = C.Counter(int(o) for o in net["o"][m])
        s_pairs = sum(IG[(o, int(x))] * k for o, k in po.items() if (o, int(x)) in IG)
        c8 = max(c8, abs(s_pairs - sx), abs(sum(po.values()) - nG))
        tr = T.get(int(x) - 1)   # amendment D1: trust.csv numbers nodes by index = address - 1
        assert tr is not None and tr[2] and tr[0] >= 1, ("C9 failed", job[:3], int(x), tr)
        dr, fw = tr[0], tr[1]
        out.append({"node": int(x), "n_G": nG, "sum_excess": sx, "e": sx / nG if nG else None,
                    "p_true": dr / (dr + fw) if dr + fw else None, "dropped": dr, "forwarded": fw,
                    "v4": v4.get(int(x)), "judged": int(x) in v4})
    return part, cfg, seed, out, c8


def evaluate():
    assert not os.path.exists(RES)
    nman = check_manifest(); t0 = time.time()
    J = [j for j in jobs_full() if j[1] in CONDS]
    with Pool(PROCS) as pool:
        res = pool.map(net_job, J, chunksize=4)
    c8 = max(r[4] for r in res); assert c8 <= 1e-9, ("C8 failed", c8)
    R4 = json.load(open(f"{fsens.fv4.V4DIR}/out/val4_results.json"))
    th = {c: (R4["thresholds_commissioning"]["v4"] if c.startswith("NOISE") else FROZEN["thresholds"]["v4"]) for c in CONDS}
    D = C.defaultdict(list)
    for p, c, n, out, _ in res:
        for d in out:
            d["flagged"] = bool(d["judged"] and d["v4"] > th[c]); D[c].append(d)
    fit = [d for d in D["S75"] if d["n_G"] > 0 and d["p_true"] is not None]
    pt = np.array([d["p_true"] for d in fit]); e = np.array([d["e"] for d in fit])
    kappa = float((e * pt).sum() / (pt * pt).sum())
    u = np.array([d["e"] * math.sqrt(d["n_G"]) for d in fit]); yb = np.array([d["flagged"] for d in fit], float)
    a, b = probit(u, yb)
    per = {}
    for c in CONDS:
        L = D[c]; usable = [d for d in L if d["n_G"] > 0]
        pred = [float(Phi(a * d["e"] * math.sqrt(d["n_G"]) + b)) for d in usable] + [0.0] * (len(L) - len(usable))
        k = sum(d["flagged"] for d in L); ci = wilson(k, len(L))
        pr = float(np.mean(pred)) if pred else float("nan")
        pts = [d for d in usable if d["p_true"] is not None]
        ee = np.array([d["e"] for d in pts]); pp = np.array([d["p_true"] for d in pts])
        r2 = float(1 - ((ee - kappa * pp) ** 2).sum() / ((ee - ee.mean()) ** 2).sum()) if len(pts) > 2 else None
        per[c] = {"active": len(L), "with_GOOD_opportunities": len(usable), "flagged": int(k), "observed_rate": k / len(L) if L else None,
                  "observed_ci95": ci, "predicted_rate": pr, "prediction_inside_ci": bool(ci[0] <= pr <= ci[1]) if L else None,
                  "median_n_G": float(np.median([d["n_G"] for d in L])) if L else None,
                  "median_p_true": float(np.median([d["p_true"] for d in L if d["p_true"] is not None])) if L else None,
                  "median_e": float(np.median([d["e"] for d in usable])) if usable else None, "M1_R2": r2}
    need = {}
    for p in PS:
        s = a * kappa * p
        need[str(p)] = {"n_50": ((-b) / s) ** 2 if s > 0 and b < 0 else None, "n_90": ((Z90 - b) / s) ** 2 if s > 0 else None}
    others = [c for c in CONDS if c != "S75"]
    out = {"banner": "Tier 1 Part D, corrected under AMENDMENT_D1.md", "manifest_files_verified": nman,
           "fit_condition": "S75 (truthful, validations 4 and 5)", "fit_droppers": len(fit),
           "M1": {"kappa": kappa}, "M2": {"a": a, "b": b}, "thresholds": th, "checks": {"C8": {"max_abs_difference": c8}},
           "conditions": per, "opportunities_needed": need,
           "accurate_in_every_other_condition": all(per[c]["prediction_inside_ci"] for c in others),
           "timing_s": time.time() - t0, "droppers": {c: D[c] for c in CONDS}}
    os.makedirs(OUT, exist_ok=True)
    json.dump(out, open(RES, "x"), indent=1, default=float)
    print("written", RES, f"({time.time() - t0:.0f} s)")


def report():
    R = json.load(open(RES)); L = ["TIER 1 PART D: DETECTABILITY MODEL (descriptive; fitted on S75 only, truthful observers)",
                                  f"check C8: {R['checks']['C8']['max_abs_difference']:.1e}; fitted on {R['fit_droppers']} droppers",
                                  f"M1: e = {R['M1']['kappa']:.4f} * p_true      M2: P(flag) = Phi({R['M2']['a']:.4f} * e * sqrt(n_G) + ({R['M2']['b']:.4f}))", "",
                                  f"{'cond':10s} {'active':>6s} {'observed (95% CI)':>24s} {'predicted':>10s} {'inside':>7s} {'med n_G':>8s} {'med p':>6s} {'M1 R2':>6s}"]
    for c, e in R["conditions"].items():
        r2 = "" if e["M1_R2"] is None else f"{e['M1_R2']:.2f}"
        L.append(f"{c:10s} {e['active']:>6d} {e['observed_rate'] * 100:>7.1f}% ({e['observed_ci95'][0] * 100:4.1f}-{e['observed_ci95'][1] * 100:4.1f}%) "
                 f"{e['predicted_rate'] * 100:>9.1f}% {str(e['prediction_inside_ci']):>7s} {e['median_n_G']:>8.0f} {e['median_p_true']:>6.2f} {r2:>6s}")
    L.append(""); L.append("GOOD opportunities needed for a 50% / 90% chance of being flagged:")
    for p, v in R["opportunities_needed"].items():
        L.append(f"  p = {p:>4s}: n_50 = {v['n_50'] if v['n_50'] is None else round(v['n_50'])}, n_90 = {v['n_90'] if v['n_90'] is None else round(v['n_90'])}")
    L.append(f"accurate in every other condition: {R['accurate_in_every_other_condition']}")
    txt = "\n".join(L) + "\n"
    open(f"{ROOT}/tier1_report_theory_a1.txt", "x").write(txt); print(txt)


def test():
    J = [j for j in jobs_dev(per_cond=2) if os.path.exists(j[4])]; t0 = time.time(); c8 = 0.0; n = 0
    for j in J:
        r = net_job(j); c8 = max(c8, r[4]); n += len(r[3])
    u = np.array([0.5, 1.0, 2.0, 3.0, 4.0, 5.0, 0.2, 3.5]); yb = np.array([0, 0, 1, 0, 1, 1, 0, 1], float)
    print(f"{len(J)} development networks, {n} active droppers: C8 max |difference| {c8:.1e}; probit on a toy sample: {probit(u, yb)}; "
          f"{time.time() - t0:.1f} s")
    assert c8 <= 1e-9


if __name__ == "__main__":
    {"test": test, "evaluate": evaluate, "report": report}[sys.argv[1]]()
