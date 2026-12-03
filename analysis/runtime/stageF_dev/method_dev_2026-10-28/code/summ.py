import json, sys, statistics as st
R = json.load(open(sys.argv[1])); TH = R["thresholds"]
for part, P in R["parts"].items():
    rows = P["rows"]; att = sorted({k.split("|")[0] for k in rows if rows[k]["AUC_all"] is not None})
    meths = sorted({k.split("|")[2] for k in rows})
    print(f"\n===== part {part}: attack conditions {att}")
    print(f"{'method':10s} " + " ".join(f"{c:>6s}" for c in att) + "   mean | worst-lie mean  camo mean | cleanFA  S75det")
    out = []
    for m in meths:
        t = [rows[f"{c}|truthful|{m}"]["AUC_all"] for c in att]
        w = [rows[f"{c}|lying_worst|{m}"]["AUC_all"] for c in att]
        cm = [rows[f"{c}|lying_camo|{m}"]["AUC_all"] for c in att]
        cl = [rows[k]["FA"] for k in rows if k.split("|")[0] in ("CL03", "CL06") and k.endswith(f"|truthful|{m}") and rows[k]["FA"] is not None]
        det = rows.get(f"S75|truthful|{m}", {}).get("det_all")
        out.append((st.mean(t), m, t, st.mean(w), st.mean(cm), st.mean(cl) if cl else None, det))
    for mt, m, t, w, cm, cl, det in sorted(out, reverse=True):
        print(f"{m:10s} " + " ".join(f"{v:6.3f}" for v in t) + f"  {mt:6.3f} |   {w:6.3f}       {cm:6.3f} |  {cl if cl is None else round(cl,3)!s:6s}  {det if det is None else round(det,3)}")
