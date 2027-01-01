#!/usr/bin/env python3
"""csi_preflight.py — run the CSI changeover checklist as far as a machine can.

Companion to the "Switching to the Pi camera (CSI)" section of
scripts/aurora-watch.md. It automates the four checks that do not need a human
standing at the window, then prints the remaining manual steps.

    1. Is the module really there?  `rpicam-still --list-cameras` must print a
       numbered camera row. With nothing attached it prints
       "No cameras available!" and STILL EXITS 0, so the exit code is worthless
       and the row regex is the actual gate.
    2. Which branch will aurora_capture take?  It must be "csi". If this says
       "usb" the module is not being seen and the USB webcam is quietly still
       doing the work.
    3. Does a CSI capture land, and does the sensor deliver signal?  A capture
       that is 0 bytes, unreadably dark, or 100% flat means the ribbon cable or
       the lens cap is the problem, not the thresholds.
    4. How much of the frame is sky at the current SKY_FRACTION?  A new lens is
       a new field of view, so 0.66 has to be re-justified against the new
       framing instead of inherited.

Exit 0 when steps 1-3 pass. Nothing here alerts, posts or edits anything.

    python3 scripts/csi_preflight.py              # against the real module
    python3 scripts/csi_preflight.py --simulate   # no hardware: a stub
                                                  # rpicam-still proves the code
                                                  # path end to end
"""
import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

KIT = Path(__file__).resolve().parent
sys.path.insert(0, str(KIT))
spec = importlib.util.spec_from_file_location("aurora_capture", KIT / "aurora_capture.py")
ac = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ac)

FFMPEG = shutil.which("ffmpeg") or "ffmpeg"
OK, BAD, WARN = "PASS", "FAIL", "WARN"
results = []


def step(number, title):
    print(f"\n── step {number}: {title}")


def record(status, line):
    results.append(status)
    print(f"   [{status}] {line}")
    return status


def measure(path):
    """(mean luma, tile min..max, spread) for a JPEG — via ffmpeg, no Pillow."""
    def raw(vf, w, h):
        out = subprocess.run([FFMPEG, "-v", "error", "-i", str(path), "-vf", vf,
                              "-f", "rawvideo", "-pix_fmt", "gray", "-"],
                             capture_output=True).stdout
        return out, w * h
    mean_raw, n = raw("scale=1:1", 1, 1)
    tiles, m = raw("scale=32:18", 32, 18)
    if not mean_raw or not tiles:
        return None
    mean = mean_raw[0]
    lo, hi = min(tiles[:m]), max(tiles[:m])
    return mean, lo, hi, hi - lo


def sky_fraction(path):
    """% of the frame that reads as sky, and the same figure for the top crop."""
    raw = subprocess.run([FFMPEG, "-v", "error", "-i", str(path),
                          "-vf", "scale=320:180", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    px = [(raw[i * 3], raw[i * 3 + 1], raw[i * 3 + 2]) for i in range(len(raw) // 3)]
    if not px:
        return None
    sky = [p[2] > p[0] + 15 and p[2] > 90 for p in px]
    whole = 100.0 * sum(sky) / len(sky)
    crop_rows = int(180 * ac.SKY_FRACTION)
    crop = sky[:crop_rows * 320]
    return whole, (100.0 * sum(crop) / len(crop) if crop else 0.0)


def stub_tool(tmpdir):
    """A fake rpicam-still: answers --list-cameras, writes a JPEG to -o."""
    tool = Path(tmpdir) / "rpicam-still"
    tool.write_text(f"""#!/usr/bin/env bash
# Stub module for rehearsing the CSI path with no hardware attached.
for a in "$@"; do
  if [ "$a" = "--list-cameras" ]; then
    echo "0 : imx477 [4056x3040] (stub module)"
    exit 0
  fi
done
out=""
prev=""
for a in "$@"; do
  [ "$prev" = "-o" ] && out="$a"
  prev="$a"
done
[ -n "$out" ] || {{ echo "stub: no -o path" >&2; exit 1; }}
exec {FFMPEG} -hide_banner -loglevel error -f lavfi \\
  -i "color=c=0x020408:s={ac.WIDTH}x{ac.HEIGHT}" \\
  -vf "drawbox=x=100:y=200:w=1000:h=120:color=0x22ff55@0.6:t=fill" \\
  -frames:v 1 -y "$out"
""")
    tool.chmod(0o755)
    return tool


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--simulate", action="store_true",
                    help="no hardware: put a stub rpicam-still on PATH and rehearse")
    ap.add_argument("--frame", help="skip capture and check this existing frame instead")
    args = ap.parse_args()

    tmp = tempfile.mkdtemp(prefix="csi_preflight_")
    if args.simulate:
        stub_tool(tmp)
        os.environ["PATH"] = tmp + os.pathsep + os.environ["PATH"]
        print(f"SIMULATED RUN — stub rpicam-still on PATH: {tmp}/rpicam-still")
        print("(a PASS below proves the code path, not the hardware)")

    print(f"kit        {KIT}")
    print(f"constants  SKY_FRACTION={ac.SKY_FRACTION} WIDTH={ac.WIDTH} HEIGHT={ac.HEIGHT} "
          f"CSI_SHUTTER_US={ac.CSI_SHUTTER_US} CSI_GAIN={ac.CSI_GAIN}")

    # ---- 1. is a module really visible?
    step(1, "module visible?")
    tool = next((t for t in ("rpicam-still", "libcamera-still") if shutil.which(t)), None)
    if not tool:
        record(BAD, "neither rpicam-still nor libcamera-still is installed — "
                    "install the Pi camera stack (libcamera-apps / rpicam-apps) first")
    else:
        out = subprocess.run([tool, "--list-cameras"], capture_output=True, text=True)
        rows = [ln.strip() for ln in (out.stdout or "").splitlines()
                if re.match(r"^\s*\d+\s*:", ln)]
        print(f"   {tool} --list-cameras → exit {out.returncode}, "
              f"{len(rows)} numbered row(s)")
        for r in rows:
            print(f"      {r}")
        if rows:
            record(OK, f"module present: {rows[0]}")
        else:
            record(BAD, "no numbered camera row — 'No cameras available!' still exits 0, "
                        "so this is the real check: the ribbon cable is not seated right, "
                        "or the module is not enabled in config.txt")

    # ---- 2. which branch will the watcher take?
    step(2, "which capture branch would the watcher use?")
    kind, dev = ac.detect_camera()
    if kind == "csi":
        record(OK, f'aurora_capture would take "csi" via {dev}')
    elif kind == "usb":
        record(BAD, f'aurora_capture would take "usb" ({dev}) — the module is not being '
                    f"seen, so the switch has NOT happened")
    else:
        record(BAD, "no camera detected at all")

    # ---- 3. does a capture land and carry signal?
    step(3, "capture + signal")
    frame = args.frame
    if not frame:
        frame = str(Path(tmp) / "csi_test.jpg")
        if kind != "csi" and not args.simulate:
            record(WARN, "skipping the CSI capture (step 2 did not select csi)")
        else:
            try:
                ac.capture_csi(dev, frame)
            except Exception as e:                       # noqa: BLE001
                record(BAD, f"CSI capture raised: {e}")
                frame = None
    if frame and Path(frame).exists():
        size = Path(frame).stat().st_size
        m = measure(frame)
        # Floor is 2 KB, not 20: this checks for an empty or truncated write, not
        # for sensor detail — a synthetic flat frame is legitimately tiny, while a
        # real 1280x720 sensor frame with noise lands far above it.
        if size < 2000:
            record(BAD, f"frame is only {size} bytes → {frame}")
        elif not m:
            record(BAD, "frame could not be measured (ffmpeg read it as empty)")
        else:
            mean, lo, hi, spread = m
            verdict = "dark/blank" if mean < 8 or spread < 6 else "signal present"
            record(OK if verdict == "signal present" else WARN,
                   f"{Path(frame).name}: {size} bytes, mean luma {mean}/255, "
                   f"tiles {lo}..{hi} (spread {spread}) → {verdict}")

        # ---- 4. framing: is SKY_FRACTION still justified?
        step(4, f"framing vs SKY_FRACTION={ac.SKY_FRACTION}")
        sf = sky_fraction(frame)
        scoring = ac.analyze(frame)
        if sf:
            whole, in_crop = sf
            verdict = "reasonable" if in_crop > 60 else "the crop is mostly not sky"
            if args.simulate:
                record(OK, f"sky is {whole:.1f}% of the frame and {in_crop:.1f}% of the scored "
                           f"crop (stub frame — not a real sky; a real run is what judges this)")
            else:
                record(OK if in_crop > 60 else WARN,
                       f"sky is {whole:.1f}% of the frame and {in_crop:.1f}% of the scored crop "
                       f"→ {verdict}")
        record(OK, f"scorer says: verdict={scoring['verdict']} chroma={scoring['chroma']} "
                   f"(green_p95={scoring['green_p95']}, magenta_p95={scoring['magenta_p95']}), "
                   f"lum_p50={scoring['lum_p50']}")

    if args.simulate:
        step("4b", "end-to-end rehearsal with the stub on PATH")
        out = str(Path(tmp) / "e2e.jpg")
        p = subprocess.run([sys.executable, str(KIT / "aurora_capture.py"), "--out", out],
                           capture_output=True, text=True)
        line = (p.stdout or "").strip().splitlines()[-1] if p.stdout.strip() else "(no output)"
        import json as _json
        try:
            j = _json.loads(line)
            good = p.returncode == 0 and j.get("camera") == "csi" and j.get("verdict") in ac.FIRING_VERDICTS
            record(OK if good else BAD,
                   f"stub frame → camera={j.get('camera')} verdict={j.get('verdict')} "
                   f"chroma={j.get('chroma')} exit={p.returncode} (want csi + firing verdict + 0)")
        except Exception:                                # noqa: BLE001
            record(BAD, f"aurora_capture.py with the stub produced unparseable output: {line}")

    # ---- 5. what a human still has to do
    print("\n── remaining manual steps (scripts/aurora-watch.md)")
    for n, line in enumerate([
        "re-aim the camera: new lens, new field of view — check the sky actually fills the top",
        "run one dry-run night on the new sensor (the watcher stays PAUSED)",
        "python3 scripts/aurora_log.py --near",
        "python3 scripts/aurora_tune.py --report ~/aurora-dev/tune.md   # re-derive the four constants",
        "python3 scripts/aurora_selftest.py                             # must stay 15/15",
        "promote a labelled frame (aurora-* / noaurora-*) from the new camera into ~/aurora-test/frames",
        "only then resume the room-facing watcher",
    ], 1):
        print(f"   {n}. {line}")

    failed = results.count(BAD)
    print(f"\n{results.count(OK)} pass, {results.count(WARN)} warn, {failed} fail")
    if args.simulate:
        print("simulated: hardware steps still unproven until the cable is in")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
