#!/usr/bin/env python3
"""M1 development (DEVELOPMENT ONLY): choosing the ambiguity margin AMBIG of ccmf_v6 on development networks.
Per network and lie, it stores v5 (full, compact), M1-overriding scores (full: every event; compact: audit) and M1's
gate decision and margin per mode. v6 for any AMBIG then follows post hoc: v6 = M1's scores if the gate passed and the
margin >= AMBIG, else v5's (exactly ccmf_v6.credibility's rule).
Networks: Tier 4's development sets (ft4_dev.SETS) and the 30 Tier 5 on-off development networks.
Usage: m1_amb_dev.py run | table"""
import collections as C, os, pickle, sys, time
from multiprocessing import Pool
import numpy as np
sys.dont_write_bytecode = True
T5C = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier5_2026-11-25/code"); sys.path.insert(0, T5C)
import ccmf_v6 as V6                                                               # noqa: E402
T4C = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code"); sys.path.insert(0, T4C)
import ft4_dev as D4, ccmf_v5 as V5                                                # noqa: E402
from ft4_common import md, fsens, arrays                                           # noqa: E402
from ft4_val import F2V                                                            # noqa: E402
HERE = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.abspath(os.path.join(HERE, "..", "out")); RES = f"{OUT}/m1_amb_dev.pkl"
T5D = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier5_2026-11-25/dev/ext")
FAMS = {"T": ("truthful",), "W": ("worst_G", "worst_B"), "K": ("camo_G", "camo_B"), "V": ("vouch_G", "vouch_B")}
LIES7 = ("truthful", "worst_G", "worst_B", "camo_G", "camo_B", "vouch_G", "vouch_B")
CAL = {}


def _init(cal):
    CAL.update(cal)


def ld(part, c, n):
    return F2V.load(c, n, T5D, "T5D") if part == "T5D" else D4.load(part, c, n)


def job(a):
    part, c, n, ch, lies = a
    net, z = ld(part, c, n); cal = CAL[ch]; fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]
    mal = set(net["mal"]); out = {}; cache = {}
    for lie in lies:
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        fam = lie.split("_")[0]
        if fam not in cache:
            cache[fam] = {m: V6.credibility_detail(net, z, y, dt, cal, m) for m in ("full", "compact")}
        s5, d5 = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full")
        s5c, _ = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "compact", d5)
        lf, okf, gf, mf = cache[fam]["full"]; lc, okc, gc, mc = cache[fam]["compact"]
        s6 = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "full", lf)[0] if okf else s5
        s6c = V5.v5_nodes(net, z, bad, y, dt, lie, Q, cal["cred"], "compact", lc)[0] if okc else s5c
        liar = lie != "truthful"
        out[lie] = (arrays(net, [s5, s5c, s6, s6c]), {"ok_f": okf, "m_f": mf, "ok_c": okc, "m_c": mc,
                    "f_L": len(lf & mal) if liar else 0, "f_H": len(lf - mal) if liar else len(lf),
                    "c_L": len(lc & mal) if liar else 0, "c_H": len(lc - mal) if liar else len(lc),
                    "v5_L": len(d5 & mal) if liar else 0, "v5_H": len(d5 - mal) if liar else len(d5)})
    return part, c, n, out


def run():
    t0 = time.time()
    cal = pickle.load(open(D4.OUTF, "rb"))["cal"]; m1 = pickle.load(open(f"{OUT}/m1_dev.pkl", "rb"))["cal"]
    for ch in cal:
        cal[ch]["m1"] = {"gate_full": m1[ch]["m1"]["gate_f"], "gate_compact": m1[ch]["m1"]["gate_a"]}
    J = [(p, c, n, ch, lies) for p, c, S, ch, lies in D4.SETS for n in S]
    J += [("T5D", "OO75", n, "STD", LIES7) for n in range(3742, 3772) if os.path.exists(f"{T5D}/ext/T5D_OO75_{n}.pkl")]
    with Pool(6, initializer=_init, initargs=(cal,)) as pool:
        R = pool.map(job, J, chunksize=1)
    pickle.dump({"R": R}, open(RES, "wb")); print("done", len(R), f"{time.time() - t0:.0f} s"); table()


def table():
    R = pickle.load(open(RES, "rb"))["R"]
    conds = []
    for p, c, n, o in R:
        if (p, c) not in conds:
            conds.append((p, c))
    TH = (-np.inf, 0.0, 5.0, 10.0, 20.0, 40.0)

    def pick(o, l, th, full=True):
        P, N = o[l][0]; i = o[l][1]
        ok, m = (i["ok_f"], i["m_f"]) if full else (i["ok_c"], i["m_c"])
        k = (2 if full else 3) if (ok and m >= th) else (0 if full else 1)
        return P[k], N[k]
    print("v6 (full) - v5 per cell for AMBIG = " + ", ".join(str(t) for t in TH) + "  | compact v6 - v5 compact, same thresholds")
    tot = C.defaultdict(list)
    for p, c in conds:
        nets = [o for pp, cc, n, o in R if (pp, cc) == (p, c)]
        for f, lies in FAMS.items():
            if not all(l in nets[0] for l in lies):
                continue
            a5 = min(md.auc(np.concatenate([o[l][0][0][0] for o in nets]), np.concatenate([o[l][0][1][0] for o in nets])) for l in lies)
            a5c = min(md.auc(np.concatenate([o[l][0][0][1] for o in nets]), np.concatenate([o[l][0][1][1] for o in nets])) for l in lies)
            row, rowc = [], []
            for th in TH:
                a = min(md.auc(np.concatenate([pick(o, l, th)[0] for o in nets]), np.concatenate([pick(o, l, th)[1] for o in nets])) for l in lies)
                ac = min(md.auc(np.concatenate([pick(o, l, th, False)[0] for o in nets]), np.concatenate([pick(o, l, th, False)[1] for o in nets])) for l in lies)
                row.append(a - a5); rowc.append(ac - a5c); tot[(f, th)].append(a - a5); tot[(f, th, "c")].append(ac - a5c)
            fb = np.mean([(o[l][1]["ok_f"] and o[l][1]["m_f"] < 10) for o in nets for l in lies])
            print(f"{f}|{p}_{c:13s} v5 {a5:.3f} | " + " ".join(f"{d:+.3f}" for d in row) + " | " + " ".join(f"{d:+.3f}" for d in rowc) + f" | ambiguous(10) {fb:.2f}")
    print("\nper family, mean (min) of v6 - v5 over cells:")
    for f in FAMS:
        print(f"  {f}: " + "  ".join(f"[{th}] {np.mean(tot[(f, th)]):+.4f} ({np.min(tot[(f, th)]):+.3f}) c {np.mean(tot[(f, th, 'c')]):+.4f} ({np.min(tot[(f, th, 'c')]):+.3f})" for th in TH))
    m = [(o[l][1]["m_f"], o[l][1]["f_H"] > o[l][1]["f_L"]) for p, c, n, o in R for l in o if o[l][1]["ok_f"]]
    wrong = sorted(x for x, w in m if w); right = sorted(x for x, w in m if not w)
    print("\nfull mode, gate passed: fits whose discredited set is mostly honest:", len(wrong), "margins", [round(x, 1) for x in wrong[:20]])
    print("  others:", len(right), "margin quantiles 1/5/10/50%:", [round(float(np.percentile(right, q)), 1) for q in (1, 5, 10, 50)] if right else [])


if __name__ == "__main__":
    {"run": run, "table": table}[sys.argv[1]]()
