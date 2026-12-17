#!/usr/bin/env python3
"""Tier 5 DEVELOPMENT networks (seeds 3741-3800, PHASE3_SEED_REGISTRY_TIER5_ADDENDUM.md) with simcopy5, through Tier 4's
per-network pipeline (simulate -> K1 -> counts -> frozen O1 emulator -> frozen extraction -> compression).
Commands:
  determinism   simcopy5 with default options reproduces simcopy3 byte for byte (dev seed 3741, S75; and AttackMode 3)
  run <cond> <first> <last>
Conditions: OO75 (on-off, p 0.75, period 600 s, duty 0.5), OO75_P300 (period 300 s), CLU75, S75."""
import gzip, hashlib, json, os, re, shutil, subprocess, sys, time
from multiprocessing import Pool
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); T5 = os.path.abspath(os.path.join(HERE, ".."))
T4C = os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier4_2026-11-23/code"); sys.path.insert(0, T4C)
import ft4_val as T4V                                                              # noqa: E402  (frozen; read only)
from ft4_val import F2, F2V, md, md4                                               # noqa: E402

RUN5, RUN3 = f"{HERE}/runargs_sc5.sh", F2.RUN
DEV = f"{T5}/dev"; SIMS, OPPS, EXTD, PART = f"{DEV}/sims", f"{DEV}/opps", f"{DEV}/ext", "T5D"
A75 = " --attackerFraction=0.2 --dropProbability=0.75"
OPT = {"OO75": A75 + " --ns3::AquaSimTrustQVBF::AttackMode=4", "OO75_P300": A75 + " --ns3::AquaSimTrustQVBF::AttackMode=4 --ns3::AquaSimTrustQVBF::OnOffPeriod=300",
       "CLU75": A75 + " --insiderPlacement=clustered", "S75": A75}
DEV_SEEDS = range(3741, 3801)


def run_one(job):
    c, n, rd, tab, part = job
    assert n in DEV_SEEDS
    if os.path.exists(f"{rd}/DONE"):
        return c, n, "done"
    if not (os.path.exists(f"{rd}/stderr.log") and F2V.complete(rd, n) == []):
        if os.path.exists(rd):
            shutil.rmtree(rd)
        r = subprocess.run(f"{RUN5} {rd} --run={n} --routing=trustq --priorityScale=0{OPT[c]}", shell=True,
                           capture_output=True, text=True).stdout.strip()
        if not r.endswith("exit=0"):
            return c, n, f"simulation failed: {r}"
        bad = F2V.complete(rd, n)
        if bad:
            return c, n, f"incomplete: {bad}"
    json.dump(F2V.counts(rd), open(f"{rd}/counts.json", "w"))
    if os.path.exists(tab):
        os.remove(tab)
    F2._emu((c, n, rd, tab, part))
    F2V.EXTD = EXTD; md.EXT = f"{EXTD}/ext"; md4.SP = f"{EXTD}/ext_sp"
    F2V._ext(job)
    F2V.compress(rd); T4V.drop_mobility(rd, n); T4V.gzip_table(tab)
    open(f"{rd}/DONE", "w").write(time.strftime("%Y-%m-%dT%H:%M:%S") + "\n")
    return c, n, "ok"


def run(c, first, last):
    for d in (SIMS, OPPS, f"{EXTD}/ext", f"{EXTD}/ext_sp", f"{EXTD}/ext_dt"):
        os.makedirs(d, exist_ok=True)
    J = [(c, n, f"{SIMS}/{c}/run_{n}", f"{OPPS}/O1_{c}_run_{n}.csv", PART) for n in range(first, last + 1)]
    t0 = time.time()
    with Pool(6, initializer=F2V._init_run) as pool:
        R = pool.map(run_one, J, chunksize=1)
    bad = [r for r in R if r[2] not in ("ok", "done")]
    print(c, len(R), "networks", f"{time.time() - t0:.0f} s", "problems:", bad)


MASK = re.compile(rb"token=\d+ ts=\d+ range=\d+")


def _md5(p, mask=False):
    op = gzip.open if p.endswith(".gz") else open
    with op(p, "rb") as f:
        b = f.read()
    return hashlib.md5(MASK.sub(b"token=X ts=X range=X", b) if mask else b).hexdigest()


def determinism():
    """the same dev seed with simcopy3 and simcopy5 (default options; and AttackMode 3): every output file identical
    (.tr compared with the 3 never-set VBHeader fields masked, as in Tier 2's check)."""
    n = 3741
    for c, opt in (("S75", A75), ("CAD75", A75 + " --ns3::AquaSimTrustQVBF::AttackMode=3")):
        a, b = f"{DEV}/determinism/sc3/{c}/run_{n}", f"{DEV}/determinism/sc5/{c}/run_{n}"
        for run_sh, d in ((RUN3, a), (RUN5, b)):
            if not os.path.exists(f"{d}/stderr.log"):
                print(subprocess.run(f"{run_sh} {d} --run={n} --routing=trustq --priorityScale=0{opt}", shell=True,
                                     capture_output=True, text=True).stdout.strip())
        fa, fb = sorted(os.listdir(a)), sorted(os.listdir(b))
        diff = [f for f in fa if _md5(f"{a}/{f}", f.endswith(".tr")) != _md5(f"{b}/{f}", f.endswith(".tr"))]
        raw = [f for f in fa if f.endswith(".tr") and _md5(f"{a}/{f}") != _md5(f"{b}/{f}")]
        print(f"determinism {c} {n}: files {fa == fb} ({len(fa)}), differing: {diff or 'none'}; .tr unmasked differs: {bool(raw)}")


if __name__ == "__main__":
    if sys.argv[1] == "determinism":
        determinism()
    else:
        run(sys.argv[2], int(sys.argv[3]), int(sys.argv[4]))
