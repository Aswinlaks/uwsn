#!/usr/bin/env python3
"""Why the adapted Donega method flags no node at the strict 5% threshold: the scores of the honest nodes of the clean
calibration networks (E1, seeds 12-21: no attackers; the networks that set every frozen threshold), for Donega and for
CCMF, computed with the project's scoring code (ffig.job, as in the comparison across settings).

Donega's score is a share of observers that distrust the node, so it cannot exceed 1.0; 9.1% of these honest nodes score
exactly 1.0, so the nearest-rank 95th percentile (its threshold) is 1.0 itself and no score can lie above it. CCMF's
score is continuous, so its threshold flags 5% of these nodes. Writes fig_donega_tie.{pdf,png} and fig_donega_tie.json.
Run: python3 make_tie_figure.py   (scores with the system numpy, as the studies did; draws with the project's pylib)"""
import json, os, pickle, sys
from multiprocessing import Pool
import numpy as np
HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
FR = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/final_review_2026-11-10")
sys.path.insert(0, f"{MD}/code"); sys.dont_write_bytecode = True
import md, fv4, ffig                                                     # noqa: E402
Q, tau, _, init = pickle.load(open(f"{FR}/demo/cache_setup.pkl", "rb"))
F = json.load(open(f"{MD}/FIGSTUDY_FROZEN.json")); TH, PI = F["thresholds"], F["tie_weights"]


def one(net):
    """(Donega score, CCMF score, silent share, expected silent share) of every judged honest node; the expected share is
    the frozen silence rate of each opportunity's kind (candidate's rank, own or overheard packet, age of its position)."""
    R = ffig.job((net, "E1", "truthful", Q, tau)); bad, y = md.lie_rows(net, "truthful"); q = Q[2][net["c"].astype(int), 0]
    return [(v["DONEGA_n1"], v.get("v4"), float(y[net["x"] == x].mean()), float(q[net["x"] == x].mean()))
            for x, v in R.items() if "DONEGA_n1" in v]


def main():
    with Pool(6, initializer=fv4._init, initargs=init) as p:
        rows = [r for L in p.map(one, md.load("E1")) for r in L]
    d = np.array([r[0] for r in rows]); c = np.array([r[1] for r in rows if r[1] is not None])
    assert md.nr95(list(d)) == TH["DONEGA_n1"] == 1.0 and abs(md.nr95(list(c)) - TH["v4"]) < 1e-12
    facts = {"honest_nodes": int(len(d)), "donega_at_1": int((d == 1.0).sum()), "donega_share_at_1": float((d == 1.0).mean()),
             "donega_above_1": int((d > 1.0).sum()), "donega_distinct": int(len(set(d.round(12)))), "tie_weight": PI["DONEGA_n1"],
             "ccmf_nodes": int(len(c)), "ccmf_above_threshold": int((c > TH["v4"]).sum()), "ccmf_distinct": int(len(set(c.round(12)))),
             "at_1_silent_share": float(np.mean([r[2] for r in rows if r[0] == 1.0])),
             "at_1_expected_silent_share": float(np.mean([r[3] for r in rows if r[0] == 1.0])),
             "others_silent_share": float(np.mean([r[2] for r in rows if r[0] < 1.0])),
             "others_expected_silent_share": float(np.mean([r[3] for r in rows if r[0] < 1.0]))}
    json.dump(facts, open(f"{HERE}/fig_donega_tie.json", "w"), indent=1); print(facts)
    sys.path.insert(0, f"{FR}/pylib")
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    for f in ("arial.ttf", "arialbd.ttf"):
        font_manager.fontManager.addfont(f"/mnt/c/Windows/Fonts/{f}")
    plt.rcParams.update({"font.family": "Arial", "font.size": 8, "pdf.fonttype": 42, "axes.edgecolor": "#c3c2b7",
                         "axes.labelcolor": "#52514e", "xtick.color": "#52514e", "ytick.color": "#52514e", "axes.linewidth": 0.6})
    INK, GREEN, BLUE, GRID = "#0b0b0b", "#1baf7a", "#2a78d6", "#e1e0d9"
    fig, axs = plt.subplots(1, 2, figsize=(7.0, 2.35))
    ax = axs[0]; bins = np.linspace(0, 1, 21)
    ax.hist(d[d < 1.0], bins=bins, color=GREEN, alpha=0.55, edgecolor="white", lw=0.6)
    ax.bar([1.0], [(d == 1.0).sum()], width=0.035, color=GREEN, edgecolor=INK, lw=0.6, zorder=3)
    ax.axvline(TH["DONEGA_n1"], color=INK, lw=0.8, ls=(0, (3, 2)))
    ax.annotate(f"{(d == 1.0).sum()} of {len(d)} honest nodes ({100 * (d == 1.0).mean():.1f}%)\nscore exactly 1.0, the maximum:\n"
                f"5% threshold = 1.0, none above it", xy=(0.985, (d == 1.0).sum()), xytext=(0.30, 75),
                fontsize=7, color=INK, arrowprops=dict(arrowstyle="-", color=INK, lw=0.6), va="top")
    ax.set_xlim(-0.03, 1.06); ax.set_xlabel("Donegà score (share of judges that distrust the node)"); ax.set_ylabel("Honest nodes")
    ax.set_title("(a) Adapted Donegà: the score ties at its maximum", fontsize=8, loc="left")
    ax = axs[1]
    ax.hist(c, bins=40, color=BLUE, alpha=0.55, edgecolor="white", lw=0.6)
    ax.axvline(TH["v4"], color=INK, lw=0.8, ls=(0, (3, 2)))
    ax.text(TH["v4"] + 0.15, ax.get_ylim()[1] * 0.92, f"Threshold {TH['v4']:.3f}:\n{int((c > TH['v4']).sum())} of {len(c)} above "
            f"({100 * (c > TH['v4']).mean():.1f}%)\n{len(set(c.round(12)))} distinct values", fontsize=7, color=INK, ha="left", va="top")
    ax.set_xlabel("CCMF score"); ax.set_ylabel("Honest nodes")
    ax.set_title("(b) CCMF: continuous, the threshold cuts at 5%", fontsize=8, loc="left")
    for ax in axs:
        ax.grid(axis="y", color=GRID, lw=0.5); ax.set_axisbelow(True)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
    fig.text(0.0, 1.0, f"Clean calibration networks (no attackers, 10 networks, {len(d)} judged honest nodes); dashed: each method's frozen threshold",
             fontsize=6.6, color="#898781", ha="left", va="bottom")
    fig.tight_layout(w_pad=2.5)
    for ext in ("pdf", "png"):
        fig.savefig(f"{HERE}/fig_donega_tie.{ext}", dpi=300, bbox_inches="tight", facecolor="white")


if __name__ == "__main__":
    main()
