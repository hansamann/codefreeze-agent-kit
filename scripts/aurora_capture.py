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

Deps: ffmpeg (USB capture + pixel scoring); v4l2-utils for USB exposure
      control (sudo apt install ffmpeg v4l2-utils).
      fswebcam works instead of ffmpeg for USB capture, Pillow instead of
      ffmpeg for scoring — both are fallbacks, not requirements.
CSI cams need rpicam-still (preinstalled on Raspberry Pi OS).
"""

import json
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

# ---------------------------------------------------------------- tunables
CSI_SHUTTER_US   = 3_000_000   # 3 s exposure for CSI modules (aurora is dim)
CSI_GAIN         = 8           # analog gain — raise for darker skies
USB_EXPOSURE_MAX = True        # try to force max manual exposure on webcams
USB_FPS          = 5           # low frame rate frees up exposure headroom
WARMUP_FRAMES    = 12          # discard N frames so auto-exposure settles
WIDTH, HEIGHT    = 1280, 720   # plenty for detection, fast to analyze
SKY_FRACTION     = 0.66        # analyze top 2/3 of frame (above horizon/roof)
CHROMA_STRONG    = 25          # p95 colour excess that means "aurora is here"
CHROMA_WEAK      = 5           # faint colour worth a human/vision second look
BRIGHT_MIN       = 6.0         # median luminance below this is an unlit frame
MOONLIT_MAX      = 60.0        # above this, sky is moonlit/clouded, not aurora-dark
CONFIRM_FRAMES   = 1           # captures per run; 2 = two frames must AGREE before firing
CONFIRM_INTERVAL_S = 8         # gap between them (--interval)
FIRING_VERDICTS  = ("aurora", "dark_green")
# GREEN_RATIO_MIN is gone: channel means are reported as green_ratio for
# readability but no longer drive the verdict (see analyze()).
# ---------------------------------------------------------------------------

def detect_camera():
    """Prefer the CSI module (better night eyes); fall back to USB webcam."""
    for tool in ("rpicam-still", "libcamera-still"):
        if shutil.which(tool):
            try:
                out = subprocess.run([tool, "--list-cameras"],
                                     capture_output=True, text=True, timeout=10)
                # A real camera row looks like "0 : imx477 [4056x3040]".
                # With no module attached the tool still exits 0 and prints
                # "No cameras available!" — a bare non-empty check is wrong.
                if re.search(r"^\s*\d+\s*:", out.stdout or "", re.M):
                    return ("csi", tool)
            except Exception:
                pass
    # CSI absent → look for V4L2 devices (USB webcams). CSI cams never
    # appear as /dev/video*, so a hit here is genuinely USB. On a Pi the
    # platform ISP/codec nodes (pispbe, rpi-hevc-dec) also enumerate
    # formats, so keep only nodes whose driver is uvcvideo.
    for d in sorted(Path("/dev").glob("video*")):
        try:
            info = subprocess.run(["v4l2-ctl", "-d", str(d), "--info"],
                                  capture_output=True, text=True, timeout=5)
            if "uvcvideo" in (info.stdout or ""):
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

def _v4l2_controls(device):
    """{'name': (min, max, value)} for the device's controls."""
    try:
        out = subprocess.run(["v4l2-ctl", "-d", device, "--list-ctrls"],
                             capture_output=True, text=True, timeout=5).stdout
    except Exception:
        return {}
    ctrls = {}
    # Menu controls (auto_exposure) omit the step= field that int controls
    # carry, so step must be optional or the single most important control
    # for night capture is silently skipped.
    for m in re.finditer(r"^\s+([a-z0-9_]+)\s+0x[0-9a-f]+\s+\(\w+\)\s*:\s*"
                         r"min=(-?\d+)\s+max=(-?\d+)(?:\s+step=\d+)?\s+"
                         r"default=-?\d+\s+value=(-?\d+)", out, re.M):
        ctrls[m.group(1)] = (int(m.group(2)), int(m.group(3)), int(m.group(4)))
    return ctrls

def _v4l2_fps(device):
    try:
        out = subprocess.run(["v4l2-ctl", "-d", device, "--get-parm"],
                             capture_output=True, text=True, timeout=5).stdout
        m = re.search(r"Frames per second: ([\d.]+)", out)
        return m.group(1) if m else None
    except Exception:
        return None

def capture_usb(device, out_path):
    # Force manual, max exposure where the camera exposes such controls.
    # Control names differ between UVC drivers, so look them up instead of
    # guessing: a wrong name is a silent no-op (v4l2-ctl prints
    # "unknown control" and still exits 0).
    restore = []
    old_fps = None
    ctrls = _v4l2_controls(device) if (USB_EXPOSURE_MAX and shutil.which("v4l2-ctl")) else {}
    if ctrls:
        # A UVC camera clamps exposure to the frame interval: at 30 fps a
        # request for 0.2 s is silently applied as ~0.05 s. Dropping the
        # frame rate first is what actually buys the night exposure
        # (measured on a C930e, units of 100 µs: 30 fps → 500, 5 fps → 624).
        old_fps = _v4l2_fps(device)
        if USB_FPS:
            subprocess.run(["v4l2-ctl", "-d", device, f"--set-parm={USB_FPS}"],
                           capture_output=True, timeout=5)
        auto = next((n for n in ("auto_exposure", "exposure_auto") if n in ctrls), None)
        expo = next((n for n in ("exposure_time_absolute", "exposure_absolute") if n in ctrls), None)
        if auto:
            # 1 = manual on the new API, 1 = manual on the old one too
            restore.append((auto, ctrls[auto][2]))
            subprocess.run(["v4l2-ctl", "-d", device, f"--set-ctrl={auto}=1"],
                           capture_output=True, timeout=5)
        if expo:
            subprocess.run(["v4l2-ctl", "-d", device,
                            f"--set-ctrl={expo}={ctrls[expo][1]}"],
                           capture_output=True, timeout=5)
        if "gain" in ctrls:
            restore.append(("gain", ctrls["gain"][2]))
            subprocess.run(["v4l2-ctl", "-d", device,
                            f"--set-ctrl=gain={ctrls['gain'][1]}"],
                           capture_output=True, timeout=5)
    try:
        if shutil.which("ffmpeg"):
            # Discard warmup frames in ONE open: the first frame off a newly
            # opened UVC device is black while auto-exposure settles, and a
            # black frame scores as "dark" and kills the whole alarm.
            warm = Path(tempfile.mkdtemp(prefix="aurora_warm_"))
            try:
                # -framerate must match the parm set above: opening at the
                # default 30 fps silently restores the exposure clamp and
                # the long exposure is lost again.
                cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "v4l2"]
                if USB_FPS:
                    cmd += ["-framerate", str(USB_FPS)]
                cmd += ["-video_size", f"{WIDTH}x{HEIGHT}",
                        "-i", device,
                        "-frames:v", str(WARMUP_FRAMES),
                        str(warm / "w%02d.jpg")]
                subprocess.run(cmd, check=True, capture_output=True, timeout=60)
                frames = sorted(warm.glob("w*.jpg"))
                if frames:
                    shutil.move(str(frames[-1]), str(out_path))
                else:
                    raise RuntimeError("ffmpeg produced no frames")
            finally:
                shutil.rmtree(warm, ignore_errors=True)
        elif shutil.which("fswebcam"):
            subprocess.run(["fswebcam", "-d", device, "-r", f"{WIDTH}x{HEIGHT}",
                            "--no-banner", "--no-timestamp", "--skip", "10",
                            str(out_path)],
                           check=True, capture_output=True, timeout=20)
        else:
            raise RuntimeError("need ffmpeg or fswebcam for USB capture")
    finally:
        # never leave the camera in manual max-exposure / low-fps mode
        if old_fps:
            try:
                subprocess.run(["v4l2-ctl", "-d", device, f"--set-parm={old_fps}"],
                               capture_output=True, timeout=5)
            except Exception:
                pass
        for name, value in restore:
            try:
                subprocess.run(["v4l2-ctl", "-d", device,
                                f"--set-ctrl={name}={value}"],
                               capture_output=True, timeout=5)
            except Exception:
                pass

def _sky_pixels(path):
    """List of (r, g, b) for the sky region, downsampled to a 160x90 grid.

    Uses ffmpeg (already required for USB capture); Pillow is only a fallback
    because it is absent from stock Pi images.
    """
    cmd = ["ffmpeg", "-v", "error", "-i", str(path),
           "-vf", f"crop=iw:trunc(ih*{SKY_FRACTION}):0:0,scale=160:90",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    try:
        raw = subprocess.run(cmd, capture_output=True, check=True, timeout=30).stdout
        if raw:
            return list(zip(raw[0::3], raw[1::3], raw[2::3]))
    except FileNotFoundError:
        pass
    from PIL import Image
    img = Image.open(path).convert("RGB")
    w, h = img.size
    sky = img.crop((0, 0, w, int(h * SKY_FRACTION)))
    return list(sky.resize((160, 90)).getdata())

def _pct(values, q):
    s = sorted(values)
    return s[min(len(s) - 1, int(q * len(s)))]

def analyze(path):
    """Chroma-percentile aurora scoring on the sky region.

    Channel means were the original approach and they fail on real
    photographs, for two reasons measured against 5 real aurora frames:

    1. Aurora is patchy. Averaging the whole sky dilutes a green arc covering
       15% of the frame, so a real display reads as neutral.
    2. Not every aurora is green. Three of the five real frames were
       magenta/red, where green excess is NEGATIVE (-38 to -69) and the old
       rule could never fire no matter where the threshold was set.

    So score with per-pixel high percentiles instead: p95 of "green excess"
    (G - max(R,B)) and p95 of "magenta excess" (min(R,B) - G). The stronger
    of the two is the frame's chroma. Magenta excess is what separates an
    aurora from a sodium lamp glow: lamp light has R and G high with B low,
    so min(R,B) - G stays negative, while pink aurora lifts both R and B.

    Median brightness only picks between aurora, dark_green and too_bright —
    chroma decides whether any coloured signal exists at all, so a bright
    display is no longer thrown away as "moonlit".
    """
    px = _sky_pixels(path)
    n = len(px)
    if n == 0:
        raise RuntimeError("could not read frame for analysis")
    r = sum(p[0] for p in px) / n
    g = sum(p[1] for p in px) / n
    b = sum(p[2] for p in px) / n
    lum_px = [0.299 * p[0] + 0.587 * p[1] + 0.114 * p[2] for p in px]
    gx = [p[1] - max(p[0], p[2]) for p in px]
    mx = [min(p[0], p[2]) - p[1] for p in px]

    lum_p50 = _pct(lum_px, 0.50)
    gx95 = _pct(gx, 0.95)
    mx95 = _pct(mx, 0.95)
    chroma = max(gx95, mx95)

    if chroma >= CHROMA_STRONG:
        # coloured signal is genuinely present; brightness only says how
        # confident we are, so a bright display stays "aurora"
        verdict = "aurora" if lum_p50 >= BRIGHT_MIN else "dark_green"
    elif chroma >= CHROMA_WEAK and lum_p50 < BRIGHT_MIN:
        verdict = "dark_green"        # faint coloured signal — tier 2 decides
    elif lum_p50 > MOONLIT_MAX:
        verdict = "too_bright"        # moonlit clouds / light pollution
    else:
        verdict = "dark"

    return {"mean_r": round(r, 1), "mean_g": round(g, 1), "mean_b": round(b, 1),
            "luminance": round(0.299 * r + 0.587 * g + 0.114 * b, 1),
            "green_ratio": round(g / max(r, b, 1.0), 2),
            "lum_p50": round(lum_p50, 1),
            "green_p95": gx95, "magenta_p95": mx95, "chroma": chroma,
            "verdict": verdict}

def apply_thresholds(override):
    """Install a --thresholds override for this process. -> dict, or None.

    Returns the effective set in the JSON field names, so a dry-run log line
    always carries the thresholds that produced its verdict — otherwise an
    experiment's rows are indistinguishable from production rows.
    """
    global CHROMA_STRONG, CHROMA_WEAK, BRIGHT_MIN, MOONLIT_MAX
    if not override:
        return None
    CHROMA_STRONG, CHROMA_WEAK, BRIGHT_MIN, MOONLIT_MAX = override
    return {"chroma_strong": CHROMA_STRONG, "chroma_weak": CHROMA_WEAK,
            "bright_min": BRIGHT_MIN, "moonlit_max": MOONLIT_MAX}


def ground_truth(name):
    """Expected verdicts from a filename prefix; None when unlabeled.

    Same convention as aurora_selftest.real_frames() so a directory of
    frames scores identically in both tools (aurora-* must fire,
    noaurora-* must stay quiet).
    """
    n = name.lower()
    if n.startswith("aurora"):
        return {"aurora", "dark_green"}
    if n.startswith("noaurora"):
        return {"dark", "too_bright"}
    if n.startswith("dark"):
        return {"dark"}
    if n.startswith(("toobright", "bright")):
        return {"too_bright"}
    return None


def _append_log(log_path, obj):
    """One JSON line per run — the dry-run record, no delivery involved."""
    path = Path(log_path).expanduser()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(obj) + "\n")


def analyze_dir(directory):
    """Score every frame in a directory against its filename ground truth.

    No camera, no network, no alerts — the offline way to work on the
    detector. Exit 0 when every labeled frame matches, 1 otherwise.
    """
    frames = [p for p in sorted(Path(directory).expanduser().iterdir())
              if p.suffix.lower() in (".jpg", ".jpeg", ".png")]
    if not frames:
        print(json.dumps({"error": f"no frames in {directory}"}))
        return 2
    fails = 0
    print(f"{'frame':38} {'lum50':>6} {'chroma':>7}  {'verdict':<11} {'expected':<22} result")
    print("-" * 100)
    for p in frames:
        r = analyze(str(p))
        exp = ground_truth(p.name)
        if exp is None:
            ok = "no ground truth"
        else:
            ok = "PASS" if r["verdict"] in exp else "FAIL"
            if ok == "FAIL":
                fails += 1
        print(f"{p.name[:37]:38} {r['lum_p50']:>6.1f} {r['chroma']:>7}  "
              f"{r['verdict']:<11} {'/'.join(sorted(exp)) if exp else '-':<22} {ok}")
    print("-" * 100)
    print(f"{len(frames) - fails}/{len(frames)} as expected")
    return 1 if fails else 0


def _sibling(path, index):
    """sky.jpg -> sky.2.jpg, so a confirmation frame cannot overwrite the first."""
    p = Path(path)
    return str(p.with_name(f"{p.stem}.{index}{p.suffix}"))


def combine_rounds(rounds, confirm, interval_s):
    """Merge this run's per-frame results into one verdict. -> (result, fired)

    confirm == 1 keeps the old single-frame behaviour and schema exactly.

    confirm > 1 makes the run fire only when EVERY frame fired. The aurora
    moves on a minutes timescale; a lamp flare, a passing headlight, a snow
    gust or one frame of sensor noise touches one frame only. Requiring
    agreement is the cheapest temporal filter there is — no thresholds move,
    and a run that disagrees reports verdict "unconfirmed" so a log or a cron
    agent can tell "one odd frame" from "a quiet sky".
    """
    first = dict(rounds[0])
    if confirm <= 1:
        return first, first["verdict"] in FIRING_VERDICTS
    fired = len(rounds) == confirm and all(r["verdict"] in FIRING_VERDICTS for r in rounds)
    if not fired and first["verdict"] in FIRING_VERDICTS:
        first["verdict"] = "unconfirmed"
    first["confirm"] = {
        "required": confirm,
        "captured": len(rounds),
        "interval_s": interval_s,
        "fired": fired,
        "verdicts": [r["verdict"] for r in rounds],
        "chroma": [r["chroma"] for r in rounds],
        "images": [r["image"] for r in rounds],
    }
    return first, fired


def main():
    argv = list(sys.argv[1:])
    log_path = None
    if "--log" in argv:
        i = argv.index("--log")
        if i + 1 >= len(argv):
            print(json.dumps({"error": "--log needs a file path"}))
            return 2
        log_path = argv[i + 1]
        del argv[i:i + 2]

    # Confirm/interval: a bad value is an error, never a silent default — a run
    # that quietly forgets its confirmation is a run that alerts on one frame.
    confirm, interval = CONFIRM_FRAMES, CONFIRM_INTERVAL_S
    for flag in ("--confirm", "--interval"):
        if flag in argv:
            i = argv.index(flag)
            if i + 1 >= len(argv):
                print(json.dumps({"error": f"{flag} needs a value"}))
                return 2
            try:
                value = int(argv[i + 1])
            except ValueError:
                print(json.dumps({"error": f"{flag} needs an integer, got {argv[i + 1]!r}"}))
                return 2
            if flag == "--confirm":
                if value < 1:
                    print(json.dumps({"error": "--confirm must be >= 1"}))
                    return 2
                confirm = value
            else:
                if value < 0:
                    print(json.dumps({"error": "--interval must be >= 0"}))
                    return 2
                interval = value
            del argv[i:i + 2]

    # Live A/B on one camera: --thresholds "strong,weak,bright,moonlit" scores
    # THIS run with other thresholds, so a candidate set can be judged against
    # the real sky without editing the file (aurora_tune.py does the same thing
    # offline, this only saves a round trip). The override is echoed in the
    # JSON so a log line always says which thresholds produced its verdict.
    threshold_override = None
    if "--thresholds" in argv:
        i = argv.index("--thresholds")
        if i + 1 >= len(argv):
            print(json.dumps({"error": "--thresholds needs 'strong,weak,bright,moonlit'"}))
            return 2
        try:
            parts = [float(x) for x in argv[i + 1].split(",")]
        except ValueError:
            print(json.dumps({"error": "--thresholds needs four numbers"}))
            return 2
        if len(parts) != 4:
            print(json.dumps({"error": "--thresholds needs four numbers: strong,weak,bright,moonlit"}))
            return 2
        del argv[i:i + 2]
        threshold_override = parts

    # Offline modes: score saved frames instead of capturing. This is how
    # the detector gets worked on without arming the camera or any alert.
    if "--analyze-dir" in argv:
        i = argv.index("--analyze-dir")
        if i + 1 >= len(argv):
            print(json.dumps({"error": "--analyze-dir needs a directory"}))
            return 2
        return analyze_dir(argv[i + 1])

    if "--analyze" in argv:
        i = argv.index("--analyze")
        paths = [p for p in argv[i + 1:] if not p.startswith("--")]
        if not paths:
            print(json.dumps({"error": "--analyze needs at least one frame path"}))
            return 2
        rc = 0
        for p in paths:
            try:
                r = analyze(p)
            except Exception as e:
                print(json.dumps({"error": f"analyze failed: {e}", "image": p}))
                return 3
            entry = dict(r, image=str(Path(p).expanduser()),
                         analyzed_at=time.strftime("%Y-%m-%dT%H:%M:%S%z"))
            print(json.dumps(entry))
            if log_path:
                _append_log(log_path, entry)
            if r["verdict"] not in ("aurora", "dark_green"):
                rc = 1
        return rc

    out = str(Path.home() / "aurora" / "sky.jpg")
    if "--out" in argv:
        out = argv[argv.index("--out") + 1]
    Path(out).parent.mkdir(parents=True, exist_ok=True)

    rounds = []
    active_thresholds = apply_thresholds(threshold_override)
    for n in range(confirm):
        path = out if n == 0 else _sibling(out, n + 1)
        kind, tool_or_dev = detect_camera()
        if not kind:
            print(json.dumps({"error": "no camera found"}))
            return 2
        try:
            if kind == "csi":
                capture_csi(tool_or_dev, path)
            else:
                capture_usb(tool_or_dev, path)
        except Exception as e:
            print(json.dumps({"error": f"capture failed: {e}"}))
            return 3

        r = analyze(path)
        r.update({"camera": kind, "device": tool_or_dev, "image": path,
                  "captured_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
        rounds.append(r)
        if r["verdict"] not in FIRING_VERDICTS:
            break                      # a quiet frame needs no confirmation
        if n + 1 < confirm:
            time.sleep(interval)

    result, fired = combine_rounds(rounds, confirm, interval)
    if active_thresholds:
        result["thresholds"] = active_thresholds
    if log_path:
        _append_log(log_path, result)
    print(json.dumps(result))
    # exit 0 only on likely aurora (confirmed, when --confirm > 1)
    return 0 if fired else 1

if __name__ == "__main__":
    sys.exit(main())
