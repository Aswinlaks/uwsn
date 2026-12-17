"""The final methods of the paper, for the live demonstration: CCMF v7 and the six adapted published methods of
validation 9 (Tier 6, OSF osf.io/wuqbz), plus CCMF v4 for reference.

Nothing here is new method code. Every score comes from validation 9's frozen code (phase3_tier6_2026-11-26/code and
the frozen Tier 1-5 code it imports, read only), called exactly as its ft6_val.score_net calls it, with the channel's
frozen calibration and flag thresholds read from validation 9's locked results (md5-checked against its outputs
manifest). The standard and the noisy channel are supported: the demonstration simulator equals validation 9's at
these settings.

    score(net, z, liars, ch) -> ({placement: {method: {node: score}}}, v7 credibility decision)

A lying observer behaviour has two placements of the lies (GOOD or BAD channel state); as in validation 9, each method
is later judged at its worse placement (pipeline.measures). Higher score = more suspicious; a node is flagged when its
score is above the method's threshold (validation 9's rule; no tie weights)."""
import hashlib, json, os, sys
import numpy as np

sys.dont_write_bytecode = True                       # never write bytecode into the frozen code folders
T6 = os.path.join(os.environ.get("UWSN_RUNS") or os.path.expanduser("~/uwsn-runs"), "stageF_dev/phase3_tier6_2026-11-26")
sys.path.insert(0, f"{T6}/code")
import ft6_val as F6                                 # noqa: E402  (frozen validation 9 harness; only its functions are used)

V7, V6, md, fsens, CP = F6.V7, F6.V6, F6.md, F6.fsens, F6.CP
RESULTS = f"{T6}/val/out/tier6_results.json"
OUTPUTS_MANIFEST = f"{T6}/MANIFEST_TIER6_OUTPUTS.md5"

# key, label, colour, marker (colours as the paper's validation 9 figure; v4 grey: the earlier version, for reference)
METHODS = [("CCMF_v7", "CCMF v7 (proposed)", "#1f5fbf", "o"),
           ("Signori", "Signori et al. (adapted)", "#e08a2c", "s"),
           ("Donega", "Donegà et al. (adapted)", "#2a9d6e", "^"),
           ("Watchdog", "Watchdog (Marti et al., adapted)", "#8c8c8c", "v"),
           ("ATEM", "ATEM (Liu et al., adapted)", "#b5487d", "D"),
           ("Almutairi", "Almutairi et al. (adapted)", "#7a5cc0", "P"),
           ("CCMF_v4", "CCMF v4 (earlier version)", "#9fc3f0", "o")]
LEAD = "CCMF_v7"
SIGNORI = ("Signori_n1", "Signori_n2")               # Signori's two variants: the better one is shown (as in the paper)
COMPONENTS = ("Signori_n1", "Signori_n2", "Donega", "Watchdog", "ATEM", "Almutairi", "CCMF_v4", "CCMF_v7")
FAMILY = {"none": ("truthful",), "worst": ("worst_G", "worst_B"), "camo": ("camo_G", "camo_B"), "vouch": ("vouch_G", "vouch_B")}
CHANNELS = ("STD", "NOISE")


def _locked(path):
    rel = os.path.relpath(path, T6)
    man = {l.split()[1]: l.split()[0] for l in open(OUTPUTS_MANIFEST) if l.strip()}
    got = hashlib.md5(open(path, "rb").read()).hexdigest()
    assert got == man[rel], f"{rel}: md5 {got} differs from the locked {man[rel]}"
    return json.load(open(path))


R6 = _locked(RESULTS)


def channel(noise):
    return "NOISE" if noise == "on" else "STD"


def calibration(ch):
    """validation 9's calibration of channel ch, as ft6_val.calibrations made it: for the standard and the noisy channel
    CCMF v4's values are the frozen ones (frozen_cfg; their stored copy is checked), the rest is read from the locked
    results."""
    c = R6["calibrations"][ch]; v4 = F6.frozen_cfg()
    assert v4["lam"] == c["v4"]["lam"] and v4["tau"] == c["v4"]["tau"], ch
    assert {k: [float(a) for a in v] for k, v in v4["zref"].items()} == c["v4"]["zref"], ch
    return {"v4": v4, "cred": c["cred"], "m1": c["m1"], "m1s": c["m1s"], "atem_theta": c["atem_theta"],
            "pooled_ref": {m: tuple(v) for m, v in c["pooled_ref"].items()}}


CAL = {ch: calibration(ch) for ch in CHANNELS}
THRESHOLDS = {ch: {m: float(R6["thresholds"][ch][m]) for m in COMPONENTS} for ch in CHANNELS}


def score(net, z, liars, ch):
    """{placement: {method: {node: score}}} for observer behaviour liars (none | worst | camo | vouch) on channel ch,
    and CCMF v7's credibility decision. Same calls as ft6_val.score_net (Tier 6), restricted to these methods."""
    cal = CAL[ch]; fsens.set_config(cal["v4"]); Q = cal["v4"]["Q"]
    lies = FAMILY[liars] if len(net["mal"]) else ("truthful",)          # without insiders nobody can lie
    out, d7, info = {}, None, None
    for lie in lies:
        bad, y, dt = md.lie_rows(net, lie, with_dt=True)
        assert np.array_equal(dt <= md.WINDOW, bad), "K3"
        s1, s2, dn = fsens.comp_nodes(net, bad, y)
        S = {"Signori_n1": s1, "Signori_n2": s2, "Donega": dn, "Watchdog": CP.watchdog(net, y),
             "ATEM": CP.atem(net, bad, y, cal["atem_theta"]), "Almutairi": CP.alm(net, bad, y),
             "CCMF_v4": fsens.v4_nodes(net, z, bad, y, lie, Q, 2)}
        if d7 is None:                                # once per behaviour: the credibility step reads the same claims for
            d6 = V6.credibility(net, z, y, dt, cal, "full")[0]          # both placements (ft6_val caches it the same way)
            d7, info = V7.credibility(net, z, y, dt, cal, "full", d6)
        S["CCMF_v7"] = V7.v7_nodes(net, z, bad, y, dt, lie, Q, cal, "full", d7)[0]
        out[lie] = S
    mal = set(int(m) for m in net["mal"])
    cred = {"discredited": sorted(int(o) for o in d7), "insiders_discredited": len({int(o) for o in d7} & mal),
            "used_v6_decision": bool(info["fallback"])}
    return out, cred
