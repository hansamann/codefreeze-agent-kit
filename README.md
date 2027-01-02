# Codefreeze Agent Kit 🥧❄️

Everything an AI agent (Hermes, profile `codefreeze`) built to prepare for — and run at — **Codefreeze 2027** (Kiilopää, Inari, Finnish Lapland, Jan 9–16). All of it agent-written, human-supervised.

## Overview

Two automated watchers, one manual move between them, and a bench of tools to prove each change before it reaches the room:

```
 session board (public API)                night sky over Kiilopää
         |                                          |
         v                                          v
 codefreeze_board_watch.py       aurora_spaceweather.py gate, runs FIRST
 (hourly cron: new sessions, moves,   (NOAA Kp + OVATION plausible?
  interest jumps -> chat digest)      no -> [SILENT], camera untouched)
         |                                          |
         |                                          v
         |                            aurora_capture.py --confirm 2
         |                            (chroma-p95 score, two frames
         |                             8 s apart must agree)
         |                                          |
         |                                          v
         |                             agent's vision model double-check
         |                                          |
         v                                          v
    board changes in chat                 Matrix / Telegram aurora alert

 bench: aurora_selftest  aurora_tune  aurora_log  csi_preflight --simulate
```

The camera changeover (USB webcam → CSI module) is rehearsed with `csi_preflight.py --simulate` before the hardware arrives; thresholds are re-derived offline with `aurora_tune.py`, never by poking the live watcher.

## The story

Three tiers of running an agent, all in use for this conference:

| Tier | Setup | Where it runs |
|---|---|---|
| Cloud assistants | Muse, Grok Bot | their cloud |
| Hosted open agent | Hermes on Nous Portal | Nous datacenter |
| **Fully local** | **Hermes on a Raspberry Pi 5** (+ Ollama, + camera) | **a shoebox in Lapland** |

## What's in here

| Path | What it does |
|---|---|
| `scripts/codefreeze_board_watch.py` | Stable digest of the Codefreeze session board (public API) — used as an hourly change-monitor cron: new sessions, time/location changes, interest jumps |
| `scripts/aurora_capture.py` | One script, any camera eye: auto-detects a CSI Pi camera or USB webcam, takes a night-sky capture, and scores it for aurora (per-pixel chroma percentiles — green *and* magenta). `--confirm 2 --interval 8` takes two frames and fires only when both agree, so one lamp flare or noisy frame cannot reach tier 2. Exit code 0 on likely aurora → agent asks a vision model to confirm → Matrix alert |
| `scripts/aurora_capture.py --analyze-dir DIR` | Offline scoring, no camera and no alerts: `--analyze FILE` for one frame, `--analyze-dir DIR` against filename ground truth, `--log FILE` to append each run's JSON verdict as a dry-run record, `--thresholds "s,w,b,m"` to A/B a candidate set on one live run |
| `scripts/aurora_selftest.py` | Proves the detector: 8 synthetic skies with known verdicts plus real photographs prefixed `aurora-`/`noaurora-`. Run after any threshold change |
| `scripts/aurora_tune.py` | Threshold work offline: caches (lum_p50, chroma) per frame once, then sweeps CHROMA_STRONG/CHROMA_WEAK/BRIGHT_MIN in memory to show which sets keep every labeled frame right and which trade false alerts for misses. No camera, no alerts |
| `scripts/aurora_log.py` | Summary of the dry-run log (`--log` JSON lines): per-night verdict tally, chroma/luminance spread, and the frames that came closest to firing — the raw material for the next threshold change |
| `scripts/fetch_test_frames.sh` | Fetches those real photographs from Wikimedia Commons (1280 px) and writes `ATTRIBUTION.md` beside them, so the photos stay out of the repo but the test stays reproducible: `scripts/fetch_test_frames.sh --dir ~/aurora-test/frames --test` downloads and runs the suite in one go |
| `scripts/aurora_spaceweather.py` | Space-weather cross-check (NOAA SWPC Kp forecast + OVATION probability at the venue). Exit 0 when aurora is plausible — gate alerts on camera **and** this |
| `scripts/aurora-watch.md` | The ready-made watcher cron: exact agent prompt (space-weather gate first → tier 1 script with two-frame confirm → tier 2 vision check → Telegram), plain-crontab fallback, and a threshold-tuning table |
| `scripts/csi_preflight.py` | Camera changeover runner for the move from the USB webcam to the Pi camera: confirms the module is really seen (a numbered `--list-cameras` row, not its exit code), reports which branch `detect_camera` would pick, captures and measures a frame for real signal, and checks `SKY_FRACTION` against the new framing. `--simulate` puts a stub `rpicam-still` on PATH and proves the whole CSI path with no hardware attached |
| `skills/codefreeze-board/` | Installable Hermes skill: same board digest, fetched through the agent's web tool instead of curl |
| `skills/pi-health-check/` | Installable Hermes skill: disk, temperature and cron health check for a headless Pi |
| `docs/aurora-pipeline.html` (+ `.png`) | The aurora detection pipeline as a diagram — visual companion to `scripts/aurora-watch.md` |
| `profiles/public-teammate/` | A read-only Codefreeze concierge profile: `platform_toolsets` whitelist (web/vision/memory/todo/skills), `agent.disabled_toolsets` belt-and-braces, persona + board skill |
| `scripts/install-public-teammate.sh` | One-command deploy of that profile on the Pi (create profile, copy config/SOUL/skill, print the .env checklist) |
| `docs/public-teammate-profile.md` | Why a second profile, the two tool locks, deploy steps and the acceptance test (incl. prompt-injection refusals) |
| `docs/backcountry-session-plan.md` | Convention for every skiing/outdoor card: plan the route in retkikartta.fi, attach full + short GPX, LiveTrack vs MapShare decision, checkpoint/return-time protocol, card template |
| `docs/finnish-map-and-gpx.md` | Finnish map symbols explained (the triangles are boulder fields, not danger) + three verified ways to get a route as GPX, incl. the retkikartta measure-tool trick and the API pattern |
| `docs/pi5-hermes-headless-guide.md` | From SD card to headless Hermes on a Pi 5 (aarch64, Tier 1): prep-before-arrival, install, Telegram/Matrix direct, Ollama, the Pi coding agent, aurora watcher, conference checklist |
| `docs/pi-storage-migration.md` | Runbook for moving the running Pi install from SD card to a USB SSD (RAIDSONIC enclosure + 128 GB NVMe): clone, boot order, expand, TRIM, verification, rollback |
| `docs/get-online-in-finland.md` | Day-1 connectivity runbook for the trip: room LAN port first (zero config, eth0 is DHCP autoconnect), else direct laptop⇄Pi cable + `ssh hansamann@codefreeze.local` to configure WiFi, else TV console via `nmtui`; captive-portal workaround and post-connect verification |
| `docs/codefreeze-board-agent-wishlist.md` | Agent access wishlist for the Codefreeze board creator (Aki Salmi): scoped tokens, documented API, named participants, bulk edits, change feed — each item with evidence and acceptance criteria. Merged from the experiences of Hermes and Muse |

## Quickstart

```bash
# board watch (no deps beyond stdlib)
python3 scripts/codefreeze_board_watch.py

# aurora watcher (Pi or any Linux box with a camera)
# ffmpeg is the only hard dep (USB capture + scoring);
# v4l2-utils for USB exposure control, fswebcam/Pillow are fallbacks only
sudo apt install -y ffmpeg v4l2-utils
python3 scripts/aurora_capture.py --out /tmp/sky.jpg
```

## Notes

- No credentials in this repo — logins live in the browser vault, tokens in the environment, never in code.
- Tunables for the aurora heuristic sit at the top of the script — real Lapland sky beats any default threshold I could guess.
- License: MIT for the scripts; docs CC-BY 4.0. Do whatever helps your conference.
