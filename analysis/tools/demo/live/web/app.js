/* G103 CCMF live demonstration: the page shown inside VS Code (served by ../server.py).
   Everything drawn here comes from the files of a pipeline run: results.json, scores.json, figures/ and anim.json
   (the first network's own logs). Nothing is invented on this page; it only arranges and animates those numbers. */
"use strict";
(function () {

// ------------------------------------------------------------------ helpers
const $ = (s, r = document) => r.querySelector(s);
const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
const esc = s => String(s).replace(/[&<>"]/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
const fin = v => v !== null && v !== undefined && isFinite(v);
const f3 = (v, d = 3) => fin(v) ? Number(v).toFixed(d) : "–";
const pct = (v, d = 0) => fin(v) ? (100 * v).toFixed(d) + "%" : "–";
const cnt = v => !fin(v) ? "–" : (Math.abs(v - Math.round(v)) < 1e-9 ? String(Math.round(v)) : v.toFixed(1));
const sleep = ms => new Promise(r => setTimeout(r, ms));
const clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const cap = s => s ? s[0].toUpperCase() + s.slice(1) : s;
function lowerBound(a, x) { let lo = 0, hi = a.length; while (lo < hi) { const m = (lo + hi) >> 1; if (a[m] < x) lo = m + 1; else hi = m; } return lo; }
function upperBound(a, x) { let lo = 0, hi = a.length; while (lo < hi) { const m = (lo + hi) >> 1; if (a[m] <= x) lo = m + 1; else hi = m; } return lo; }
async function get(url) {
  const r = await fetch(url, { cache: "no-store" });
  let d = {}; try { d = await r.json(); } catch (e) { /* not JSON */ }
  return { status: r.status, data: d };
}
async function post(url, body) {
  const r = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "X-UASN": "1" }, body: JSON.stringify(body || {}) });
  return r.json();
}
function rgba(hex, a) {
  const n = parseInt(hex.slice(1), 16);
  return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${clamp(a, 0, 1).toFixed(3)})`;
}

// The methods of the run shown. Runs of the final methods (17 Dec on) list them in results.json: CCMF v7 first, the six
// adapted published methods of validation 9 (Signori et al. as the better of its two variants), CCMF v4 for reference.
// Runs made before then used CCMF v4 and three adapted methods, and still display as they did.
const OLD_METHODS = { list: ["v4", "g_CA_n2_k1", "DONEGA_n1", "WATCHDOG"], lead: "v4",
  names: { v4: "CCMF (proposed)", g_CA_n2_k1: "Signori et al. (adapted)", DONEGA_n1: "Donegà et al. (adapted)",
           WATCHDOG: "Watchdog (Marti et al., adapted)" },
  colours: { v4: "#4a9bff", g_CA_n2_k1: "#f08a5d", DONEGA_n1: "#3cc995", WATCHDOG: "#b0aea7" } };
const DARK = { CCMF_v7: "#4a9bff", Signori: "#f08a5d", Donega: "#3cc995", Watchdog: "#b0aea7", ATEM: "#e070a8",
               Almutairi: "#a98bff", CCMF_v4: "#9cc4f2" };                 // the same hues, brightened for the dark page
let METHODS = OLD_METHODS.list, MN = OLD_METHODS.names, MC = OLD_METHODS.colours, LEAD = OLD_METHODS.lead;
function setMethods(R) {
  if (R && R.methods_meta && R.lead) {
    METHODS = R.methods_meta.map(m => m[0]); LEAD = R.lead;
    MN = Object.fromEntries(R.methods_meta.map(m => [m[0], m[1]]));
    MC = Object.fromEntries(R.methods_meta.map(m => [m[0], DARK[m[0]] || m[2]]));
  } else { METHODS = OLD_METHODS.list; MN = OLD_METHODS.names; MC = OLD_METHODS.colours; LEAD = OLD_METHODS.lead; }
}
const SHORT = m => MN[m].split(" (")[0] + (m === LEAD ? " (proposed)" : "");
function how(r) {                                   // which variant and placement of the lies a method is shown with
  const v = r.component === "Signori_n1" ? "pairs with 1+ opportunities" : r.component === "Signori_n2" ? "pairs with 2+ opportunities" : "";
  const p = r.placement && r.placement !== "truthful" ? `lies in ${r.placement.endsWith("_B") ? "BAD" : "GOOD"} state` : "";
  const t = [v, p].filter(Boolean).join("; ");
  return t ? ` <span class="muted small">(${esc(t)})</span>` : "";
}
const LIE_TXT = { none: "truthful observers", worst: "worst-case lying insiders", camo: "camouflaged lying insiders",
                  vouch: "colluding (vouching) insiders" };
const C = { box: "#2b4466", surf: "#3f79b5", honest: "#8396b0", source: "#6cc0ff", sink: "#ffd166", insider: "#ff9b8f",
            dropper: "#ff4d4d", flag: "#4a9bff", hop: "#5cc8ff", deliver: "#3ddc97", drop: "#ff4d4d", stand: "#93a3b8",
            coll: "#ffb84d", match: "#3ddc97", silent: "#ff9f5a", busy: "#9aa9bd", observer: "#2dd4bf", text: "#e6edf6", muted: "#8ea3bd" };
const ACT_TXT = ["sends", "relays", "stands down (heard a better-placed relay)", "DROPS", "receives (sink)",
                 "stands down (not placed well enough)", "heard it outside the pipe", "no record", "too many neighbours"];

const UI = { spec: null, state: null, runs: [], runName: null, run: null, scores: null, thr: null, thrFromFile: null,
             logJob: -1, logLines: [], formDirty: false, paramsVersion: -1, lastJob: null, validated: null,
             knownRuns: new Set(), lastRunsCheck: 0, setIdx: 0, pendingSet: null };
let anim = null;

// ------------------------------------------------------------------ terminal colours
function ansiToHtml(line) {
  let out = "", open = 0;
  for (const part of line.split(/(\x1b\[[0-9;]*m)/)) {
    const m = part.match(/^\x1b\[([0-9;]*)m$/);
    if (!m) { out += esc(part); continue; }
    const codes = m[1].split(";").filter(Boolean).map(Number);
    if (!codes.length || codes.includes(0)) { out += "</span>".repeat(open); open = 0; }
    for (const c of codes) {
      const cls = { 1: "b", 2: "dim", 31: "red", 32: "green", 33: "yellow" }[c];
      if (cls) { out += `<span class="a-${cls}">`; open++; }
    }
  }
  return out + "</span>".repeat(open);
}

// ------------------------------------------------------------------ parameters form
const SEC_TITLE = { network: "Network", traffic: "Traffic (packet count)", attack: "Attack", detection: "Detection", run: "Run",
                    sweep: "Vary one setting (graphs against it)" };
const SWEEP_EX = { nodes: "60, 100, 140", speed: "0.1, 0.3, 1", sources: "5, 10, 20", packet_rate: "0.02, 0.033, 0.05",
                   attackers: "10, 20, 40", drop: "0.25, 0.5, 0.75, 1" };
const MAX_VALUES = 6, MAX_SWEEP_NETWORKS = 96;               // the server's limits for a live run
const sweepKey = p => p === "rate" ? "packet_rate" : p;   // the pipeline's name -> the form's name
const STEP = { nodes: 1, speed: 0.05, sources: 1, packet_rate: 0.001, attackers: 1, drop: 0.05, networks: 1 };
function buildForm(spec) {
  const form = $("#paramForm"); form.innerHTML = "";
  const groups = {};
  for (const s of spec) (groups[s.section] = groups[s.section] || []).push(s);
  for (const [sec, items] of Object.entries(groups)) {
    const fs = document.createElement("fieldset");
    fs.innerHTML = `<legend>${esc(SEC_TITLE[sec] || sec)}</legend>`;
    for (const s of items) {
      const row = document.createElement("label"); row.className = "prow" + (s.key === "values" ? " wide" : ""); row.title = s.help;
      const nm = document.createElement("span"); nm.className = "pname"; nm.textContent = s.key; row.appendChild(nm);
      let inp;
      if (s.type === "str" && Array.isArray(s.range)) {
        inp = document.createElement("select");
        for (const o of s.range) { const op = document.createElement("option"); op.value = o; op.textContent = o; inp.appendChild(op); }
      } else {
        inp = document.createElement("input");
        if (s.key === "threshold") { inp.type = "text"; inp.placeholder = "frozen"; }
        else if (s.key === "values") { inp.type = "text"; inp.placeholder = "vary = none"; }
        else { inp.type = "number"; inp.min = s.range[0]; inp.max = s.range[1]; inp.step = STEP[s.key] || "any"; }
      }
      inp.id = "p_" + s.key; inp.dataset.key = s.key;
      inp.addEventListener("input", () => { UI.formDirty = true; onFormChange(); });
      row.appendChild(inp);
      const help = document.createElement("span"); help.className = "phelp"; help.textContent = s.help; row.appendChild(help);
      fs.appendChild(row);
    }
    form.appendChild(fs);
  }
}
function formValues() {
  const v = {};
  for (const s of UI.spec) {
    const el = $("#p_" + s.key); let x = el.value.trim();
    if (s.type === "int" || s.type === "float") x = x === "" ? s.default : Number(x);
    v[s.key] = x;
  }
  return v;
}
function setForm(vals) {
  for (const s of UI.spec) {
    const el = $("#p_" + s.key); if (!el) continue;
    const v = vals[s.key]; el.value = v === undefined || v === null ? "" : String(v);
  }
  UI.formDirty = false; onFormChange();
}
function packetsOf(v) {
  const bps = Math.floor(v.packet_rate * 80 * 8);
  return bps <= 0 ? 0 : v.sources * Math.floor(2898 / (640 / bps));
}
function sweepOf(v) {                                    // the varied values as typed (the server checks them again); null: none
  if (!v.vary || v.vary === "none") return null;
  const xs = String(v.values || "").split(",").map(x => x.trim()).filter(x => x !== "").map(Number);
  return xs.some(x => !isFinite(x)) ? [] : [...new Set(xs)].sort((a, b) => a - b);
}
function onFormChange() {
  const v = formValues(), sw = sweepOf(v);
  for (const s of UI.spec) {                              // the varied setting's own field is replaced by the values typed below
    const el = $("#p_" + s.key); if (el) el.closest(".prow").classList.toggle("varied", !!sw && s.key === v.vary);
  }
  const vin = $("#p_values");
  if (vin) { vin.disabled = sw === null; vin.placeholder = sw === null ? "vary = none" : "e.g. " + (SWEEP_EX[v.vary] || ""); }
  const sets = sw && sw.length ? sw.map(x => ({ ...v, [v.vary]: x })) : [v];
  const one = u => Math.ceil(v.networks / (u.nodes <= 150 ? 12 : 8)) * 22 * Math.pow(u.nodes / 100, 1.3);
  const secs = sets.reduce((a, u) => a + one(u), 0) + 35 + 25 * (sets.length - 1) + 15;   // 24 Nov: 60/100/140 x 12 took 3 min
  const gb = sets.reduce((a, u) => a + v.networks * 0.09 * u.nodes / 100, 0);
  const pks = sets.map(packetsOf), pk = pks[0], per = v.sources ? Math.round(pk / v.sources) : 0;
  const time = `about ${Math.max(1, Math.round(secs / 60))} min and ${gb.toFixed(1)} GB while it runs`;
  if (sw === null) {
    $("#estimate").innerHTML = `Each network sends about <b>${pk.toLocaleString()}</b> packets (${v.sources} sources × ${per}). ` +
      `A run of ${v.networks} networks takes ${time}.`;
  } else if (sw.length < 2 || sw.length > MAX_VALUES) {
    $("#estimate").innerHTML = `<span class="warn">Type 2 to ${MAX_VALUES} different values of <b>${esc(v.vary)}</b>, separated by commas ` +
      `(e.g. ${esc(SWEEP_EX[v.vary] || "")}).</span>`;
  } else {
    const tot = sw.length * v.networks, lo = Math.min(...pks), hi = Math.max(...pks);
    $("#estimate").innerHTML = `Varying <b>${esc(v.vary)}</b> = ${sw.join(", ")}: ${sw.length} values × ${v.networks} networks = <b>${tot}</b> networks ` +
      `(the same seeds at every value), ${time}. ` + (tot > MAX_SWEEP_NETWORKS ? `<span class="warn">At most ${MAX_SWEEP_NETWORKS} networks in all: ` +
      `use fewer values or fewer networks.</span> ` : "") +
      `Each network sends about <b>${lo === hi ? lo.toLocaleString() : lo.toLocaleString() + "–" + hi.toLocaleString()}</b> packets. Every graph is drawn against ${esc(v.vary)}.`;
  }
  // mark the values that differ from the run on screen
  const p = UI.run && UI.run.results.params;
  if (p) {
    const shown = { nodes: p.nodes, speed: p.speed, noise: p.noise, sources: p.sources ?? 10, packet_rate: p.rate ?? 0.033,
                    attackers: p.attackers, drop: p.drop, mode: p.attack, liars: p.liars, networks: p.networks };
    const RS = UI.run.results.sweep;
    shown.vary = RS ? sweepKey(RS.param) : "none";
    if (RS && sw) shown.values = RS.values.join(", ");
    if (sw) v.values = sw.join(", "); else $("#p_values")?.classList.remove("changed");
    for (const [k, x] of Object.entries(shown)) {
      const el = $("#p_" + k); if (!el) continue;
      const a = el.tagName === "SELECT" || typeof x === "string" ? String(v[k]) : Number(v[k]);
      el.classList.toggle("changed", typeof a === "number" ? Math.abs(a - Number(x)) > 1e-9 : a !== String(x));
    }
  }
}

// ------------------------------------------------------------------ server state, progress and log
const STAGES = ["Simulate the networks (ns-3)", "Observers record what they hear", "Score every node (CCMF and the others)",
                "Reveal the ground truth", "Results and graphs", "Prepare the network animation"];
function renderStages(job) {
  const ol = $("#stages"); if (!ol.children.length) ol.innerHTML = STAGES.map(s => `<li>${esc(s)}</li>`).join("");
  const st = job.state === "done" ? 7 : job.stage;
  $$("li", ol).forEach((li, i) => {
    li.className = (job.state === "done" || i + 1 < st) ? "done" : (i + 1 === st && job.state === "running" ? "now" : "");
  });
  let f = 0;
  if (job.state === "done") f = 1;
  else if (job.stage > 0) f = (job.stage - 1 + (job.stage === 1 && job.sim_total ? job.sim_done / job.sim_total : 0.4)) / 6;
  $("#barFill").style.width = (100 * f).toFixed(1) + "%";
  if (job.started) {
    const end = job.ended || (UI.state ? UI.state.now : Date.now() / 1000);
    $("#runClock").textContent = `${job.state === "running" ? "running for" : "took"} ${Math.round(end - job.started)} s`;
  }
}
function setStatus(cls, text) { const p = $("#status"); p.className = "pill " + cls; p.textContent = text; }
function renderState(st) {
  const j = st.job;
  if (j.state === "running" || j.state === "stopping") {
    let s = j.stage_text || "Running";
    if (j.stage === 1 && j.sim_total) s = `Simulating: ${j.sim_done} of ${j.sim_total} networks`;
    setStatus("running", s.replace(/\s*\.\.\.\s*$/, ""));
  } else if (j.state === "done") setStatus("done", "Run finished");
  else if (j.state === "failed") setStatus("failed", "Run failed: see the log");
  else if (j.state === "stopped") setStatus("idle", "Run stopped");
  else setStatus("idle", st.pending ? "Waiting to run" : "Ready");
  $("#disk").textContent = `C: ${st.free_gb.toFixed(0)} GB free`;
  $("#runBtn").disabled = j.state === "running" || j.state === "stopping";
  $("#stopBtn").disabled = j.state !== "running";
  $("#autorun").checked = st.autorun;
  renderStages(j);
  if (st.params_version !== UI.paramsVersion) {
    const first = UI.paramsVersion < 0;
    UI.paramsVersion = st.params_version;
    if (!UI.formDirty) { setForm(st.params); if (!first) flashNote("parameters.ini was saved: the form shows its new values."); }
    else showNote("parameters.ini changed on disk while you were editing the form.", "Load the file's values", () => setForm(UI.state.params));
    const t = st.params.threshold;
    UI.thrFromFile = (typeof t === "number") ? t : null;
    if (UI.run) { UI.thr = UI.thrFromFile ?? UI.run.results.frozen.thresholds[LEAD]; renderThreshold(); if (anim) anim.setThreshold(UI.thr); }
  }
  const pe = st.param_errors || [];
  const msg = $("#paramMsg");
  if (pe.length) { msg.className = "msg err"; msg.textContent = "parameters.ini: " + pe.join("; "); }
  else if (msg.dataset.sticky !== "1") { msg.className = "msg"; msg.textContent = ""; }
}
function showNote(text, btn, fn) {
  const n = $("#fileNote"); n.classList.remove("hidden"); n.innerHTML = esc(text) + (btn ? ` <button>${esc(btn)}</button>` : "");
  if (btn) $("button", n).onclick = () => { fn(); n.classList.add("hidden"); };
}
function flashNote(text) { showNote(text); clearTimeout(flashNote.t); flashNote.t = setTimeout(() => $("#fileNote").classList.add("hidden"), 4000); }
async function pullLog(job) {
  if (job.id !== UI.logJob) { UI.logJob = job.id; UI.logLines = []; }
  const { data } = await get(`/api/log?from=${UI.logLines.length}`);
  if (data.job !== UI.logJob) return;
  UI.logLines.length = Math.min(UI.logLines.length, data.from);
  UI.logLines.push(...data.lines);
  const el = $("#log"), atEnd = el.scrollTop + el.clientHeight >= el.scrollHeight - 30;
  el.innerHTML = UI.logLines.slice(-600).map(ansiToHtml).join("\n");
  if (atEnd) el.scrollTop = el.scrollHeight;
}
async function poll() {
  let running = false;
  try {
    const { data: st } = await get("/api/state");
    UI.state = st; renderState(st);
    const j = st.job; running = j.state === "running" || j.state === "stopping";
    if (j.id !== UI.logJob || j.n_lines !== UI.logLines.length || running) await pullLog(j);
    const prev = UI.lastJob;
    if (prev && prev.id === j.id && (prev.state === "running" || prev.state === "stopping") && !running) {
      await refreshRuns();
      if ($("#follow").checked && j.state === "done" && j.run) await selectRun(j.run);
    }
    UI.lastJob = j;
    if (!running && Date.now() - UI.lastRunsCheck > 6000) {        // runs made from a VS Code task or the terminal
      UI.lastRunsCheck = Date.now();
      const before = new Set(UI.knownRuns); await refreshRuns();
      const fresh = UI.runs.filter(r => !before.has(r.name));
      if (fresh.length && before.size && $("#follow").checked) await selectRun(fresh[0].name);
    }
  } catch (e) {
    setStatus("offline", "Dashboard server not reachable (is its terminal still running?)");
  }
  setTimeout(poll, running ? 700 : 1500);
}

// ------------------------------------------------------------------ runs
function runLabel(r) {
  const d = new Date(r.time * 1000);
  const when = d.toLocaleDateString(undefined, { day: "2-digit", month: "short" }) + " " + d.toTimeString().slice(0, 5);
  return `${when} · ${r.description} · ${LIE_TXT[r.liars] || r.liars} · ${r.networks} networks` + (r.anim === "ready" || r.anim === "possible" ? " · animation" : "");
}
async function refreshRuns() {
  const { data } = await get("/api/runs"); if (!Array.isArray(data)) return;
  UI.runs = data; data.forEach(r => UI.knownRuns.add(r.name));
  const sel = $("#runSel"), keep = UI.runName;
  sel.innerHTML = data.map(r => `<option value="${esc(r.name)}">${esc(runLabel(r))}</option>`).join("");
  if (keep) sel.value = keep;
}
async function selectRun(name) { $("#runSel").value = name; await loadRun(name); }
async function loadRun(name) {
  UI.runName = name;
  const { status, data } = await get(`/api/run?name=${encodeURIComponent(name)}`);
  if (status !== 200) { $("#runDesc").textContent = "This run cannot be read: " + (data.error || status); return; }
  UI.run = data; UI.scores = null; setMethods(data.results);
  const K = data.results.settings.length, RS = data.results.sweep;
  UI.setIdx = UI.pendingSet !== null && UI.pendingSet >= 0 && UI.pendingSet < K ? UI.pendingSet : 0; UI.pendingSet = null;
  if (RS && K > 1) {
    $("#setSel").innerHTML = data.results.settings.map((S, i) => `<option value="${i}">${esc(sweepKey(RS.param))} = ${RS.values[i]}</option>`).join("");
    $("#setSel").value = String(UI.setIdx); $("#setBox").classList.remove("hidden");
  } else $("#setBox").classList.add("hidden");
  if (data.info.scores) { const r = await get(`/api/scores?name=${encodeURIComponent(name)}`); if (r.status === 200) UI.scores = r.data; }
  UI.thr = UI.thrFromFile ?? data.results.frozen.thresholds[LEAD];
  const R = data.results, p = R.params;
  $("#runDesc").innerHTML = `<b>${esc(cap(data.info.description))}</b> · ${esc(LIE_TXT[p.liars])} · ${p.networks} networks per setting ` +
    `(seeds ${p.seeds[0]}–${p.seeds[p.seeds.length - 1]}) · run ${esc(name)}`;
  renderResults(); renderGraphs(); renderThreshold(); onFormChange();
  loadAnim(name, UI.setIdx);
}
function valueText(k) {                                    // "nodes = 140" for value k of a varied run, else ""
  const RS = UI.run && UI.run.results.sweep;
  return RS && UI.run.results.settings.length > 1 ? `${sweepKey(RS.param)} = ${RS.values[k]}` : "";
}
async function loadAnim(name, k = 0) {
  anim.unload(); anim.message("Loading the network animation ...");
  const which = valueText(k) ? ` of ${valueText(k)}` : "";
  for (let tries = 0; tries < 400; tries++) {
    if (UI.runName !== name || UI.setIdx !== k) return;
    const r = await fetch(`/api/anim?name=${encodeURIComponent(name)}&k=${k}`, { cache: "no-store" });
    if (r.status === 200) { const A = await r.json(); if (UI.runName === name && UI.setIdx === k) { anim.load(A); anim.setThreshold(UI.thr); } return; }
    let j = {}; try { j = await r.json(); } catch (e) { /* */ }
    if (r.status === 202) { anim.message(`Preparing the network animation${which} from this run's own logs (about 20 s) ...`); await sleep(2000); continue; }
    anim.message(`No animation for this run: ${j.state || "not available"}.<br><br>Results and graphs are on the other tabs. ` +
                 `Start a new run (left) to see its network animated.`);
    return;
  }
}

// ------------------------------------------------------------------ results tab
function renderResults() {
  const R = UI.run.results; let h = "";
  if (R.sweep && R.settings.length > 1) {
    const pn = sweepKey(R.sweep.param);
    h += `<div class="card"><div class="cardhead"><h2>AUC of each method as ${esc(pn)} changes</h2><span class="muted small">` +
         `${R.params.networks} networks at every value, with the same seeds · the Graphs tab draws every measure against ${esc(pn)}</span></div>` +
         `<table class="mt"><thead><tr><th>${esc(pn)}</th>` + METHODS.map(m => `<th><span class="sw" style="background:${MC[m]}"></span>${esc(MN[m])}</th>`).join("") +
         `<th>CCMF: droppers caught</th><th>CCMF: honest nodes flagged</th></tr></thead><tbody>`;
    R.settings.forEach((S, i) => {
      const a = m => S.methods[m] && fin(S.methods[m].AUC) ? S.methods[m].AUC : null;
      const best = Math.max(...METHODS.map(m => a(m) ?? -1)), c = S.methods[LEAD];
      h += `<tr><td class="mono">${R.sweep.values[i]}</td>` + METHODS.map(m => `<td class="${a(m) !== null && a(m) === best ? "best" : ""}">${f3(a(m))}</td>`).join("") +
           `<td>${c ? `${cnt(c.caught)} of ${c.active} (${pct(c.det)})` : "–"}</td><td>${c ? `${cnt(c.false_alarms)} of ${c.honest} (${pct(c.FA, 1)})` : "–"}</td></tr>`;
    });
    h += `</tbody></table><div class="explain">Bold: the highest AUC at that value. The full table of each value follows.</div></div>`;
  }
  R.settings.forEach(S => {
    h += `<div class="card"><div class="cardhead"><h2>${esc(cap(S.description))}</h2><span class="muted small">${S.networks} networks · ` +
         `seeds ${S.seeds[0]}–${S.seeds[S.seeds.length - 1]} · ${S.insiders} insiders, ${S.droppers} of them dropped packets · ` +
         `${esc(LIE_TXT[R.params.liars])}</span></div>`;
    h += `<table class="mt"><thead><tr><th>Method</th><th>AUC [95% interval]</th><th>Droppers caught</th>` +
         `<th>False alarms (honest nodes flagged)</th><th>Caught at 5% false alarms</th></tr></thead><tbody>`;
    for (const m of METHODS) {
      const r = S.methods[m]; if (!r) continue;
      h += `<tr class="${m === LEAD ? "lead" : ""}"><td><span class="sw" style="background:${MC[m]}"></span>${esc(MN[m])}${how(r)}</td>` +
           `<td>${f3(r.AUC)} <span class="muted">${r.AUC_ci ? `[${f3(r.AUC_ci[0], 2)}, ${f3(r.AUC_ci[1], 2)}]` : ""}</span></td>` +
           `<td>${cnt(r.caught)} of ${r.active} (${pct(r.det)})</td><td>${cnt(r.false_alarms)} of ${r.honest} (${pct(r.FA, 1)})</td>` +
           `<td>${pct(r.det_at_FA5)}</td></tr>`;
    }
    h += `</tbody></table></div>`;
  });
  h += `<div class="explain">AUC: the chance that a true dropper is ranked above an honest node (1.0 perfect, 0.5 guessing), pooled over the networks. ` +
       (LEAD === "v4"
        ? `Droppers caught and false alarms: each method's frozen threshold, set once on clean networks so that about 5% of honest nodes are flagged ` +
          `(a node exactly at a threshold counts with the frozen tie weight; only Donegà's score ties there, at its maximum 1.0). `
        : `Droppers caught and false alarms: each method's threshold from validation 9, set once on 40 clean networks of this channel so that ` +
          `5% of their honest nodes are flagged; a node is flagged when its score is above it (Donegà et al.'s threshold equals its highest ` +
          `possible score, so it never flags). With lying observers, every method is shown at its worse placement of the lies (GOOD or BAD ` +
          `channel state), as in the paper, and Signori et al. at the better of its two variants. `) +
       `Caught at 5% false alarms: each method's ROC curve read at exactly 5% false alarms, the same budget for every method. ` +
       `95% intervals: network-cluster bootstrap; with a dozen networks they are wide.</div>`;
  $("#resTables").innerHTML = h;
  $("#summaryTxt").textContent = UI.run.summary || "";
  renderTop();
}
function scorePools(si) {
  const nets = UI.scores.settings[si].networks, P = [], N = [];
  for (const nt of nets) {
    const s = nt.scores[LEAD], ins = new Set(nt.insiders), val = x => (s[x] === null || s[x] === undefined) ? -Infinity : s[x];
    for (const d of nt.droppers) P.push(val(d));
    for (const u of nt.universe) if (!ins.has(u)) N.push(val(u));
  }
  return { P, N };
}
function renderThreshold() {
  const box = $("#thrBox");
  if (!UI.run) return;
  if (!UI.scores) {
    box.innerHTML = `<p class="muted">This run was made before every node's score was stored (23 Nov), so the threshold cannot be changed for it. ` +
                    `Start a new run to use the slider.</p>`; return;
  }
  const R = UI.run.results, si = UI.setIdx, { P, N } = scorePools(si), frozen = R.frozen.thresholds[LEAD];
  const all = P.concat(N).filter(isFinite), lo = Math.min(...all, frozen), hi = Math.max(...all, frozen);
  const pad = (hi - lo) * 0.03 || 0.1;
  const sets = valueText(si) ? `<p class="small" style="margin:0 0 6px">Shown: the networks with <b>${esc(valueText(si))}</b> ` +
      `(choose another value with "Value shown" above the tabs).</p>` : "";
  box.innerHTML = `<div class="thrgrid"><div>
      <p class="muted small" style="margin-top:0">CCMF flags a node when its score is above this threshold. The frozen value (${f3(frozen)}) was set once on clean networks.
      Move it to see the trade-off on this run's ${R.settings[si].networks} networks: a lower threshold catches more droppers but flags more honest nodes.</p>
      ${sets}
      <div class="thrrow"><span class="mono">${f3(lo - pad, 2)}</span><input type="range" id="thr" min="${lo - pad}" max="${hi + pad}" step="any">
        <span class="mono">${f3(hi + pad, 2)}</span></div>
      <div class="thrrow"><span>Threshold <b class="big mono" id="thrVal"></b></span>
        <button id="thrFrozen">Frozen value</button><button id="thrSave" title="Write this threshold to parameters.ini">Save to parameters.ini</button></div>
      <div class="kv" id="thrKV"></div>
      <p class="muted small">Pooled over all networks of the run: droppers = insiders that actually dropped packets; honest nodes = scored nodes that are not insiders.
      The animation uses the same threshold for its flagged nodes.</p>
    </div><div><canvas id="roc"></canvas><div class="muted small" style="margin-top:4px">ROC curves of the methods on this run (pooled).
      Filled dot: CCMF at the threshold above; ring: CCMF at its frozen threshold.</div></div></div>`;
  const s = $("#thr"); s.value = UI.thr;
  const upd = () => {
    const th = Number(s.value); UI.thr = th; $("#thrVal").textContent = f3(th);
    const c = P.filter(x => x > th).length, fa = N.filter(x => x > th).length;
    const cF = P.filter(x => x > frozen).length, faF = N.filter(x => x > frozen).length;
    $("#thrKV").innerHTML =
      `<div class="stat"><div class="v">${c} of ${P.length}</div><div class="k">droppers caught (${pct(P.length ? c / P.length : null)}); frozen: ${cF} (${pct(P.length ? cF / P.length : null)})</div></div>` +
      `<div class="stat"><div class="v">${fa} of ${N.length}</div><div class="k">honest nodes flagged (${pct(N.length ? fa / N.length : null, 1)}); frozen: ${faF} (${pct(N.length ? faF / N.length : null, 1)})</div></div>`;
    drawRoc(si, P.length ? c / P.length : null, N.length ? fa / N.length : null, P.length ? cF / P.length : null, N.length ? faF / N.length : null);
    if (anim) anim.setThreshold(th);
  };
  s.addEventListener("input", upd);
  $("#thrFrozen").onclick = () => { s.value = frozen; upd(); };
  $("#thrSave").onclick = async () => {
    const v = formValues(); v.threshold = Math.abs(Number(s.value) - frozen) < 1e-9 ? "frozen" : Number(Number(s.value).toFixed(4));
    const r = await post("/api/save", { params: v });
    const msg = $("#paramMsg"); msg.className = "msg " + (r.ok ? "ok" : "err");
    msg.textContent = r.ok ? `Threshold ${v.threshold} written to parameters.ini.` : r.error;
  };
  upd();
}
function drawRoc(si, tp, fp, tpF, fpF) {
  const cv = $("#roc"); if (!cv) return;
  const dpr = window.devicePixelRatio || 1, W = cv.clientWidth || 380, H = cv.clientHeight || 330;
  cv.width = W * dpr; cv.height = H * dpr; const c = cv.getContext("2d"); c.setTransform(dpr, 0, 0, dpr, 0, 0);
  const m = { l: 46, r: 12, t: 14, b: 38 }, pw = W - m.l - m.r, ph = H - m.t - m.b;
  const X = v => m.l + pw * v, Y = v => m.t + ph * (1 - v);
  c.clearRect(0, 0, W, H); c.font = "11px Segoe UI, Arial"; c.fillStyle = C.muted; c.strokeStyle = "#22344f"; c.lineWidth = 1;
  for (let k = 0; k <= 5; k++) {
    const v = k / 5;
    c.beginPath(); c.moveTo(X(0), Y(v)); c.lineTo(X(1), Y(v)); c.stroke();
    c.textAlign = "right"; c.fillText((100 * v).toFixed(0) + "%", m.l - 6, Y(v) + 4);
    c.textAlign = "center"; c.fillText((100 * v).toFixed(0) + "%", X(v), m.t + ph + 15);
  }
  c.fillText("Honest nodes flagged (false-alarm rate)", m.l + pw / 2, H - 6);
  c.save(); c.translate(12, m.t + ph / 2); c.rotate(-Math.PI / 2); c.fillText("Droppers caught", 0, 0); c.restore();
  c.setLineDash([3, 3]); c.strokeStyle = "#5b6b82";
  c.beginPath(); c.moveTo(X(0.05), Y(0)); c.lineTo(X(0.05), Y(1)); c.stroke();
  c.beginPath(); c.moveTo(X(0), Y(0)); c.lineTo(X(1), Y(1)); c.stroke(); c.setLineDash([]);
  const roc = UI.run.results.settings[si].roc;
  for (const mth of METHODS.slice().reverse()) {
    const r = roc[mth]; if (!r) continue;
    c.strokeStyle = MC[mth]; c.lineWidth = mth === LEAD ? 2.4 : 1.6; c.beginPath();
    r[0].forEach((x, i) => { const px = X(x), py = Y(r[1][i]); i ? c.lineTo(px, py) : c.moveTo(px, py); }); c.stroke();
  }
  let ly = m.t + ph - METHODS.length * 15 - 4;
  c.fillStyle = "rgba(13,21,36,0.88)"; c.fillRect(X(0.56), ly - 15, X(1) - X(0.56), METHODS.length * 15 + 6);   // legend backdrop
  for (const mth of METHODS) { c.fillStyle = MC[mth]; c.fillRect(X(0.58), ly - 8, 14, 3); c.fillStyle = C.text; c.textAlign = "left"; c.fillText(SHORT(mth), X(0.58) + 20, ly - 3); ly += 15; }
  if (fin(fpF) && fin(tpF)) { c.strokeStyle = MC[LEAD]; c.lineWidth = 2; c.beginPath(); c.arc(X(fpF), Y(tpF), 6, 0, 7); c.stroke(); }
  if (fin(fp) && fin(tp)) { c.fillStyle = MC[LEAD]; c.strokeStyle = "#fff"; c.lineWidth = 1.5; c.beginPath(); c.arc(X(fp), Y(tp), 5, 0, 7); c.fill(); c.stroke(); }
  c.fillStyle = C.muted; c.textAlign = "left"; c.fillText("5%", X(0.05) + 3, m.t + 10);
}
function renderTop() {
  const box = $("#topBox");
  if (!UI.scores) { box.innerHTML = `<pre class="log" style="height:auto">${esc((UI.run.summary.split("\n\n").pop()) || "")}</pre>`; return; }
  const n0 = UI.scores.settings[UI.setIdx].networks[0], s = n0.scores[LEAD], ins = new Set(n0.insiders), drp = new Set(n0.droppers);
  $("#topTitle").textContent = "Network 1" + (valueText(UI.setIdx) ? ` with ${valueText(UI.setIdx)}` : "") + ": the most suspicious nodes according to " + SHORT(LEAD).replace(" (proposed)", "");
  const rows = Object.entries(s).filter(([, v]) => v !== null).map(([k, v]) => [Number(k), v]).sort((a, b) => b[1] - a[1]).slice(0, 10);
  box.innerHTML = `<p class="muted small" style="margin-top:0">Network ${n0.seed}. Truth: <span class="truth-d">dropper</span> = insider that dropped packets; ` +
    `<span class="truth-i">insider, did not drop</span>; <span class="truth-h">honest</span>. Flagged at the threshold in use (${f3(UI.thr)}).</p>` +
    `<table class="mt"><thead><tr><th>Rank</th><th>Node</th><th>CCMF score</th><th>Flagged</th><th>Truth</th></tr></thead><tbody>` +
    rows.map(([x, v], i) => `<tr><td>${i + 1}</td><td>${x}</td><td>${f3(v, 2)}</td><td>${v > UI.thr ? "FLAGGED" : ""}</td>` +
      `<td class="${drp.has(x) ? "truth-d" : ins.has(x) ? "truth-i" : "truth-h"}">${drp.has(x) ? "dropper" : ins.has(x) ? "insider, did not drop" : "honest"}</td></tr>`).join("") +
    `</tbody></table>`;
}

// ------------------------------------------------------------------ graphs tab
const FIG_CAP = {
  fig_overview: "Overview of this run: (a) droppers caught, (b) honest nodes flagged with the 5% target dashed, (c) AUC with its 95% interval, (d) ROC curve.",
  fig_detection: "Droppers caught and honest nodes flagged at each method's frozen threshold.",
  fig_auc: "AUC of each method with its 95% interval (network-cluster bootstrap).",
  fig_matched: "Droppers caught when every method flags exactly 5% of the honest nodes.",
  fig_roc: "ROC curves, pooled over the networks of this run.",
  fig_sweep_panels: "Every measure against the varied setting (same seeds at each value).",
  fig_sweep_auc: "AUC of each method against the varied setting.",
  fig_sweep_detection: "Droppers caught at each method's frozen threshold, against the varied setting.",
  fig_sweep_false_alarms: "Honest nodes flagged at each method's frozen threshold, against the varied setting (dashed: the 5% target).",
  fig_sweep_matched: "Droppers caught when every method flags exactly 5% of the honest nodes, against the varied setting.",
  fig_map: "The first network seen from above: the nodes CCMF flagged and the true droppers (for a varied run: its first value).",
};
function renderGraphs() {
  const R = UI.run, name = R.info.name, order = Object.keys(FIG_CAP);
  const figs = R.figures.slice().sort((a, b) => {
    const ia = order.indexOf(a.replace(".png", "")), ib = order.indexOf(b.replace(".png", ""));
    return (ia < 0 ? 99 : ia) - (ib < 0 ? 99 : ib) || a.localeCompare(b);
  });
  $("#graphs").innerHTML = figs.length ? figs.map(f => {
    const k = f.replace(".png", ""), src = `/files/${encodeURIComponent(name)}/figures/${encodeURIComponent(f)}?v=${R.mtime}`;
    return `<div class="fig"><img src="${src}" alt="${esc(k)}" data-cap="${esc(FIG_CAP[k] || k)}"><div class="cap">${esc(FIG_CAP[k] || k.replace(/_/g, " "))}</div></div>`;
  }).join("") : `<p class="muted">This run has no graphs.</p>`;
  $$("#graphs img").forEach(im => im.onclick = () => lightbox(im.src, im.dataset.cap));
}
function lightbox(src, capText) {
  const lb = $("#lightbox"); $("img", lb).src = src; $(".cap", lb).textContent = capText || ""; lb.classList.remove("hidden");
}

// ------------------------------------------------------------------ validated tab (records shown as stored)
function inlineMd(s) {
  return esc(s).replace(/`([^`]+)`/g, "<code>$1</code>").replace(/\*\*([^*]+)\*\*/g, "<b>$1</b>")
    .replace(/(^|[\s(])\*([^*\s][^*]*?)\*(?=[\s).,;:]|$)/g, "$1<i>$2</i>");
}
function mdToHtml(text) {
  const L = text.replace(/\r/g, "").split("\n"); let h = "", i = 0, list = null, para = [];
  const flush = () => { if (para.length) { h += `<p>${inlineMd(para.join(" "))}</p>`; para = []; } };
  const close = () => { if (list) { h += `</${list}>`; list = null; } };
  while (i < L.length) {
    const s = L[i]; let m;
    if (/^\s*$/.test(s)) { flush(); close(); i++; continue; }
    if (/^```/.test(s)) { flush(); close(); let j = i + 1, code = []; while (j < L.length && !/^```/.test(L[j])) code.push(L[j++]);
      h += `<pre class="report">${esc(code.join("\n"))}</pre>`; i = j + 1; continue; }
    if ((m = s.match(/^(#{1,6})\s+(.*)$/))) { flush(); close(); const lv = Math.min(6, m[1].length + 2); h += `<h${lv}>${inlineMd(m[2])}</h${lv}>`; i++; continue; }
    if (/^\s*\|.*\|\s*$/.test(s) && i + 1 < L.length && /^\s*\|?\s*:?-{3,}/.test(L[i + 1])) {
      flush(); close();
      const cells = r => r.trim().replace(/^\|/, "").replace(/\|$/, "").split("|").map(x => x.trim());
      h += "<table><thead><tr>" + cells(s).map(x => `<th>${inlineMd(x)}</th>`).join("") + "</tr></thead><tbody>";
      i += 2;
      while (i < L.length && /^\s*\|.*\|\s*$/.test(L[i])) { h += "<tr>" + cells(L[i]).map(x => `<td>${inlineMd(x)}</td>`).join("") + "</tr>"; i++; }
      h += "</tbody></table>"; continue;
    }
    if ((m = s.match(/^(\s*)([-*]|\d+[.)])\s+(.*)$/))) {
      flush(); const kind = /\d/.test(m[2]) ? "ol" : "ul";
      if (list !== kind) { close(); h += `<${kind}>`; list = kind; }
      h += `<li style="margin-left:${Math.min(60, m[1].length * 8)}px">${inlineMd(m[3])}</li>`; i++; continue;
    }
    if (list && /^\s{2,}\S/.test(s)) { h = h.replace(/<\/li>$/, " " + inlineMd(s.trim()) + "</li>"); i++; continue; }
    para.push(s.trim()); i++;
  }
  flush(); close(); return h;
}
async function loadValidated() {
  if (UI.validated) return;
  const { status, data } = await get("/api/validated");
  if (status !== 200) { $("#validated").innerHTML = `<p class="msg err">Could not read the validated results: ${esc(data.error || status)}</p>`; return; }
  UI.validated = data;
  let h = `<p class="muted">The locked results of every study, shown exactly as stored when the study ended. Just now, each file's md5 was ` +
          `compared with its study's outputs manifest (written when the study ended); a changed file would be marked CHANGED.</p>`;
  data.studies.forEach((s, k) => {
    const bad = s.files.filter(f => f.status !== "verified").length;
    h += `<details class="study" ${k === 0 ? "open" : ""}><summary><span>${esc(s.title)}</span>` +
         `<span class="badge ${bad ? "no" : "ok"}">${bad ? bad + " not verified" : s.files.length === 1 ? "verified" : "all " + s.files.length + " files verified"}</span></summary><div class="inner">`;
    for (const f of s.files) {
      h += `<div class="filehead"><div><b>${esc(f.label)}</b> <span class="path">${esc(f.path || "")}${f.md5 ? " · md5 " + f.md5 : ""}</span></div>` +
           `<span class="badge ${f.status === "verified" ? "ok" : "no"}">${esc(f.status)}</span></div>`;
      if (f.text === undefined) continue;
      if (f.kind === "md") h += `<div class="mdbox">${mdToHtml(f.text)}</div>`;
      else h += `<details><summary class="muted small">Show the full report (${f.text.split("\n").length} lines)</summary><pre class="report">${esc(f.text)}</pre></details>`;
    }
    h += `<p class="muted small">Manifest${s.manifests.length > 1 ? "s" : ""}: ${s.manifests.map(esc).join(", ")}</p></div></details>`;
  });
  h += `<h3 style="margin-top:22px">Figures of the paper and the report</h3><p class="muted small">Drawn from the locked results by their own scripts; ` +
       `the comparison-across-settings figures were redrawn by make_report_figures.sh, which checks them against the printed copies.</p><div class="gallery">` +
       data.figures.map(f => `<div class="fig"><img src="/api/vfile?id=${encodeURIComponent(f.id)}" alt="${esc(f.name)}" data-cap="${esc(f.title)}">` +
         `<div class="cap">${esc(f.title)} <span class="muted small">(${esc(f.name)})</span></div></div>`).join("") + `</div>`;
  $("#validated").innerHTML = h;
  $$("#validated .fig img").forEach(im => im.onclick = () => lightbox(im.src, im.dataset.cap));
}

// ------------------------------------------------------------------ the network animation
class NetAnim {
  constructor() {
    this.cv = $("#cv"); this.ctx = this.cv.getContext("2d"); this.tl = $("#tl"); this.tctx = this.tl.getContext("2d");
    this.A = null; this.t = 0; this.playing = false; this.speed = 30; this.yaw = -0.62; this.pitch = 0.42; this.zoom = 1;
    this.sel = null; this.hover = null; this.follow = null; this.thr = 0; this.dirty = true; this.lastTs = null; this.lastSide = 0;
    this.opt = { tx: true, obs: false, col: false, sus: true, rev: false };
    this.bind();
    new ResizeObserver(() => this.fit()).observe($("#canvasbox"));
    requestAnimationFrame(ts => this.frame(ts));
  }
  message(html) { const m = $("#animMsg"); m.innerHTML = html; m.classList.remove("hidden"); }
  unload() { this.A = null; this.playing = false; this.follow = null; this.updatePlay(); $("#story").classList.add("hidden"); }
  setThreshold(th) { this.thr = th; this.dirty = true; this.sideAt = 0; }

  load(A) {
    this.A = A; const D0 = A.dec, n = A.n;
    const F = a => Float64Array.from(a, v => v / 1000), I = a => Int32Array.from(a);
    const D = this.d = { t: F(D0.t), node: I(D0.node), pkt: I(D0.pkt), up: I(D0.up), act: Uint8Array.from(D0.act) };
    this.r = { t: F(A.rx.t), node: I(A.rx.node), tx: I(A.rx.tx), pkt: I(A.rx.pkt) };
    this.u = { t: F(A.und.t), node: I(A.und.node), tx: I(A.und.tx) };
    this.o = { t: F(A.obs.t), o: I(A.obs.o), x: I(A.obs.x), pkt: I(A.obs.pkt), out: Uint8Array.from(A.obs.out), bad: Uint8Array.from(A.obs.bad) };
    const P = A.packets;
    this.p = { src: P.src, pk: P.pk, t0: P.t0.map(v => v / 1000), fate: P.fate, tEnd: P.t_end.map(v => v === null ? null : v / 1000) };
    this.T = A.T; const N = D.t.length;
    const tx = new Map();                                  // when each node sent each packet (ORIGIN or FWD)
    for (let i = 0; i < N; i++) if (D.act[i] <= 1) { const k = D.pkt[i] * 4096 + D.node[i]; if (!tx.has(k)) tx.set(k, D.t[i]); }
    this.hop0 = new Float64Array(N); this.hop1 = new Float64Array(N);
    for (let i = 0; i < N; i++) {                          // the copy left the upstream at hop0 and arrived here at hop1
      if (D.act[i] === 0) { this.hop0[i] = this.hop1[i] = D.t[i]; continue; }
      const t0 = tx.get(D.pkt[i] * 4096 + D.up[i]);
      if (t0 === undefined || t0 > D.t[i]) { this.hop0[i] = this.hop1[i] = D.t[i]; continue; }
      const a = this.posAt(D.up[i], t0), b = this.posAt(D.node[i], t0);
      this.hop0[i] = t0; this.hop1[i] = Math.min(D.t[i], t0 + Math.hypot(a[0] - b[0], a[1] - b[1], a[2] - b[2]) / A.sound);
    }
    this.byPkt = new Map(); for (let i = 0; i < N; i++) { const k = D.pkt[i]; if (!this.byPkt.has(k)) this.byPkt.set(k, []); this.byPkt.get(k).push(i); }
    this.rxByPkt = new Map(); for (let i = 0; i < this.r.t.length; i++) { const k = this.r.pkt[i]; if (!this.rxByPkt.has(k)) this.rxByPkt.set(k, []); this.rxByPkt.get(k).push(i); }
    const pick = f => { const out = []; for (let i = 0; i < N; i++) if (f(i)) out.push(D.t[i]); return Float64Array.from(out); };
    this.tSent = pick(i => D.act[i] === 0); this.tDrop = pick(i => D.act[i] === 3);
    this.tDel = Float64Array.from(this.p.tEnd.filter((v, k) => this.p.fate[k] === 1 && v !== null)).sort();
    const ot = (f) => { const out = []; for (let i = 0; i < this.o.t.length; i++) if (f(i)) out.push(this.o.t[i]); return Float64Array.from(out); };
    this.tMatch = ot(i => this.o.out[i] === 0); this.tSilG = ot(i => this.o.out[i] === 1 && !this.o.bad[i]); this.tSilB = ot(i => this.o.out[i] === 1 && this.o.bad[i]);
    this.ns = Array.from({ length: n + 1 }, () => ({ fwd: 0, drop: 0, stand: 0, out: 0, about: [0, 0, 0], made: 0, src: false }));
    for (let i = 0; i < N; i++) { const s = this.ns[D.node[i]], a = D.act[i]; if (a === 1) s.fwd++; else if (a === 3) s.drop++; else if (a === 2 || a === 5) s.stand++; else if (a === 6) s.out++; }
    for (let i = 0; i < this.o.t.length; i++) { this.ns[this.o.x[i]].about[this.o.out[i] === 0 ? 0 : (this.o.bad[i] ? 2 : 1)]++; this.ns[this.o.o[i]].made++; }
    A.sources.forEach(a => { if (this.ns[a]) this.ns[a].src = true; });
    this.ins = new Set(A.truth.insiders); this.drp = new Set(A.truth.droppers); this.uni = new Set(A.universe);
    this.evT = A.evol.T; this.ev = A.evol[A.lead || "v4"];
    this.t = 0; this.follow = null; this.sel = null; this.playing = false; this.updatePlay();
    $("#time").max = this.T; $("#animMsg").classList.add("hidden"); $("#story").classList.add("hidden"); $("#f_off").classList.add("hidden");
    $("#f_del").disabled = !A.examples.deliver; $("#f_drop").disabled = !A.examples.drop; $("#f_col").disabled = !A.examples.collision;
    this.legend(); this.fit(); this.tlCache = null; this.dirty = true; this.sideAt = 0;
    this.applyHash();
  }
  applyHash() {                                            // links such as #t=1500&rev=1&follow=drop (also used for checks)
    const h = new URLSearchParams(location.hash.slice(1)); if (![...h.keys()].length || this.hashDone) return; this.hashDone = true;
    for (const [k, id] of [["obs", "o_obs"], ["col", "o_col"], ["rev", "o_rev"], ["sus", "o_sus"], ["tx", "o_tx"]]) {
      if (h.has(k)) { const on = h.get(k) === "1"; this.opt[k] = on; $("#" + id).checked = on; }
    }
    if (h.has("speed")) { this.speed = Number(h.get("speed")); $("#speed").value = h.get("speed"); }
    if (h.has("view")) { $("#view").value = h.get("view"); $("#view").onchange({ target: $("#view") }); }
    if (h.has("sel")) this.sel = Number(h.get("sel"));
    const f = h.get("follow"), X = this.A.examples;
    if (f === "deliver" && X.deliver) this.followPacket(X.deliver.pkt);
    else if (f === "drop" && X.drop) this.followPacket(X.drop.pkt);
    else if (f === "col" && X.collision) this.followPacket(X.collision.pkt, X.collision);
    if (h.has("t")) { this.t = Number(h.get("t")); this.playing = h.get("play") === "1"; this.updatePlay(); }
    this.legend(); this.dirty = true;
  }

  // ---------------------------------------------------------------- geometry
  posAt(a, t) {
    const F = this.A.pos, dt = this.A.dt_pos, kmax = F.length - 1;
    const k = clamp((t - 0.5) / dt, 0, kmax), i = Math.floor(k), j = Math.min(i + 1, kmax), w = k - i, b = (a - 1) * 3, fi = F[i], fj = F[j];
    return [fi[b] + (fj[b] - fi[b]) * w, fi[b + 1] + (fj[b + 1] - fi[b + 1]) * w, fi[b + 2] + (fj[b + 2] - fi[b + 2]) * w];
  }
  rot(x, y, z) {                                          // z is the depth below the surface; the surface is drawn on top
    const X = x - 1500, Y = y - 1500, Z = 1250 - z, cy = Math.cos(this.yaw), sy = Math.sin(this.yaw), cp = Math.cos(this.pitch), sp = Math.sin(this.pitch);
    const x1 = X * cy - Y * sy, y1 = X * sy + Y * cy;
    return [x1, Z * cp + y1 * sp, -Z * sp + y1 * cp];
  }
  layout() {
    let x0 = 1e9, x1 = -1e9, y0 = 1e9, y1 = -1e9;
    for (const x of [0, 3000]) for (const y of [0, 3000]) for (const z of [0, 2500]) {
      const q = this.rot(x, y, z); x0 = Math.min(x0, q[0]); x1 = Math.max(x1, q[0]); y0 = Math.min(y0, q[1]); y1 = Math.max(y1, q[1]);
    }
    const m = 30; this.s = Math.min((this.W - 2 * m) / (x1 - x0), (this.H - 2 * m - 30) / (y1 - y0)) * this.zoom;
    this.ox = this.W / 2 - this.s * (x0 + x1) / 2; this.oy = this.H / 2 + 12 + this.s * (y0 + y1) / 2;
  }
  P(x, y, z) { const q = this.rot(x, y, z); return [this.ox + this.s * q[0], this.oy - this.s * q[1], q[2]]; }
  fit() {
    const dpr = window.devicePixelRatio || 1, r = this.cv.getBoundingClientRect(), tr = this.tl.getBoundingClientRect();
    this.W = Math.max(300, r.width); this.H = Math.max(240, r.height); this.TW = Math.max(300, tr.width); this.TH = Math.max(60, tr.height);
    this.cv.width = Math.round(this.W * dpr); this.cv.height = Math.round(this.H * dpr); this.ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.tl.width = Math.round(this.TW * dpr); this.tl.height = Math.round(this.TH * dpr); this.tctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    this.tlCache = null; this.dirty = true;
    if (this.A) { try { this.draw(); this.timeline(); } catch (e) { this.fail(e); } }   // resizing clears a canvas: redraw now
  }
  fail(e) {                                                // VS Code's built-in browser has no console: say it on the page
    console.error(e); this.playing = false; this.updatePlay();
    this.message(`The animation stopped on an error: ${esc(e && e.message ? e.message : e)}<br><br>Reload the dashboard tab to continue.`);
  }

  // ---------------------------------------------------------------- scores
  scoreAt(a, t) {
    if (!this.A) return null;
    if (t >= this.T - 1e-6) { const v = this.A.final[this.A.lead || "v4"][a]; return v === undefined ? null : v; }
    const k = upperBound(this.evT, t) - 1; if (k < 0) return null;
    const v = this.ev[k][a]; return v === undefined ? null : v;
  }
  evidenceTime(t) { if (t >= this.T - 1e-6) return this.T; const k = upperBound(this.evT, t) - 1; return k < 0 ? null : this.evT[k]; }

  // ---------------------------------------------------------------- loop
  frame(ts) {
    requestAnimationFrame(t2 => this.frame(t2));
    if (!this.A) { this.lastTs = ts; return; }
    if (this.playing && this.lastTs !== null) {
      const dt = Math.min(0.1, (ts - this.lastTs) / 1000), F = this.follow;
      this.t += dt * (F ? F.speed : this.speed);
      if (F && this.t > F.t1 + 1.5) { this.t = F.t1 + 1.5; this.playing = false; this.updatePlay(); }
      if (this.t >= this.T) { this.t = this.T; this.playing = false; this.updatePlay(); }
      this.dirty = true;
    }
    this.lastTs = ts;
    if (!this.dirty) return;
    this.dirty = false;
    try {
      this.draw(); this.timeline();
      if (ts - this.lastSide > 160 || !this.playing) { this.lastSide = ts; this.side(); }
    } catch (e) { this.fail(e); return; }
    $("#time").value = this.t;
    $("#tlabel").textContent = `${this.t.toFixed(1)} s (${(this.t / 60).toFixed(1)} min)`;
  }
  updatePlay() { $("#play").innerHTML = this.playing ? "&#10074;&#10074;" : "&#9654;"; }

  // ---------------------------------------------------------------- drawing primitives
  line(a, b, col, al, w, dash) {
    const c = this.ctx; c.strokeStyle = rgba(col, al); c.lineWidth = w; c.setLineDash(dash || []);
    c.beginPath(); c.moveTo(a[0], a[1]); c.lineTo(b[0], b[1]); c.stroke(); c.setLineDash([]);
  }
  dot(p, col, r) { const c = this.ctx; c.fillStyle = col; c.beginPath(); c.arc(p[0], p[1], r, 0, 7); c.fill(); }
  ringAt(p, r, col, al, w) { const c = this.ctx; c.strokeStyle = rgba(col, al); c.lineWidth = w; c.beginPath(); c.arc(p[0], p[1], Math.max(0.5, r), 0, 7); c.stroke(); }
  wave(node, age, persist, col, real) {                    // an acoustic transmission: 1 km range, sound at 1500 m/s
    const p = this.scr[node]; if (age < 0) return;
    const R = this.A.range * this.s;
    if (real || (this.follow ? true : this.speed <= 5)) {
      const r = Math.min(age * this.A.sound, this.A.range) * this.s, grow = age * this.A.sound < this.A.range;
      this.ringAt(p, r, col, grow ? 0.55 : 0.5 * (1 - age / persist), grow ? 1.6 : 1);
    } else {
      const u = age / persist; if (u > 1) return;
      this.ringAt(p, R * Math.min(1, 0.25 + 2.5 * u), col, 0.35 * (1 - u), 1.2);
    }
  }
  cross(p, col, al) {
    const c = this.ctx, s = 6; c.strokeStyle = rgba(col, al); c.lineWidth = 2.6;
    c.beginPath(); c.moveTo(p[0] - s, p[1] - s); c.lineTo(p[0] + s, p[1] + s); c.moveTo(p[0] + s, p[1] - s); c.lineTo(p[0] - s, p[1] + s); c.stroke();
  }
  label(p, text, col, al) {                               // labels move up until they no longer overlap one already drawn
    const c = this.ctx; c.font = "600 12px Segoe UI, Arial"; c.textAlign = "left";
    const w = c.measureText(text).width + 8, x = p[0] + 9; let y = p[1] - 21;
    const hit = yy => this.placed.some(r => x < r[0] + r[2] && r[0] < x + w && yy < r[1] + 17 && r[1] < yy + 17);
    for (let k = 0; k < 6 && hit(y); k++) y -= 19;
    this.placed.push([x, y, w]);
    if (y < p[1] - 21) this.line([p[0] + 3, p[1] - 3], [x, y + 17], col, 0.5 * al, 1);
    c.fillStyle = rgba("#070d17", 0.82 * al); c.fillRect(x, y, w, 17);
    c.fillStyle = rgba(col, al); c.fillText(text, x + 4, y + 13);
  }
  pipe(node, ttx, al) {                                    // HH-VBF: a pipe of 400 m radius from this relay towards the sink
    const a = this.posAt(node, ttx), A_ = this.P(a[0], a[1], a[2]), s = this.posAt(this.A.sink, ttx), B_ = this.P(s[0], s[1], s[2]);
    const dx = B_[0] - A_[0], dy = B_[1] - A_[1], L = Math.hypot(dx, dy) || 1, w = this.A.pipe * this.s, nx = -dy / L * w, ny = dx / L * w;
    const c = this.ctx; c.fillStyle = rgba(C.hop, 0.07 * al); c.strokeStyle = rgba(C.hop, 0.35 * al); c.lineWidth = 1; c.setLineDash([5, 5]);
    c.beginPath(); c.moveTo(A_[0] + nx, A_[1] + ny); c.lineTo(B_[0] + nx, B_[1] + ny); c.lineTo(B_[0] - nx, B_[1] - ny); c.lineTo(A_[0] - nx, A_[1] - ny);
    c.closePath(); c.fill(); c.stroke();
    c.beginPath(); c.moveTo(A_[0], A_[1]); c.lineTo(B_[0], B_[1]); c.strokeStyle = rgba(C.hop, 0.25 * al); c.stroke(); c.setLineDash([]);
  }

  draw() {
    const c = this.ctx, t = this.t; this.layout(); this.placed = [];
    c.clearRect(0, 0, this.W, this.H);
    this.box();
    const n = this.A.n; this.scr = new Array(n + 1);
    for (let a = 1; a <= n; a++) { const p = this.posAt(a, t); this.scr[a] = this.P(p[0], p[1], p[2]); }
    const persist = Math.max(1.5, Math.min(40, this.speed * 0.8));
    if (this.follow) this.drawFollow(t);
    else {
      if (this.opt.obs) this.drawObs(t, persist);
      if (this.opt.col) this.drawCol(t, persist);
      if (this.opt.tx) this.drawTraffic(t, persist);
    }
    this.nodes(t);
    this.hud(t);
  }
  box() {
    const c = this.ctx, E = [[0, 0, 0], [3000, 0, 0], [3000, 3000, 0], [0, 3000, 0]].map(q => this.P(...q)),
          B = [[0, 0, 2500], [3000, 0, 2500], [3000, 3000, 2500], [0, 3000, 2500]].map(q => this.P(...q));
    c.fillStyle = rgba(C.surf, 0.10); c.beginPath(); E.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.closePath(); c.fill();
    c.strokeStyle = rgba(C.surf, 0.6); c.lineWidth = 1.2; c.stroke();
    c.strokeStyle = rgba(C.box, 0.9); c.lineWidth = 1; c.beginPath();
    B.forEach((p, i) => i ? c.lineTo(p[0], p[1]) : c.moveTo(p[0], p[1])); c.closePath();
    for (let i = 0; i < 4; i++) { c.moveTo(E[i][0], E[i][1]); c.lineTo(B[i][0], B[i][1]); }
    c.stroke();
    c.font = "11px Segoe UI, Arial"; c.fillStyle = C.muted; c.textAlign = "left";
    const lab = E.reduce((a, b) => (b[1] < a[1] ? b : a));
    c.fillText("sea surface", lab[0] + 6, lab[1] - 6);
    const bot = B.reduce((a, b) => (b[1] > a[1] ? b : a));
    c.fillText("2.5 km deep", bot[0] + 6, bot[1] + 14);
    const e01 = [(E[0][0] + E[1][0]) / 2, (E[0][1] + E[1][1]) / 2];
    c.fillText("3 km", e01[0] + 4, e01[1] - 4);
  }
  drawTraffic(t, persist) {
    const D = this.d, lo = lowerBound(D.t, t - persist - 1), hi = upperBound(D.t, t + 8);
    for (let i = lo; i < hi; i++) {
      const a = D.act[i]; if (a === 2 || a >= 5) continue;             // stand-downs and out-of-pipe copies: only when following
      const td = D.t[i];
      if (a === 0) { if (td <= t) this.wave(D.node[i], t - td, persist, C.hop); continue; }
      const h0 = this.hop0[i], h1 = this.hop1[i]; if (h0 > t) continue;
      const col = a === 3 ? C.drop : a === 4 ? C.deliver : C.hop, A_ = this.scr[D.up[i]], B_ = this.scr[D.node[i]];
      if (t < h1) { const w = (t - h0) / Math.max(1e-6, h1 - h0); this.line(A_, B_, col, 0.25, 1); this.dot([A_[0] + (B_[0] - A_[0]) * w, A_[1] + (B_[1] - A_[1]) * w], col, 3); continue; }
      const age = t - h1; if (age > persist) continue;
      const al = 1 - age / persist;
      this.line(A_, B_, col, 0.85 * al, a === 3 ? 2 : 1.4, a === 3 ? [5, 4] : null);
      if (a === 1 && td <= t) this.wave(D.node[i], t - td, persist, C.hop);
      if (a === 3 && td <= t) this.cross(B_, C.drop, Math.max(0.35, al));
      if (a === 4) this.ringAt(B_, 6 + 10 * Math.min(1, age / 2), C.deliver, al, 2);
    }
  }
  drawObs(t, persist) {
    const O = this.o, lo = lowerBound(O.t, t - persist), hi = upperBound(O.t, t);
    for (let i = lo; i < hi; i++) {
      const al = 1 - (t - O.t[i]) / persist, a = this.scr[O.o[i]], b = this.scr[O.x[i]];
      if (O.out[i] === 0) this.line(a, b, C.match, 0.45 * al, 1);
      else if (!O.bad[i]) this.line(a, b, C.silent, 0.75 * al, 1.4);
      else this.line(a, b, C.busy, 0.5 * al, 1, [2, 3]);
    }
  }
  drawCol(t, persist) {
    const U = this.u, lo = lowerBound(U.t, t - persist), hi = upperBound(U.t, t);
    for (let i = lo; i < hi; i++) { const al = 1 - (t - U.t[i]) / persist; this.ringAt(this.scr[U.node[i]], 7, C.coll, 0.8 * al, 1.6); }
  }
  drawFollow(t) {
    const F = this.follow, list = this.byPkt.get(F.pkt) || [], D = this.d;
    for (const i of list) { const a = D.act[i], td = D.t[i]; if (a <= 1 && td <= t && t - td < 3.5) this.pipe(D.node[i], td, 1 - (t - td) / 3.5); }
    for (const j of this.rxByPkt.get(F.pkt) || []) {
      const tr = this.r.t[j]; if (tr <= t && t - tr < 2) this.ringAt(this.scr[this.r.node[j]], 5, C.text, 0.6 * (1 - (t - tr) / 2), 1);
    }
    for (const i of list) {
      const a = D.act[i], td = D.t[i];
      if (a === 0) { if (td <= t) { this.wave(D.node[i], t - td, 3, C.hop, true); if (t - td < 2.5) this.label(this.scr[D.node[i]], "source sends", C.hop, 1); } continue; }
      const h0 = this.hop0[i], h1 = this.hop1[i]; if (h0 > t) continue;
      const A_ = this.scr[D.up[i]], B_ = this.scr[D.node[i]];
      if (a === 2 || a >= 5) {
        if (td <= t && t - td < 2.5) { const al = 1 - (t - td) / 2.5; this.ringAt(B_, 6, C.stand, al, 1.4); if (a !== 6) this.label(B_, "stands down", C.stand, al); }
        continue;
      }
      const col = a === 3 ? C.drop : a === 4 ? C.deliver : C.hop;
      if (t < h1) { const w = (t - h0) / Math.max(1e-6, h1 - h0); this.line(A_, B_, col, 0.3, 1); this.dot([A_[0] + (B_[0] - A_[0]) * w, A_[1] + (B_[1] - A_[1]) * w], col, 4.5); continue; }
      this.line(A_, B_, col, 0.95, a === 3 ? 2.6 : 2.4, a === 3 ? [6, 4] : null);
      if (td > t) this.label(B_, `waits ${(td - t).toFixed(2)} s (hold time)`, col === C.drop ? C.hop : col, 0.95);
      else if (a === 1) { this.wave(D.node[i], t - td, 3, C.hop, true); if (t - td < 2) this.label(B_, "relays", C.hop, 1); }
      else if (a === 3) { this.cross(B_, C.drop, 1); this.label(B_, "DROPS it", C.drop, 1); }
      else if (a === 4) { this.ringAt(B_, 8 + 6 * Math.min(1, (t - td) / 2), C.deliver, 1, 2.4); this.label(B_, "delivered to the sink", C.deliver, 1); }
    }
    const X = F.col;
    if (X && t >= X.t_fwd - 0.2) {
      const o = this.scr[X.o], x = this.scr[X.x];
      this.ringAt(o, 11, C.observer, 1, 2.4); this.ringAt(x, 11, C.flag, 1, 2.4);
      if (t >= X.t_rx) {
        for (const k of X.interferers) if (this.scr[k]) { this.ringAt(this.scr[k], 10, C.coll, 1, 2); this.line(this.scr[k], o, C.coll, 0.7, 1.4, [3, 3]); }
        this.label(o, `observer ${X.o}: collision, cannot decode`, C.coll, 1);
      } else this.label(o, `observer ${X.o} listens`, C.observer, 1);
    }
  }
  nodes(t) {
    const c = this.ctx, n = this.A.n, order = [];
    for (let a = 1; a <= n; a++) order.push(a);
    order.sort((p, q) => this.scr[q][2] - this.scr[p][2]);
    const chain = this.follow ? new Set((this.byPkt.get(this.follow.pkt) || []).filter(i => this.d.act[i] <= 4 && this.d.act[i] !== 2).map(i => this.d.node[i])) : null;
    for (const a of order) {
      const p = this.scr[a];
      if (a === this.A.sink) { this.star(p, 9); continue; }
      const sc = this.opt.sus ? this.scoreAt(a, t) : null, flagged = sc !== null && sc > this.thr;
      if (sc !== null && this.thr > 0) {
        const u = clamp(sc / this.thr, 0, 1.6);
        if (u > 0.4) { c.fillStyle = rgba(C.flag, 0.08 + 0.25 * (u - 0.4)); c.beginPath(); c.arc(p[0], p[1], 5 + 9 * (u - 0.4), 0, 7); c.fill(); }
      }
      let col = this.ns[a].src ? C.source : C.honest;
      if (this.opt.rev && this.ins.has(a)) col = this.drp.has(a) ? C.dropper : C.insider;
      const dim = chain && !chain.has(a) ? 0.45 : 1;
      c.fillStyle = rgba(col, dim); c.beginPath(); c.arc(p[0], p[1], this.ns[a].src ? 4.4 : 3.6, 0, 7); c.fill();
      if (this.ns[a].src) this.ringAt(p, 6.5, C.source, 0.7 * dim, 1);
      if (flagged) this.ringAt(p, 8, C.flag, 1, 2.4);
      if (this.opt.rev && this.drp.has(a)) this.ringAt(p, 11, C.dropper, 0.95, 1.8);
      if (a === this.sel) this.ringAt(p, 13, "#ffffff", 0.95, 1.5);
      if (a === this.hover || a === this.sel || flagged || (chain && chain.has(a))) {
        c.font = "11px Segoe UI, Arial"; c.fillStyle = rgba(C.text, 0.9); c.textAlign = "left"; c.fillText(String(a), p[0] + 7, p[1] + 13);
      }
    }
  }
  star(p, r) {
    const c = this.ctx; c.fillStyle = C.sink; c.beginPath();
    for (let k = 0; k < 10; k++) { const a = -Math.PI / 2 + k * Math.PI / 5, rr = k % 2 ? r * 0.45 : r; c.lineTo(p[0] + rr * Math.cos(a), p[1] + rr * Math.sin(a)); }
    c.closePath(); c.fill(); c.font = "600 11px Segoe UI, Arial"; c.fillStyle = C.sink; c.textAlign = "left"; c.fillText("sink", p[0] + 11, p[1] - 6);
  }
  hud(t) {
    const c = this.ctx, A = this.A; c.font = "12px Segoe UI, Arial"; c.textAlign = "left"; c.fillStyle = C.text;
    c.fillText(`Network ${A.seed} · ${A.description}`, 12, 20);
    const ev = this.evidenceTime(t);
    c.fillStyle = C.muted;
    c.fillText(this.follow ? `Slow motion (${this.follow.speed}x): one packet, step by step` :
               `Speed ${this.speed}x · ${this.opt.sus ? (ev === null ? "CCMF scores start at 300 s (too little evidence before)" : `CCMF scores from the evidence up to ${ev} s`) : ""}`, 12, 37);
    c.textAlign = "right"; c.fillText("drag to rotate · scroll to zoom · click a node", this.W - 12, 20);
  }

  // ---------------------------------------------------------------- timeline
  timeline() {
    const c = this.tctx, W = this.TW, H = this.TH, T = this.T, m = { l: 48, r: 14, t: 24, b: 20 }, pw = W - m.l - m.r, ph = H - m.t - m.b;
    if (!this.tlCache) {
      const oc = document.createElement("canvas"), dpr = window.devicePixelRatio || 1; oc.width = W * dpr; oc.height = H * dpr;
      const g = oc.getContext("2d"); g.setTransform(dpr, 0, 0, dpr, 0, 0);
      const maxY = Math.max(1, this.tSent.length); g.font = "11px Segoe UI, Arial"; g.strokeStyle = "#1d2d45"; g.fillStyle = C.muted; g.lineWidth = 1;
      for (let k = 0; k <= 2; k++) { const v = Math.round(maxY * k / 2), y = m.t + ph * (1 - v / maxY); g.beginPath(); g.moveTo(m.l, y); g.lineTo(m.l + pw, y); g.stroke(); g.textAlign = "right"; g.fillText(String(v), m.l - 6, y + 4); }
      for (let s = 0; s <= T; s += 500) { g.textAlign = "center"; g.fillText(s + " s", m.l + pw * s / T, H - 5); }
      const series = [[this.tSent, C.hop, "packets sent"], [this.tDel, C.deliver, "delivered to the sink"], [this.tDrop, C.drop, "packet copies dropped by insiders"]];
      let lx = m.l;
      for (const [arr, col, name] of series) {
        g.strokeStyle = col; g.lineWidth = 2; g.beginPath();
        for (let k = 0; k <= 400; k++) { const tt = T * k / 400, v = upperBound(arr, tt), x = m.l + pw * tt / T, y = m.t + ph * (1 - v / maxY); k ? g.lineTo(x, y) : g.moveTo(x, y); }
        g.stroke(); g.fillStyle = col; g.fillRect(lx, 8, 14, 3); g.fillStyle = C.text; g.textAlign = "left";
        const lab = `${name} (${arr.length.toLocaleString()})`; g.fillText(lab, lx + 19, 13); lx += 34 + g.measureText(lab).width;
      }
      this.tlCache = oc; this.tlm = { m, pw, ph };
    }
    c.clearRect(0, 0, W, H); c.drawImage(this.tlCache, 0, 0, W, H);
    const x = m.l + pw * this.t / T; c.strokeStyle = "#ffffff"; c.lineWidth = 1.2; c.beginPath(); c.moveTo(x, m.t - 4); c.lineTo(x, m.t + ph); c.stroke();
  }

  // ---------------------------------------------------------------- side panel
  side() {
    if (!this.A) return;
    const t = this.t, ub = upperBound, sent = ub(this.tSent, t), del = ub(this.tDel, t), drop = ub(this.tDrop, t), col = ub(this.u.t, t);
    const mt = ub(this.tMatch, t), sg = ub(this.tSilG, t), sb = ub(this.tSilB, t);
    $("#stats").innerHTML =
      `<div class="stat"><div class="v">${sent.toLocaleString()}</div><div class="k">packets sent</div></div>` +
      `<div class="stat"><div class="v" style="color:${C.deliver}">${del.toLocaleString()}</div><div class="k">delivered (${sent ? Math.round(100 * del / sent) : 0}%)</div></div>` +
      `<div class="stat"><div class="v" style="color:${C.drop}">${drop.toLocaleString()}</div><div class="k">packet copies dropped by insiders</div></div>` +
      `<div class="stat"><div class="v" style="color:${C.coll}">${col.toLocaleString()}</div><div class="k">collisions at receivers</div></div>` +
      `<div class="stat" style="grid-column: span 2"><div class="v">${(mt + sg + sb).toLocaleString()}</div><div class="k">observer records: ` +
      `<span style="color:${C.match}">${mt.toLocaleString()} heard it relay</span> · <span style="color:${C.silent}">${sg.toLocaleString()} silent, clear channel</span> · ` +
      `<span style="color:${C.busy}">${sb.toLocaleString()} silent, busy channel</span></div></div>`;
    const ev = this.evidenceTime(t), box = $("#suspects");
    if (ev === null) box.innerHTML = `<div class="muted small">No scores before 300 s: too little evidence yet.</div>`;
    else {
      const sc = []; for (const x of this.uni) { const v = this.scoreAt(x, t); if (v !== null) sc.push([v, x]); }
      sc.sort((a, b) => b[0] - a[0]); const top = sc.slice(0, 8), mx = Math.max(this.thr * 1.3, ...(top.length ? [top[0][0]] : [1]));
      box.innerHTML = `<div class="muted small" style="margin-bottom:4px">Evidence up to ${ev} s; white mark = flag threshold ${f3(this.thr, 2)}</div>` + top.map(([v, x]) => {
        const truth = this.opt.rev ? (this.drp.has(x) ? C.dropper : this.ins.has(x) ? C.insider : C.honest) : C.flag;
        return `<div class="row" data-node="${x}"><span>node ${x}</span><span class="bar2"><span style="width:${clamp(100 * v / mx, 0, 100)}%;background:${truth}"></span>` +
               `<i class="thr" style="left:${clamp(100 * this.thr / mx, 0, 100)}%"></i></span><span class="mono">${f3(v, 2)}</span></div>`;
      }).join("") + (this.opt.rev ? `<div class="muted small">Bars: <span style="color:${C.dropper}">dropper</span>, <span style="color:${C.insider}">insider that did not drop</span>, grey honest.</div>` : "");
      $$(".row", box).forEach(r => r.onclick = () => { this.sel = Number(r.dataset.node); this.dirty = true; this.sideAt = 0; });
    }
    this.nodeInfo(t); this.events(t);
  }
  nodeInfo(t) {
    const el = $("#nodeInfo"), a = this.sel;
    if (!a) { el.innerHTML = "Click a node in the network (or a bar above)."; el.className = "nodeinfo muted small"; return; }
    const s = this.ns[a], sc = this.scoreAt(a, t), role = a === this.A.sink ? "the sink" : (s.src ? "a source" : "a sensor node");
    const truth = this.opt.rev ? (this.drp.has(a) ? ` · <b style="color:${C.dropper}">insider that dropped packets</b>` : this.ins.has(a) ? ` · <b style="color:${C.insider}">insider (did not drop)</b>` : " · honest") : "";
    el.className = "nodeinfo small";
    el.innerHTML = `<b>Node ${a}</b>, ${role}${truth}<br>Relayed ${s.fwd} packets, dropped ${s.drop}${this.opt.rev ? "" : " (drops are hidden from the observers)"}, stood down ${s.stand} times.<br>` +
      `Observers' records about it: <span style="color:${C.match}">${s.about[0]} relayed</span>, <span style="color:${C.silent}">${s.about[1]} silent on a clear channel</span>, ` +
      `<span style="color:${C.busy}">${s.about[2]} silent on a busy channel</span>.<br>As an observer it made ${s.made} records.<br>` +
      `CCMF score now: <b>${sc === null ? "not scored yet" : f3(sc, 2)}</b>${sc !== null && sc > this.thr ? ` <b style="color:${C.flag}">FLAGGED</b>` : ""}` +
      (this.uni.has(a) ? "" : "<br><span class='muted'>Never seen as an expected relay, so no observer could judge it.</span>");
  }
  pkName(k) { return `${this.p.src[k]}·${this.p.pk[k]}`; }
  events(t) {
    const el = $("#events"), D = this.d;
    if (this.follow) {
      const F = this.follow, list = (this.byPkt.get(F.pkt) || []).filter(i => D.t[i] <= t), k = F.pkt, fate = this.p.fate[k];
      $("#evTitle").textContent = `Packet ${this.pkName(k)}, step by step`;
      const shown = list.filter(i => D.act[i] !== 6).slice(-14);
      const outN = list.filter(i => D.act[i] === 6).length;
      el.innerHTML = shown.map(i => {
        const a = D.act[i], extra = (a === 1 || a === 3) ? ` after waiting ${(D.t[i] - this.hop1[i]).toFixed(2)} s` : "";
        const who = a === 0 ? `source ${D.node[i]}` : a === 4 ? "sink" : `node ${D.node[i]}`;
        return `<div><span class="t">${D.t[i].toFixed(2)} s</span>${who} ${ACT_TXT[a]}${a > 0 && a !== 4 ? ` (copy from ${D.up[i]})` : a === 4 ? ` from ${D.up[i]}` : ""}${extra}</div>`;
      }).join("") + (outN ? `<div class="muted">${outN} other nodes heard it outside the pipe and ignored it.</div>` : "");
      const end = this.p.tEnd[k], story = $("#story");
      const dropper = [...new Set((this.byPkt.get(k) || []).filter(i => D.act[i] === 3).map(i => D.node[i]))];
      const fateTxt = fate === 1 ? `delivered to the sink after ${(end - this.p.t0[k]).toFixed(1)} s` :
        fate === 2 ? `never reached the sink; ${dropper.length === 1 ? "insider " + dropper[0] + " dropped it" : "insiders " + dropper.join(" and ") + " dropped copies of it"}` :
        "never reached the sink: no relay took it further";
      let txt = `<b>Packet ${this.pkName(k)}</b> from source node ${this.p.src[k]}: ${fateTxt}.<br>`;
      if (F.col) txt += `Honest node ${F.col.x} relays it at ${F.col.t_fwd.toFixed(1)} s. Observer ${F.col.o} is listening, but another transmission arrives at the same moment ` +
                        `(${F.col.interferers.length === 1 ? "node" : "nodes"} ${F.col.interferers.join(", ")}), so it records a silence. Its own receiver reported a failed decode at that moment: CCMF uses that as the channel state ` +
                        `(busy = BAD, clear = GOOD), and drops show up as silences on a clear channel.`;
      else txt += `Each relay waits a hold time that is shorter the better it is placed (further ahead, nearer the pipe axis); nodes that hear a better-placed relay first stand down. ` +
                  (fate === 2 ? `The insider sends nothing: the only trace is a silence where a relay was expected.` : `The dashed band is the 400 m pipe from the current relay towards the sink.`);
      story.innerHTML = txt; story.classList.remove("hidden");
      return;
    }
    $("#evTitle").textContent = "Latest events"; $("#story").classList.add("hidden");
    const out = []; let i = upperBound(D.t, t) - 1;
    while (i >= 0 && out.length < 6 && t - D.t[i] < 600) {
      const a = D.act[i];
      if (a === 0 || a === 1 || a === 3 || a === 4) {
        const k = D.pkt[i], who = a === 0 ? `source ${D.node[i]} sends` : a === 1 ? `node ${D.node[i]} relays` : a === 3 ? `<b style="color:${C.drop}">node ${D.node[i]} drops</b>` : `<span style="color:${C.deliver}">sink receives</span>`;
        out.push(`<div data-pkt="${k}" title="Follow this packet"><span class="t">${D.t[i].toFixed(1)} s</span>${who} packet ${this.pkName(k)}</div>`);
      }
      i--;
    }
    el.innerHTML = out.join("") || `<div class="muted small">Press play.</div>`;
    $$("div[data-pkt]", el).forEach(d => d.onclick = () => this.followPacket(Number(d.dataset.pkt)));
  }

  // ---------------------------------------------------------------- follow a packet
  followPacket(k, col) {
    const list = this.byPkt.get(k); if (!list || !list.length) return;
    const D = this.d; let t1 = D.t[list[0]]; for (const i of list) t1 = Math.max(t1, D.t[i]);
    this.follow = { pkt: k, t0: D.t[list[0]], t1, speed: 0.5, col: col || null };
    this.t = Math.max(0, (col ? col.t_fwd - 0.8 : D.t[list[0]] - 0.3)); this.playing = true; this.updatePlay();
    $("#f_off").classList.remove("hidden"); this.dirty = true; this.sideAt = 0;
  }
  stopFollow() { this.follow = null; $("#f_off").classList.add("hidden"); $("#story").classList.add("hidden"); this.dirty = true; }

  // ---------------------------------------------------------------- input
  nearest(mx, my) {
    if (!this.scr) return null; let best = null, bd = 11;
    for (let a = 1; a < this.scr.length; a++) { const p = this.scr[a], d = Math.hypot(p[0] - mx, p[1] - my); if (d < bd) { bd = d; best = a; } }
    return best;
  }
  bind() {
    const cv = this.cv; let drag = null;
    cv.addEventListener("pointerdown", e => { drag = { x: e.clientX, y: e.clientY, moved: 0, yaw: this.yaw, pitch: this.pitch }; cv.setPointerCapture(e.pointerId); cv.classList.add("drag"); });
    cv.addEventListener("pointermove", e => {
      const r = cv.getBoundingClientRect(), mx = e.clientX - r.left, my = e.clientY - r.top;
      if (drag) {
        const dx = e.clientX - drag.x, dy = e.clientY - drag.y; drag.moved = Math.max(drag.moved, Math.hypot(dx, dy));
        if (drag.moved > 3) { this.yaw = drag.yaw + dx * 0.008; this.pitch = clamp(drag.pitch + dy * 0.008, -0.15, Math.PI / 2); $("#view").value = "3d"; this.dirty = true; }
        return;
      }
      const a = this.nearest(mx, my);
      if (a !== this.hover) { this.hover = a; this.dirty = true; }
      const tip = $("#tip");
      if (a && this.A) {
        const s = this.ns[a], sc = this.scoreAt(a, this.t);
        tip.innerHTML = a === this.A.sink ? "<b>The sink</b> (on the surface)" :
          `<b>Node ${a}</b>${s.src ? " (source)" : ""}${this.opt.rev && this.ins.has(a) ? (this.drp.has(a) ? " · insider, dropped packets" : " · insider, did not drop") : ""}<br>` +
          `relayed ${s.fwd} · stood down ${s.stand}<br>records about it: ${s.about[0]} relayed / ${s.about[1]} clear silent / ${s.about[2]} busy silent<br>` +
          `CCMF score now: ${sc === null ? "–" : f3(sc, 2)}${sc !== null && sc > this.thr ? " (flagged)" : ""}`;
        tip.style.left = Math.min(mx + 14, this.W - 300) + "px"; tip.style.top = (my + 14) + "px"; tip.classList.remove("hidden");
      } else tip.classList.add("hidden");
    });
    const up = e => {
      if (!drag) return; cv.classList.remove("drag");
      if (drag.moved <= 3) { const r = cv.getBoundingClientRect(), a = this.nearest(e.clientX - r.left, e.clientY - r.top); this.sel = a === this.sel ? null : a; this.dirty = true; this.sideAt = 0; this.side(); }
      drag = null;
    };
    cv.addEventListener("pointerup", up); cv.addEventListener("pointercancel", () => { drag = null; cv.classList.remove("drag"); });
    cv.addEventListener("pointerleave", () => { $("#tip").classList.add("hidden"); if (this.hover) { this.hover = null; this.dirty = true; } });
    cv.addEventListener("wheel", e => { e.preventDefault(); this.zoom = clamp(this.zoom * (e.deltaY < 0 ? 1.1 : 1 / 1.1), 0.6, 4); this.dirty = true; }, { passive: false });
    const seek = e => { if (!this.A || !this.tlm) return; const r = this.tl.getBoundingClientRect(), { m, pw } = this.tlm; this.t = clamp((e.clientX - r.left - m.l) / pw, 0, 1) * this.T; this.dirty = true; };
    let tdrag = false;
    this.tl.addEventListener("pointerdown", e => { tdrag = true; this.tl.setPointerCapture(e.pointerId); seek(e); });
    this.tl.addEventListener("pointermove", e => { if (tdrag) seek(e); });
    this.tl.addEventListener("pointerup", () => { tdrag = false; });
    $("#play").onclick = () => { if (!this.A) return; if (this.t >= this.T) this.t = 0; this.playing = !this.playing; this.updatePlay(); this.dirty = true; };
    $("#time").addEventListener("input", e => { this.t = Number(e.target.value); this.dirty = true; });
    $("#speed").onchange = e => { this.speed = Number(e.target.value); this.dirty = true; };
    $("#view").onchange = e => {
      const v = e.target.value; [this.yaw, this.pitch] = v === "top" ? [0, Math.PI / 2] : v === "side" ? [0, 0] : [-0.62, 0.42]; this.zoom = 1; this.dirty = true;
    };
    for (const [id, k] of [["o_tx", "tx"], ["o_obs", "obs"], ["o_col", "col"], ["o_sus", "sus"], ["o_rev", "rev"]]) {
      $("#" + id).onchange = e => { this.opt[k] = e.target.checked; this.dirty = true; this.sideAt = 0; this.side(); this.legend(); };
    }
    $("#f_del").onclick = () => this.A && this.A.examples.deliver && this.followPacket(this.A.examples.deliver.pkt);
    $("#f_drop").onclick = () => this.A && this.A.examples.drop && this.followPacket(this.A.examples.drop.pkt);
    $("#f_col").onclick = () => { const X = this.A && this.A.examples.collision; if (X && X.pkt !== null) this.followPacket(X.pkt, X); };
    $("#f_off").onclick = () => this.stopFollow();
    document.addEventListener("keydown", e => {
      if (e.code === "Space" && !/INPUT|SELECT|TEXTAREA|BUTTON/.test(document.activeElement.tagName) && $("#tab-anim").classList.contains("active")) { e.preventDefault(); $("#play").click(); }
    });
  }
  legend() {
    const it = [[C.honest, "sensor node", "dot"], [C.source, "source", "dot"], [C.sink, "sink (surface)", "dot"], [C.hop, "packet relayed / acoustic transmission", "line"],
                [C.drop, "drop by an insider (✕)", "line"], [C.deliver, "delivered to the sink", "line"], [C.flag, "flagged by CCMF (ring; glow = suspicion)", "ring"]];
    if (this.opt.obs) it.push([C.match, "record: heard it relay", "line"], [C.silent, "record: silent, clear channel", "line"], [C.busy, "record: silent, busy channel", "dash"]);
    if (this.opt.col) it.push([C.coll, "collision (undecodable reception)", "ring"]);
    if (this.opt.rev) it.push([C.dropper, "insider that dropped (truth)", "dot"], [C.insider, "insider that did not drop (truth)", "dot"]);
    $("#legend").innerHTML = it.map(([c, l, k]) => `<span><i style="${k === "dot" ? `background:${c};width:10px;height:10px;border-radius:50%` :
      k === "ring" ? `border:2px solid ${c};width:10px;height:10px;border-radius:50%` : k === "dash" ? `border-top:2px dashed ${c};height:0` : `background:${c};height:3px`}"></i>${esc(l)}</span>`).join("");
  }
}

// ------------------------------------------------------------------ start
function tabs() {
  $$(".tabs button").forEach(b => b.onclick = () => {
    $$(".tabs button").forEach(x => x.classList.toggle("active", x === b));
    $$(".tab").forEach(x => x.classList.toggle("active", x.id === "tab-" + b.dataset.tab));
    if (b.dataset.tab === "validated") loadValidated();
    if (b.dataset.tab === "anim" && anim) anim.fit();
    if (b.dataset.tab === "results" && UI.scores) renderThreshold();
  });
}
async function init() {
  tabs();
  anim = new NetAnim();
  $("#lightbox").onclick = () => $("#lightbox").classList.add("hidden");
  $("#runSel").onchange = e => loadRun(e.target.value);
  $("#setSel").onchange = e => { UI.setIdx = Number(e.target.value); renderThreshold(); renderTop(); loadAnim(UI.runName, UI.setIdx); };
  $("#runBtn").onclick = async () => {
    const msg = $("#paramMsg"); msg.dataset.sticky = "1";
    const r = await post("/api/start", { params: formValues() });
    msg.className = "msg " + (r.ok ? "ok" : "err"); msg.textContent = r.ok ? "Run started: follow it on the right of this panel and in the log." : r.error;
    if (r.ok) UI.formDirty = false;
    setTimeout(() => { msg.dataset.sticky = ""; }, 6000);
  };
  $("#saveBtn").onclick = async () => {
    const msg = $("#paramMsg"); msg.dataset.sticky = "1"; const r = await post("/api/save", { params: formValues() });
    msg.className = "msg " + (r.ok ? "ok" : "err"); msg.textContent = r.ok ? "Saved to parameters.ini." : r.error; if (r.ok) UI.formDirty = false;
    setTimeout(() => { msg.dataset.sticky = ""; }, 6000);
  };
  $("#stopBtn").onclick = async () => { const r = await post("/api/stop"); if (!r.ok) $("#paramMsg").textContent = r.error; };
  $("#autorun").onchange = e => post("/api/autorun", { on: e.target.checked });
  const { data: spec } = await get("/api/spec"); UI.spec = spec; buildForm(spec);
  await refreshRuns();
  const st = await get("/api/state"); UI.state = st.data; renderState(st.data); UI.lastJob = st.data.job;
  const want = new URLSearchParams(location.hash.slice(1)).get("run"), wantSet = new URLSearchParams(location.hash.slice(1)).get("set");
  const pickRun = UI.runs.find(r => r.name === want) || UI.runs.find(r => r.anim === "ready") || UI.runs.find(r => r.anim === "possible") || UI.runs[0];
  UI.pendingSet = pickRun && pickRun.name === want && wantSet !== null ? Number(wantSet) : null;
  if (pickRun) await selectRun(pickRun.name);
  else anim.message("No run yet: press Run simulation on the left.");
  UI.lastRunsCheck = Date.now();
  const tab = new URLSearchParams(location.hash.slice(1)).get("tab");
  if (tab) { const b = $(`.tabs button[data-tab="${tab}"]`); if (b) b.click(); }
  poll();
}
init();
})();
