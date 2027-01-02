# Backcountry session cards: route + live link

Convention for every skiing / outdoor session card on the Codefreeze board:

> **Plan the route in `retkikartta.fi` → export GPX → attach the GPX to the card → put a
> live-position link and a return time in the description.**

The card is the briefing document. Anyone joining should be able to answer three questions
before leaving the fell centre: *where are we going, how long is it, and who knows where I am
if I don't come back on time.*

## 1. Plan the route (once per session, ~20 min)

1. **`retkikartta.fi`** (Metsähallitus) is the reference for *what exists*: official trails,
   winter/ski tracks, lean-to shelters (laavu), open wilderness huts (autiotupa), campfire sites,
   park boundaries, snowmobile routes. Use it to choose a line and to place bail-out points — it
   is a viewing/planning service, not a drawing tool.
2. **Get the GPX** — three verified paths, in order of effort:
   - **Official trail, one click**: `luontoon.fi` → the trail page → **Download GPX** (EN site;
     e.g. "Latu Kiilopää–Rautulampi" 23 km → clean GPX 1.1).
   - **Your own line, drawn in retkikartta**: Map tools → **Measure distance** → click the
     waypoints → **double-click to finish** → the **GPX** button becomes active → download
     `measurement.gpx`. The "Add your own markings" tool has **no** export; only the measure tool
     does. Freehand, not snapped to trails.
   - **The whole official latu network, scripted**: the retkikartta API search with
     `categories=99201,99202,99203` and a UKK bbox, then
     `/downloads/gpx/routes/<feature_id>?lang=fi` per route.
   Full details, incl. the endpoint pattern and the dead-host trap: `docs/finnish-map-and-gpx.md`.
3. Record in the plan: **distance, expected duration, ascent, start point, bail-out points**
   (a hut, a road crossing, a groomed track), and the **turn-around time**.
4. Keep one *shorter* variant for bad weather — whiteout days are common in January.

## 2. Attach to the card

Board cards accept attachments, so the GPX goes on the card itself:

- `kiilopaa-ski-<date>-full.gpx` — the main route
- `kiilopaa-ski-<date>-short.gpx` — the bad-weather variant

Card description template (paste and fill):

```
Route: <name> — <km> km, ~<h> h, <m> m ascent
Start: <place + time>   Return by: <time>
GPX attached (full + short variant). Load it before we leave.
Bring: thermos, head light, layers for -20C, snack, phone charged + power bank
Live position: <link>            <- posted at start, see below
Terrain bail-outs: <hut> at km <x>, <road> at km <y>
If we split: regroup at <point> at <time>; nobody leaves alone.
```

## 3. The live link — two honest options

| | **Garmin LiveTrack** (or Strava Beacon) | **Garmin MapShare** (inReach) |
|---|---|---|
| Needs | Garmin device **tethered to a phone with mobile data** (or Strava app on the phone) | rented inReach (e.g. Garmin 66i, €70/week at NorthHike) |
| Link | public URL, browser view, no account | public page `mapshare.garmin.com/<user>` |
| In the valleys / park interior | ❌ stops updating, silently | ✅ keeps updating over Iridium |
| Verdict | perfect for the resort corridor | the only one that survives backcountry |

**Decision rule for the kit:** if the session stays on the maintained-track corridor, a
phone-based link is enough and costs nothing. The moment the route leaves the corridor, rent
the inReach and publish the MapShare link — that is also the session where two-way messaging
and SOS matter, so one rental covers link and safety.

### Publishing the link

- Create the link **at the start point**, not days earlier (LiveTrack/Beacon links expire).
- Paste it into the card description and into the room chat in the same message as "we're off".
- State the **return time** in that message — that is what people will act on.
- If someone who stayed behind doesn't see an update by return time + 30 min, the first call
  is **112**, with the route GPX and last known position.

### What a last known position is worth

A phone-based link dies in the valleys — but it dies *informatively*. Search and rescue works
from three inputs, and they are exactly what this card provides:

| Input | Comes from |
|---|---|
| **Last known position (LKP)** | the last live-track ping |
| **Planned route** | the attached GPX |
| **Overdue time** | the return time in the description |

Together they define a **search box**: rescuers search from where the signal stopped, along the
intended corridor, at the expected pace. A one-hour-old ping is worth enormously more than none —
it is a starting anchor, not a fix. What it cannot tell them is where you are *now*, which is why
the third input matters as much as the first two.

Two habits that upgrade the LKP:

1. **Make breadcrumbs deliberate.** A passive LKP is wherever the last tower saw you; a
   checkpoint message from a named top at a stated time is a *chosen* position at a known place.
2. **SMS queues itself.** Compose the checkpoint message even in a dead zone — it sits in the
   outbox and sends at the next tower, turning "no signal" into "delayed location report", which
   is precisely what a search team wants. (Airplane mode is the one exception: turn the radio
   back on at the top.)

## 4. Checkpoint discipline

Anchors that need no technology:

- **Check in at every top and break** — that's where signal exists; one message, then airplane
  mode back on.
- **On the card, name two checkpoints with times.** People following along know when silence
  is expected and when it isn't.
- **Log the route and return time with the fell centre / hotel desk** before leaving; Finnish
  practice expects it and it's the cheapest insurance available.
- **Nobody leaves a group alone**, and the group waits at bail-out points listed on the card.

## 5. Pre-session checklist

| When | Do |
|---|---|
| T-7 days | route drawn, GPX attached, card description filled, short variant chosen |
| T-1 day | farecast + wind checked, live-link method chosen (phone vs inReach), inReach reserved if going off-corridor |
| T-0 | link created and posted at the start point with the return time; route logged with the fell centre; group told the bail-out points |

## 6. Why this is worth the 20 minutes

Two out of three Codefreeze outdoor sessions are "come along, it'll be fun" — which is exactly
when nobody plans. A GPX and a return time turn a friendly ski into a legible plan: participants
know the effort, the fell centre knows where you are, and the person following at home sees a
dot move. The card carries the plan; the agent only has to remind you to fill it in.
