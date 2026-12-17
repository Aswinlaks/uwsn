#!/usr/bin/env python3
"""OSF route without a project (OSF answered "Project creation is currently disabled"): fills the draft registration made
in osf_draft.json — uploads every file of the Desktop folder to the draft's file area (md5 confirmed by OSF), attaches them
to the form, sets the summary, the foreknowledge answer and the metadata, and submits the registration with an embargo.
Writes osf_registration.json (ids and links only). The token (~/.osf_token) is never printed."""
import hashlib, json, os, sys, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import osf_register as O                                                  # noqa: E402  (constants, API helper)

T2 = O.T2; D = json.load(open(f"{T2}/osf_draft.json")); did, dn = D["draft_id"], D["branched_from"]["id"]
assert not os.path.exists(O.OUT), "already registered"
files = sorted(f for f in os.listdir(O.SRC) if os.path.isfile(f"{O.SRC}/{f}")); assert len(files) == 8, files
st, me = O.call("GET", f"{O.API}/users/me/"); who = me["data"]["attributes"]["full_name"]
att, up = [], {}
for f in files:
    raw = open(f"{O.SRC}/{f}", "rb").read(); local = hashlib.md5(raw).hexdigest()
    st, r = O.call("PUT", f"{O.FILES}/resources/{dn}/providers/osfstorage/?kind=file&name={urllib.parse.quote(f)}", raw=raw,
                   ctype="application/octet-stream")
    a = r["data"]["attributes"]; assert a["extra"]["hashes"]["md5"] == local, ("upload md5 mismatch", f)
    up[f] = local; print(f"  uploaded {f} (md5 {local[:8]} confirmed by OSF)")
    fid = r["data"]["id"].split("/")[-1]
    att.append({"file_id": fid, "file_name": f, "file_urls": {"html": f"https://osf.io/project/{dn}/files/osfstorage/{fid}",
                                                              "download": f"https://osf.io/download/{fid}"},
                "file_hashes": {"sha256": a["extra"]["hashes"]["sha256"]}})
summary = open(f"{O.SRC}/REGISTRATION_SUMMARY.txt").read().split("attach every file of this folder):\n", 1)[1].strip()
O.call("PATCH", f"{O.API}/draft_registrations/{did}/", {"data": {"type": "draft_registrations", "id": did,
    "attributes": {"title": O.TITLE, "description": O.DESC, "category": "project",
                   "registration_responses": {"432-2": summary, "432-4": O.FOREKNOWLEDGE, "432-14": att},
                   "node_license": {"year": "2026", "copyright_holders": [who]}, "subjects": O.SUBJECTS},
    "relationships": {"license": {"data": {"type": "licenses", "id": O.NO_LICENSE}}}}})
st, chk = O.call("GET", f"{O.API}/draft_registrations/{did}/")
resp = chk["data"]["attributes"]["registration_responses"]
assert resp.get("432-2", "").startswith("This registration fixes two plans") and resp.get("432-4") == O.FOREKNOWLEDGE, "responses not stored"
print("draft filled: summary, foreknowledge answer, files", len(resp.get("432-14") or []), "| metadata set")
if len(sys.argv) > 1 and sys.argv[1] == "fill-only":
    sys.exit(0)
st, reg = O.call("POST", f"{O.API}/registrations/", {"data": {"type": "registrations", "attributes": {
    "draft_registration": did, "registration_choice": "embargo", "lift_embargo": O.EMBARGO_UNTIL}}})
rid = reg["data"]["id"]; a = reg["data"]["attributes"]
res = {"draft_registration": did, "registration": f"https://osf.io/{rid}/", "registration_id": rid,
       "date_registered": a.get("date_registered"), "pending_embargo_approval": a.get("pending_embargo_approval"),
       "embargo_end_date": a.get("embargo_end_date"), "files_md5": up}
json.dump(res, open(O.OUT, "x"), indent=1); print(json.dumps(res, indent=1))
