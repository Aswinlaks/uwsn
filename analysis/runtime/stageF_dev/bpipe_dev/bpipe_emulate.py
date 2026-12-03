#!/usr/bin/env python3
"""DEVELOPMENT-ONLY / B-PIPE OFFLINE EMULATOR - NOT FINAL EVIDENCE.
Offline opportunity construction for two observer-local evidence definitions (approved 2026-10-14):
  O1    - the frozen observer (analysis/stageE/e1/observer.py observe(), l.59-128), re-implemented with ONE change:
          the causal outcome rule (X's first decoded copy among copies observed at or before t0 + 8 s; no lower bound).
  BPIPE - our adapted per-hop pipe-geometry baseline: O1 without the Aqua-Sim alpha <= 1.5 eligibility test and
          without the HH-VBF hold-time ranking (rank, n_elig, k2 empty). Not a published method. The O1-vs-BPIPE
          comparison tests the two removed rules JOINTLY, never individually.
Inputs: observer.load_inputs only (O's own [RXHDR] decodes, own trace 't' records, own mobility). Never imports truth.py.
usage: bpipe_emulate.py <O1|BPIPE> <population> <run> <outroot>"""
import bisect, csv, math, os, sys, collections as C
from bpipe_common import *
import observer
from observer import load_inputs, fmt, COLS
from geom import (R, W, PRIO, SINK, TGT, EPS, STALE, WINDOW, unwrap, res6, dist, projection, alpha_aquasim,
                  hold_paper, age_bin, rank_bin)

BCOLS = COLS + ["alpha", "o1_eligible"]


def causal_first(copies, t0):
    """Causal outcome rule: the first (log-order) copy observed at or before t0 + WINDOW; earlier copies count."""
    for c in copies:
        if c[0] <= t0 + WINDOW:
            return c
    return None


def observe_mode(o, dec, own, mob, mode):
    """Mirror of observer.observe (frozen l.59-128). Differences: (i) causal outcome rule, both modes;
    (ii) mode BPIPE drops the alpha test and the ranking. Everything else is verbatim."""
    assert mode in ("O1", "BPIPE")
    st = C.Counter()
    rxby = C.defaultdict(list)
    events = []
    for (t, tx, s, p, f, d, tgt) in dec:
        rxby[(s, p)].append((t, tx, f, d))
        events.append((t, 1, tx, s, p, t, f, tgt))
    dec_times = sorted(e[0] for e in dec)
    for (t0, s, p, f) in own:
        events.append((t0 - res6(t0), 0, o, s, p, t0, f, TGT))
        lo = bisect.bisect_left(dec_times, t0 - res6(t0))
        hi = bisect.bisect_right(dec_times, t0 + res6(t0))
        st["tie_window_decodes"] += hi - lo
    events.sort(key=lambda e: (e[0], e[1], e[2], e[3], e[4]))

    table = {}
    pending, cur_key = [], None
    opps = []
    for key, kind, u, s, p, t0, fu, tgt in events:
        if key != cur_key:
            for (y, ty, fy) in pending:
                prev = table.get(y)
                table[y] = (ty, fy, prev[0] if prev else None, prev[1] if prev else None)
            pending, cur_key = [], key
        sec = int(math.floor(t0))
        po = mob.get(sec)
        if po is None:
            st["no_own_position"] += 1
        else:
            cand = []
            for x, (lt, lf, pt, pf) in table.items():
                if x in (o, u, SINK, s) or t0 - lt > STALE:
                    continue
                if dist(lf, fu) > R or projection(lf, fu, tgt) > W:          # range + per-hop pipe (both modes)
                    continue
                a = alpha_aquasim(lf, fu, fu, tgt)
                if mode == "O1" and a > PRIO:                                  # alpha test (O1 only)
                    continue
                cand.append((x, lf, lt, a))
            if mode == "O1":
                elig = sorted((hold_paper(lf, fu, tgt), x, lf, lt, a) for (x, lf, lt, a) in cand)   # frozen rank
                ranked = [(rank, x, lf, lt, a) for rank, (hp, x, lf, lt, a) in enumerate(elig, 1)]
            else:
                ranked = [(None, x, lf, lt, a) for (x, lf, lt, a) in sorted(cand, key=lambda c: c[0])]  # C1: by X
            for rank, x, lf, lt, a in ranked:
                if dist(po, lf) > R:                                           # hearing filter
                    continue
                heard = [(tr, fx, dx) for (tr, tx, fx, dx) in rxby[(s, p)] if tx == x]
                first = causal_first(heard, t0)
                if first is not None:
                    tr, fx, dx = first
                    rec = tuple(fx[i] - unwrap(dx[i]) for i in range(3))
                    out = "MATCH" if dist(rec, fu) <= EPS else "OTHER-UP"
                    ts = tr
                else:
                    tr, rec, out = None, None, "SILENT"
                    ts = t0 + WINDOW
                    st["heard_only_after_window"] += int(bool(heard))
                age = t0 - lt
                op = {"o": o, "x": x, "u": u, "s": s, "p": p, "t0": t0, "own": int(kind == 0),
                      "rank": rank, "n_elig": len(ranked) if mode == "O1" else None, "age": age,
                      "k1": int(kind == 0), "k2": rank_bin(rank) if mode == "O1" else None, "k3": age_bin(age),
                      "out": out, "resp_t": tr, "ts": ts, "rec": rec, "fu": fu, "xpos": lf,
                      "alpha": a, "o1_eligible": int(a <= PRIO)}
                opps.append(op)
        if kind == 1:
            pending.append((u, t0, fu))
    return opps, st


def write(rundir_, run, mode, path):
    dec, own, mob = load_inputs(rundir_, run)
    nodes = sorted(set(dec) | set(own))
    cols = COLS if mode == "O1" else BCOLS
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tot = C.Counter()
    with open(path, "x", newline="") as fh:                     # observer.main() write logic; refuse to overwrite
        w = csv.writer(fh)
        w.writerow(["run"] + cols)
        for o in nodes:
            opps, st = observe_mode(o, dec.get(o, []), own.get(o, []), mob.get(o, {}), mode)
            tot.update(st)
            for op in opps:
                tot["out_" + op["out"]] += 1
                w.writerow([run] + [fmt(op[c]) for c in cols])
    return tot


if __name__ == "__main__":
    mode, pop, run, root = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
    require(mode in ("O1", "BPIPE") and pop in POPS and run in POPS[pop][1], "arguments")
    check_frozen()
    path = out_path(os.path.abspath(root), mode, pop, run)
    require(not os.path.exists(path), f"{path} exists (refusing to overwrite)")
    tot = write(rundir(pop, run), run, mode, path)
    require("truth" not in sys.modules, "truth.py was imported")
    check_frozen()
    print(mode, pop, run, dict(sorted(tot.items())), "truth imported:", "truth" in sys.modules)
