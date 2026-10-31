#!/usr/bin/env python3
"""Comparison figures in the style of the evaluation of EAQTE (Khoshvaght et al., Figs. 5-10): one line or bar group per method against one
varied setting. Reads the comparison-figure study results (FIGSTUDY_PLAN.md) and writes PDF + PNG.

Colour and marker follow the method in every figure (palette_check.py, all pairs on white: worst normal-vision dE 21.8,
worst colour-blind dE 9.2; the green has contrast 2.82 on white, so every line also has a marker and the values are in
the tables). Four methods (deviation D2 of the study: EAQTE is not presented as a comparator). Usage: make_comparison_figures.py <figstudy_results.json> <output dir>"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "pylib"))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt                                          # noqa: E402
from matplotlib.lines import Line2D                                      # noqa: E402

INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
METHODS = [("v4", "CCMF (proposed)", "#2a78d6", "o"), ("g_CA_n2_k1", "Signori et al.", "#eb6834", "s"),
           ("DONEGA_n1", "Donegà et al.", "#1baf7a", "^"), ("WATCHDOG", "Watchdog (Marti et al.)", "#52514e", "v")]
OFF = lambda k: k - (len(METHODS) - 1) / 2                               # noqa: E731  (symmetric dodge)
LINES = {"F1": ("det", "Malicious nodes (%)", "Detection rate (%)", (("F_AF10", 10), ("F_BASE", 20), ("F_AF30", 30), ("F_AF40", 40))),
         "F4": ("det", "Drop probability of the insiders", "Detection rate (%)",
                (("F_P25", 0.25), ("F_P50", 0.5), ("F_BASE", 0.75), ("F_P100", 1.0)))}
BARS = {"F2": ("FA", "Sensor speed (m/s)", "False-alarm rate (%)", (("F_V015", "0.15"), ("F_BASE", "0.3"), ("F_V06", "0.6"), ("F_V12", "1.2"))),
        "F3": ("FA", "Number of nodes (same volume)", "False-alarm rate (%)", (("F_N70", "70"), ("F_BASE", "100"), ("F_N140", "140")))}
NAMES = {"F1": "fig_cmp_malicious", "F2": "fig_cmp_speed", "F3": "fig_cmp_density", "F4": "fig_cmp_droprate",
         "F5": "fig_cmp_lying", "F6": "fig_cmp_matched"}
CONF = [("F_BASE", "standard attack"), ("F_AF10", "10% malicious"), ("F_AF30", "30% malicious"), ("F_AF40", "40% malicious"),
        ("F_P25", "drop prob. 0.25"), ("F_P50", "drop prob. 0.5"), ("F_P100", "drop prob. 1.0"), ("F_V015", "speed 0.15 m/s"),
        ("F_V06", "speed 0.6 m/s"), ("F_V12", "speed 1.2 m/s"), ("F_N70", "70 nodes"), ("F_N140", "140 nodes")]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": 0.6, "xtick.major.width": 0.6,
                     "ytick.major.width": 0.6, "legend.frameon": False})


def style(ax):
    ax.grid(axis="y", color=GRID, lw=0.5); ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)


def legend(fig, y=-0.02):
    h = [Line2D([], [], color=c, marker=mk, ms=4.6, lw=1.4, mec="white", mew=0.6, label=lab) for _, lab, c, mk in METHODS]
    fig.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, y), ncol=2, fontsize=7, handlelength=2.2, columnspacing=1.2)


def save(fig, out, name):
    for ext in ("pdf", "png"):
        fig.savefig(f"{out}/{name}.{ext}", dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def pct(v):
    return 100 * v


def line_fig(R, key, out):
    met, xl, yl, levels = LINES[key]
    fig, ax = plt.subplots(figsize=(3.5, 2.3)); xs = [x for _, x in levels]
    span = max(xs) - min(xs); dodge = {m: OFF(k) * 0.014 * span for k, (m, *_rest) in enumerate(METHODS)}
    for m, lab, c, mk in METHODS:
        y = [pct(R[cfg]["truthful"][m][met]) for cfg, _ in levels]
        lo = [pct(R[cfg]["truthful"][m][met + "_r"][0]) for cfg, _ in levels]
        hi = [pct(R[cfg]["truthful"][m][met + "_r"][1]) for cfg, _ in levels]
        xd = [x + dodge[m] for x in xs]
        ax.vlines(xd, lo, hi, color=c, lw=0.8, alpha=0.75, zorder=2)
        ax.plot(xd, y, color=c, lw=1.4 if m != "v4" else 1.9, marker=mk, ms=4.6 if m != "v4" else 5.4, mec="white", mew=0.6, zorder=3 + (m == "v4"))
    ax.set_xticks(xs); ax.set_xlabel(xl); ax.set_ylabel(yl); ax.set_ylim(0, 100); style(ax)
    legend(fig); save(fig, out, NAMES[key])


def bar_fig(R, key, out):
    met, xl, yl, levels = BARS[key]
    fig, ax = plt.subplots(figsize=(3.5, 2.3)); w = 0.2
    for k, (m, lab, c, mk) in enumerate(METHODS):
        for g, (cfg, _) in enumerate(levels):
            v = R[cfg]["truthful"][m]; x = g + OFF(k) * w
            ax.bar([x], [pct(v[met])], width=w * 0.86, color=c, zorder=2)
            ax.vlines([x], [pct(v[met + "_r"][0])], [pct(v[met + "_r"][1])], color=INK, lw=0.6, zorder=3)
    ax.axhline(5, color=INK, lw=0.7, ls=(0, (3, 2)), zorder=1)
    ax.set_xticks(range(len(levels))); ax.set_xticklabels([l for _, l in levels]); ax.set_xlabel(xl); ax.set_ylabel(yl)
    top = max(pct(R[cfg]["truthful"][m][met + "_r"][1]) for cfg, _ in levels for m, *_ in METHODS)
    ax.set_ylim(0, max(10, top * 1.15)); style(ax)
    h = [Line2D([], [], color=c, marker="s", ms=6, lw=0, label=lab) for _, lab, c, mk in METHODS]
    h.insert(2, Line2D([], [], color=INK, lw=0.7, ls=(0, (3, 2)), label="5% calibration target"))  # columns fill top-down
    fig.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, -0.02), ncol=2, fontsize=7, handletextpad=0.3, columnspacing=1.2)
    save(fig, out, NAMES[key])


def lying_fig(R, out):
    L = R["F_BASE"]["lying_share"]; shares = sorted(L, key=float); xs = [float(s) for s in shares]
    fig, ax = plt.subplots(figsize=(3.5, 2.3))
    for k, (m, lab, c, mk) in enumerate(METHODS):
        xd = [x + OFF(k) * 1.2 for x in xs]
        ax.vlines(xd, [L[s][m]["AUC_r"][0] for s in shares], [L[s][m]["AUC_r"][1] for s in shares], color=c, lw=0.8, alpha=0.75, zorder=2)
        ax.plot(xd, [L[s][m]["AUC"] for s in shares], color=c, lw=1.4 if m != "v4" else 1.9, marker=mk,
                ms=4.6 if m != "v4" else 5.4, mec="white", mew=0.6, zorder=3 + (m == "v4"))
    ax.set_xticks(xs); ax.set_xlabel("Insiders that lie as observers (%)"); ax.set_ylabel("AUC$_{all}$ (worse placement)")
    style(ax); legend(fig); save(fig, out, NAMES["F5"])


def matched_fig(R, out):
    rows = [(c, lab) for c, lab in CONF if c in R]
    fig, ax = plt.subplots(figsize=(3.5, 0.32 * len(rows) + 0.6))
    for k, (m, lab, c, mk) in enumerate(METHODS):
        for j, (cfg, _) in enumerate(rows):
            v = R[cfg]["truthful"][m]; y = -j - OFF(k) * 0.16
            ax.hlines([y], [pct(v["det_at_FA5_r"][0])], [pct(v["det_at_FA5_r"][1])], color=c, lw=0.8, alpha=0.75, zorder=2)
            ax.plot([pct(v["det_at_FA5"])], [y], marker=mk, color=c, ms=4.2 if m != "v4" else 5.0, mec="white", mew=0.5, ls="none", zorder=3)
    ax.set_yticks([-j for j in range(len(rows))]); ax.set_yticklabels([lab for _, lab in rows])
    ax.set_xlabel("Detection rate at a matched 5% false-alarm rate (%)"); ax.set_xlim(0, 100)
    ax.grid(axis="x", color=GRID, lw=0.5); ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)
    legend(fig, y=0.0); save(fig, out, NAMES["F6"])


def panels_fig(R, out):
    """paper figure: the five settings' graphs as small multiples (two-column width), legend in the sixth slot."""
    fig, axs = plt.subplots(2, 3, figsize=(7.16, 4.3))
    def lines(ax, key, title):
        met, xl, yl, levels = LINES[key]; xs = [x for _, x in levels]; span = max(xs) - min(xs)
        for k, (m, lab, c, mk) in enumerate(METHODS):
            xd = [x + OFF(k) * 0.014 * span for x in xs]
            ax.vlines(xd, [pct(R[cfg]["truthful"][m][met + "_r"][0]) for cfg, _ in levels],
                      [pct(R[cfg]["truthful"][m][met + "_r"][1]) for cfg, _ in levels], color=c, lw=0.7, alpha=0.75)
            ax.plot(xd, [pct(R[cfg]["truthful"][m][met]) for cfg, _ in levels], color=c, lw=1.2 if m != "v4" else 1.6,
                    marker=mk, ms=3.6 if m != "v4" else 4.2, mec="white", mew=0.5, zorder=3 + (m == "v4"))
        ax.set_xticks(xs); ax.set_xlabel(xl, fontsize=6.8); ax.set_ylabel(yl, fontsize=6.8); ax.set_ylim(0, 100)
        ax.set_title(title, fontsize=7.2, loc="left", color=INK); style(ax); ax.tick_params(labelsize=6.3)
    def bars(ax, key, title):
        met, xl, yl, levels = BARS[key]; w = 0.2
        for k, (m, lab, c, mk) in enumerate(METHODS):
            for g, (cfg, _) in enumerate(levels):
                v = R[cfg]["truthful"][m]; x = g + OFF(k) * w
                ax.bar([x], [pct(v[met])], width=w * 0.86, color=c)
                ax.vlines([x], [pct(v[met + "_r"][0])], [pct(v[met + "_r"][1])], color=INK, lw=0.5)
        ax.axhline(5, color=INK, lw=0.6, ls=(0, (3, 2)))
        ax.set_xticks(range(len(levels))); ax.set_xticklabels([l for _, l in levels]); ax.set_xlabel(xl, fontsize=6.8)
        ax.set_ylabel(yl, fontsize=6.8); ax.set_title(title, fontsize=7.2, loc="left", color=INK); style(ax); ax.tick_params(labelsize=6.3)
        top = max(pct(R[cfg]["truthful"][m][met + "_r"][1]) for cfg, _ in levels for m, *_ in METHODS); ax.set_ylim(0, max(10, top * 1.15))
    lines(axs[0, 0], "F1", "(a) more malicious nodes"); bars(axs[0, 1], "F2", "(b) faster nodes"); bars(axs[0, 2], "F3", "(c) denser network")
    lines(axs[1, 0], "F4", "(d) higher drop probability")
    L = R["F_BASE"]["lying_share"]; sh = sorted(L, key=float); xs = [float(s) for s in sh]; ax = axs[1, 1]
    for k, (m, lab, c, mk) in enumerate(METHODS):
        xd = [x + OFF(k) * 1.2 for x in xs]
        ax.vlines(xd, [L[s][m]["AUC_r"][0] for s in sh], [L[s][m]["AUC_r"][1] for s in sh], color=c, lw=0.7, alpha=0.75)
        ax.plot(xd, [L[s][m]["AUC"] for s in sh], color=c, lw=1.2 if m != "v4" else 1.6, marker=mk, ms=3.6 if m != "v4" else 4.2,
                mec="white", mew=0.5, zorder=3 + (m == "v4"))
    ax.set_xticks(xs); ax.set_xlabel("Insiders that lie (%)", fontsize=6.8); ax.set_ylabel("AUC$_{all}$", fontsize=6.8)
    ax.set_title("(e) lying insiders", fontsize=7.2, loc="left", color=INK); style(ax); ax.tick_params(labelsize=6.3)
    axs[1, 2].axis("off")
    h = [Line2D([], [], color=c, marker=mk, ms=4.4, lw=1.3, mec="white", mew=0.5, label=lab) for _, lab, c, mk in METHODS]
    axs[1, 2].legend(handles=h, loc="center", fontsize=7.2, frameon=False, title="100 new networks per point;\n95% bootstrap intervals",
                     title_fontsize=6.6)
    fig.tight_layout(w_pad=1.2, h_pad=1.0); save(fig, out, "fig_cmp_panels")


def main(path, out):
    os.makedirs(out, exist_ok=True)
    R = json.load(open(path))["configs"]
    for k in LINES:
        line_fig(R, k, out)
    for k in BARS:
        bar_fig(R, k, out)
    lying_fig(R, out); matched_fig(R, out); panels_fig(R, out)
    print("written", sorted(os.listdir(out)))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
