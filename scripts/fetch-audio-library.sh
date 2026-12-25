#!/usr/bin/env bash
set -euo pipefail

# Fetches only the offline CC0/CC-BY audio files (248 MB, 890 recordings)
# from upstream doorlessai/stickman-video-director via sparse checkout.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="$ROOT/assets/b-audio-library/audio"
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT

echo "-> Sparse-cloning audio library from doorlessai/stickman-video-director..."
git clone --depth 1 --filter=blob:none --sparse \
  https://github.com/doorlessai/stickman-video-director.git "$TMP/svd"
git -C "$TMP/svd" sparse-checkout set --no-cone \
  /skills/directing-stickman-videos/assets/b-audio-library/audio/

mkdir -p "$TARGET"
cp -R "$TMP/svd/skills/directing-stickman-videos/assets/b-audio-library/audio/"* "$TARGET/"

echo "✓ Audio library installed at: $TARGET"
echo "  (Note: music & some SFX are CC-BY-3.0/4.0; keep exported CREDITS.md when publishing.)"
