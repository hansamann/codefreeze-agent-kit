#!/usr/bin/env python3
"""Codefreeze 2027 board watch: fetch the public sessions JSON and emit a
stable, sorted digest. Output is deterministic (no timestamps), so the cron
monitor only wakes the agent when the board actually changes.
"""
import json
import urllib.request

URL = "https://board.codefreeze.fi/api/conference/codefreeze-2027/sessions"
req = urllib.request.Request(
    URL,
    headers={"User-Agent": "Mozilla/5.0", "Accept": "application/json"},
)
with urllib.request.urlopen(req, timeout=30) as r:
    data = json.load(r)

sessions = data.get("sessions", [])
lines = []
for s in sorted(
    sessions,
    key=lambda x: (x.get("day", ""), x.get("time", ""), x.get("title", "")),
):
    lines.append(
        "%s | %s %s | loc=%s | interested=%s"
        % (
            s.get("title", ""),
            s.get("day", ""),
            s.get("time", "no time"),
            s.get("location", "none"),
            s.get("interestCount", 0),
        )
    )
print("\n".join(lines))
