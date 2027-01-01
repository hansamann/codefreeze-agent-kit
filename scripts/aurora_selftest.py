#!/usr/bin/env python3
"""aurora_selftest.py — does the aurora heuristic still say the right thing?

Runs aurora_capture.analyze() over two kinds of frames:

  1. Synthetic skies generated here, with known ground truth (dark sky, faint
     arc, bright aurora, moonlit cloud, lamp glow). These are regression
     guards: they prove the scoring logic and thresholds behave, and they
     survive offline.
  2. Real photographs, read from a directory, if you pass one. Ground truth
     comes from the filename prefix: aurora-*, dark-*, toobright-*.
     Synthetic frames can only prove the code does what the thresholds say —
     only real sky proves the thresholds are right.

Usage:
    python3 scripts/aurora_selftest.py                    # synthetic only
    python3 scripts/aurora_selftest.py --dir ~/aurora-test/frames
    python3 scripts/aurora_selftest.py --dir FRAMES --strict   # fail on miss

Exit 0 when every frame gets an expected verdict, 1 otherwise.
"""
import argparse
import importlib.util
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
AC_PATH = HERE / "aurora_capture.py"


def load_capture():
    spec = importlib.util.spec_from_file_location("aurora_capture", AC_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def write_ppm(path, w, h, pixel):
    """Binary PPM. No Pillow, no numpy — one function, zero deps."""
    rows = bytearray()
    for y in range(h):
        for x in range(w):
            rows.extend(pixel(x, y))
    Path(path).write_bytes(b"P6\n%d %d\n255\n" % (w, h) + bytes(rows))


def to_jpg(ppm, jpg):
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(ppm), str(jpg)],
                   check=True, capture_output=True, timeout=60)


def synth_frames(outdir):
    """(name, expected verdict, pixel fn). Sky sits in the top 2/3 of frame."""
    w, h = 320, 240
    sky_h = int(h * 0.66)

    def flat(r, g, b):
        return lambda x, y: (r, g, b)

    def arc(r, g, b, band=0.35):
        # horizontal band across the sky = a plausible arc
        def px(x, y):
            return (r, g, b) if y < sky_h * band else (0, 0, 0)
        return px

    def gradient(c0, c1):
        def px(x, y):
            t = y / max(sky_h - 1, 1)
            return tuple(int(c0[i] + (c1[i] - c0[i]) * min(t, 1)) for i in range(3))
        return px

    def noise(r, g, b, seed=1):
        # deterministic pseudo-noise so the test is reproducible
        state = seed
        def px(x, y):
            nonlocal state
            state = (1103515245 * state + 12345) & 0x7FFFFFFF
            j = (state >> 16) % 9 - 4
            return (max(0, min(255, r + j)), max(0, min(255, g + j)),
                    max(0, min(255, b + j)))
        return px

    return [
        # name, expected verdicts, pixel function, note
        ("synth-clear-dark-sky", {"dark"}, flat(2, 3, 5),
         "no aurora, no moon"),
        ("synth-faint-green-arc", {"dark_green"}, arc(6, 12, 7),
         "faint arc: below BRIGHT_MIN, green-dominant"),
        ("synth-modest-aurora", {"aurora"}, gradient((8, 40, 14), (2, 8, 4)),
         "clear green aurora over dark sky"),
        ("synth-strong-aurora", {"aurora"}, flat(20, 120, 40),
         "bright display"),
        ("synth-moonlit-cloud", {"too_bright"}, flat(120, 125, 130),
         "gray cloud bank above MOONLIT_MAX"),
        ("synth-snow-lit-sky", {"too_bright"}, flat(90, 92, 100),
         "snow + light pollution"),
        ("synth-lamp-glow", {"too_bright"}, gradient((180, 170, 120), (10, 10, 12)),
         "warm sodium glow on clouds: bright but NOT green"),
        ("synth-sensor-noise", {"dark"}, noise(3, 4, 4),
         "amplified noise floor"),
    ]


def real_frames(directory):
    """Ground truth from the filename prefix:
    aurora-*    must fire (aurora or dark_green)
    noaurora-*  must stay quiet (dark or too_bright)
    dark-* / toobright-*  assert one specific quiet verdict
    anything else is measured but not scored.
    """
    out = []
    for p in sorted(Path(directory).expanduser().iterdir()):
        if p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
            continue
        name = p.name.lower()
        if name.startswith("aurora"):
            exp = {"aurora", "dark_green"}
        elif name.startswith("noaurora"):
            exp = {"dark", "too_bright"}
        elif name.startswith("dark"):
            exp = {"dark"}
        elif name.startswith(("toobright", "bright")):
            exp = {"too_bright"}
        else:
            exp = None
        out.append((str(p), exp))
    return out


def confirmation_checks(ac):
    """Pure-logic checks for the two-frame confirmation (no camera involved).

    The confirmation is what stops one odd frame — a lamp flare, a headlight,
    sensor noise — from reaching tier 2, so it gets its own regression guard
    rather than riding on the frame suite.
    """
    def frame(verdict, chroma=30, image="f.jpg"):
        return {"verdict": verdict, "chroma": chroma, "image": image}

    cases = [
        # (name, rounds, confirm, expect_fired, expect_verdict)
        ("single quiet frame", [frame("dark")], 1, False, "dark"),
        ("single firing frame", [frame("aurora")], 1, True, "aurora"),
        ("two frames agree (aurora)", [frame("aurora"), frame("aurora")], 2, True, "aurora"),
        ("two frames agree (faint)", [frame("dark_green"), frame("dark_green")], 2, True, "dark_green"),
        ("one frame only, second quiet", [frame("aurora"), frame("dark")], 2, False, "unconfirmed"),
        ("lamp flare then dark", [frame("dark_green"), frame("too_bright")], 2, False, "unconfirmed"),
        ("still quiet on first frame", [frame("dark")], 2, False, "dark"),
    ]
    out = []
    for name, rounds, confirm, want_fired, want_verdict in cases:
        result, fired = ac.combine_rounds(rounds, confirm, 8)
        ok = (fired == want_fired and result["verdict"] == want_verdict)
        # a single-frame run must not grow a "confirm" block: old schema
        if confirm == 1 and "confirm" in result:
            ok = False
        out.append((name, ok, f"fired={fired} verdict={result['verdict']}"))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", help="directory of real frames, prefixed aurora-/dark-/toobright-")
    ap.add_argument("--show", action="store_true", help="keep the generated frames and print the path")
    args = ap.parse_args()

    ac = load_capture()
    tmp = Path(tempfile.mkdtemp(prefix="aurora_selftest_"))
    cases = []

    try:
        for name, expected, px, note in synth_frames(tmp):
            ppm = tmp / (name + ".ppm")
            jpg = tmp / (name + ".jpg")
            # sky in the top 2/3; the bottom third is always ground
            write_ppm(ppm, 320, 240, lambda x, y, f=px: f(x, y) if y < int(240 * 0.66) else (4, 4, 4))
            to_jpg(ppm, jpg)
            ppm.unlink()
            cases.append((str(jpg), expected, note))

        if args.dir:
            for path, expected in real_frames(args.dir):
                cases.append((path, expected, "real photograph"))

        fails = 0
        print(f"{'frame':38} {'lum50':>6} {'chroma':>7}  {'verdict':<11} {'expected':<12} result")
        print("-" * 92)
        for path, expected, note in cases:
            r = ac.analyze(path)
            verdict = r["verdict"]
            if expected is None:
                ok = "no ground truth"
            else:
                ok = "PASS" if verdict in expected else "FAIL"
                if verdict not in expected:
                    fails += 1
            name = Path(path).name[:37]
            exp = "/".join(sorted(expected)) if expected else "-"
            print(f"{name:38} {r['lum_p50']:>6.1f} {r['chroma']:>7}  "
                  f"{verdict:<11} {exp:<12} {ok}")

        print("-" * 92)

        conf = confirmation_checks(ac)
        conf_fails = sum(0 if ok else 1 for _n, ok, _d in conf)
        print("two-frame confirmation (--confirm N, logic only):")
        for name, ok, detail in conf:
            print(f"  {name:34} {'PASS' if ok else 'FAIL':<5} {detail}")
        print("-" * 92)

        fails += conf_fails
        total = len(cases) + len(conf)
        print(f"{total - fails}/{total} as expected"
              + (f" — {fails} MISMATCH" if fails else ""))
        if args.show:
            print(f"frames kept in {tmp}")
        return 1 if fails else 0
    finally:
        if not args.show:
            shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
