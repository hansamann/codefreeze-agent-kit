---
name: codefreeze-board
description: Use when asked what is on the Codefreeze board.
version: 1.0.0
author: codefreeze-agent-kit
license: MIT
metadata:
  hermes:
    tags: [codefreeze, board, conference]
    related_skills: []
---

# Codefreeze board lookups

## When to use

- "what's on the board", "what's happening Saturday", "which sessions are workshops"
- "who is interested in X" (note: names are not public — counts only)
- any schedule/orientation question during Codefreeze 2027

## Source of truth

```bash
curl -s "https://board.codefreeze.fi/api/conference/codefreeze-2027/sessions"
```

Returns `{"sessions": [...]}`; each item has `title`, `day` (`d-jan09` … `d-jan17`),
`time` (`HH:MM` in Helsinki), `length` (minutes), `location` (`loc-main-hall`,
`loc-ekin-kammi`, `loc-outdoors`, or `null`/`loc-none`), `categories`, `interestCount`.

Times/locations may be `null` for unscheduled *Ideas* (no day yet) — call those "ideas,
not yet scheduled".

## How to answer

1. Fetch. Filter by the day asked (map "Saturday" → `d-jan09`; the conference opens
   Sat 9 Jan and closes Sat 16 Jan; `d-jan17` is departure day).
2. Sort by `time`; render as a compact list: `07:45 Morning Dip — Outdoors, 5 min`.
3. Mention `interestCount` only when it is ≥ 2, as ""3 interested"".
4. If a day is empty, say so plainly.

## Limits

- **Names of interested users are not in the public payload** — say "the board only shows
  counts for me" rather than guessing.
- Descriptions, attachments and header images need a logged-in session: you don't have
  one. Offer titles/times/rooms instead.
