#!/usr/bin/env python3
"""Reads the OSF token that the user pasted into Notepad (Downloads\\osf_token.txt), tries the obvious clean-ups (spaces and
line breaks, terminal paste markers, a token pasted several times), keeps the version OSF accepts in ~/.osf_token
(mode 600) and deletes the Notepad file. The token is never printed; on failure only its character make-up is shown."""
import json, os, re, urllib.request
SRC = "/mnt/c/Users/aswin/Downloads/osf_token.txt"


def dedupe(t):
    for k in range(20, len(t) // 2 + 1):
        if len(t) % k == 0 and t == t[:k] * (len(t) // k):
            return t[:k]
    return t


def accepted(t):
    req = urllib.request.Request("https://api.osf.io/v2/users/me/", headers={"Authorization": "Bearer " + t, "User-Agent": "registration-script/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.load(r)["data"]["attributes"]["full_name"]
    except urllib.error.HTTPError:
        return None


raw = open(SRC, "rb").read().decode("utf-8-sig", errors="replace")
cands = []
for t in (raw.strip(), re.sub(r"\s+", "", raw.replace("\x1b[200~", "").replace("\x1b[201~", "")),
          re.sub(r"[^A-Za-z0-9]", "", raw)):
    t = dedupe(t)
    if t and t not in cands:
        cands.append(t)
for i, t in enumerate(cands):
    name = accepted(t)
    if name:
        fd = os.open(os.path.expanduser("~/.osf_token"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        os.write(fd, t.encode()); os.close(fd); os.remove(SRC)
        print(f"saved: OSF accepts the token (account: {name}); clean-up step {i}; the Notepad file was deleted")
        break
else:
    other = sorted(set(c for c in raw if not c.isalnum()))
    print(f"OSF accepted none of the versions. The file has {len(raw)} characters: {sum(c.isalpha() for c in raw)} letters, "
          f"{sum(c.isdigit() for c in raw)} digits, other characters {[repr(c) for c in other]}. Nothing was saved.")
