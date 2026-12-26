# Pi 5 storage migration: SD card → USB SSD

**Status:** planned, waiting for parts.
**Parts ordered:** RAIDSONIC ICY BOX IB-1807MT-C31 enclosure (M.2 NVMe, 2230–2280, USB-C 3.2 Gen 2, PCIe 3.0 ×2 internal) + 128 GB M.2 2280 NVMe drive (Innovation IT Performance, 3D TLC, PCIe 3.0 ×4).
**Goal:** boot the Pi from the SSD with **zero reconfiguration** — the working install (Nous auth, config, memories, skills, crons, Telegram + Matrix credentials, repo clone) moves as-is.

> **Do not flash a fresh Raspberry Pi OS to the SSD.** It works, but you would redo
> `hermes setup`, provider login, both messaging pairings, all cron jobs and the repo
> clone. Clone instead — 15 minutes, nothing to re-onboard.

## 1. Identify the drives (never skip this)

```bash
lsblk
```
Expected: SD card = `mmcblk0`, new SSD = `sda`. **Confirm before any `dd`.** A swapped
source/target destroys the working install.

## 2. Clone the running system

**Option A — `rpi-clone` (recommended: rsync-based, resizes for you)**

```bash
git clone https://github.com/billw2/rpi-clone && cd rpi-clone
sudo ./rpi-clone sda -f -v
```

**Option B — raw copy (fine, but resize is a separate step)**

```bash
sudo dd if=/dev/mmcblk0 of=/dev/sda bs=4M conv=fsync status=progress
```

Sanity check before running: `if=` is the **SD**, `of=` is the **new SSD**.

## 3. Set the boot order

```bash
sudo raspi-config      # Advanced Options → Boot Order → NVMe/USB boot
sudo reboot
```

Keep the SD inserted: with USB boot first, the Pi should now boot from the SSD.

## 4. Verify you are actually on the SSD

```bash
lsblk                  # / must be on sda, not mmcblk0
df -h /                # raw-copy path: ~29G until expanded (normal)
sudo raspi-config --expand-rootfs     # Option B only; then reboot
df -h /                # should now show ~115G
```

## 5. Treat the SSD like an SSD

```bash
sudo systemctl enable --now fstrim.timer
```

Periodic TRIM keeps write performance and lifespan healthy (the USB bridge does not
always pass TRIM itself, but the timer is harmless and helps when it does).

## 4b. Functional check (the part that matters)

```bash
hermes doctor                  # auth, config, gateway service
systemctl --user status hermes # gateway running, linger active
```
Then, from your phone:
- "hi" to the Pi's **Telegram** bot → it answers
- a message in its **Matrix** room → it answers

Both replying = migration complete.

## 6. Keep the SD as a rescue disk

The old card is now your rollback: set boot order back to SD, reboot, and everything is
as it was before. Pack it for Lapland — a travel machine with two boot media is
genuinely safer than one.

## What to expect afterwards

| | Before (SD) | After (USB SSD) |
|---|---|---|
| Ollama cold model load | ~13 s | ~2–3 s |
| OS/DB writes | slow, wear-risk | fast, wear-safe |
| `fstrim` | n/a | enabled |
| Boot medium | single point of failure | SSD + rescue SD |

## Known caveats

- **USB 3.0 vs 2.4 GHz WiFi**: some USB 3.0 bridges cause RF noise near the Pi's
  antenna. Prefer 5 GHz WiFi, keep the drive and cable away from the board.
- **Enclosure speed cap**: IB-1807 is internally PCIe 3.0 ×2 (~1 GB/s), and the Pi's
  USB-A port is 5 Gbps — no drive spec above that will be felt.
- **Power**: a bus-powered M.2 SSD is fine on the official 5 V/5 A supply; avoid 2.5″
  HDDs (spin-up current).
- If the enclosure ships without a USB-C→USB-A cable, use a **USB 3.0-rated**
  C-socket/A-plug adapter (a USB 2.0 cable silently caps the SSD to ~40 MB/s).

## Rollback (if anything misbehaves)

1. Power off, reinsert the SD card.
2. `sudo raspi-config` → Boot Order → **SD card boot** (or remove the SSD, which forces
   the fallback).
3. Boot, confirm `lsblk` shows `/` on `mmcblk0`.
4. Re-apply the SSD later; the clone can simply be redone.
