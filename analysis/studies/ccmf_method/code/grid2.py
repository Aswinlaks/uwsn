import json, sys, statistics as st
R = json.load(open(sys.argv[1])); N = int(sys.argv[2]) if len(sys.argv) > 2 else 40
def stats(P, m):
    rows = P["rows"]; att = sorted({k.split("|")[0] for k in rows if rows[k]["AUC_all"] is not None})
    g = lambda c, l: rows[f"{c}|{l}|{m}"]["AUC_all"]
    t = [g(c, "truthful") for c in att]
    w = [min(g(c, "worst_G"), g(c, "worst_B")) for c in att]
    cm = [min(g(c, "camo_G"), g(c, "camo_B")) for c in att]
    cl = [rows[k]["FA"] for k in rows if k.split("|")[0] in ("CL03", "CL06") and k.endswith(f"|truthful|{m}") and rows[k]["FA"] is not None]
    return st.mean(t), st.mean(w), st.mean(cm), (st.mean(cl) if cl else float("nan")), rows.get(f"S75|truthful|{m}", {}).get("det_all"), t, w, cm
print(f"{'method':14s} | A: truth  worst   camo  cleanFA S75det | B: truth  worst   camo  cleanFA S75det | mean")
allm = sorted({k.split("|")[2] for k in R["parts"]["A"]["rows"]})
out = []
for m in allm:
    a = stats(R["parts"]["A"], m); b = stats(R["parts"]["B"], m); out.append(((a[0] + b[0]) / 2, m, a, b))
sel = sorted(out, reverse=True)[:N]
must = ("R3", "R0", "BETA", "CA-med", "CA-max", "DONEGA", "DONEGA_n1", "DONEGA_n5", "KHALIL", "KHALIL_n5")
sel += [o for o in out if o[1] in must and o not in sel]
for mt, m, a, b in sel:
    f = lambda s: f"{s[0]:.3f}  {s[1]:.3f}  {s[2]:.3f}  {s[3]:.3f}  {s[4] if s[4] is None else round(s[4],3)!s:5s}"
    print(f"{m:14s} | {f(a)} | {f(b)} | {mt:.3f}")
