#!/bin/bash
# One-time setup and health check for talking-head-edit. Safe to rerun: it only installs
# what is missing and prints one line per item.
#
#   bash setup.sh                 # required pieces
#   bash setup.sh --with-denoise  # also the optional DeepFilterNet noise remover
#
# Installs into ~/.talking-head-edit (override with TALKING_HEAD_EDIT_HOME):
#   venv/     Python with mlx-whisper, numpy, onnxruntime
#   models/   rvm_mobilenetv3_fp32.onnx (Robust Video Matting, GPL-3.0, from its GitHub release)
#   bin/      person_matte, to_sdr (compiled here from the .swift files), deep-filter (optional)
# HyperFrames is only checked, never installed here (see SKILL.md step 0).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOOLS="${TALKING_HEAD_EDIT_HOME:-$HOME/.talking-head-edit}"
mkdir -p "$TOOLS/bin" "$TOOLS/models"
say() { printf '%-14s %s\n' "$1" "$2"; }

RVM_URL="https://github.com/PeterL1n/RobustVideoMatting/releases/download/v1.0.0/rvm_mobilenetv3_fp32.onnx"
RVM_SHA="88d4531297118f595bf2fd60f6f566aec2e559393802d1f436c380f0cbbd2828"
DF_URL="https://github.com/Rikorose/DeepFilterNet/releases/download/v0.5.6/deep-filter-0.5.6-aarch64-apple-darwin"
DF_SHA="4601e7f4e4c03e59a4c5b5000216ef3add3e808799cfccd95e14e83ea4611081"

fetch() {  # url sha256 destination
  local tmp="$3.part"
  curl -fsSL -o "$tmp" "$1"
  if [ "$(shasum -a 256 "$tmp" | cut -d' ' -f1)" != "$2" ]; then
    rm -f "$tmp"; say "$(basename "$3")" "CHECKSUM MISMATCH, not installed"; return 1
  fi
  mv "$tmp" "$3"
}

if [ "$(uname -s)" != "Darwin" ] || [ "$(uname -m)" != "arm64" ]; then
  say platform "$(uname -s) $(uname -m): this skill needs macOS on Apple Silicon"; exit 1
fi
say platform "macOS $(sw_vers -productVersion) arm64"

command -v ffmpeg >/dev/null || { say ffmpeg "MISSING -> brew install ffmpeg"; exit 1; }
ffmpeg -hide_banner -encoders 2>/dev/null | grep -q libvpx-vp9 \
  && say ffmpeg "ok ($(ffmpeg -version | head -1 | cut -d' ' -f3))" \
  || say ffmpeg "no libvpx-vp9 encoder: the transparent cut-out needs it -> brew reinstall ffmpeg"

NODE_MAJOR=$(node -v 2>/dev/null | sed 's/v\([0-9]*\).*/\1/' || true)
[ "${NODE_MAJOR:-0}" -ge 22 ] && say node "ok ($(node -v))" || say node "needs 22+ for HyperFrames -> brew install node"

command -v swiftc >/dev/null || { say swiftc "MISSING -> xcode-select --install"; exit 1; }

# Python venv
if [ ! -x "$TOOLS/venv/bin/python" ]; then
  PYBASE=""
  for p in python3.13 python3.12 python3.14 python3.11 python3; do
    if command -v "$p" >/dev/null && "$p" -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
      PYBASE="$p"; break
    fi
  done
  [ -n "$PYBASE" ] || { say python "need Python 3.10+ -> brew install python"; exit 1; }
  "$PYBASE" -m venv "$TOOLS/venv"
  say venv "created with $("$PYBASE" --version)"
fi
PY="$TOOLS/venv/bin/python"
if ! "$PY" -c "import mlx_whisper, numpy, onnxruntime" 2>/dev/null; then
  "$PY" -m pip install -q -U pip mlx-whisper numpy onnxruntime
  say packages "installed mlx-whisper, numpy, onnxruntime"
else
  say packages "ok"
fi
ls "$HOME/.cache/huggingface/hub" 2>/dev/null | grep -q whisper-large-v3-turbo \
  && say whisper-model "ok (cached)" || say whisper-model "downloads ~1.6 GB on first transcription"

RVM="$TOOLS/models/rvm_mobilenetv3_fp32.onnx"
if [ ! -f "$RVM" ]; then
  fetch "$RVM_URL" "$RVM_SHA" "$RVM" && say rvm-model "downloaded (15 MB, GPL-3.0)"
else
  say rvm-model "ok"
fi

for tool in person_matte to_sdr; do
  if [ ! -x "$TOOLS/bin/$tool" ] || [ "$HERE/$tool.swift" -nt "$TOOLS/bin/$tool" ]; then
    if swiftc -O "$HERE/$tool.swift" -o "$TOOLS/bin/$tool" 2>"$TOOLS/bin/$tool.log"; then
      say "$tool" "compiled"
    else
      say "$tool" "COMPILE FAILED:"; cat "$TOOLS/bin/$tool.log"; exit 1
    fi
  else
    say "$tool" "ok"
  fi
done

if [ "${1:-}" = "--with-denoise" ] && [ ! -x "$TOOLS/bin/deep-filter" ]; then
  fetch "$DF_URL" "$DF_SHA" "$TOOLS/bin/deep-filter" && chmod +x "$TOOLS/bin/deep-filter" \
    && say deep-filter "downloaded (DeepFilterNet 0.5.6, MIT/Apache-2.0)"
elif [ -x "$TOOLS/bin/deep-filter" ]; then
  say deep-filter "ok"
else
  say deep-filter "not installed (optional: setup.sh --with-denoise)"
fi

# HyperFrames 0.8.200+ ships four core skills; the new `hyperframes` has references/captions.md.
has_skill() { [ -f "$HOME/.claude/skills/$1" ] || [ -f "$HOME/.agents/skills/$1" ]; }
MISSING=""
has_skill hyperframes/references/captions.md || MISSING="$MISSING hyperframes"
for s in hyperframes-cli hyperframes-registry media-use; do
  has_skill "$s/SKILL.md" || MISSING="$MISSING $s"
done
if [ -z "$MISSING" ]; then
  say hyperframes "ok (skills installed, CLI $(cd /tmp && HYPERFRAMES_SKIP_SKILLS=1 npx -y hyperframes --version 2>/dev/null | tail -1))"
else
  say hyperframes "missing or out of date:$MISSING -> see SKILL.md step 0"
fi
RETIRED=""
for s in hyperframes-core hyperframes-animation hyperframes-audio hyperframes-keyframes \
         hyperframes-creative hyperframes-studio embedded-captions talking-head-recut \
         general-video motion-graphics faceless-explainer music-to-video pr-to-video \
         product-launch-video; do
  has_skill "$s/SKILL.md" && RETIRED="$RETIRED $s"
done
[ -z "$RETIRED" ] || say hf-retired "old HyperFrames skills still installed:$RETIRED -> see SKILL.md step 0"
