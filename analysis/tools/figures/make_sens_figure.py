#!/usr/bin/env python3
"""Sensitivity figure for the report, drawn only from the locked sensitivity results (reads only; md5 checked against
their outputs manifest). Run: PYTHONPATH=../pylib python3 make_sens_figure.py  ->  fig_sens.pdf and fig_sens.png here.
For each setting: the difference between CCMF's AUC_all and the best adapted method's in each of the 22 combinations
(thin lines) and the smallest of the 22 (bold), at every tested value; the frozen value is marked."""
import hashlib, json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
REL, MAN = "sens/out/sens_results.json", "sens/MANIFEST_SENSITIVITY_OUTPUTS.md5"
want = {l.split()[1]: l.split()[0] for l in open(f"{MD}/{MAN}") if l.strip()}
assert want[REL] == hashlib.md5(open(f"{MD}/{REL}", "rb").read()).hexdigest(), "results do not match their manifest"
R = json.load(open(f"{MD}/{REL}"))
INK, INK2, MUTED, GRID, AXIS, BLUE, LINE = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7", "#2a78d6", "#bdbcb4"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": 0.6, "xtick.major.width": 0.6,
                     "ytick.major.width": 0.6, "legend.frameon": False, "savefig.dpi": 300, "figure.dpi": 150})
PANELS = [("a", "Shrinkage: $a$ in $\\lambda = a/\\bar q$"), ("p", "Consistency cut-off: percentile of $D$"),
          ("W", "Channel-state window (s)"), ("strata", "Strata of the expected silence $q$"), ("k", "Corroboration minimum $k$")]
cf = {c["name"]: c for c in R["configs"]}
cells = list(R["cells"])
fig, grid = plt.subplots(2, 3, figsize=(6.3, 4.2), sharey=True)
axes = grid.ravel()
for i, (ax, (s, title)) in enumerate(zip(axes, PANELS)):
    names = R["summary"][s]["configs"] + ["frozen"]
    key = (lambda n: -int(cf[n][s])) if s == "strata" else (lambda n: float(cf[n][s]))     # strata: fine to coarse
    names.sort(key=key); x = list(range(len(names)))
    for c in cells:
        ax.plot(x, [R["cells"][c]["configs"][n]["delta"] for n in names], color=LINE, lw=0.7, zorder=1)
    low = [min(R["cells"][c]["configs"][n]["delta"] for c in cells) for n in names]
    ax.plot(x, low, color=BLUE, lw=1.6, marker="o", ms=3.8, mec="white", mew=0.6, zorder=3)
    ax.axhline(0, color=INK2, lw=0.7, ls=(0, (3, 2)), zorder=2)
    f = names.index("frozen"); ax.axvspan(f - 0.28, f + 0.28, color=GRID, lw=0, zorder=0)
    ax.set_xticks(x); ax.set_xticklabels([f"{cf[n][s]:g}" if s != "strata" else cf[n][s] for n in names])
    ax.get_xticklabels()[f].set_fontweight("bold"); ax.get_xticklabels()[f].set_color(INK)
    ax.set_xlim(-0.5, len(names) - 0.5)
    ax.set_title(title, fontsize=7.5, color=INK, pad=4)
    ax.grid(axis="y", color=GRID, lw=0.5); ax.set_axisbelow(True)
    for sp in ("top", "right"):
        ax.spines[sp].set_visible(False)
    if i % 3:
        ax.tick_params(axis="y", length=0)
    else:
        ax.set_ylabel("CCMF minus best adapted\nmethod ($\\mathrm{AUC}_{\\mathrm{all}}$)")
axes[-1].axis("off")
handles = [Line2D([], [], color=LINE, lw=0.9, label="each of the 22 combinations"),
           Line2D([], [], color=BLUE, lw=1.6, marker="o", ms=3.8, mec="white", mew=0.6, label="smallest of the 22"),
           Line2D([], [], color=INK2, lw=0.7, ls=(0, (3, 2)), label="level with the best\nadapted method"),
           plt.Rectangle((0, 0), 1, 1, color=GRID, label="frozen value (in bold)")]
axes[-1].legend(handles=handles, loc="center", fontsize=7.2, handlelength=2.4, labelspacing=1.0)
fig.tight_layout(h_pad=1.2, w_pad=0.6)
for ext in ("pdf", "png"):
    fig.savefig(f"{HERE}/fig_sens.{ext}", bbox_inches="tight", facecolor="white")
print("written", f"{HERE}/fig_sens.pdf")
