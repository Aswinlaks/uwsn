#!/usr/bin/env python3
"""Registers the frozen Tier 2 and Tier 3 plans on OSF with the user's personal access token (read from ~/.osf_token,
never printed): creates a private project, uploads every file of the Desktop folder G103_OSF_registration (checking each
upload's md5 against the local file), creates an Open-Ended Registration draft with the summary, and submits it with an
embargo. Writes osf_registration.json (ids and links only) next to the plans. Usage: osf_register.py [check]"""
import hashlib, json, os, sys, urllib.parse, urllib.request
T2 = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = "/mnt/c/Users/aswin/OneDrive/Desktop/G103_OSF_registration"
API, FILES = "https://api.osf.io/v2", "https://files.osf.io/v1"
SCHEMA = "6afb9b928dd335a001daa56c"                                       # Open-Ended Registration, version 4
NO_LICENSE = "563c1cf88c5e4a3877f9e965"
SUBJECTS = [["584240da54be81056cecaca9", "584240da54be81056cecabf7", "584240d954be81056ceca86c"]]   # Engineering > ECE > Systems and Communications
FOREKNOWLEDGE = ("Data does not yet exist. No part of the data that will be used for this analysis plan exists, and no part "
                 "will be generated until after this plan is registered.")
EMBARGO_UNTIL = "2027-12-31T00:00:00"
TITLE = "CCMF Phase III: prespecified validations of Tier 2 (physical channel, smarter attackers) and Tier 3 (closing the loop)"
DESC = ("Frozen analysis plans of the CCMF study (passive multi-observer attribution of selective forwarding in HH-VBF "
        "underwater acoustic sensor networks, Aqua-Sim-NG on ns-3.41), registered before any of their networks is simulated.")
OUT = f"{T2}/osf_registration.json"


def token():
    t = open(os.path.expanduser("~/.osf_token")).read().strip()
    assert t, "empty token file"
    return t


def call(method, url, body=None, raw=None, ctype="application/vnd.api+json"):
    h = {"Authorization": "Bearer " + token(), "Accept": "application/vnd.api+json; version=2.20", "User-Agent": "registration-script/1.0"}
    data = raw if raw is not None else (json.dumps(body).encode() if body is not None else None)
    if data is not None:
        h["Content-Type"] = ctype
    req = urllib.request.Request(url, data=data, headers=h, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            txt = r.read().decode()
            return r.status, (json.loads(txt) if txt else {})
    except urllib.error.HTTPError as e:
        msg = e.read().decode(errors="replace")[:800]
        raise SystemExit(f"OSF API {method} {url.split('?')[0]} -> HTTP {e.code}: {msg}")


def main():
    st, me = call("GET", f"{API}/users/me/")
    who = me["data"]["attributes"]["full_name"]; print("authenticated as:", who)
    if len(sys.argv) > 1 and sys.argv[1] == "check":
        return
    assert not os.path.exists(OUT), "already registered (see osf_registration.json)"
    files = sorted(f for f in os.listdir(SRC) if os.path.isfile(f"{SRC}/{f}"))
    assert len(files) == 8, files
    st, node = call("POST", f"{API}/nodes/", {"data": {"type": "nodes", "attributes": {"title": TITLE, "category": "project",
                                                                                      "description": DESC, "public": False}}})
    nid = node["data"]["id"]; print("project created (private):", f"https://osf.io/{nid}/")
    up = {}
    for f in files:
        raw = open(f"{SRC}/{f}", "rb").read(); local = hashlib.md5(raw).hexdigest()
        st, r = call("PUT", f"{FILES}/resources/{nid}/providers/osfstorage/?kind=file&name={urllib.parse.quote(f)}", raw=raw,
                     ctype="application/octet-stream")
        remote = r["data"]["attributes"]["extra"]["hashes"]["md5"]
        assert remote == local, ("upload md5 mismatch", f, local, remote)
        up[f] = local; print(f"  uploaded {f} (md5 {local[:8]} confirmed by OSF)")
    summary = open(f"{SRC}/REGISTRATION_SUMMARY.txt").read().split("attach every file of this folder):\n", 1)[1].strip()
    st, dr = call("POST", f"{API}/draft_registrations/", {"data": {"type": "draft_registrations",
        "attributes": {"title": TITLE, "description": DESC, "category": "project",
                       "registration_responses": {"432-2": summary, "432-4": FOREKNOWLEDGE}},
        "relationships": {"branched_from": {"data": {"type": "nodes", "id": nid}},
                          "registration_schema": {"data": {"type": "registration-schemas", "id": SCHEMA}},
                          "provider": {"data": {"type": "registration-providers", "id": "osf"}}}}})
    did = dr["data"]["id"]; print("draft registration:", did)
    call("PATCH", f"{API}/draft_registrations/{did}/", {"data": {"type": "draft_registrations", "id": did,
        "attributes": {"node_license": {"year": "2026", "copyright_holders": [who]}, "subjects": SUBJECTS},
        "relationships": {"license": {"data": {"type": "licenses", "id": NO_LICENSE}}}}})
    st, reg = call("POST", f"{API}/registrations/", {"data": {"type": "registrations", "attributes": {
        "draft_registration": did, "registration_choice": "embargo", "lift_embargo": EMBARGO_UNTIL}}})
    rid = reg["data"]["id"]; a = reg["data"]["attributes"]
    res = {"project": f"https://osf.io/{nid}/", "registration": f"https://osf.io/{rid}/", "registration_id": rid,
           "date_registered": a.get("date_registered"), "pending_embargo_approval": a.get("pending_embargo_approval"),
           "embargo_end_date": a.get("embargo_end_date"), "files_md5": up}
    json.dump(res, open(OUT, "x"), indent=1); print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
