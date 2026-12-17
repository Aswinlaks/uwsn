#!/usr/bin/env python3
"""Second step of the no-project route: the 8 files are already in the draft's file area (osf_register_draft.py, md5s
confirmed). Lists them (md5 checked again against the local files), fills the form and the metadata (subjects as a list of
subject relationships, the format this API version expects), verifies, and with "submit" registers with the embargo.
Usage: osf_register_finish.py [submit]"""
import hashlib, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import osf_register as O                                                  # noqa: E402

T2 = O.T2; D = json.load(open(f"{T2}/osf_draft.json")); did, dn = D["draft_id"], D["branched_from"]["id"]
assert not os.path.exists(O.OUT), "already registered"
st, me = O.call("GET", f"{O.API}/users/me/"); who = me["data"]["attributes"]["full_name"]
st, ls = O.call("GET", f"{O.FILES}/resources/{dn}/providers/osfstorage/")
remote = {x["attributes"]["name"]: x for x in ls["data"]}
local = sorted(f for f in os.listdir(O.SRC) if os.path.isfile(f"{O.SRC}/{f}"))
assert sorted(remote) == local, ("file lists differ", sorted(remote), local)
att, md5s = [], {}
for f in local:
    x = remote[f]; h = x["attributes"]["extra"]["hashes"]; m = hashlib.md5(open(f"{O.SRC}/{f}", "rb").read()).hexdigest()
    assert h["md5"] == m, ("md5 differs", f); md5s[f] = m
    fid = x["attributes"]["path"].strip("/")
    att.append({"file_id": fid, "file_name": f, "file_urls": {"html": f"https://osf.io/project/{dn}/files/osfstorage/{fid}",
                                                              "download": f"https://osf.io/download/{fid}"},
                "file_hashes": {"sha256": h["sha256"]}})
print("8 files present in the draft, md5s match the frozen copies")
summary = open(f"{O.SRC}/REGISTRATION_SUMMARY.txt").read().split("attach every file of this folder):\n", 1)[1].strip()
O.call("PATCH", f"{O.API}/draft_registrations/{did}/", {"data": {"type": "draft_registrations", "id": did,
    "attributes": {"title": O.TITLE, "description": O.DESC, "category": "project",
                   "registration_responses": {"432-2": summary, "432-4": O.FOREKNOWLEDGE, "432-14": att},
                   "node_license": {"year": "2026", "copyright_holders": [who]}},
    "relationships": {"license": {"data": {"type": "licenses", "id": O.NO_LICENSE}},
                      "subjects": {"data": [{"type": "subjects", "id": O.SUBJECTS[0][-1]}]}}}})
st, chk = O.call("GET", f"{O.API}/draft_registrations/{did}/?embed=subjects")
a = chk["data"]["attributes"]; resp = a["registration_responses"]
assert resp.get("432-2", "").startswith("This registration fixes two plans") and resp.get("432-4") == O.FOREKNOWLEDGE, "responses not stored"
print("form filled: summary, foreknowledge answer,", len(resp.get("432-14") or []), "files | title:", a.get("title")[:60],
      "| license holder:", (a.get("node_license") or {}).get("copyright_holders"))
if len(sys.argv) > 1 and sys.argv[1] == "submit":
    st, reg = O.call("POST", f"{O.API}/registrations/", {"data": {"type": "registrations", "attributes": {
        "draft_registration": did, "registration_choice": "embargo", "lift_embargo": O.EMBARGO_UNTIL}}})
    rid = reg["data"]["id"]; ra = reg["data"]["attributes"]
    res = {"draft_registration": did, "registration": f"https://osf.io/{rid}/", "registration_id": rid,
           "date_registered": ra.get("date_registered"), "pending_embargo_approval": ra.get("pending_embargo_approval"),
           "embargo_end_date": ra.get("embargo_end_date"), "files_md5": md5s}
    json.dump(res, open(O.OUT, "x"), indent=1); print(json.dumps(res, indent=1))
