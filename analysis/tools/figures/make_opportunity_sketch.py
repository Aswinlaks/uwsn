#!/usr/bin/env python3
"""Sketch of one forwarding event in HH-VBF as a passive observer sees it (illustration, no data). Geometry in units of
1000/3 m: pipe radius 1.2 (400 m); A, B, C and O within 3.0 (1000 m) of U, and A, B, C within 3.0 of O. Writes fig_opportunity.pdf/.png.
Usage: make_opportunity_sketch.py <output dir>"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pylib"))
import numpy as np                                                       # noqa: E402
import matplotlib                                                        # noqa: E402
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                          # noqa: E402
from matplotlib.patches import FancyArrowPatch, Polygon                  # noqa: E402

INK, INK2, MUTED = "#0b0b0b", "#52514e", "#898781"
BLUE, RED, PIPE, EDGE = "#2a78d6", "#d03b3b", "#edf2f8", "#9aa5b1"
W, RANGE, LP = 1.2, 3.0, 5.1                                             # pipe radius, range, drawn pipe length
U, A, B, C, E, O = (np.array(p, float) for p in ((0, 0), (2.6, 0.15), (1.9, 0.8), (1.2, -0.6), (0.5, -1.7), (2.0, -1.8)))
dist = lambda a, b: float(np.hypot(*(a - b)))                            # noqa: E731
for name, x in (("A", A), ("B", B), ("C", C), ("O", O)):
    assert dist(x, U) <= RANGE, name                                     # everyone involved hears U
for name, x in (("A", A), ("B", B), ("C", C)):
    assert abs(x[1]) <= W and dist(x, O) <= RANGE, name                  # candidates: in the pipe, heard by O
assert abs(E[1]) > W and abs(O[1]) > W                                   # E and O: outside the pipe

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 6.6})
fig, ax = plt.subplots(figsize=(3.5, 2.1))
ax.add_patch(Polygon([(0, W), (LP, W), (LP, -W), (0, -W)], closed=True, fc=PIPE, ec="none", zorder=0))
for y in (W, -W):                                                        # open towards the sink
    ax.plot([0, LP], [y, y], color=EDGE, lw=0.7, ls=(0, (3, 2)), zorder=0)
ax.plot([0, 0], [-W, W], color=EDGE, lw=0.7, ls=(0, (3, 2)), zorder=0)
ax.add_patch(FancyArrowPatch((0.25, 0), (LP, 0), arrowstyle="-|>", mutation_scale=7, color=MUTED, lw=0.7, zorder=1))
ax.text(LP, -0.13, "To the sink", color=MUTED, ha="right", va="top", fontsize=6.2)
ax.text(LP - 0.05, -W + 0.1, "Pipe, radius 400 m", color=INK2, ha="right", va="bottom", fontsize=6.0)


def arrow(a, b, ls="-", shrink=5.5):
    ax.add_patch(FancyArrowPatch(tuple(a), tuple(b), arrowstyle="-|>", mutation_scale=6, color=INK2, lw=0.6, ls=ls,
                                 shrinkA=shrink, shrinkB=shrink, zorder=2))


arrow(U, O); arrow(A, O); arrow(A, B, ls=(0, (2, 1.5)))                 # O hears U and A; B hears A
style = {"U": (INK2, INK2, "o"), "A": ("white", INK, "o"), "B": ("white", INK, "o"), "C": (RED, RED, "o"), "E": ("white", MUTED, "o"),
         "O": (BLUE, BLUE, "D")}
for name, x in (("U", U), ("A", A), ("B", B), ("C", C), ("E", E), ("O", O)):
    fc, ec, mk = style[name]
    ax.plot(*x, marker=mk, ms=7 if mk == "o" else 6.5, mfc=fc, mec=ec, mew=0.9, zorder=3)
    dx, dy = {"A": (0, 0.25), "O": (0, -0.27)}.get(name, (-0.17, 0.2))
    ax.text(x[0] + dx, x[1] + dy, name, ha="center", va="center", fontsize=7, fontweight="bold",
            color={"C": RED, "E": MUTED, "O": BLUE}.get(name, INK))
tag = lambda x, s, c=INK: ax.text(x[0] + 0.19, x[1], s, ha="left", va="center", fontsize=6.4, color=c)  # noqa: E731
tag(A, "MATCH"); tag(B, "SILENT"); tag(C, "SILENT", RED)
ax.text(U[0] + 0.19, U[1] + 0.3, "Forwards m at $t_0$", ha="left", va="center", fontsize=6.4, color=INK)
ax.text(O[0] + 0.19, O[1], "Receiver clear until $t_0$ + 8 s (GOOD)", ha="left", va="center", fontsize=6.4, color=BLUE)
handles = [plt.Line2D([], [], marker="o", ls="", ms=6, mfc="white", mec=INK, label="Honest node"),
           plt.Line2D([], [], marker="o", ls="", ms=6, mfc=RED, mec=RED, label="Insider"),
           plt.Line2D([], [], marker="D", ls="", ms=5.5, mfc=BLUE, mec=BLUE, label="Observer")]
ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, 1.0), ncol=3, frameon=False, fontsize=6.2, handletextpad=0.2,
          columnspacing=0.9, borderaxespad=0)
ax.set_aspect("equal"); ax.axis("off")
ax.set_xlim(-0.4, LP + 0.05); ax.set_ylim(-2.1, 2.05)
out = sys.argv[1] if len(sys.argv) > 1 else HERE
for ext in ("pdf", "png"):
    fig.savefig(f"{out}/fig_opportunity.{ext}", dpi=300, bbox_inches="tight", facecolor="white")
print("written", f"{out}/fig_opportunity.pdf")
