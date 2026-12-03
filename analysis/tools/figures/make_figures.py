#!/usr/bin/env python3
"""Figures for the final-review paper and report, drawn only from locked result files (reads only).
Run: PYTHONPATH=../pylib python3 make_figures.py   ->  PDF + PNG in this folder.
Colour follows the method in every figure (palette validated for all pairs on white: worst CVD dE 9.2, normal 24.0);
every method also has its own marker, so identity never rests on colour alone."""
import json, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
V4 = json.load(open(f"{MD}/val4/out/val4_results.json"))
INK, INK2, MUTED, GRID, AXIS = "#0b0b0b", "#52514e", "#898781", "#e1e0d9", "#c3c2b7"
STYLE = {  # method -> (label, colour, marker, filled)
    "v4": ("CCMF v4 (proposed)", "#2a78d6", "o", True),
    "SIG": ("Signori et al. (best variant)", "#eb6834", "s", True),
    "DON": ("Donegà et al.", "#1baf7a", "^", True),
    "v3": ("CCMF v3 (ours, previous)", MUTED, "D", False),
}
COND = [("S75", "Standard"), ("S30", "Stealthy dropper"), ("ENV", "Adaptive dropper"), ("V06", "Fast current"), ("AF30", "30% insiders")]
FAMT = [("T", "Truthful observers"), ("W", "Worst-case liars"), ("K", "Camouflaged liars"), ("V", "Colluding (vouching) liars")]
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": AXIS, "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.linewidth": 0.6, "xtick.major.width": 0.6,
                     "ytick.major.width": 0.6, "legend.frameon": False, "savefig.dpi": 300, "figure.dpi": 150})


def aucs(cell):
    a = V4["primary"][cell]["AUCs"]
    return {"v4": a["v4"], "SIG": max(a["g_CA_n1_k1"], a["g_CA_n2_k1"]), "DON": a["DONEGA_n1"], "v3": a["v3"]}


DODGE = {"v4": 0.21, "SIG": 0.07, "DON": -0.07, "v3": -0.21}           # vertical offsets so close values never hide each other


def dot(ax, y, x, key, size=5.2):
    lab, col, mk, filled = STYLE[key]
    ax.plot([x], [y], marker=mk, ms=size, mfc=col if filled else "white", mec=col if not filled else "white",
            mew=1.0 if not filled else 0.8, ls="none", zorder=3)


def style_axes(ax):
    ax.grid(axis="x", color=GRID, lw=0.5, ls="-"); ax.set_axisbelow(True)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis="y", length=0)


def legend_handles(keys):
    out = []
    for k in keys:
        lab, col, mk, filled = STYLE[k]
        out.append(Line2D([], [], marker=mk, ls="none", ms=5.2, mfc=col if filled else "white", mec=col if not filled else "white",
                          mew=1.0 if not filled else 0.8, label=lab))
    return out


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(f"{HERE}/{name}.{ext}", bbox_inches="tight", facecolor="white")
    plt.close(fig)


def fig_auc_by_condition():
    fig, axs = plt.subplots(1, 4, figsize=(7.16, 2.35), sharey=True)
    for ax, (fam, title) in zip(axs, FAMT):
        for i, (c, name) in enumerate(COND):
            y = len(COND) - 1 - i; A = aucs(f"{fam}|{c}")
            for k in ("v3", "DON", "SIG", "v4"):
                dot(ax, y + DODGE[k], A[k], k)
        ax.set_title(title, fontsize=8, color=INK, pad=4); ax.set_xlim(0.45, 0.96); ax.set_xticks([0.5, 0.6, 0.7, 0.8, 0.9])
        style_axes(ax); ax.set_xlabel("AUC (all nodes)", fontsize=7.5)
    axs[0].set_yticks(range(len(COND))); axs[0].set_yticklabels([f"{n} ({c})" for c, n in reversed(COND)])
    fig.legend(handles=legend_handles(("v4", "SIG", "DON", "v3")), loc="upper center", ncol=4, bbox_to_anchor=(0.55, 1.10), fontsize=7.5)
    save(fig, "fig_auc_by_condition")


def fig_noise():
    fig, ax = plt.subplots(figsize=(3.5, 1.35))
    rows = [("NOISE_S75", "Noisy channel, standard"), ("NOISE_S30", "Noisy channel, stealthy")]
    for i, (c, name) in enumerate(rows):
        y = len(rows) - 1 - i; A = aucs(f"T|{c}")
        for k in ("v3", "DON", "SIG", "v4"):
            dot(ax, y + DODGE[k], A[k], k)
    ax.set_yticks(range(len(rows))); ax.set_yticklabels([n for c, n in reversed(rows)]); ax.set_ylim(-0.6, 1.6)
    ax.set_xlim(0.64, 0.89); ax.set_xlabel("AUC (all nodes), truthful observers", fontsize=7.5); style_axes(ax)
    ax.legend(handles=legend_handles(("v4", "SIG", "DON", "v3")), loc="upper center", ncol=2, bbox_to_anchor=(0.42, 1.42), fontsize=7)
    save(fig, "fig_noise")


def fig_forest():
    order = [("T", c) for c in ("S75", "S30", "ENV", "V06", "AF30", "NOISE_S75", "NOISE_S30")] + \
            [(f, c) for f in ("W", "K", "V") for c in ("S75", "S30", "ENV", "V06", "AF30")]
    names = dict(COND + [("NOISE_S75", "Noisy, standard"), ("NOISE_S30", "Noisy, stealthy")])
    fam_name = dict(FAMT)
    fig, ax = plt.subplots(figsize=(3.5, 4.6)); col = STYLE["v4"][1]
    ylabels, y, ys = [], 0, []
    for fam in ("T", "W", "K", "V"):
        cells = [(f, c) for f, c in order if f == fam]
        ylabels.append((y, fam_name[fam], True)); y += 1
        for f, c in cells:
            v = V4["primary"][f"{f}|{c}"]; lo, hi = v["ci95"]
            ax.plot([lo, hi], [-y, -y], color=col, lw=1.1, solid_capstyle="round", zorder=2)
            ax.plot([v["delta"]], [-y], marker="o", ms=4.6, mfc=col if v["holm_rejected"] else "white", mec=col, mew=1.0, zorder=3)
            tag = " (non-inferiority)" if v["margin"] else ""
            ylabels.append((y, f"{names[c]}{tag}", False)); y += 1
        y += 0.4
    ax.axvline(0, color=AXIS, lw=0.8, zorder=1)
    ax.axvline(-0.01, color=MUTED, lw=0.6, zorder=1)
    ax.set_xlim(-0.03, 0.165); ax.set_xticks([-0.02, 0, 0.05, 0.10, 0.15]); ax.set_xticklabels(["-0.02", "0", "0.05", "0.10", "0.15"])
    ax.set_yticks([-yy for yy, _, _ in ylabels]); ax.set_yticklabels([t for _, t, _ in ylabels])
    for tick, (_, _, hdr) in zip(ax.get_yticklabels(), ylabels):
        if hdr:
            tick.set_fontweight("bold"); tick.set_color(INK)
    ax.set_xlabel("AUC difference: CCMF v4 minus best published method\n(point estimate, 95% bootstrap interval)", fontsize=7.5)
    style_axes(ax); ax.set_ylim(-y + 0.2, 1.6)
    ax.legend(handles=[Line2D([], [], marker="o", ls="none", ms=4.6, mfc=col, mec=col, label="supported (Holm, 22 tests)"),
                       Line2D([], [], marker="o", ls="none", ms=4.6, mfc="white", mec=col, mew=1.0, label="not shown"),
                       Line2D([], [], color=MUTED, lw=0.6, label="non-inferiority margin (-0.01)")],
              loc="upper center", bbox_to_anchor=(0.32, -0.15), ncol=2, fontsize=7)
    save(fig, "fig_forest_val4")


def fig_collusion_dev():
    """Development data only (not a validation): the first corroboration version against the final packet-majority
    version under colluding (vouching) liars, with the published methods for reference."""
    d5 = json.load(open(f"{MD}/out/dev5_results.json"))["auc"]; d6 = json.load(open(f"{MD}/out/dev6_results.json"))["auc"]
    w = lambda R, c, m: min(R[f"STD|{c}|vouch_G|{m}"], R[f"STD|{c}|vouch_B|{m}"])                 # noqa: E731
    fig, ax = plt.subplots(figsize=(3.5, 2.25)); col = STYLE["v4"][1]
    for i, (c, name) in enumerate(COND):
        y = len(COND) - 1 - i
        a, b = w(d5, c, "v4_c2f"), w(d6, c, "v4_c2m")
        ax.plot([a, b], [y + 0.12, y + 0.12], color=col, lw=1.1, zorder=2, solid_capstyle="round")
        ax.plot([a], [y + 0.12], marker="o", ms=4.8, mfc="white", mec=col, mew=1.0, zorder=3)
        ax.plot([b], [y + 0.12], marker="o", ms=5.6, mfc=col, mec="white", mew=0.8, zorder=3)
        dot(ax, y - 0.16, max(w(d6, c, "g_CA_n1_k1"), w(d6, c, "g_CA_n2_k1")), "SIG", size=4.6)
        dot(ax, y - 0.16, w(d6, c, "DONEGA_n1"), "DON", size=4.6)
    ax.set_yticks(range(len(COND))); ax.set_yticklabels([f"{n} ({c})" for c, n in reversed(COND)])
    ax.set_xlim(0.56, 0.92); ax.set_xlabel("AUC (all nodes) under colluding liars", fontsize=7.5); style_axes(ax)
    h = [Line2D([], [], marker="o", ls="none", ms=4.8, mfc="white", mec=col, mew=1.0, label="v4, first version (no defence)"),
         Line2D([], [], marker="o", ls="none", ms=5.6, mfc=col, mec="white", mew=0.8, label="v4, packet majority (final)")] + \
        legend_handles(("SIG", "DON"))
    ax.legend(handles=h, loc="upper center", bbox_to_anchor=(0.36, -0.22), ncol=2, fontsize=6.8)
    save(fig, "fig_collusion_dev")


if __name__ == "__main__":
    fig_auc_by_condition(); fig_noise(); fig_forest(); fig_collusion_dev()
    print("figures written to", HERE)
