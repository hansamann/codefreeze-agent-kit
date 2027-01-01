# Aurora watch — the cron job

The ready-made watcher job for `aurora_capture.py`. Two ways to install it: let the
Pi's own Hermes create it (recommended — it can do the vision check), or a plain
crontab entry (no agent involved, script-only).

## Option A — ask the Pi's Hermes (recommended, includes the vision check)

Paste this into the Pi agent's Telegram or Matrix chat:

> Create a cron job called "aurora watch": run every 10 minutes between 20:00 and
> 02:00 (Europe/Helsinki). Each run, in this order:
> 1. Space-weather gate: `python3 $HOME/codefreeze-agent-kit/scripts/aurora_spaceweather.py --json`.
>    If it exits 1 or errors, output exactly [SILENT] and stop — the camera never fires.
> 2. Camera screen, confirmed: `python3 $HOME/codefreeze-agent-kit/scripts/aurora_capture.py --confirm 2 --interval 8`.
>    Two frames 8 s apart; exits 0 only when BOTH fired. If it exits 1 or `confirm.fired`
>    is false, output exactly [SILENT] and stop.
> 3. Vision check: look at the last image in `confirm.images` and decide whether it is
>    really the aurora (not clouds lit by lamps, sensor noise or snow glow). If not,
>    output exactly [SILENT] and stop.
> 4. If real: send me the image plus "AURORA OVER KIILOPÄÄ — look north".
> Silence is the default — never reply "no aurora" or a status report.
> Deliver to my Telegram.

What you get:

- **Tier 1.5 (script, runs FIRST)**: space-weather veto (NOAA Kp + OVATION) — on an
  implausible night the run ends before a single capture.
- **Tier 1 (script)**: chroma-percentile screen with two-frame confirmation. Exits 0
  only on a *possible* aurora that two frames agree on.
- **Tier 2 (the agent, on demand)**: when tier 1 fires, the agent looks at the actual
  image with a vision model and rejects clouds, lamp glow and sensor noise.
- **Delivery**: only real aurora reaches your phone — the agent stays silent otherwise,
  so the job doesn't spam you at 01:40 on a cloudy night.

Adjust the window to your latitude/season; `20:00–02:00` fits Lapland in January
(dark from ~15:00, aurora peak usually 21:00–01:00).

## Option B — plain crontab (no agent, no vision check)

```bash
crontab -e
```

```cron
# Aurora watch: capture every 10 min 20:00–02:00, log verdicts
*/10 20-23,0-2 * * * /usr/bin/python3 $HOME/codefreeze-agent-kit/scripts/aurora_capture.py --out $HOME/aurora/sky.jpg >> $HOME/aurora/watch.log 2>&1

# Then alert yourself on a positive verdict (edit the URL/hook to your own)
*/10 20-23,0-2 * * * grep -q '"verdict": "aurora"' $HOME/aurora/watch.log && curl -s "https://api.telegram.org/bot<TOKEN>/sendMessage?chat_id=<CHAT_ID>&text=AURORA%20OVER%20KIILOP%C3%84%C3%84"
```

Caveats for the plain route: `%` inside crontab lines must be escaped as `\%`; the
log-grep alert can double-fire (grep sees the whole file, not just the latest line);
and there is no cloud/noise rejection — expect false positives on moonlit nights.
That is exactly the work tier 2 does for you in Option A.

## Cross-check with space weather (tier 1.5)

The camera can be fooled by a lamp, a lens flare or a green LED. Space weather
cannot see your sky, but it cannot be fooled either — so gate the alert on both:

```bash
python3 scripts/aurora_spaceweather.py            # Kiilopää, human-readable
python3 scripts/aurora_spaceweather.py --json     # exit 0 = plausible, 1 = no
```

It reads NOAA SWPC's Kp forecast and the OVATION aurora-probability grid at the
venue's coordinates (68.42 N, 27.41 E) — no key, no account. Alert only when
the camera fires **and** this exits 0; when the camera sees something and space
weather says the oval is nowhere near Lapland, it is a lamp, not an aurora.

Caveat that matters: at 68 N the oval covers the site most nights, so this gate
rarely vetoes on the trip. Its real value is the opposite direction — telling
you a *quiet* night is genuinely quiet instead of a camera failure, and giving
the alert a Kp number so the message reads "Kp 5.3" rather than "something
green happened".

## Working on the detector without spamming the room

Threshold work does not need a single message posted. Three offline tools, and a
dry run that logs instead of alerting:

```bash
# 1. Score saved frames against their filename ground truth (no camera, no alert)
python3 scripts/aurora_capture.py --analyze-dir ~/aurora-test/frames
python3 scripts/aurora_capture.py --analyze ~/aurora-dev/live.jpg     # one frame, JSON

# 2. Sweep the thresholds in memory (metrics cached once per frame)
python3 scripts/aurora_tune.py --report ~/aurora-dev/tune.md

# 3. Summarise what a night actually looked like
python3 scripts/aurora_log.py --near
```

The dry run is a second cron job that captures and scores on the same schedule but
writes only to a log — `no_agent` (no LLM call, no vision, no delivery target),
`deliver: local`:

```bash
~/.hermes/scripts/aurora_dryrun.sh          # what the job runs
python3 scripts/aurora_capture.py --out ~/aurora-dev/live.jpg \
        --log ~/aurora-dev/dryrun.jsonl
```

With the dry run armed you can pause the room-facing watcher (`cronjob_manage`
→ pause) and lose nothing: every 10 minutes still lands in `dryrun.jsonl`, so
the night's chroma/luminance history is there to set thresholds from. Resume the
watcher when the numbers say the detector is behaving.

Loop: collect nights → `aurora_log.py --near` → copy the frames worth keeping
into the frames dir with an `aurora-`/`noaurora-` name → `aurora_tune.py` →
edit the four constants → `aurora_selftest.py` → resume the watcher. The tuner
prints false alerts and misses separately on purpose: a false alert costs a
message in the room, a miss costs the display, and only you can price them.

To try a candidate set on the real sky before editing anything:

```bash
python3 scripts/aurora_capture.py --out ~/aurora-dev/ab.jpg --confirm 2 \
        --thresholds "20,4,6,60"
```

`--thresholds strong,weak,bright,moonlit` scores that one run with the given
numbers and echoes them in the JSON as `thresholds`, so an experiment's log
line is never mistaken for production.

## Two-frame confirmation (the cheap anti-spam filter)

`--confirm N` (with `--interval SECONDS`) takes N frames per run and fires only
when **every** frame fires. Aurora moves over minutes; a lamp flare, a passing
headlight, a snow gust or one frame of sensor noise touches a single frame. So
this filters the one-frame false positive without touching any threshold:

```bash
python3 scripts/aurora_capture.py --confirm 2 --interval 8
```

Behaviour worth knowing:

- The first quiet frame ends the run immediately — no second capture, no sleep.
- Disagreement reports verdict `unconfirmed` (not `aurora`), so the log and the
  cron agent can both tell "one odd frame" from "a quiet sky".
- The JSON gains a `confirm` block: `fired`, `verdicts`, `chroma`, `images`.
  With `--confirm 1` (the default) the output and schema are unchanged.
- Cost is one extra capture and one extra ffmpeg analysis per firing run.

The watcher uses `--confirm 2 --interval 8`, and the vision check looks at the
last image in `confirm.images`. The logic has its own regression cases in
`aurora_selftest.py` (agreement, disagreement, early exit), because a broken
confirmation that reports "fired" too easily is exactly the bug that spams the
room.

## Proving the detector still works

```bash
python3 scripts/aurora_selftest.py                                   # synthetic only
./scripts/fetch_test_frames.sh --dir ~/aurora-test/frames --test     # + real photos
```

The real photographs are not committed to this repo — each keeps its own
licence, so `fetch_test_frames.sh` downloads them from Wikimedia Commons (1280
px) and writes `ATTRIBUTION.md` beside them. `--test` runs the suite right
after downloading; add `--force` to refresh existing frames.

Eight synthetic skies (clear dark, faint arc, modest and strong aurora, moonlit
cloud, snow-lit sky, sodium lamp glow, sensor noise) plus any real photographs
whose names start `aurora-` (must fire) or `noaurora-` (must stay quiet). Run it
after any edit to the scoring code, and once on the trip against real frames.

## Tuning after the first nights

`aurora_capture.py` keeps its thresholds at the top of the file. Scoring is by
per-pixel **chroma percentile**, not channel means: `green_p95` is p95 of
`G - max(R,B)` and `magenta_p95` is p95 of `min(R,B) - G`, and the larger of the
two is `chroma`. Means were abandoned because they miss patchy aurora and can
never see magenta displays at all (3 of 5 real frames tested had negative
green excess).

| Constant | Default | Raise it if | Lower it if |
|---|---|---|---|
| `CHROMA_STRONG` | 25 | lamp/sensor colour keeps firing `aurora` | real displays log as `dark`/`too_bright` |
| `CHROMA_WEAK` | 5 | `dark_green` fires on empty starry sky | faint arcs never reach the vision check |
| `BRIGHT_MIN` | 6.0 | dim aurora is labelled `dark_green` instead of `aurora` | a lit room reads as `aurora` |
| `MOONLIT_MAX` | 60.0 | moonlit cloud lands in `aurora` | bright displays get rejected as `too_bright` |
| `SKY_FRACTION` | 0.66 | trees/buildings fill the top of the frame | horizon glow matters in your window |

The defaults were calibrated on 8 synthetic frames and 5 real aurora photographs
(15/15 in the selftest as shipped). Photographs are tone-mapped and your camera
frame is not, so treat them as a starting point, not a calibration — log the JSON
nightly for a week and set thresholds from what you actually saw.

## Switching to the Pi camera (CSI) before the trip

The ribbon cable arrives in the next days; the plan is to move off the USB C930e
onto the Pi camera module before flying to Finland. Nothing needs editing for the
switch — and that is the trap, so treat it as a deliberate changeover:

`detect_camera()` prefers CSI whenever `rpicam-still --list-cameras` prints a real
camera row, so attaching the module silently flips the capture path, the exposure
model and the framing all at once:

| | USB C930e (today) | CSI module |
|---|---|---|
| Exposure | 624 units ≈ 62 ms at 5 fps (clamped by frame interval) | 3 s shutter, gain 8 |
| White balance | camera auto | fixed `--awbgains 1,1` so AWB cannot cancel the green |
| Denoise | camera default | off — we want raw signal |
| Field of view | 90° class webcam | whatever the module's lens is |

Checklist for the changeover:

1. Attach, then confirm the module is really seen: `rpicam-still --list-cameras`
   must print a numbered camera row (with nothing attached it prints
   "No cameras available!" and still exits 0), and a test capture must land.
2. Confirm the script took the CSI branch — the JSON now carries
   `"camera": "csi"` instead of `"camera": "usb"`.
3. Re-aim and re-frame: different lens, different field of view. Re-check
   `SKY_FRACTION` against the new framing rather than inheriting 0.66.
4. Run one dry-run night on the new sensor, then `aurora_log.py --near`.
5. Re-derive the four thresholds with `aurora_tune.py` — do not assume the C930e
   numbers transfer in either direction. More exposure means a lower noise floor
   *and* stronger real signal; only your own frames say where the boundary sits.
6. `aurora_selftest.py` must stay 15/15 before any edit ships. It proves the code,
   not the sensor: the fixtures are synthetic plus other people's photographs.
7. Promote a labelled frame from the new camera (`aurora-*` / `noaurora-*`) into
   `~/aurora-test/frames` — that is the fixture that actually carries the sensor.
8. Only then resume the room-facing watcher.

