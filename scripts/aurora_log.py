#!/usr/bin/env python3
"""aurora_log.py — read the dry-run log and say what the detector saw.

aurora_capture.py --log FILE appends one JSON line per run. This turns that
file into the two things threshold work needs: a per-night verdict tally and
the frames that came closest to firing (the ones worth tuning against).

Usage:
    python3 scripts/aurora_log.py                       # ~/aurora-dev/dryrun.jsonl
    python3 scripts/aurora_log.py --log FILE
    python3 scripts/aurora_log.py --near                # only near-miss frames
Exit 0 always: this is a report, not a gate.
"""
import argparse
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

FIRING = ("aurora", "dark_green")


def rows(path):
    out = []
    p = Path(path).expanduser()
    if not p.exists():
        return out
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        r["_night"] = (r.get("captured_at") or r.get("analyzed_at") or "")[:10]
        out.append(r)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--log", default="~/aurora-dev/dryrun.jsonl")
    ap.add_argument("--near", action="store_true",
                    help="list only frames within 10 chroma of firing")
    ap.add_argument("--chroma-near", type=int, default=10)
    args = ap.parse_args()

    rs = rows(args.log)
    if not rs:
        print(f"no rows in {Path(args.log).expanduser()} — has the dry run fired yet?")
        return 0

    by_night = defaultdict(list)
    for r in rs:
        by_night[r["_night"]].append(r)

    print(f"{Path(args.log).expanduser()} — {len(rs)} runs over {len(by_night)} date(s)\n")
    print(f"{'night':12} {'runs':>5} {'fired':>6}  verdicts")
    for night in sorted(by_night):
        night_rows = by_night[night]
        tally = Counter(r.get("verdict", "error") for r in night_rows)
        fired = sum(v for k, v in tally.items() if k in FIRING)
        summary = ", ".join(f"{k}:{v}" for k, v in tally.most_common())
        print(f"{night:12} {len(night_rows):>5} {fired:>6}  {summary}")

    vals = [r for r in rs if "chroma" in r]
    if vals:
        chroma = sorted(r["chroma"] for r in vals)
        lum = sorted(r["lum_p50"] for r in vals if "lum_p50" in r)
        print(f"\nchroma: min {chroma[0]}  p50 {chroma[len(chroma) // 2]}  max {chroma[-1]}")
        if lum:
            print(f"lum_p50: min {lum[0]}  p50 {lum[len(lum) // 2]}  max {lum[-1]}")

    near = [r for r in vals if r["chroma"] >= (25 - args.chroma_near)]
    if args.near:
        print(f"\nwithin {args.chroma_near} chroma of CHROMA_STRONG=25 ({len(near)} frames):")
        for r in sorted(near, key=lambda r: -r["chroma"]):
            print(f"  {r.get('captured_at', '?'):26} chroma {r['chroma']:>4} "
                  f"lum50 {r.get('lum_p50', '?'):>6}  {r.get('verdict')}  {r.get('image', '')}")

    fired = [r for r in vals if r.get("verdict") in FIRING]
    if fired:
        print(f"\n{len(fired)} frame(s) would have alerted (tier 1 only — tier 2 "
              f"vision still gets the last word):")
        for r in fired[-5:]:
            print(f"  {r.get('captured_at', '?'):26} chroma {r['chroma']:>4} "
                  f"lum50 {r.get('lum_p50', '?'):>6}  {r.get('verdict')}  {r.get('image', '')}")
    else:
        print("\nno frame would have alerted — the room stayed quiet by detection, "
              "not by silence.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
