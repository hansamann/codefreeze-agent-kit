#!/usr/bin/env python3
"""
aurora_capture.py — one script, any camera eye.

Auto-detects what's attached (CSI Pi camera module via libcamera, or any
USB/UVC webcam via V4L2), takes a night-sky capture with the best exposure
it can get, and scores the frame for aurora (green-channel dominance in the
sky region).

Output: a JSON line on stdout + exit code 0 when aurora is suspected.
The Hermes agent (cron) can then run tier 2: ask a vision model "is this
the aurora?" before alerting Telegram.

Usage:
    python3 aurora_capture.py [--out /home/pi/aurora/sky.jpg]

Deps: python3-pil (Pillow); fswebcam + v4l2-utils for USB cams
      (sudo apt install python3-pil fswebcam v4l2-utils)
CSI cams need rpicam-still (preinstalled on Raspberry Pi OS).
"""

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------- tunables
CSI_SHUTTER_US   = 3_000_000   # 3 s exposure for CSI modules (aurora is dim)
CSI_GAIN         = 8           # analog gain — raise for darker skies
USB_EXPOSURE_MAX = True        # try to force max manual exposure on webcams
WIDTH, HEIGHT    = 1280, 720   # plenty for detection, fast to analyze
SKY_FRACTION     = 0.66        # analyze top 2/3 of frame (above horizon/roof)
GREEN_RATIO_MIN  = 1.25        # G channel must exceed max(R,B) by this factor
BRIGHT_MIN       = 6.0         # mean sky luminance floor (0-255) — dark sky ≈ 2-4
MOONLIT_MAX      = 60.0        # above this, sky is moonlit/clouded, not aurora-dark
# ---------------------------------------------------------------------------

def detect_camera():
    """Prefer the CSI module (better night eyes); fall back to USB webcam."""
    for tool in ("rpicam-still", "libcamera-still"):
        if shutil.which(tool):
            try:
                out = subprocess.run([tool, "--list-cameras"],
                                     capture_output=True, text=True, timeout=10)
                if out.stdout.strip():
                    return ("csi", tool)
            except Exception:
                pass
    # CSI absent → look for V4L2 devices (USB webcams). CSI cams never
    # appear as /dev/video*, so a hit here is genuinely USB.
    for d in sorted(Path("/dev").glob("video*")):
        try:
            out = subprocess.run(["v4l2-ctl", f"-d {d}", "--list-formats"],
                                 capture_output=True, text=True, timeout=5)
            if out.stdout and "Pixel Format" in (out.stdout + (out.stderr or "")):
                return ("usb", str(d))
        except Exception:
            continue
    return (None, None)

def capture_csi(tool, out_path):
    cmd = [tool, "--width", str(WIDTH), "--height", str(HEIGHT),
           "--shutter", str(CSI_SHUTTER_US), "--gain", str(CSI_GAIN),
           "--awbgains", "1,1",        # fixed white balance: don't
                                       # auto-correct the green away
           "--denoise", "off",         # we want raw signal, not smoothing
           "-n", "-o", str(out_path)]
    subprocess.run(cmd, check=True, capture_output=True, timeout=30)

def capture_usb(device, out_path):
    # Try to force manual, max exposure — many webcams allow this.
    if USB_EXPOSURE_MAX and shutil.which("v4l2-ctl"):
        try:
            subprocess.run(["v4l2-ctl", f"-d {device}",
                            "--set-ctrl=exposure_auto=1"],
                           capture_output=True, timeout=5)
            subprocess.run(["v4l2-ctl", f"-d {device}",
                            "--set-ctrl=exposure_absolute=10000"],
                           capture_output=True, timeout=5)
            subprocess.run(["v4l2-ctl", f"-d {device}",
                            "--set-ctrl=gain=60"],
                           capture_output=True, timeout=5)
        except Exception:
            pass
    if shutil.which("fswebcam"):
        subprocess.run(["fswebcam", "-d", device, "-r", f"{WIDTH}x{HEIGHT}",
                       "--no-banner", "--no-timestamp", str(out_path)],
                      check=True, capture_output=True, timeout=20)
    elif shutil.which("ffmpeg"):
        subprocess.run(["ffmpeg", "-y", "-f", "v4l2",
                       "-video_size", f"{WIDTH}x{HEIGHT}",
                       "-i", device, "-frames:v", "1", str(out_path)],
                      check=True, capture_output=True, timeout=20)
    else:
        raise RuntimeError("need fswebcam or ffmpeg for USB capture")

def analyze(path):
    """Green-dominance heuristic on the sky region."""
    from PIL import Image
    img = Image.open(path).convert("RGB")
    w, h = img.size
    sky = img.crop((0, 0, w, int(h * SKY_FRACTION)))
    px = sky.resize((160, 90)).getdata()
    n = len(px)
    r = sum(p[0] for p in px) / n
    g = sum(p[1] for p in px) / n
    b = sum(p[2] for p in px) / n
    lum = 0.299 * r + 0.587 * g + 0.114 * b
    green_ratio = g / max(r, b, 1.0)
    if lum > MOONLIT_MAX:
        verdict = "too_bright"        # moonlit clouds / light pollution
    elif lum >= BRIGHT_MIN and green_ratio >= GREEN_RATIO_MIN:
        verdict = "aurora"           # bright enough AND green-dominant
    elif green_ratio >= GREEN_RATIO_MIN and lum < BRIGHT_MIN:
        verdict = "dark_green"       # maybe faint aurora — let tier 2 decide
    else:
        verdict = "dark"
    return {"mean_r": round(r, 1), "mean_g": round(g, 1), "mean_b": round(b, 1),
            "luminance": round(lum, 1), "green_ratio": round(green_ratio, 2),
            "verdict": verdict}

def main():
    out = "/home/pi/aurora/sky.jpg"
    if "--out" in sys.argv:
        out = sys.argv[sys.argv.index("--out") + 1]
    Path(out).parent.mkdir(parents=True, exist_ok=True)

    kind, tool_or_dev = detect_camera()
    if not kind:
        print(json.dumps({"error": "no camera found"}))
        return 2
    try:
        if kind == "csi":
            capture_csi(tool_or_dev, out)
        else:
            capture_usb(tool_or_dev, out)
    except Exception as e:
        print(json.dumps({"error": f"capture failed: {e}"}))
        return 3

    result = analyze(out)
    result.update({"camera": kind, "device": tool_or_dev, "image": out,
                   "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    print(json.dumps(result))
    # exit 0 only on likely aurora → shell/cron can act on it
    return 0 if result["verdict"] in ("aurora", "dark_green") else 1

if __name__ == "__main__":
    sys.exit(main())
