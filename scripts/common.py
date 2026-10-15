"""Shared paths and helpers for the talking-head-edit scripts.

Every Python script in this folder runs with the skill's own venv (made by setup.sh):
    ~/.talking-head-edit/venv/bin/python <script> ...
Override the tools folder with TALKING_HEAD_EDIT_HOME.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
HOME = Path(os.environ.get("TALKING_HEAD_EDIT_HOME", Path.home() / ".talking-head-edit"))
BIN = HOME / "bin"                      # person_matte, to_sdr (compiled), deep-filter (optional)
MODELS = HOME / "models"                # rvm_mobilenetv3_fp32.onnx
PY = HOME / "venv" / "bin" / "python"
# Default: low priority on the efficiency cores (cool and quiet, ~5x slower for ffmpeg).
# TALKING_HEAD_EDIT_SPEED=fast keeps low priority but allows the performance cores.
FAST = os.environ.get("TALKING_HEAD_EDIT_SPEED") == "fast"
COOL = ["nice", "-n", "15"] + (["taskpolicy", "-b"] if sys.platform == "darwin" and not FAST else [])
HDR_TRANSFERS = {"arib-std-b67": "HLG", "smpte2084": "PQ"}


def run_setup():
    subprocess.run(["bash", str(SCRIPTS / "setup.sh")], check=True)


def probe(path, entries="stream=codec_type,width,height,r_frame_rate,color_transfer:format=duration"):
    out = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", entries,
                                   "-of", "json", str(path)], text=True)
    return json.loads(out)


def duration(path):
    return float(probe(path, "format=duration")["format"]["duration"])


def video_info(path):
    """(width, height, fps as 'num/den' string, color_transfer) of the first video stream."""
    for s in probe(path)["streams"]:
        if s.get("codec_type") == "video":
            return s["width"], s["height"], s["r_frame_rate"], s.get("color_transfer", "")
    sys.exit(f"{path}: no video stream")


def is_hdr(path):
    return video_info(path)[3] in HDR_TRANSFERS


def envelope(path, hop=0.01, audio=None):
    """Loudness envelope of a file's first audio track: numpy array of dBFS per `hop` seconds."""
    import numpy as np
    rate = 16000
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(audio or path), "-map", "0:a:0",
                                   "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"])
    x = np.frombuffer(raw, np.int16).astype(np.float32) / 32768
    n = int(rate * hop)
    frames = len(x) // n
    rms = np.sqrt((x[:frames * n].reshape(frames, n) ** 2).mean(1))
    return 20 * np.log10(rms + 1e-9)


def speech_threshold(db):
    """dB level that separates speech from room tone, from the envelope itself."""
    import numpy as np
    floor = float(np.percentile(db, 10))
    loud = db[db > floor + 15]
    speech = float(np.median(loud)) if loud.size else floor + 25
    return max(floor + 12, speech - 20), floor, speech
