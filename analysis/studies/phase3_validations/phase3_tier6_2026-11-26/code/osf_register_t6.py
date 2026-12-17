#!/usr/bin/env python3
"""Registers the frozen Tier 6 (validation 9) plan on OSF with the user's personal access token (~/.osf_token, never printed), by the
no-project route that worked for Tiers 2-3 (OSF: "Project creation is currently disabled"): a draft registration
(Open-Ended Registration) -> the 8 files of the Desktop folder G103_OSF_registration_T6 uploaded to the draft's file
area (md5 confirmed by OSF) and attached -> summary, foreknowledge answer, licence and subject -> submitted with an
embargo. Writes ../osf_draft_t6.json and ../osf_registration_t6.json (ids and links only).
Usage: osf_register_t6.py check | register"""
import hashlib, json, os, sys, time, urllib.parse
sys.path.insert(0, os.path.expanduser("~/uwsn-runs/stageF_dev/phase3_tier2_2026-11-22/code"))
import osf_register as O                                                  # noqa: E402  (API helper and constants)
T6 = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
SRC = "/mnt/c/Users/aswin/OneDrive/Desktop/G103_OSF_registration_T6"
DRAFT, OUT = f"{T6}/osf_draft_t6.json", f"{T6}/osf_registration_t6.json"
TITLE = "CCMF Phase III Tier 6 (validation 9): prespecified validation of CCMF v7 (CCMF v6 with a pooled clear-channel component), against CCMF v6, v5, v4 and six adapted published methods"
DESC = ("Frozen analysis plan of the CCMF study (passive multi-observer attribution of selective forwarding in HH-VBF "
        "underwater acoustic sensor networks, Aqua-Sim-NG on ns-3.41), registered before any of its networks is simulated.")


def call(*a, **k):
    for i in range(6):
        try:
            return O.call(*a, **k)
        except SystemExit as e:
            if any(f"HTTP {c}" in str(e) for c in (502, 503, 504)) and i < 5:
                time.sleep(5 * (i + 1)); continue
            raise


def main():
    st, me = call("GET", f"{O.API}/users/me/"); who = me["data"]["attributes"]["full_name"]
    print("authenticated as:", who)
    if sys.argv[1] == "check":
        return
    assert not os.path.exists(OUT), "already registered"
    files = sorted(f for f in os.listdir(SRC) if os.path.isfile(f"{SRC}/{f}")); assert len(files) == 8, files
    if os.path.exists(DRAFT):
        D = json.load(open(DRAFT))
    else:
        st, dr = call("POST", f"{O.API}/draft_registrations/", {"data": {"type": "draft_registrations",
            "attributes": {"title": TITLE, "description": DESC, "category": "project"},
            "relationships": {"registration_schema": {"data": {"type": "registration-schemas", "id": O.SCHEMA}},
                              "provider": {"data": {"type": "registration-providers", "id": "osf"}}}}})
        D = {"draft_id": dr["data"]["id"], "branched_from": dr["data"]["relationships"]["branched_from"]["data"]}
        json.dump(D, open(DRAFT, "x")); print("draft registration:", D["draft_id"], "| draft node:", D["branched_from"]["id"])
    did, dn = D["draft_id"], D["branched_from"]["id"]
    st, ls = call("GET", f"{O.FILES}/resources/{dn}/providers/osfstorage/")
    have = {x["attributes"]["name"] for x in ls.get("data", [])}
    for f in files:
        if f in have:
            continue
        raw = open(f"{SRC}/{f}", "rb").read()
        st, r = call("PUT", f"{O.FILES}/resources/{dn}/providers/osfstorage/?kind=file&name={urllib.parse.quote(f)}", raw=raw,
                     ctype="application/octet-stream")
        assert r["data"]["attributes"]["extra"]["hashes"]["md5"] == hashlib.md5(raw).hexdigest(), ("upload md5", f)
        print(f"  uploaded {f} (md5 confirmed by OSF)")
    st, ls = call("GET", f"{O.FILES}/resources/{dn}/providers/osfstorage/")
    remote = {x["attributes"]["name"]: x for x in ls["data"]}; assert sorted(remote) == files, ("file lists differ", sorted(remote), files)
    att, md5s = [], {}
    for f in files:
        x = remote[f]; h = x["attributes"]["extra"]["hashes"]; m = hashlib.md5(open(f"{SRC}/{f}", "rb").read()).hexdigest()
        assert h["md5"] == m, ("md5 differs", f); md5s[f] = m; fid = x["attributes"]["path"].strip("/")
        att.append({"file_id": fid, "file_name": f, "file_urls": {"html": f"https://osf.io/project/{dn}/files/osfstorage/{fid}",
                                                                  "download": f"https://osf.io/download/{fid}"},
                    "file_hashes": {"sha256": h["sha256"]}})
    summary = open(f"{SRC}/REGISTRATION_SUMMARY.txt").read().strip()
    call("PATCH", f"{O.API}/draft_registrations/{did}/", {"data": {"type": "draft_registrations", "id": did,
        "attributes": {"title": TITLE, "description": DESC, "category": "project",
                       "registration_responses": {"432-2": summary, "432-4": O.FOREKNOWLEDGE, "432-14": att},
                       "node_license": {"year": "2026", "copyright_holders": [who]}},
        "relationships": {"license": {"data": {"type": "licenses", "id": O.NO_LICENSE}},
                          "subjects": {"data": [{"type": "subjects", "id": O.SUBJECTS[0][-1]}]}}}})
    st, chk = call("GET", f"{O.API}/draft_registrations/{did}/")
    resp = chk["data"]["attributes"]["registration_responses"]
    assert resp.get("432-2", "").startswith("Registration summary (G103") and resp.get("432-4") == O.FOREKNOWLEDGE, "responses not stored"
    print("form filled:", len(resp.get("432-14") or []), "files attached | title:", chk["data"]["attributes"]["title"][:70])
    st, reg = call("POST", f"{O.API}/registrations/", {"data": {"type": "registrations", "attributes": {
        "draft_registration_id": did, "embargo_end_date": O.EMBARGO_UNTIL}}})
    rid = reg["data"]["id"]; a = reg["data"]["attributes"]
    res = {"draft_registration": did, "registration": f"https://osf.io/{rid}/", "registration_id": rid,
           "date_registered": a.get("date_registered"), "pending_embargo_approval": a.get("pending_embargo_approval"),
           "embargo_end_date": a.get("embargo_end_date"), "archiving": a.get("archiving"), "files_md5": md5s}
    json.dump(res, open(OUT, "x"), indent=1); print("REGISTERED:", json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
