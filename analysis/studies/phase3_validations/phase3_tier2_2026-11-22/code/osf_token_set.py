#!/usr/bin/env python3
"""Asks for the OSF personal access token (hidden), checks it with OSF at once, and saves it to ~/.osf_token (mode 600)
only if OSF accepts it. The token is never printed."""
import getpass, json, os, urllib.request
t = getpass.getpass("Paste the OSF token (paste ONCE; it stays hidden), then press Enter: ").strip()
for k in range(20, len(t) // 2 + 1):                                     # the same token pasted several times in a row
    if len(t) % k == 0 and t == t[:k] * (len(t) // k):
        t = t[:k]; break
req = urllib.request.Request("https://api.osf.io/v2/users/me/", headers={"Authorization": "Bearer " + t, "User-Agent": "registration-script/1.0"})
try:
    with urllib.request.urlopen(req, timeout=60) as r:
        name = json.load(r)["data"]["attributes"]["full_name"]
except urllib.error.HTTPError as e:
    raise SystemExit(f"OSF did not accept this token (HTTP {e.code}; {len(t)} characters were entered). Nothing was saved. "
                     "Copy the token again, or delete it in OSF and create a new one, then run this again.")
fd = os.open(os.path.expanduser("~/.osf_token"), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
os.write(fd, t.encode()); os.close(fd)
print(f"saved: OSF accepts the token (account: {name})")
