"""Tier 1 (../TIER1_PLAN.md): shared paths, job lists, manifest check, bootstrap helpers and the record times (C5).
The validated modules of CCMF are imported unchanged from method_dev_2026-10-28/code."""
import collections as C, hashlib, math, os, sys
import numpy as np
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, ".."))
MD = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/method_dev_2026-10-28")
sys.path.insert(0, f"{MD}/code")
import md, md2, md3, md4, md5, md6, fv4, fv5, fsens                    # noqa: E402,F401  (md5 installs the vouch model)

MANIFEST = f"{ROOT}/MANIFEST_TIER1_FREEZE.md5"
OUT = f"{ROOT}/out"
BOOT_SEED, B, TOL, PROCS = 20261122, 10_000, 1e-12, 7
COMP, NM = fsens.COMP, fsens.NM
ATT, NATT = md.ATT, fv4.NATT
CONDS = ATT + NATT
FAMS = fsens.FAMS
CELLS22 = fsens.CELLS22
FROZEN = fsens.FROZEN
WIN = md.WINDOW                                                          # 8 s: a record is decided by t0 + 8 s


def jobs_full():
    """(part, cfg, seed, run dir, observer table) of every network of validations 4 and 5 (1,670, as fsens.jobs)."""
    J = [(p, c, n, rd, tab) for c, n, rd, tab, p in fv4.jobs()] + [(p, c, n, rd, tab) for c, n, rd, tab, p in fv5.jobs()]
    assert len(J) == 1670 and [(p, c, n) for p, c, n, _, _ in J] == fsens.jobs()
    return J


def jobs_e1():
    return [(p, c, n, rd, tab) for c, n, rd, tab, p in md.jobs("E1")]


def jobs_dev(per_cond=3):
    """development networks of validation 2 (seeds 351-450; development data for v4) used by the code test only."""
    import fv2
    J = [(p, c, n, rd, tab) for c, n, rd, tab, p in fv2.jobs()]
    by = C.defaultdict(list)
    for j in J:
        by[j[1]].append(j)
    return [j for c in sorted(by) for j in sorted(by[c], key=lambda t: t[2])[:per_cond]]


def check_manifest():
    bad, n = [], 0
    for line in open(MANIFEST):
        h, p = line.rstrip("\n").split("  ", 1); n += 1
        if hashlib.md5(open(p, "rb").read()).hexdigest() != h:
            bad.append(p)
    assert not bad, ("manifest mismatch", bad[:5])
    return n


def record_times(net, z, tab):
    """t0 of every extracted row and of every stored corroboration record, read from the observer table in the order the
    extraction read it (md.extract_one skips OTHER-UP rows; md4.extract_sp_one keeps MATCH and OTHER-UP records).
    Check C5: observer, candidate, source, packet and upstream node agree in every row and record."""
    tr, te, K, E = [], [], [], []
    for r in md.diag.read_rows(tab):
        o, x, s, p, u, out, t0 = int(r["o"]), int(r["x"]), int(r["s"]), int(r["p"]), int(r["u"]), r["out"], float(r["t0"])
        if out in ("MATCH", "OTHER-UP"):
            te.append(t0); E.append((o, x, s, p, u, 1 if out == "MATCH" else 2))
        if out != "OTHER-UP":
            tr.append(t0); K.append((o, x, s, p, u))
    K = np.array(K, np.int64).reshape(-1, 5); E = np.array(E, np.int64).reshape(-1, 6)
    assert len(K) == len(net["y"]), ("C5 failed: row count", net["part"], net["cfg"], net["seed"])
    assert (np.array_equal(K[:, 0], net["o"]) and np.array_equal(K[:, 1], net["x"]) and np.array_equal(K[:, 2], z["s"])
            and np.array_equal(K[:, 3], z["p"]) and np.array_equal(K[:, 4], z["u"])), ("C5 failed: row keys", net["seed"])
    assert np.array_equal(E, z["ev"].astype(np.int64)), ("C5 failed: corroboration records", net["seed"])
    return np.array(tr, float), np.array(te, float)


# ------------------------------------------------------------------ pooled AUC and network-cluster bootstrap
def boot_counts(nn, rng):
    return np.array([np.bincount(rng.choice(nn, size=nn, replace=True), minlength=nn) for _ in range(B)], float)


def auc_full_and_draws(Ps, Ns, Cn):
    """pooled AUC_all of the full sample and of every bootstrap replicate (fsens.gmat; ties count one half)."""
    G = fsens.gmat(Ps, Ns); nP = np.array([len(x) for x in Ps], float); nN = np.array([len(x) for x in Ns], float)
    full = G.sum() / (nP.sum() * nN.sum())
    c4 = abs(full - md.auc(np.concatenate(Ps), np.concatenate(Ns)))
    den = (Cn @ nP) * (Cn @ nN); assert (den > 0).all()
    return full, ((Cn @ G) * Cn).sum(1) / den, c4


def ci(d):
    return [float(np.percentile(d, 2.5)), float(np.percentile(d, 97.5))]


def wilson(k, n, z=1.959963984540054):
    if n == 0:
        return [float("nan"), float("nan")]
    p = k / n; d = 1 + z * z / n; c = p + z * z / (2 * n); h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return [(c - h) / d, (c + h) / d]


def set_frozen():
    """the frozen v4 constants (as fsens.set_config of the frozen configuration)."""
    md2.SHRINK_W = FROZEN["SHRINK_W"]; md2.ZREF.update({m: tuple(v) for m, v in FROZEN["ZREF"].items()}); md5.CUT = FROZEN["cut"]
