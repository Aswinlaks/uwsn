import json, sys, statistics as st
R = json.load(open(sys.argv[1]))
def stats(P, m):
    rows = P["rows"]; att = sorted({k.split("|")[0] for k in rows if rows[k]["AUC_all"] is not None})
    t = [rows[f"{c}|truthful|{m}"]["AUC_all"] for c in att]
    w = [rows[f"{c}|lying_worst|{m}"]["AUC_all"] for c in att]
    cm = [rows[f"{c}|lying_camo|{m}"]["AUC_all"] for c in att]
    cl = [rows[k]["FA"] for k in rows if k.split("|")[0] in ("CL03", "CL06") and k.endswith(f"|truthful|{m}") and rows[k]["FA"] is not None]
    return st.mean(t), st.mean(w), st.mean(cm), (st.mean(cl) if cl else float("nan")), rows.get(f"S75|truthful|{m}", {}).get("det_all")
print(f"{'method':18s} | A: truth  worst   camo  cleanFA S75det | B: truth  worst   camo  cleanFA S75det | mean truth")
allm = sorted({k.split("|")[2] for k in R["parts"]["A"]["rows"]})
out = []
for m in allm:
    a = stats(R["parts"]["A"], m); b = stats(R["parts"]["B"], m)
    out.append(((a[0] + b[0]) / 2, m, a, b))
for mt, m, a, b in sorted(out, reverse=True)[:45]:
    f = lambda s: f"{s[0]:.3f}  {s[1]:.3f}  {s[2]:.3f}  {s[3]:.3f}  {s[4] if s[4] is None else round(s[4],3)!s:5s}"
    print(f"{m:18s} | {f(a)} | {f(b)} | {mt:.3f}")
