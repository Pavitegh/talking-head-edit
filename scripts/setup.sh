#!/bin/bash
# One-time setup check for talking-head-edit. Safe to rerun: it only installs what is missing
# and prints what it did. HyperFrames skills are NOT installed here (see SKILL.md step 0);
# its CLI needs no install, it runs through npx.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)"
ENV="$HOME/.instagram-analysis-env"     # shared with the instagram-analysis skill

say() { printf '%-14s %s\n' "$1" "$2"; }

command -v ffmpeg >/dev/null && say ffmpeg "ok ($(ffmpeg -version | head -1 | cut -d' ' -f3))" \
  || { say ffmpeg "MISSING -> brew install ffmpeg"; exit 1; }

NODE_MAJOR=$(node -v 2>/dev/null | sed 's/v\([0-9]*\).*/\1/')
[ "${NODE_MAJOR:-0}" -ge 22 ] && say node "ok ($(node -v))" \
  || say node "needs 22+ for HyperFrames -> brew install node"

if [ ! -x "$ENV/bin/python" ]; then
  python3 -m venv "$ENV"; say whisper-env "created $ENV"
fi
if ! "$ENV/bin/python" -c "import mlx_whisper" 2>/dev/null; then
  "$ENV/bin/pip" install -q -U mlx-whisper; say mlx-whisper "installed"
else
  say mlx-whisper "ok"
fi
ls "$HOME/.cache/huggingface/hub" 2>/dev/null | grep -q whisper-large-v3-turbo \
  && say whisper-model "ok (cached)" \
  || say whisper-model "downloads ~1.6 GB on first transcription"

BIN="$HERE/bin/person_matte"
if [ ! -x "$BIN" ] || [ "$HERE/person_matte.swift" -nt "$BIN" ]; then
  mkdir -p "$HERE/bin"
  swiftc -O "$HERE/person_matte.swift" -o "$BIN" 2>/dev/null
  say person_matte "compiled"
else
  say person_matte "ok"
fi

SDR="$HERE/bin/to_sdr"
if [ ! -x "$SDR" ] || [ "$HERE/to_sdr.swift" -nt "$SDR" ]; then
  mkdir -p "$HERE/bin"
  swiftc -O "$HERE/to_sdr.swift" -o "$SDR" 2>/dev/null
  say to_sdr "compiled"
else
  say to_sdr "ok"
fi

if [ -f "$HOME/.claude/skills/hyperframes-core/SKILL.md" ]; then
  say hyperframes "ok (skills installed, CLI $(cd /tmp && npx -y hyperframes --version 2>/dev/null | tail -1))"
else
  say hyperframes "skills not installed -> see SKILL.md step 0"
fi
