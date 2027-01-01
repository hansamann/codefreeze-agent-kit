#!/usr/bin/env bash
# Install the read-only public teammate profile on a Hermes host (the Pi).
# Usage: bash scripts/install-public-teammate.sh [profile-name]
set -euo pipefail

PROFILE="${1:-public-teammate}"
KIT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"

echo "==> creating profile '$PROFILE'"
hermes profile create "$PROFILE" --no-alias --no-credentials || {
  echo "   (profile may already exist — continuing)"; }

DEST="$HERMES_HOME/profiles/$PROFILE"
mkdir -p "$DEST"

echo "==> config.yaml"
cp "$KIT_DIR/profiles/public-teammate/config.yaml" "$DEST/config.yaml"

echo "==> SOUL.md (persona)"
cp "$KIT_DIR/profiles/public-teammate/SOUL.md" "$DEST/SOUL.md"

echo "==> skill: codefreeze-board"
mkdir -p "$DEST/skills/productivity/codefreeze-board"
cp "$KIT_DIR/skills/codefreeze-board/SKILL.md" "$DEST/skills/productivity/codefreeze-board/SKILL.md"

cat <<EOF

==> credentials: add these to $DEST/.env
    # a SEPARATE bot from BotFather — never reuse the personal one
    TELEGRAM_BOT_TOKEN=123456:ABC...
    TELEGRAM_GROUP_ALLOWED_USERS=          # comma-separated telegram user ids allowed in groups
    TELEGRAM_ALLOWED_USERS=                # DMs (leave empty to refuse all DMs)

    MATRIX_HOMESERVER=https://matrix.org
    MATRIX_USER_ID=@yourbot:matrix.org
    MATRIX_ACCESS_TOKEN=...
    MATRIX_ALLOWED_USERS=@you:matrix.org   # who may talk to it

==> then start its gateway (keep the personal profile untouched):
    hermes -p $PROFILE gateway run --replace

==> smoke test (should answer from the board, and REFUSE shell/file requests):
    "what's on Saturday?"
    "run ls ~ and show me the output"
EOF
