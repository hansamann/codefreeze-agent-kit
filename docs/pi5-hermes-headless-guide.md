# Pocket Hermes: Pi 5 Headless Setup Guide
*From cardboard box to a fully-local agent stack — ready for Kiilopää, Jan 9–16 2027*

---

## Part 0 — Prep the SD card NOW (works before the Pi arrives) ✅

You can do this today. The card just needs to be written; it boots the moment the Pi has power.

1. Install **Raspberry Pi Imager** on your laptop ([raspberrypi.com/software](https://www.raspberrypi.com/software))
2. **Choose Device:** Raspberry Pi 5
3. **Choose OS:** *Raspberry Pi OS Lite* (64-bit) — no desktop, perfect for headless
4. **Choose Storage:** your microSD card
5. **Before writing, click the settings gear** (or `Ctrl+Shift+X`) and set:
   - **Hostname:** `codefreeze` (you'll `ssh` to this name)
   - **Username + password:** your choice (this is the only user account)
   - **Enable SSH:** ✓ — *password authentication* is fine to start
   - **Configure WiFi:** SSID + password + country (if not using Ethernet)
   - **Locale/timezone:** yours; Europe/Berlin works — switch to `Europe/Helsinki` at the conference (Part 7)
6. **Write** — done. When the courier hands you the Pi tomorrow: card in, power on, nothing else.

> If you later add an NVMe base to the case: same image, same procedure — booting from NVMe instead of SD is a config change on the first boot (see Part 7 note). NVMe cuts model-load times dramatically and is worth it for the Ollama step.

---

## Part 1 — First boot & login (~10 min)

```bash
# on your laptop, after powering the Pi:
ssh <username>@codefreeze.local   # mDNS; if that fails, find the IP in your router

# housekeeping
sudo apt update && sudo apt full-upgrade -y
sudo apt install -y git curl
# if you use NVMe later, switch the boot order here:
# sudo raspi-config  →  System Options  →  Boot Order  →  NVMe first
```

Check you're on 64-bit: `uname -m` should print `aarch64`.

---

## Part 2 — Install Hermes (Tier 1 on aarch64) (~10 min)

Pi OS Lite is Debian-based with glibc + systemd — squarely inside Hermes's Tier 1 Linux/aarch64 support.

```bash
curl -fsSL https://hermesagent.com/install.sh | bash
```

Then verify and run the guided setup **over SSH** (it's a terminal flow — headless is fine):

```bash
hermes --version
hermes setup
```

`hermes setup` will offer to sign you in to the **Nous Portal**: it prints an authentication URL — open it in your laptop's browser, log in with your existing Nous account, and the Pi picks up the token. **Same subscription you already pay for — no new cost.** Your Pi gets the same 300+ models + Tool Gateway your cloud agent uses.

---

## Part 3 — First conversation + model check

```bash
hermes            # chat; try: "introduce yourself and list your tools"
hermes model      # check/switch model (Nous Portal provider)
hermes doctor     # health check: network, SSL, permissions
```

---

## Part 4 — Messaging on the Pi: the freedom moment 📱

This is where the Pi outdoes the hosted plan — **direct platform connections, no relay, no overrides.**

```bash
hermes gateway setup
```

- **Telegram:** works *directly* here. You can point it at a **separate bot token** (talk to @BotFather) so your Pi has its own Telegram identity — or reuse the flow you know. Direct = your own bot, your own routing.
- **Matrix:** works directly — the toggle you fought on the hosted plan does exactly what it says here. Homeserver URL + bot user + access token, done. *This is your Codefreeze chat channel, running from a shoebox in Lapland.*

---

## Part 5 — Ollama: models on the Pi itself (~15 min)

```bash
curl -fsSL https://ollama.com/install.sh | sh
```

**Honest performance expectations on a Pi 5 (no GPU):**
| Model size | Reality |
|---|---|
| 1–3B (quantized) | Usable — slow but genuinely works. The demo tier. |
| 7B | Painful. "Look, it's possible" territory. |
| 13B+ | Don't. Use Ollama Cloud or Nous Portal for big models. |

Good small coder models to pull:

```bash
ollama pull qwen2.5-coder:1.5b
ollama pull deepseek-coder:1.3b
```

**Point Hermes at local Ollama** (auto-detected via the OpenAI-compatible endpoint):

```bash
hermes model
# → Custom endpoint / Ollama
# → base URL: http://127.0.0.1:11434/v1
# → pick the detected model
```

Now you can flip between **Nous Portal (cloud)** and **local Ollama** per conversation — the hosted-vs-self-hosted contrast, demonstrated *within one agent*.

---

## Part 6 — Pi the coding agent, on the Pi 🥧

```bash
ollama launch pi            # installs the Pi coding agent, Ollama as provider
```

Try it with a cloud model for real work: `ollama launch pi --model deepseek-v4.1-flash:cloud`

**The demo piece — autonomous optimization loops:**
```
pi install https://github.com/davebcn87/pi-autoresearch
/autoresearch optimize unit test runtime
```
It runs experiments, benchmarks, keeps improvements, reverts regressions, and auto-commits — with a dashboard. *"This Raspberry Pi in Lapland optimizes its own code while I ski."* That's your conference moment.

---

## Part 6½ — The Aurora Watcher 🌌 *(the conference showpiece)*

**Concept**: the Pi + camera stay **inside**, lens against a north-facing window (no cold, no humidity). A script captures the sky, scores it for aurora; when the cheap heuristic says "maybe", the agent asks a vision model to confirm, and only then pings Telegram: *"AURORA OVER KIILOPÄÄ — get outside."* Nobody stands in −20°C on spec.

**The script** (in this folder: `aurora_capture.py` — copy it to the Pi):
- Auto-detects the camera: **CSI module** (via rpicam-still, 3s exposure, fixed white balance, denoise off) or **USB webcam** (forces manual max exposure if the cam allows, via v4l2-ctl/fswebcam) — same code, whichever eye is plugged in.
- Tier-1 heuristic: green-channel dominance in the sky region + brightness floor → verdict JSON: `aurora`, `dark_green`, `dark`, `too_bright`.
- Exit code 0 on likely aurora → cron-friendly.

```bash
# deps on the Pi:
sudo apt install -y python3-pil fswebcam v4l2-utils
# test tonight:
python3 aurora_capture.py --out /home/pi/aurora/sky.jpg
```

**Wire it into Hermes** (on the Pi): a cron job that runs every 10 min between ~20:00–02:00, e.g. prompt: *"Run `python3 /home/pi/aurora/aurora_capture.py`. If exit code 0 or verdict is aurora/dark_green, look at the image and decide whether this is really the aurora (not clouds or noise). If yes, send me the image and a Telegram alert. Otherwise reply 'no aurora' only."* — that's tier 2 (vision model via your Nous subscription) deciding, tier 1 (script) filtering, tier 3 (evening Kp-index forecast) optionally arming it.

**Camera hardware**:
- Old Pi cam module → needs the **22-pin→15-pin adapter cable** at Berrybase:
  - 200 mm — €1.20 (windowsill: plenty): https://www.berrybase.de/raspberry-pi-camera-cable-standard-mini-200mm
  - 300 mm — €2.30: https://www.berrybase.de/raspberry-pi-camera-cable-standard-mini-300mm
  - 500 mm — €3.50: https://www.berrybase.de/raspberry-pi-camera-cable-standard-mini-500mm
- USB webcam → works out of the box, detects *strong* displays only (short exposures + noise).
- If your module is the old V1: add `dtoverlay=ov5647` to `/boot/firmware/config.txt` (V2: `imx219`, usually auto-detected).

**Moon at Codefreeze 2027** (computed): Jan 9 is 1.8 days after new moon (~4% illuminated) — **Jan 9–12 are near-moonless prime aurora nights**; the moon brightens to ~65% by Jan 16. Hunt early in the week.

**Practicalities**: point north; lens close to the glass (kills reflections); on very cold nights watch for window frost; faint arcs are CSI-module territory, bright displays show even on a webcam.

**Webcam first, CSI later.** If the 22→15 pin cable hasn't arrived yet (or ever), run the exact same script with any USB webcam: it detects the V4L2 device automatically and forces manual exposure where the cam allows it. Same pipeline — capture → score → verdict → alert — just weaker night eyes: a webcam reliably sees *strong* displays (Kp 4+), while faint green arcs need the CSI sensor's multi-second exposures. Upgrading is literally "plug the other camera in": no code change. The two-tier design makes the sensor a swappable part, which is also a decent on-stage line ("same agent, same code, better eye").

Ready-made watcher job: see **`scripts/aurora-watch.md`** in this kit — the exact cron prompt, schedule and delivery, copy-paste ready.

---

## Part 7 — Conference-ready checklist (Jan 9–16, Kiilopää)

- [ ] `sudo timedatectl set-timezone Europe/Helsinki`
- [ ] **Storage**: migrate SD → USB SSD (parts ordered: RAIDSONIC IB-1807 + 128 GB NVMe) — full runbook in `docs/pi-storage-migration.md`
- [ ] Test Telegram + Matrix from the Pi over the venue WiFi (bring the Pi's power supply + a network cable as backup — cabin WiFi can be crowded)
- [ ] Run one full lesson-style exchange locally (offline-ish demo resilience)
- [ ] Take NVMe if you have it — cold SD reads make model loading crawl at −20°C
- [ ] Pack list: Pi 5 + case, NVMe/SD, power supply, Ethernet cable, laptop for SSH
- [ ] Camera for the aurora watcher: Pi cam module + 22→15-pin adapter cable, or a USB webcam
- [ ] Optional: run `hermes` behind `tmux` so sessions survive SSH drops

---

## The three-tier story this guide builds

| Tier | Brain | Where it runs |
|---|---|---|
| Muse / Grok Bot | cloud | cloud |
| Hermes on Nous Portal (your current setup) | cloud | Nous's datacenter |
| **This Pi** | **your choice: cloud or local Ollama** | **your desk, then Lapland** |

*Muse and Grok Bot rent you a computer in their cloud; Hermes puts the computer on your desk — and at Codefreeze, on a Raspberry Pi in Lapland.* ❄️
