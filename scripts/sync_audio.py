#!/usr/bin/env python3
"""Line up a separately recorded audio file with the camera's sound.

  ~/.instagram-analysis-env/bin/python sync_audio.py <camera video> <recorder audio> <synced.wav>

Finds the offset by cross-correlating the first 90 s of both (8 kHz mono), then writes
the recorder audio shifted and trimmed to the video's length. Pass synced.wav to
cut.py --audio. Prints the offset and a confidence; below about 5, check by ear.
"""
import subprocess
import sys

import numpy as np

RATE, SPAN = 8000, 90
cam, rec, out = sys.argv[1:4]


def pcm(path):
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-t", str(SPAN), "-i", path, "-vn",
                                   "-ac", "1", "-ar", str(RATE), "-f", "s16le", "-"])
    x = np.frombuffer(raw, np.int16).astype(np.float32)
    return (x - x.mean()) / (x.std() + 1e-9)


a, b = pcm(cam), pcm(rec)
n = 1 << int(np.ceil(np.log2(len(a) + len(b))))
corr = np.fft.irfft(np.fft.rfft(a, n) * np.conj(np.fft.rfft(b, n)), n)
lag = int(np.argmax(corr))
if lag > n // 2:
    lag -= n
conf = float(corr.max() / (np.abs(corr).mean() + 1e-9))
offset = lag / RATE   # >0: recorder started later than camera
print(f"offset {offset:+.3f}s (recorder {'starts after' if offset > 0 else 'starts before'} camera), "
      f"confidence {conf:.1f}")

dur = subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration",
                               "-of", "csv=p=0", cam], text=True).strip()
if offset >= 0:
    af = f"adelay={int(offset * 1000)}:all=1"
else:
    af = f"atrim=start={-offset:.4f},asetpts=PTS-STARTPTS"
subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", rec, "-af", f"{af},apad", "-t", dur,
                "-ar", "48000", out], check=True)
print(f"-> {out}")
