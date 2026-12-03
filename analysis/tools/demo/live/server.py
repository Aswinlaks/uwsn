#!/usr/bin/env python3
"""Live dashboard of the G103 project (CCMF), shown inside VS Code.

A small web server for this machine only (127.0.0.1). It
  - reads and writes live/parameters.ini, the values of the next run (edit the file in VS Code or use the form);
  - starts the one-command pipeline (../run_pipeline.sh) with those values and streams its terminal output;
  - when a run ends, prepares the network animation of its first network (anim_export.py);
  - serves every stored run (results/<run>/: results.json, scores.json, summary.txt, figures/, anim.json) and the
    locked validated results (validated.py, each file checked against its outputs manifest) to the page in web/.
Open the page inside VS Code with the built-in Simple Browser (see HOW_TO_RUN.md, section 0).

  ./start_dashboard.sh                 (VS Code task "UASN 0"), then http://localhost:8765"""
import configparser, glob, gzip, http.server, json, math, mimetypes, os, re, shutil, signal, subprocess, sys, threading, time
import urllib.parse

HERE = os.path.dirname(os.path.abspath(__file__)); DEMO = os.path.dirname(HERE)
RESULTS, WEB, PARAMS = f"{DEMO}/results", f"{HERE}/web", f"{HERE}/parameters.ini"
FR = os.path.dirname(DEMO); SIMLIVE = f"{FR}/simlive"
PORT = int(os.environ.get("UASN_PORT", "8765"))
MIN_FREE_GB = 15.0                                   # project rule: keep at least 15 GB free on C:

# (key, section, type, default, range or choices, explanation)
SPEC = [
    ("nodes", "network", int, 100, (30, 250), "Number of nodes including the sink (the volume stays 3 km x 3 km x 2.5 km)"),
    ("speed", "network", float, 0.3, (0.05, 2.0), "Median drift speed of the nodes, m/s"),
    ("noise", "network", str, "off", ("off", "on"), "Noisy channel: 7% extra missed and corrupted receptions"),
    ("sources", "traffic", int, 10, (1, 40), "Source nodes that send data packets to the sink"),
    ("packet_rate", "traffic", float, 0.033, (0.01, 0.1), "Packets per second sent by each source (0.033 = about one every 30 s)"),
    ("attackers", "attack", float, 20, (0, 60), "Malicious insiders, % of the non-sink nodes"),
    ("drop", "attack", float, 0.75, (0, 1), "Probability that an insider drops a packet it should forward"),
    ("mode", "attack", str, "plain", ("plain", "adaptive"), "plain, or adaptive: drops only while it has fewer neighbours than usual"),
    ("liars", "attack", str, "none", ("none", "worst", "camo", "vouch"), "What the insiders report when they act as observers"),
    ("threshold", "detection", str, "frozen", None, "CCMF flag threshold: frozen (set once on clean networks) or a number"),
    ("networks", "run", int, 12, (2, 48), "Networks simulated per run (12 take about a minute); with a varied setting, per value"),
    ("vary", "sweep", str, "none", ("none", "nodes", "speed", "sources", "packet_rate", "attackers", "drop"),
     "none, or the one setting to vary: the run repeats with each value below on the same networks (seeds), "
     "and every graph is drawn against that setting"),
    ("values", "sweep", str, "", None, "The values of the varied setting, separated by commas (2 to 6 values), e.g. 60, 100, 140"),
]
SWEEP_PIPE = {"nodes": "nodes", "speed": "speed", "sources": "sources", "packet_rate": "rate", "attackers": "attackers", "drop": "drop"}
MAX_VALUES, MAX_SWEEP_NETWORKS = 6, 96               # a varied run: at most 6 values and 96 networks in all (about 6 min)
HEADER = """; G103 CCMF live demonstration: the values of the next simulation run.
; Change a value here and save (Ctrl+S): the dashboard shows the new values at once, and starts a new run by itself when
; "Run automatically when parameters.ini is saved" is ticked (otherwise press "Run simulation" there).
; Every number, graph and the network animation of that run come from the new simulations.
"""
SECTIONS = {"network": "the network", "traffic": "the traffic (packet count = sources x packet_rate x 2898 s)",
            "attack": "the attack", "detection": "the detection", "run": "the run",
            "sweep": "vary one setting (vary = none: one setting only; otherwise the value above is replaced by each value below)"}

LOCK = threading.Lock()
STATE = {"autorun": False, "params_mtime": 0.0, "params_version": 0, "pending": False, "last_change": 0.0}
JOB = {"id": 0, "state": "idle", "lines": [], "started": None, "ended": None, "exit": None, "run": None, "stage": 0,
       "stage_text": "", "sim_done": 0, "sim_total": 0, "params": None, "error": None, "proc": None}
ANIM = {}                                            # run name -> "preparing" | "failed: ..." while anim.json is made
VALID = {"data": None, "files": {}}


# ------------------------------------------------------------------ parameters
def read_params():
    """values of parameters.ini (defaults for anything missing) and the list of problems found."""
    cp = configparser.ConfigParser(inline_comment_prefixes=(";", "#"), comment_prefixes=(";", "#"))
    vals, errs = {}, []
    try:
        cp.read(PARAMS)
    except configparser.Error as e:
        errs.append(f"parameters.ini cannot be read: {e}".splitlines()[0])
    for key, sec, typ, dflt, rng, _ in SPEC:
        raw = cp.get(sec, key, fallback=None) if cp.has_section(sec) else None
        vals[key], err = check_value(key, raw, typ, dflt, rng)
        if err:
            errs.append(err)
    if not errs:
        errs += cross_check(vals)
    return vals, errs


def check_value(key, raw, typ, dflt, rng):
    if raw is None or str(raw).strip() == "":
        return dflt, None
    raw = str(raw).strip()
    if key == "values":                                   # checked with the varied setting (cross_check)
        return raw, None
    if key == "threshold":
        if raw.lower() == "frozen":
            return "frozen", None
        try:
            v = float(raw); assert math.isfinite(v)
            return v, None
        except (ValueError, AssertionError):
            return dflt, f"threshold: 'frozen' or a number, not '{raw}'"
    if typ is str:
        return (raw.lower(), None) if raw.lower() in rng else (dflt, f"{key}: one of {', '.join(rng)}, not '{raw}'")
    try:
        v = typ(float(raw)) if typ is int and float(raw).is_integer() else typ(raw)
    except ValueError:
        return dflt, f"{key}: a number is needed, not '{raw}'"
    if not (rng[0] <= v <= rng[1]):
        return dflt, f"{key}: {raw} is outside {rng[0]:g}-{rng[1]:g}"
    return v, None


def validate(p):
    """the same checks for values sent by the page; returns (clean values, problems)."""
    vals, errs = {}, []
    for key, sec, typ, dflt, rng, _ in SPEC:
        vals[key], e = check_value(key, p.get(key), typ, dflt, rng)
        if e:
            errs.append(e)
    if not errs:
        errs += cross_check(vals)
    return vals, errs


def sweep_list(vals):
    """the values of the varied setting (distinct, ascending), or None when nothing is varied; and the problem, if any."""
    key = vals.get("vary", "none")
    if key == "none":
        return None, None
    typ, rng = next((t, r) for k, _, t, _, r, _ in SPEC if k == key)
    out = []
    for x in (y.strip() for y in str(vals.get("values", "")).split(",")):
        if not x:
            continue
        v, e = check_value(key, x, typ, None, rng)
        if e:
            return None, f"values: {e}"
        out.append(v)
    out = sorted(set(out))
    if not 2 <= len(out) <= MAX_VALUES:
        return None, f"values: give 2 to {MAX_VALUES} different values of {key}, separated by commas (e.g. 60, 100, 140 for nodes)"
    if len(out) * vals["networks"] > MAX_SWEEP_NETWORKS:
        return None, (f"values: {len(out)} values x {vals['networks']} networks = {len(out) * vals['networks']} networks; "
                      f"a live run takes at most {MAX_SWEEP_NETWORKS} (fewer values or fewer networks)")
    return out, None


def cross_check(vals):
    """checks that involve more than one value; the varied values are written back in a clean form."""
    errs = []
    sw, e = sweep_list(vals)
    if e:
        return [e]
    if sw:
        vals["values"] = ", ".join(f"{v:g}" if isinstance(v, float) else str(v) for v in sw)
    nodes = sw if vals["vary"] == "nodes" else [vals["nodes"]]
    sources = sw if vals["vary"] == "sources" else [vals["sources"]]
    if max(sources) >= min(nodes):
        errs.append("sources: must be fewer than the nodes" + (" (for every value varied)" if sw else ""))
    return errs


def needs_simlive(vals):
    """more traffic than the standard needs the demonstration simulator copy (../simlive)."""
    sw, _ = sweep_list(vals)
    src = sw if sw and vals["vary"] == "sources" else [vals["sources"]]
    rate = sw if sw and vals["vary"] == "packet_rate" else [vals["packet_rate"]]
    return any(x != 10 for x in src) or any(abs(x - 0.033) > 1e-12 for x in rate)


def write_params(vals):
    lines = [HEADER.rstrip("\n")]
    for sec in ("network", "traffic", "attack", "detection", "run", "sweep"):
        lines.append(f"\n; {SECTIONS[sec][0].upper()}{SECTIONS[sec][1:]}\n[{sec}]")
        for key, s, typ, dflt, rng, txt in SPEC:
            if s != sec:
                continue
            v = vals[key]; v = f"{v:g}" if isinstance(v, float) else str(v)
            extra = f" ({' | '.join(rng)})" if typ is str and rng else (f" ({rng[0]:g}-{rng[1]:g}; default {dflt:g})" if rng else "")
            lines.append(f"{key:<12s}= {v:<10s} ; {txt}{extra}")   # a space before ';': else it is read as part of the value
    tmp = PARAMS + ".part"
    with open(tmp, "w") as f:
        f.write("\n".join(lines) + "\n")
    with LOCK:                                            # the watcher compares under the same lock: no double run
        os.replace(tmp, PARAMS)
        STATE["params_mtime"] = os.path.getmtime(PARAMS); STATE["params_version"] += 1


def pipeline_args(v):
    a = ["--nodes", str(v["nodes"]), "--attackers", f"{v['attackers']:g}", "--drop", f"{v['drop']:g}", "--speed", f"{v['speed']:g}",
         "--attack", v["mode"], "--noise", v["noise"], "--liars", v["liars"], "--networks", str(v["networks"]), "--video", "none"]
    if v["sources"] != 10:
        a += ["--sources", str(v["sources"])]
    if abs(v["packet_rate"] - 0.033) > 1e-12:
        a += ["--rate", f"{v['packet_rate']:g}"]
    sw, _ = sweep_list(v)
    if sw:
        a += ["--sweep", f"{SWEEP_PIPE[v['vary']]}=" + ",".join(f"{x:g}" if isinstance(x, float) else str(x) for x in sw)]
    return a


def packets_estimate(v):
    """packets a run sends: each source sends at floor(rate x 640) bit/s with 80-byte packets from 2 s to 2900 s."""
    bps = math.floor(v["packet_rate"] * 80 * 8)
    return 0 if bps <= 0 else int(v["sources"] * (2898.0 // (640.0 / bps)))


# ------------------------------------------------------------------ disk
def free_gb():
    st = os.statvfs("/mnt/c") if os.path.isdir("/mnt/c") else os.statvfs(os.path.expanduser("~"))
    return st.f_bavail * st.f_frsize / 2**30


def need_gb(v):
    sw, _ = sweep_list(v)
    nodes = (sw if v["vary"] == "nodes" else [v["nodes"]] * len(sw)) if sw else [v["nodes"]]
    return sum(v["networks"] * 0.09 * n / 100 for n in nodes)


# ------------------------------------------------------------------ jobs
STAGE = re.compile(r"\[(\d)/5\]")
SIMPROG = re.compile(r"(\d+) of (\d+) networks simulated")
ANSI = re.compile(r"\x1b\[[0-9;]*m")


def add_line(line):
    plain = ANSI.sub("", line)
    with LOCK:
        L = JOB["lines"]
        if SIMPROG.search(plain) and L and SIMPROG.search(ANSI.sub("", L[-1])):
            L[-1] = line                                  # the simulation counter overwrites itself, as on a terminal
        else:
            L.append(line)
        m = STAGE.search(plain)
        if m:
            JOB["stage"] = int(m.group(1)); JOB["stage_text"] = plain.strip()
        m = SIMPROG.search(plain)
        if m:
            JOB["sim_done"], JOB["sim_total"] = int(m.group(1)), int(m.group(2))
        m = re.search(r"results -> (\S+)", plain)
        if m and JOB["run"] is None:
            JOB["run"] = os.path.basename(m.group(1).rstrip("/"))


def start_job(vals):
    with LOCK:
        if JOB["state"] == "running":
            return "a run is already in progress"
    f, need = free_gb(), need_gb(vals)
    if f < MIN_FREE_GB + need:
        return f"only {f:.0f} GB free on C:; a run needs about {need:.1f} GB and {MIN_FREE_GB:.0f} GB must stay free"
    if needs_simlive(vals) and not os.path.exists(f"{SIMLIVE}/runargs_live.sh"):
        return "sources and packet_rate need the demonstration simulator copy, which is not built yet"
    args = [f"{DEMO}/run_pipeline.sh"] + pipeline_args(vals)
    with LOCK:
        JOB.update({"id": JOB["id"] + 1, "state": "running", "lines": [], "started": time.time(), "ended": None, "exit": None,
                    "run": None, "stage": 0, "stage_text": "starting", "sim_done": 0, "sim_total": 0, "params": dict(vals),
                    "error": None})
        STATE["pending"] = False
    add_line("$ ./run_pipeline.sh " + " ".join(args[1:]))
    env = {**os.environ, "PYTHONUNBUFFERED": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    p = subprocess.Popen(args, cwd=DEMO, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1, env=env,
                         start_new_session=True)
    with LOCK:
        JOB["proc"] = p
    threading.Thread(target=watch_job, args=(p, JOB["id"]), daemon=True).start()
    return None


def watch_job(p, jid):
    for line in p.stdout:
        add_line(line.rstrip("\n"))
    rc = p.wait()
    with LOCK:
        if JOB["id"] != jid:
            return
        JOB["exit"] = rc; run = JOB["run"]; stopped = JOB["state"] == "stopping"
    if rc == 0 and run:
        add_line(""); add_line("\x1b[1m[6/6] Preparing the network animation of the first network ...\x1b[0m")
        with LOCK:
            JOB["stage"] = 6; JOB["stage_text"] = "[6/6] Preparing the network animation"
        ok, msg = make_anim(run)
        add_line(("      " + msg) if ok else f"\x1b[31m      animation not prepared: {msg}\x1b[0m")
        add_line(f"\x1b[1mDone.\x1b[0m The dashboard now shows run {run}.")
    elif stopped:
        add_line("\x1b[33mStopped by the user.\x1b[0m")
    else:
        add_line(f"\x1b[31mThe pipeline ended with exit code {rc}; see the lines above.\x1b[0m")
    with LOCK:
        JOB["state"] = "done" if rc == 0 else ("stopped" if stopped else "failed")
        JOB["ended"] = time.time(); JOB["proc"] = None
        pend = STATE["pending"] and STATE["autorun"]
    if pend:
        vals, errs = read_params()
        if not errs:
            err = start_job(vals)
            if err:
                add_line(f"\x1b[31mNot started: {err}\x1b[0m")


def stop_job():
    with LOCK:
        p = JOB["proc"]
        if not p or JOB["state"] != "running":
            return "no run in progress"
        JOB["state"] = "stopping"
    try:
        os.killpg(p.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    return None


def anim_key(run, k):
    return run if k == 0 else f"{run}#{k}"


def make_anim(run, k=0):
    """the animation data of a run's first network (of setting k when a setting was varied), in a child process: it
    imports the method code."""
    out = f"{RESULTS}/{run}"
    with LOCK:
        ANIM[anim_key(run, k)] = "preparing"
    try:
        r = subprocess.run([sys.executable, "-B", f"{HERE}/anim_export.py", out, str(k)], cwd=DEMO, capture_output=True, text=True,
                           timeout=900, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        ok = r.returncode == 0 and os.path.exists(f"{out}/anim.json" if k == 0 else f"{out}/anim_s{k}.json")
        msg = (r.stdout.strip().splitlines() or ["done"])[-1].strip() if ok else ((r.stderr or r.stdout).strip().splitlines() or ["error"])[-1]
    except subprocess.TimeoutExpired:
        ok, msg = False, "took longer than 15 minutes"
    with LOCK:
        ANIM[anim_key(run, k)] = "ready" if ok else f"failed: {msg}"
    return ok, msg


def watcher():
    """parameters.ini saved in VS Code -> new values shown; with automatic runs on, a run starts (or waits for the current one)."""
    while True:
        time.sleep(0.7)
        with LOCK:
            try:
                m = os.path.getmtime(PARAMS)
            except OSError:
                continue
            changed = m != STATE["params_mtime"]
            if changed:
                STATE["params_mtime"] = m; STATE["params_version"] += 1; STATE["last_change"] = time.time()
                auto = STATE["autorun"]
        if not changed or not auto:
            continue
        time.sleep(1.2)                                   # let a burst of saves settle
        vals, errs = read_params()
        if errs:
            add_line(f"\x1b[31mparameters.ini saved with a problem, no run started: {'; '.join(errs)}\x1b[0m")
            continue
        with LOCK:
            busy = JOB["state"] in ("running", "stopping")
            if busy:
                STATE["pending"] = True
        if not busy:
            err = start_job(vals)
            if err:
                add_line(f"\x1b[31mNot started: {err}\x1b[0m")


# ------------------------------------------------------------------ runs
def run_info(name):
    d = f"{RESULTS}/{name}"
    try:
        R = json.load(open(f"{d}/results.json"))
    except (OSError, ValueError):
        return None
    p = R["params"]; S = R["settings"]
    sys.path.insert(0, HERE)
    import anim_export
    st = ANIM.get(name) if ANIM.get(name) == "preparing" else anim_export.available(d)
    return {"name": name, "time": os.path.getmtime(f"{d}/results.json"), "description": S[0]["description"] if not R["sweep"]
            else f"varied {R['sweep']['param']} = {', '.join(f'{v:g}' for v in R['sweep']['values'])}",
            "liars": p["liars"], "networks": p["networks"], "seeds": [p["seeds"][0], p["seeds"][-1]], "sweep": R["sweep"],
            "anim": st, "scores": os.path.exists(f"{d}/scores.json"), "video": os.path.exists(f"{d}/simulation_video.mp4")}


def list_runs():
    out = []
    for n in os.listdir(RESULTS):
        if n.startswith("report_figures") or not os.path.exists(f"{RESULTS}/{n}/results.json"):
            continue
        i = run_info(n)
        if i:
            out.append(i)
    return sorted(out, key=lambda r: -r["time"])


def safe_run(name):
    if not name or "/" in name or name.startswith(".") or not os.path.isdir(f"{RESULTS}/{name}"):
        return None
    return f"{RESULTS}/{name}"


# ------------------------------------------------------------------ http
def finite(x):
    """NaN and infinities become null: the browser's JSON reader accepts neither."""
    if isinstance(x, float):
        return x if math.isfinite(x) else None
    if isinstance(x, dict):
        return {k: finite(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [finite(v) for v in x]
    return x


class H(http.server.BaseHTTPRequestHandler):
    server_version = "UASN-dashboard/1.0"

    def log_message(self, fmt, *a):                       # quiet: the terminal shows the server's own messages only
        pass

    def send(self, code, body, ctype="application/json", gz=False, cache=False):
        if isinstance(body, (dict, list)):
            body = json.dumps(finite(body), separators=(",", ":"), allow_nan=False).encode()
        elif isinstance(body, str):
            body = body.encode()
        if gz and len(body) > 2048 and "gzip" in self.headers.get("Accept-Encoding", ""):
            body = gzip.compress(body, 5); enc = True
        else:
            enc = False
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "max-age=3600" if cache else "no-store")
        if enc:
            self.send_header("Content-Encoding", "gzip")
        self.end_headers()
        self.wfile.write(body)

    def file(self, path, cache=True):
        ctype = mimetypes.guess_type(path)[0] or "application/octet-stream"
        if path.endswith((".txt", ".md", ".log")):
            ctype = "text/plain; charset=utf-8"
        with open(path, "rb") as f:
            self.send(200, f.read(), ctype, gz=ctype.startswith(("text", "application/json")), cache=cache)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); q = dict(urllib.parse.parse_qsl(u.query)); path = u.path
        try:
            if path in ("/", "/index.html"):
                return self.file(f"{WEB}/index.html", cache=False)
            if path.startswith("/static/"):
                f = os.path.realpath(f"{WEB}/{path[8:]}")
                if f.startswith(os.path.realpath(WEB) + "/") and os.path.isfile(f):
                    return self.file(f, cache=False)
                return self.send(404, {"error": "not found"})
            if path == "/api/spec":
                return self.send(200, [{"key": k, "section": s, "type": t.__name__, "default": d, "range": r, "help": h}
                                       for k, s, t, d, r, h in SPEC])
            if path == "/api/state":
                vals, errs = read_params()
                with LOCK:
                    job = {k: v for k, v in JOB.items() if k not in ("lines", "proc")}; job["n_lines"] = len(JOB["lines"])
                    st = {k: STATE[k] for k in ("autorun", "params_version", "pending")}
                return self.send(200, {"now": time.time(), "params": vals, "param_errors": errs, "packets": packets_estimate(vals),
                                       "need_gb": need_gb(vals), "free_gb": free_gb(), "min_free_gb": MIN_FREE_GB, **st, "job": job,
                                       "simlive": os.path.exists(f"{SIMLIVE}/runargs_live.sh")})
            if path == "/api/log":
                k = int(q.get("from", 0))
                with LOCK:
                    L = JOB["lines"]; jid = JOB["id"]
                    # the last line may have been overwritten (simulation counter): resend it
                    start = max(0, min(k, len(L)) - 1)
                    return self.send(200, {"job": jid, "from": start, "lines": L[start:], "next": len(L)})
            if path == "/api/runs":
                return self.send(200, list_runs())
            if path == "/api/run":
                d = safe_run(q.get("name"))
                if not d:
                    return self.send(404, {"error": "no such run"})
                info = run_info(os.path.basename(d))
                figs = sorted(f for f in os.listdir(f"{d}/figures") if f.endswith(".png")) if os.path.isdir(f"{d}/figures") else []
                return self.send(200, {"info": info, "results": json.load(open(f"{d}/results.json")),
                                       "summary": open(f"{d}/summary.txt").read() if os.path.exists(f"{d}/summary.txt") else "",
                                       "figures": figs, "mtime": os.path.getmtime(f"{d}/results.json")}, gz=True)
            if path == "/api/scores":
                d = safe_run(q.get("name"))
                if not d or not os.path.exists(f"{d}/scores.json"):
                    return self.send(404, {"error": "this run has no per-node scores (made before 23 Nov)"})
                return self.file(f"{d}/scores.json", cache=False)
            if path == "/api/anim":
                d = safe_run(q.get("name")); k = q.get("k", "0")
                if not d or not k.isdigit():
                    return self.send(404, {"error": "no such run"})
                name, k = os.path.basename(d), int(k)
                f = f"{d}/anim.json" if k == 0 else f"{d}/anim_s{k}.json"
                if os.path.exists(f):
                    return self.file(f, cache=False)
                sys.path.insert(0, HERE)
                import anim_export
                with LOCK:
                    st = ANIM.get(anim_key(name, k))
                    if st is None or st.startswith("failed"):
                        st2 = anim_export.available(d, k)
                        st = st if st and st2 == "possible" else st2  # a failure is reported once, not retried forever
                    if st == "possible":
                        ANIM[anim_key(name, k)] = "preparing"
                        threading.Thread(target=make_anim, args=(name, k), daemon=True).start(); st = "preparing"
                if st == "preparing":
                    return self.send(202, {"state": "preparing"})
                return self.send(404, {"state": st})
            if path.startswith("/files/"):
                parts = path[7:].split("/", 1)
                d = safe_run(urllib.parse.unquote(parts[0])) if len(parts) == 2 else None
                if d:
                    f = os.path.realpath(f"{d}/{urllib.parse.unquote(parts[1])}")
                    if f.startswith(os.path.realpath(d) + "/") and os.path.isfile(f):
                        return self.file(f, cache=False)
                return self.send(404, {"error": "not found"})
            if path == "/api/validated":
                build_validated()
                return self.send(200, VALID["data"], gz=True)
            if path == "/api/vfile":
                build_validated()
                f = VALID["files"].get(q.get("id"))
                return self.file(f) if f else self.send(404, {"error": "not found"})
            return self.send(404, {"error": "not found"})
        except (BrokenPipeError, ConnectionResetError):
            pass
        except Exception as e:                            # noqa: BLE001  (report to the page, keep serving)
            try:
                self.send(500, {"error": f"{type(e).__name__}: {e}"})
            except Exception:                             # noqa: BLE001
                pass

    def do_POST(self):
        # only the dashboard page itself may change anything: same origin and a custom header (no cross-site requests)
        if self.headers.get("X-UASN") != "1":
            return self.send(403, {"error": "forbidden"})
        o = self.headers.get("Origin")
        if o and urllib.parse.urlparse(o).netloc != self.headers.get("Host"):
            return self.send(403, {"error": "forbidden"})
        try:
            n = int(self.headers.get("Content-Length", 0)); body = json.loads(self.rfile.read(n) or b"{}")
        except ValueError:
            return self.send(400, {"error": "bad request"})
        path = urllib.parse.urlparse(self.path).path
        if path in ("/api/save", "/api/start"):
            vals, errs = validate(body.get("params", {}))
            if errs:
                return self.send(200, {"ok": False, "error": "; ".join(errs)})
            write_params(vals)
            if path == "/api/save":
                return self.send(200, {"ok": True})
            err = start_job(vals)
            return self.send(200, {"ok": err is None, "error": err})
        if path == "/api/autorun":
            with LOCK:
                STATE["autorun"] = bool(body.get("on"))
            return self.send(200, {"ok": True})
        if path == "/api/stop":
            err = stop_job()
            return self.send(200, {"ok": err is None, "error": err})
        if path == "/api/rerun_anim":
            d = safe_run(body.get("name"))
            for f in (glob.glob(f"{d}/anim.json") + glob.glob(f"{d}/anim_s*.json")) if d else []:
                os.remove(f)
            with LOCK:
                for key in [x for x in ANIM if d and (x == os.path.basename(d) or x.startswith(os.path.basename(d) + "#"))]:
                    del ANIM[key]
            return self.send(200, {"ok": bool(d)})
        return self.send(404, {"error": "not found"})


def build_validated():
    if VALID["data"] is None:
        sys.path.insert(0, HERE)
        import validated
        VALID["data"], VALID["files"] = validated.collect()


def main():
    if not os.path.exists(PARAMS):
        write_params({k: d for k, _, _, d, _, _ in SPEC})
    STATE["params_mtime"] = os.path.getmtime(PARAMS)
    threading.Thread(target=watcher, daemon=True).start()
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", PORT), H)
    srv.daemon_threads = True
    print(f"\033[1mG103 live dashboard running:\033[0m  http://localhost:{PORT}\n"
          f"  Ctrl+click the link to open it inside VS Code (or Ctrl+Shift+P > 'Simple Browser: Show' and paste it).\n"
          f"  Parameters: {PARAMS}\n  Stop the dashboard with Ctrl+C in this terminal.", flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        stop_job()


if __name__ == "__main__":
    main()
