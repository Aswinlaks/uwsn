"""Graphs of one pipeline run, drawn with the style of the report's comparison figures (figures/make_comparison_figures.py:
same colours, markers, fonts and interval style), so a graph from a fresh run reads like the report's. Every graph names
the setting, the number of networks and the seeds it was computed from."""
import importlib.util, os, sys
import numpy as np
FR = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
sys.path.insert(0, f"{FR}/pylib")
_spec = importlib.util.spec_from_file_location("cmpfig", f"{FR}/figures/make_comparison_figures.py")
cf = importlib.util.module_from_spec(_spec); _spec.loader.exec_module(cf)
plt, Line2D = cf.plt, cf.Line2D
METHODS = cf.METHODS                         # (key, label, colour, marker): CCMF, Signori, Donega, Watchdog - as in the report
LEAD = "v4"                                  # runs of the final methods (17 Dec on) set both from results.json (all_figures)
INK, INK2, MUTED, GRID = cf.INK, cf.INK2, cf.MUTED, cf.GRID
AXIS = {"nodes": "Number of nodes (same 3 km x 3 km x 2.5 km volume)", "attackers": "Malicious nodes (%)",
        "drop": "Drop probability of the insiders", "speed": "Median sensor speed (m/s)",
        "sources": "Number of source nodes", "rate": "Packets per second per source"}


def pct(v):
    return None if v is None else 100 * v


def note(fig, R, y=1.0):
    p = R["params"]; S = R["settings"]; seeds = p["seeds"]
    lie = {"none": "truthful observers", "worst": "worst-case lying insiders", "camo": "camouflaged lying insiders",
           "vouch": "colluding insiders"}[p["liars"]]
    what = S[0]["description"] if not R["sweep"] else f"varied: {R['sweep']['param']} = {', '.join(f'{v:g}' for v in R['sweep']['values'])}"
    fig.text(0.0, y, f"This run: {what}; {lie}; {len(seeds)} new networks per point (seeds {seeds[0]}-{seeds[-1]})",
             fontsize=6.2, color=MUTED, ha="left", va="bottom", transform=fig.transFigure)


def legend(fig, y=-0.02, extra=None):
    h = [Line2D([], [], color=c, marker=mk, ms=4.6, lw=1.4, mec="white", mew=0.6, label=lab) for _, lab, c, mk in METHODS]
    if extra:
        h.append(extra)
    fig.legend(handles=h, loc="upper center", bbox_to_anchor=(0.5, y), ncol=min(len(h), 3 if len(METHODS) <= 4 else 4), fontsize=7,
               handlelength=2.2, columnspacing=1.2)


def target():
    return Line2D([], [], color=INK, lw=0.7, ls=(0, (3, 2)), label="5% calibration target")


def bars(ax, M, key, ylab, five=False):
    for k, (m, lab, c, mk) in enumerate(METHODS):
        v = M[m]
        if v[key] is None:
            continue
        ax.bar([k], [pct(v[key])], width=0.62, color=c, zorder=2)
        top = pct(v[key])
        if v[key + "_ci"]:
            ax.vlines([k], [pct(v[key + "_ci"][0])], [pct(v[key + "_ci"][1])], color=INK, lw=0.7, zorder=3); top = pct(v[key + "_ci"][1])
        ax.annotate(f"{pct(v[key]):.1f}", (k, top), xytext=(0, 2), textcoords="offset points", ha="center", va="bottom",
                    fontsize=6.4, color=INK2)
    if five:
        ax.axhline(5, color=INK, lw=0.7, ls=(0, (3, 2)), zorder=1)
    ax.set_xticks(range(len(METHODS)))
    ax.set_xticklabels([lab.split(" (")[0].replace(" et al.", "") for _, lab, *_ in METHODS],
                       rotation=0 if len(METHODS) <= 4 else 30, ha="center" if len(METHODS) <= 4 else "right")
    ax.set_ylabel(ylab); cf.style(ax)
    top = max([pct(M[m][key + "_ci"][1]) if M[m][key + "_ci"] else pct(M[m][key]) for m, *_ in METHODS if M[m][key] is not None] + [5])
    ax.set_ylim(0, max(10, top * 1.18))


def dots(ax, M, key, xlab, lo=None):
    vals = []
    for k, (m, lab, c, mk) in enumerate(METHODS):
        v = M[m]
        if v[key] is None:
            continue
        y = -k
        if v[key + "_ci"]:
            ax.hlines([y], [v[key + "_ci"][0]], [v[key + "_ci"][1]], color=c, lw=1.0, alpha=0.8); vals.append(v[key + "_ci"][0])
        ax.plot([v[key]], [y], marker=mk, color=c, ms=5.4 if m == LEAD else 4.6, mec="white", mew=0.5, ls="none", zorder=3)
        ax.text(v[key], y + 0.22, f"{v[key]:.3f}", ha="center", va="bottom", fontsize=6.4, color=INK2); vals.append(v[key])
    ax.set_yticks([-k for k in range(len(METHODS))]); ax.set_yticklabels([lab for _, lab, *_ in METHODS])
    ax.set_xlabel(xlab); ax.set_ylim(-len(METHODS) + 0.5, 0.7)
    ax.set_xlim(lo if lo is not None else max(0.0, min(vals + [1.0]) - 0.05), 1.0)
    ax.grid(axis="x", color=GRID, lw=0.5); ax.set_axisbelow(True); ax.tick_params(axis="y", length=0)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)


def roc_ax(ax, S, zoom):
    for m, lab, c, mk in METHODS:
        cur = S["roc"].get(m)
        if cur:
            ax.plot(cur[0], cur[1], color=c, lw=1.9 if m == LEAD else 1.3, zorder=3 + (m == LEAD))
    ax.axvline(0.05, color=INK, lw=0.7, ls=(0, (3, 2)))
    ax.plot([0, 1], [0, 1], color=GRID, lw=0.8, zorder=1)
    ax.set_xlim(0, 0.2 if zoom else 1); ax.set_ylim(0, 1); ax.set_xlabel("False-alarm rate (honest nodes flagged)")
    ax.set_ylabel("Detection rate (droppers flagged)"); cf.style(ax); ax.grid(axis="x", color=GRID, lw=0.5)


def single(R, out):
    S = R["settings"][0]; M = S["methods"]; files = []
    fig, axs = plt.subplots(1, 2, figsize=(7.0, 2.5))
    bars(axs[0], M, "det", "Detection rate (%)"); axs[0].set_title("(a) Droppers caught", fontsize=7.4, loc="left")
    bars(axs[1], M, "FA", "False-alarm rate (%)", five=True); axs[1].set_title("(b) Honest nodes flagged", fontsize=7.4, loc="left")
    fig.tight_layout(w_pad=2.0); note(fig, R, 1.0); legend(fig, extra=target()); files += save(fig, out, "fig_detection")
    hh = 2.0 if len(METHODS) <= 4 else 2.9
    fig, ax = plt.subplots(figsize=(4.2, hh)); dots(ax, M, "AUC", "AUC$_{all}$ (95% bootstrap interval)")
    note(fig, R, 0.98); files += save(fig, out, "fig_auc")
    fig, ax = plt.subplots(figsize=(4.2, hh)); dots(ax, M, "det_at_FA5", "Detection rate at a matched 5% false-alarm rate", lo=0.0)
    note(fig, R, 0.98); files += save(fig, out, "fig_matched")
    fig, axs = plt.subplots(1, 2, figsize=(7.0, 2.7)); roc_ax(axs[0], S, False); roc_ax(axs[1], S, True)
    axs[0].set_title("(a) ROC curve, pooled over the networks", fontsize=7.4, loc="left")
    axs[1].set_title("(b) Zoom: low false-alarm rates", fontsize=7.4, loc="left")
    fig.tight_layout(w_pad=2.0); note(fig, R, 1.0)
    legend(fig, extra=Line2D([], [], color=INK, lw=0.7, ls=(0, (3, 2)), label="5% false alarms")); files += save(fig, out, "fig_roc")
    fig, axs = plt.subplots(2, 2, figsize=(7.0, 5.0 if len(METHODS) <= 4 else 5.8))
    bars(axs[0, 0], M, "det", "Detection rate (%)"); axs[0, 0].set_title("(a) Droppers caught", fontsize=7.4, loc="left")
    bars(axs[0, 1], M, "FA", "False-alarm rate (%)", five=True); axs[0, 1].set_title("(b) Honest nodes flagged", fontsize=7.4, loc="left")
    dots(axs[1, 0], M, "AUC", "AUC$_{all}$"); axs[1, 0].set_title("(c) Ranking quality", fontsize=7.4, loc="left")
    roc_ax(axs[1, 1], S, True); axs[1, 1].set_title("(d) ROC curve, low false-alarm rates", fontsize=7.4, loc="left")
    fig.tight_layout(w_pad=2.0, h_pad=1.6); note(fig, R, 1.0); legend(fig, extra=target()); files += save(fig, out, "fig_overview")
    return files


def sweep_ax(ax, R, key, ylab, as_pct, five=False):
    p = R["sweep"]["param"]; xs = R["sweep"]["values"]; span = (max(xs) - min(xs)) or 1.0
    for k, (m, lab, c, mk) in enumerate(METHODS):
        pts = [(x, S["methods"][m]) for x, S in zip(xs, R["settings"]) if S["methods"][m][key] is not None]
        if not pts:
            continue
        f = (lambda v: 100 * v) if as_pct else (lambda v: v)
        xd = [x + cf.OFF(k) * 0.014 * span for x, _ in pts]
        lo = [f(v[key + "_ci"][0]) if v[key + "_ci"] else f(v[key]) for _, v in pts]
        hi = [f(v[key + "_ci"][1]) if v[key + "_ci"] else f(v[key]) for _, v in pts]
        ax.vlines(xd, lo, hi, color=c, lw=0.8, alpha=0.75, zorder=2)
        ax.plot(xd, [f(v[key]) for _, v in pts], color=c, lw=1.9 if m == LEAD else 1.4, marker=mk, ms=5.4 if m == LEAD else 4.6,
                mec="white", mew=0.6, zorder=3 + (m == LEAD))
    if five:
        ax.axhline(5, color=INK, lw=0.7, ls=(0, (3, 2)), zorder=1)
    ax.set_xticks(xs); ax.set_xticklabels([f"{x:g}" for x in xs]); ax.set_xlabel(AXIS[p]); ax.set_ylabel(ylab); cf.style(ax)
    if as_pct and not five:
        ax.set_ylim(0, 100)


def sweep(R, out):
    files = []
    for key, name, ylab, as_pct, five in (("det", "fig_sweep_detection", "Detection rate (%)", True, False),
                                         ("FA", "fig_sweep_false_alarms", "False-alarm rate (%)", True, True),
                                         ("AUC", "fig_sweep_auc", "AUC$_{all}$", False, False),
                                         ("det_at_FA5", "fig_sweep_matched", "Detection at matched 5% false alarms (%)", True, False)):
        fig, ax = plt.subplots(figsize=(3.6, 2.4)); sweep_ax(ax, R, key, ylab, as_pct, five)
        if five:
            ax.set_ylim(0, max(10, ax.get_ylim()[1]))
        note(fig, R, 0.99); legend(fig, extra=target() if five else None); files += save(fig, out, name)
    fig, axs = plt.subplots(2, 2, figsize=(7.0, 5.0 if len(METHODS) <= 4 else 5.8))
    for ax, (key, ylab, as_pct, five, t) in zip(axs.flat, (("det", "Detection rate (%)", True, False, "(a) Droppers caught"),
                                                          ("FA", "False-alarm rate (%)", True, True, "(b) Honest nodes flagged"),
                                                          ("AUC", "AUC$_{all}$", False, False, "(c) Ranking quality"),
                                                          ("det_at_FA5", "Detection at 5% false alarms (%)", True, False,
                                                           "(d) Detection at a matched 5% false-alarm rate"))):
        sweep_ax(ax, R, key, ylab, as_pct, five); ax.set_title(t, fontsize=7.4, loc="left")
        if five:
            ax.set_ylim(0, max(10, ax.get_ylim()[1]))
    fig.tight_layout(w_pad=2.0, h_pad=1.6); note(fig, R, 1.0); legend(fig, extra=target()); files += save(fig, out, "fig_sweep_panels")
    return files


def save(fig, out, name):
    fs = []
    for ext in ("png", "pdf"):
        fig.savefig(f"{out}/{name}.{ext}", dpi=200, bbox_inches="tight", facecolor="white"); fs.append(f"{out}/{name}.{ext}")
    plt.close(fig)
    return fs


def all_figures(R, out):
    global METHODS, LEAD
    METHODS = [tuple(m) for m in R["methods_meta"]] if R.get("methods_meta") else cf.METHODS
    LEAD = R.get("lead", "v4")
    os.makedirs(out, exist_ok=True)
    return single(R, out) if not R["sweep"] else sweep(R, out)
