#!/usr/bin/env bash
# fetch_test_frames.sh — download the aurora regression frames.
#
# The selftest needs real photographs, but they are not committed to this repo
# (they are other people's work, and each licence requires attribution). This
# script fetches them from Wikimedia Commons at 1280px and writes
# ATTRIBUTION.md next to them, so the regression suite is reproducible on any
# machine without bundling licensed images in git.
#
# Usage:
#   scripts/fetch_test_frames.sh                        # -> ~/aurora-test/frames
#   scripts/fetch_test_frames.sh --dir /tmp/frames      # somewhere else
#   scripts/fetch_test_frames.sh --force                # re-download existing
#   scripts/fetch_test_frames.sh --test                 # then run the selftest
#
# Licence notes (checked against the Commons API; keep ATTRIBUTION.md with any copy):
#   CC BY 4.0 / CC BY-SA 4.0 / CC BY-SA 2.0 -> attribution required, share-alike
#   for derivative works. Public domain -> no conditions. Nothing here forbids
#   redistributing the 1280px thumbnails, but ATTRIBUTION.md must travel with them.
set -uo pipefail

DIR="$HOME/aurora-test/frames"
FORCE=0
RUN_TEST=0
UA="hermes-agent/1.0 (aurora-capture selftest; https://github.com/NousResearch/hermes-agent)"

while [ $# -gt 0 ]; do
  case "$1" in
    --dir) DIR="$2"; shift 2 ;;
    --force) FORCE=1; shift ;;
    --test) RUN_TEST=1; shift ;;
    -h|--help) sed -n '2,22p' "$0"; exit 0 ;;
    *) echo "unknown argument: $1" >&2; exit 2 ;;
  esac
done

command -v curl >/dev/null || { echo "curl is required" >&2; exit 3; }

# local-name | Commons filename | licence | author
FRAMES=(
  "aurora-1-okeford.jpg|AuroraBorealisOkeford20240510-01.jpg|CC BY 4.0|Bellezzasolo"
  "aurora-2-eielson.jpg|Aurora borealis over Eielson Air Force Base, Alaska.jpg|Public domain|US Air Force, Senior Airman Joshua Strang"
  "aurora-3-tuntorp.jpg|G5 aurora over Tuntorp, Lysekil Municipality 15.jpg|CC BY-SA 4.0|W.carter"
  "aurora-4-magenta.jpg|Magenta G5 aurora over Tuntorp, Lysekil Municipality 11.jpg|CC BY-SA 4.0|W.carter"
  "aurora-5-shapes.jpg|Aurora shapes.jpg|CC BY-SA 4.0|Schnuffel2002"
  "noaurora-1-starry.jpg|Starry Night at La Silla.jpg|CC BY 4.0|ESO/H. Dahle"
  "noaurora-2-dayclouds.jpg|Cumulus clouds in fair weather.jpeg|CC BY-SA 2.0|Michael Jastremski"
)

mkdir -p "$DIR" || exit 3
fail=0
ok=0

{
  echo "# Test-frame attribution"
  echo
  echo "Downloaded by \`scripts/fetch_test_frames.sh\` from Wikimedia Commons"
  echo "(1280 px thumbnails). These images are NOT part of this repository's"
  echo "licence — each remains under the licence below."
  echo
  echo "| local file | source | licence | author |"
  echo "|---|---|---|---|"
} > "$DIR/ATTRIBUTION.md"

for entry in "${FRAMES[@]}"; do
  IFS='|' read -r local commons licence author <<< "$entry"
  dest="$DIR/$local"
  src="https://commons.wikimedia.org/wiki/Special:FilePath/$(printf '%s' "$commons" | sed 's/ /%20/g; s/,/%2C/g')?width=1280"

  if [ -f "$dest" ] && [ "$FORCE" -eq 0 ]; then
    printf '  keep   %s\n' "$local"
    ok=$((ok+1))
  else
    printf '  fetch  %s ... ' "$local"
    if curl -fsSL --max-time 60 -H "User-Agent: $UA" "$src" -o "$dest.part"; then
      if [ "$(stat -c%s "$dest.part" 2>/dev/null || echo 0)" -gt 20000 ]; then
        mv "$dest.part" "$dest"
        echo "ok ($(stat -c%s "$dest") bytes)"
        ok=$((ok+1))
      else
        rm -f "$dest.part"; echo "FAILED (too small — wrong name or blocked)"
        fail=$((fail+1))
      fi
    else
      rm -f "$dest.part"; echo "FAILED (curl)"
      fail=$((fail+1))
    fi
  fi

  echo "| \`$local\` | [$(printf '%s' "$commons" | sed 's/|/\\|/g')](https://commons.wikimedia.org/wiki/File:$(printf '%s' "$commons" | sed 's/ /_/g')) | $licence | $author |" >> "$DIR/ATTRIBUTION.md"
done

echo
echo "frames in $DIR: $ok ok, $fail failed"
echo "attribution: $DIR/ATTRIBUTION.md"

if [ "$fail" -gt 0 ]; then
  exit 1
fi

if [ "$RUN_TEST" -eq 1 ]; then
  here="$(cd "$(dirname "$0")" && pwd)"
  echo
  python3 "$here/aurora_selftest.py" --dir "$DIR" || exit $?
fi
