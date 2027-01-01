#!/usr/bin/env python3
"""aurora_tune.py — choose the aurora thresholds from data, offline.

Tier-1 scoring in aurora_capture.py is four constants:

    CHROMA_STRONG   p95 colour excess that means "aurora is here"
    CHROMA_WEAK     faint colour worth a vision second look
    BRIGHT_MIN      median luminance below this is an unlit frame
    MOONLIT_MAX     above this the sky is moonlit cloud / light pollution

The verdict only ever depends on (lum_p50, chroma), so those two numbers are
cached once per frame and every candidate threshold set is evaluated in pure
Python — no ffmpeg per combination, no camera, no alerts, no room posts.

Frame set: the synthetic skies from aurora_selftest.py (known ground truth,
offline) plus any real photographs in --frames whose names carry the same
prefixes (aurora-* must fire, noaurora-* must stay quiet).

Usage:
    python3 scripts/aurora_tune.py                       # synth + ~/aurora-test/frames
    python3 scripts/aurora_tune.py --frames DIR
    python3 scripts/aurora_tune.py --no-synth --frames DIR
    python3 scripts/aurora_tune.py --report ~/aurora-dev/tune.md
    python3 scripts/aurora_tune.py --set "20,5,6.0,60"   # score one explicit set

Exit 0 when the shipped defaults pass every labeled frame, 1 otherwise.
"""
import argparse
import importlib.util
import json
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def verdict_for(lum_p50, chroma, strong, weak, bright_min, moonlit_max):
    """The exact branch table of aurora_capture.analyze(), thresholds split out.

    Kept byte-for-byte equivalent on purpose: aurora_tune asserts the replica
    matches the real analyze() at the shipped defaults before sweeping, so a
    change to the scoring logic cannot silently desync the tuner.
    """
    if chroma >= strong:
        return "aurora" if lum_p50 >= bright_min else "dark_green"
    if chroma >= weak and lum_p50 < bright_min:
        return "dark_green"
    if lum_p50 > moonlit_max:
        return "too_bright"
    return "dark"


def collect_cases(ac, selftest, frames_dir, use_synth):
    """[(name, expected set|None, lum_p50, chroma, green_p95, magenta_p95)]."""
    cases = []
    tmp = Path(tempfile.mkdtemp(prefix="aurora_tune_"))
    try:
        if use_synth:
            for name, expected, px, _note in selftest.synth_frames(tmp):
                ppm = tmp / (name + ".ppm")
                jpg = tmp / (name + ".jpg")
                selftest.write_ppm(ppm, 320, 240,
                                   lambda x, y, f=px: f(x, y) if y < int(240 * 0.66) else (4, 4, 4))
                selftest.to_jpg(ppm, jpg)
                ppm.unlink()
                cases.append((name, expected, ac.analyze(str(jpg))))
        if frames_dir:
            d = Path(frames_dir).expanduser()
            for p in sorted(d.iterdir()) if d.is_dir() else []:
                if p.suffix.lower() not in (".jpg", ".jpeg", ".png"):
                    continue
                cases.append((p.name, ac.ground_truth(p.name), ac.analyze(str(p))))
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return cases


def score(cases, strong, weak, bright_min, moonlit_max):
    """(failures, false positives, false negatives, [failing names])."""
    fp = fn = 0
    failing = []
    for name, expected, m in cases:
        if expected is None:
            continue
        v = verdict_for(m["lum_p50"], m["chroma"], strong, weak, bright_min, moonlit_max)
        if v in expected:
            continue
        failing.append(f"{name}->{v}")
        fired = v in ("aurora", "dark_green")
        if fired:
            fp += 1      # a quiet sky alerted: this is the spam we are avoiding
        else:
            fn += 1      # a real display stayed silent: the miss that matters
    return fp + fn, fp, fn, failing


def margins(cases, ac):
    """How much room each frame has before its verdict flips."""
    rows = []
    for name, expected, m in cases:
        c, lum = m["chroma"], m["lum_p50"]
        if c >= ac.CHROMA_STRONG:
            detail = f"chroma {c} vs CHROMA_STRONG {ac.CHROMA_STRONG} (+{c - ac.CHROMA_STRONG})"
        elif c >= ac.CHROMA_WEAK:
            detail = f"chroma {c} vs CHROMA_WEAK {ac.CHROMA_WEAK} (+{c - ac.CHROMA_WEAK})"
        else:
            detail = f"chroma {c} vs CHROMA_WEAK {ac.CHROMA_WEAK} ({c - ac.CHROMA_WEAK})"
        if abs(lum - ac.BRIGHT_MIN) < 8 or abs(lum - ac.MOONLIT_MAX) < 12:
            detail += f" | lum {lum} near a brightness boundary"
        rows.append((name, m["verdict"], detail))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--frames", default="~/aurora-test/frames",
                    help="directory of real frames (default ~/aurora-test/frames)")
    ap.add_argument("--no-synth", action="store_true", help="real frames only")
    ap.add_argument("--set", help="score one explicit set: strong,weak,bright_min,moonlit_max")
    ap.add_argument("--top", type=int, default=10, help="rows to print from the sweep")
    ap.add_argument("--report", help="also write the report to this file")
    args = ap.parse_args()

    ac = load("aurora_capture", HERE / "aurora_capture.py")
    st = load("aurora_selftest", HERE / "aurora_selftest.py")

    cases = collect_cases(ac, st, args.frames, not args.no_synth)
    labeled = [c for c in cases if c[1] is not None]
    if not labeled:
        print("no labeled frames — nothing to tune against")
        return 2

    out = []

    def say(line=""):
        print(line)
        out.append(line)

    # Guard: the in-memory replica must agree with the shipped analyze().
    for name, expected, m in cases:
        real = m["verdict"]
        replica = verdict_for(m["lum_p50"], m["chroma"], ac.CHROMA_STRONG,
                              ac.CHROMA_WEAK, ac.BRIGHT_MIN, ac.MOONLIT_MAX)
        if real != replica:
            say(f"REPLICA MISMATCH on {name}: analyze()={real} tuner={replica}")
            return 3

    say(f"frames: {len(cases)} ({len(labeled)} labeled)")
    say(f"shipped defaults: CHROMA_STRONG={ac.CHROMA_STRONG} CHROMA_WEAK={ac.CHROMA_WEAK} "
        f"BRIGHT_MIN={ac.BRIGHT_MIN} MOONLIT_MAX={ac.MOONLIT_MAX}")
    say()

    base = (ac.CHROMA_STRONG, ac.CHROMA_WEAK, ac.BRIGHT_MIN, ac.MOONLIT_MAX)
    fails, fp, fn, failing = score(cases, *base)
    say(f"defaults score: {len(labeled) - fails}/{len(labeled)} correct  "
        f"(false alerts {fp}, misses {fn})")
    if failing:
        say("  failing: " + ", ".join(failing))
    say()

    say("per-frame headroom (how close each verdict is to flipping):")
    for name, verdict, detail in margins(cases, ac):
        say(f"  {name[:40]:42} {verdict:<11} {detail}")
    say()

    if args.set:
        strong, weak, bright_min, moonlit_max = (float(x) for x in args.set.split(","))
        fails, fp, fn, failing = score(cases, strong, weak, bright_min, moonlit_max)
        say(f"explicit set {args.set}: {len(labeled) - fails}/{len(labeled)} correct "
            f"(false alerts {fp}, misses {fn})")
        if failing:
            say("  failing: " + ", ".join(failing))

    # Sweep. Rank by failures first, then false alerts (spam), then how far the
    # set has moved from the shipped defaults (prefer the smallest change).
    results = []
    for strong in range(10, 50, 5):
        for weak in range(2, 22, 2):
            if weak >= strong:
                continue
            for bright in range(2, 16, 2):
                fails, fp, fn, failing = score(cases, strong, weak, bright, base[3])
                drift = (abs(strong - base[0]) / 5 + abs(weak - base[1]) / 2
                         + abs(bright - base[2]) / 2)
                results.append((fails, fp, fn, drift, strong, weak, bright, failing))
    results.sort(key=lambda r: (r[0], r[1], r[3]))

    say("sweep, best sets (CHROMA_STRONG/CHROMA_WEAK/BRIGHT_MIN, MOONLIT_MAX fixed):")
    say(f"  {'strong':>6} {'weak':>5} {'bright':>7} {'correct':>8} {'false':>6} {'misses':>7}  failing")
    for fails, fp, fn, _drift, strong, weak, bright, failing in results[:args.top]:
        say(f"  {strong:>6} {weak:>5} {bright:>7} {len(labeled) - fails:>5}/{len(labeled):<3}"
            f" {fp:>6} {fn:>7}  {', '.join(failing) if failing else '-'}")
    say()

    best = results[0]
    if best[0] == 0 and best[1] == 0:
        say(f"verdict: a set with zero false alerts and zero misses exists — "
            f"CHROMA_STRONG={best[4]} CHROMA_WEAK={best[5]} BRIGHT_MIN={best[6]}")
    else:
        say(f"verdict: no set reaches zero errors on this frame set; best is "
            f"CHROMA_STRONG={best[4]} CHROMA_WEAK={best[5]} BRIGHT_MIN={best[6]} "
            f"with {best[1]} false alerts / {best[2]} misses")
    say("thresholds only move what tier 1 flags — tier 2 (the vision check) still "
        "decides what reaches the room, so prefer the set with fewer misses when "
        "the false-alert counts tie.")

    if args.report:
        rp = Path(args.report).expanduser()
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text("\n".join(out) + "\n", encoding="utf-8")
        print(f"\nreport written to {rp}")

    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
