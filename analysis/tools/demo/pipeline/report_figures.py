#!/usr/bin/env python3
"""Redraw every data figure of the report and the slides from the stored results of the project's simulations, with the
same scripts that drew them, and check each new drawing against the copy used in the report (pixel by pixel).

  fig_auc_by_condition   validation 4, 870 simulated networks   figures/make_figures.py        <- val4/out/val4_results.json
  fig_cmp_panels         comparison across settings, 1,200      figures/make_comparison_figures.py <- figstudy_results.json
  demo map + terminal    demonstration networks 5032-5043       run_demo.sh --replay (scores them again from their logs)

The result files are checked against their md5 manifests first (they are locked: never edited after evaluation).
Usage: ./make_report_figures.sh [--open]"""
import datetime, hashlib, re, importlib.util, json, os, shutil, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.dirname(HERE); FR = os.path.dirname(DEMO)
ER = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/external_review_2026-11-16")
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
sys.path.insert(0, f"{FR}/pylib"); sys.dont_write_bytecode = True
import numpy as np                                                       # noqa: E402
from PIL import Image                                                    # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


def locked(rel, manifest):
    man = {l.split()[1]: l.split()[0] for l in open(f"{MD}/{manifest}") if l.strip()}
    h = hashlib.md5(open(f"{MD}/{rel}", "rb").read()).hexdigest()
    assert h == man[rel], f"{rel}: md5 differs from its manifest"
    return f"{MD}/{rel}", h[:8]


def same(a, b):
    if not os.path.exists(b):
        return "no copy to compare"
    x, y = np.asarray(Image.open(a).convert("RGB")), np.asarray(Image.open(b).convert("RGB"))
    if x.shape != y.shape:
        return f"differs (size {x.shape[1]}x{x.shape[0]} vs {y.shape[1]}x{y.shape[0]})"
    d = int((x != y).any(axis=2).sum())
    return "identical, pixel for pixel" if d == 0 else f"differs in {100 * d / (x.shape[0] * x.shape[1]):.2f}% of the pixels"


def alone(job, out, arg=""):
    """each drawing script runs in a fresh Python process, as it did when it drew the report's figure (no settings leak)."""
    subprocess.run([sys.executable, "-B", __file__, "job", job, out, arg], check=True)


def job(name, out, arg):
    if name == "auc":
        m = load("make_figures", f"{FR}/figures/make_figures.py"); m.HERE = out; m.fig_auc_by_condition()
    elif name == "cmp":
        load("make_comparison_figures", f"{FR}/figures/make_comparison_figures.py").main(arg, f"{out}/comparison")
    elif name == "terminal":
        m = load("make_diagrams", f"{ER}/figures/make_diagrams.py"); m.HERE = out; m.terminal()


def main():
    out = f"{DEMO}/results/report_figures_{datetime.datetime.now():%Y-%m-%d_%H%M%S}"; os.makedirs(f"{out}/demo_run")
    print(f"\033[1mRedrawing the report's figures from the stored results -> {out}\033[0m")
    v4, h4 = locked("val4/out/val4_results.json", "val4/MANIFEST_VALIDATION4_OUTPUTS.md5")
    fs, hf = locked("figstudy/out/figstudy_results.json", "figstudy/MANIFEST_FIGSTUDY_OUTPUTS.md5")
    print(f"  locked inputs verified: val4_results.json (md5 {h4}), figstudy_results.json (md5 {hf})")
    rows = []
    alone("auc", out)
    rows.append(("fig_auc_by_condition", "validation 4 (870 networks)", f"{out}/fig_auc_by_condition.png", f"{FR}/figures/fig_auc_by_condition.png"))
    alone("cmp", out, fs)
    rows.append(("fig_cmp_panels", "comparison across settings (1,200 networks)", f"{out}/comparison/fig_cmp_panels.png", f"{FR}/figures/comparison/fig_cmp_panels.png"))
    env = {k: v for k, v in os.environ.items() if k != "PYTHONPATH" or os.environ.get("UWSN_RUNS")}   # the demo scores with its own numpy (in a checkout: analysis/.pylib)
    r = subprocess.run([f"{DEMO}/run_demo.sh", "--replay", "--seed", "5032", "--liars", "worst"], env=env, capture_output=True, text=True, check=True)
    open(f"{out}/demo_run/demo_output_ansi.txt", "w").write(r.stdout)
    shutil.copy(f"{DEMO}/out/demo_S75_5032-5043_worst.png", f"{out}/demo_map_5032.png")
    alone("terminal", out)
    rows.append(("demo_map_5032", "demonstration networks 5032-5043", f"{out}/demo_map_5032.png", f"{ER}/report/figures/demo_map_5032.png"))
    rows.append(("fig_demo_terminal", "demonstration networks 5032-5043", f"{out}/fig_demo_terminal.png", f"{ER}/figures/fig_demo_terminal.png"))
    print(f"\n  {'figure':22s} {'drawn from':46s} compared with the copy in the report")
    for name, src, new, old in rows:
        res = same(new, old)
        if name == "fig_demo_terminal" and res.startswith("differs"):               # the replay's run time changes each time
            strip = lambda t: [l for l in re.sub(r"\x1b\[[0-9;]*m", "", t).split("\n") if not l.startswith("Total time")]   # noqa: E731
            if strip(open(f"{out}/demo_run/demo_output_ansi.txt").read()) == strip(open(f"{ER}/figures/demo_run/demo_output_ansi.txt").read()):
                res = "same output, line for line (only the 'Total time' line differs)"
        print(f"  {name:22s} {src:46s} {res}")
    print(f"\n  Folder: {out}")
    if "--open" in sys.argv:
        subprocess.run(f'explorer.exe "$(wslpath -w "{out}")"', shell=True)


if __name__ == "__main__":
    job(*sys.argv[2:5]) if sys.argv[1:2] == ["job"] else main()
