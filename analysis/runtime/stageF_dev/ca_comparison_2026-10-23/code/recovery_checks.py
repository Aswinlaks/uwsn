#!/usr/bin/env python3
"""Recovery Amendment 2 checks (rules fixed in AMENDMENT_2_APPROVAL.md before any recovery run). Mechanical only: byte /
line prefix comparison, file presence, meta configuration fields and median sensor speed. No outcome field is read.
Commands: replay | batch"""
import csv, hashlib, json, math, os, re, statistics as st, subprocess, sys
W = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/ca_comparison_2026-10-23"); S = f"{W}/sims"; I = f"{W}/sims_interrupted"
PV = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/prospective_validation_2026-10-23")
INTERRUPTED = [("CL03", 276), ("S75", 276), ("S30", 276), ("ENV", 276), ("CL03", 277), ("S75", 277)]
MASK = re.compile(rb"token=\S+ ts=\S+ range=\S+")
CFG = {"CL03": ("0", "0", "0", "0"), "S75": ("0.2", "0.75", "0", "20"), "S30": ("0.2", "0.3", "0", "20"), "ENV": ("0.2", "0.75", "1", "20")}


def md5(p):
    h = hashlib.md5()
    with open(p, "rb") as fh:
        for b in iter(lambda: fh.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def replay():
    out = {}; ok_all = True
    for c, n in INTERRUPTED:
        for f in ("stderr.log", "stdout.log", f"v1_{n}.tr", f"v1_{n}_energy.csv", f"v1_{n}_mobility.csv"):
            a = open(f"{I}/{c}/run_{n}/{f}", "rb").read(); b = open(f"{S}/{c}/run_{n}/{f}", "rb").read()
            raw = b.startswith(a); rec = {"partial_bytes": len(a), "recovered_bytes": len(b), "raw_prefix": raw}
            ok = raw
            if not raw and f.endswith(".tr"):
                cut = a.rfind(b"\n") + 1; pl = a[:cut].split(b"\n")[:-1]; bl = b.split(b"\n")[:len(pl)]
                masked = len(bl) == len(pl) and all(MASK.sub(b"token=X ts=X range=X", x) == MASK.sub(b"token=X ts=X range=X", y) for x, y in zip(pl, bl))
                rec.update({"masked_complete_lines_identical": masked, "complete_lines": len(pl), "excluded_tail_bytes": len(a) - cut})
                ok = masked
            rec["pass"] = ok; ok_all &= ok
            out[f"{c}/run_{n}/{f}"] = rec
    out["REPLAY_IDENTITY_PASS"] = bool(ok_all)
    json.dump(out, open(f"{W}/recovery_replay_identity.json", "x"), indent=1)
    print(json.dumps(out, indent=1))


def batch():
    res = {}
    status = {}
    for log in (f"{S}/runs.log", f"{S}/runs_recovery.log"):
        for l in open(log):
            if l.strip():
                p, e = l.split(); m = re.search(r"/(CL03|S75|S30|ENV)/run_(\d+)$", p)
                status.setdefault((m[1], int(m[2])), []).append(e)
    planned = {(c, n) for c in CFG for n in range(241, 281)}
    res["pairs_logged"] = len(status); res["every_pair_exactly_once_exit0"] = (set(status) == planned and all(v == ["exit=0"] for v in status.values()))
    bad_files, bad_cfg, speeds = [], [], []
    for c, n in sorted(planned):
        d = f"{S}/{c}/run_{n}"
        want = {"stderr.log", "stdout.log", f"v1_{n}.tr", f"v1_{n}_energy.csv", f"v1_{n}_mobility.csv", f"v1_{n}_meta.csv", f"v1_{n}_trust.csv", f"v1_{n}_observed.csv"}
        if not os.path.isdir(d) or set(os.listdir(d)) != want:
            bad_files.append(f"{c}/{n}"); continue
        rows = list(csv.reader(open(f"{d}/v1_{n}_meta.csv"))); m = dict(zip(rows[0], rows[1]))
        af, dp, mode, nm = CFG[c]
        ok = (m["run"] == str(n) and m["attacker_fraction"] == af and m["drop_probability"] == dp and m["attack_mode"] == mode
              and m["num_malicious"] == nm and m["routing"].endswith("AquaSimTrustQVBF") and m["hop_by_hop"] == "1"
              and m["priority_scale"] == "0" and m["observed_trust_weight"] == "0" and m["propagation"].endswith("RangePropagation"))
        sp = [math.sqrt(float(r["vx"]) ** 2 + float(r["vy"]) ** 2 + float(r["vz"]) ** 2) for r in csv.DictReader(open(f"{d}/v1_{n}_mobility.csv")) if r["node_id"] != "0"]
        med = st.median(sp); speeds.append(med); ok &= abs(med - 0.3) <= 1e-6
        if not ok:
            bad_cfg.append(f"{c}/{n}")
    res.update({"runs_with_incomplete_file_set": bad_files, "configuration_mismatches": bad_cfg, "max_abs_speed_dev": max(abs(s - 0.3) for s in speeds)})
    res["partial_dirs_absent_from_evaluator_paths"] = all(not os.path.exists(f"{S}/{c}/run_{n}") or set(os.listdir(f"{S}/{c}/run_{n}")) >= {f"v1_{n}_meta.csv"} for c, n in INTERRUPTED)
    res["interrupted_hashes_still_OK"] = subprocess.run(["md5sum", "-c", "--quiet", f"{W}/recovery_partial_outputs.md5"], cwd=I, capture_output=True).returncode == 0
    frozen = {f"{W}/code/cv.py": "c525c3db", f"{W}/frozen/CA_THRESHOLDS.json": "7af38157", f"{PV}/out/TRAINING_MODELS.json": "a590e609",
              f"{PV}/out/FROZEN_MODEL.json": "0c72bb80", f"{W}/PLAN_FINAL.md": "aa861eec", f"{W}/AMENDMENT_1.md": "d6994050",
              f"{W}/GATE_RECORD.md": "cbadf4a5", f"{W}/STUDY_STOPPED.md": "0330353f", f"{W}/RECOVERY_AMENDMENT_2_PROPOSED.md": "aafa7e94"}
    res["frozen_artifacts_unchanged"] = {os.path.basename(p): md5(p)[:8] == h for p, h in frozen.items()}
    res["gate_results_unchanged"] = subprocess.run(f"grep -E 'validation/(validation_results|gate_results)\\.json' {W}/MANIFEST.md5 | md5sum -c --quiet",
                                                   shell=True, cwd=W, capture_output=True).returncode == 0
    res["prospective_frozen_code_unchanged"] = subprocess.run(f"grep -E 'frozen/' {PV}/MANIFEST.md5 | md5sum -c --quiet", shell=True, cwd=PV, capture_output=True).returncode == 0
    res["BATCH_PASS"] = bool(res["every_pair_exactly_once_exit0"] and not bad_files and not bad_cfg and res["partial_dirs_absent_from_evaluator_paths"]
                             and res["interrupted_hashes_still_OK"] and all(res["frozen_artifacts_unchanged"].values()) and res["gate_results_unchanged"]
                             and res["prospective_frozen_code_unchanged"])
    json.dump(res, open(f"{W}/recovery_batch_check.json", "x"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    {"replay": replay, "batch": batch}[sys.argv[1]]()
