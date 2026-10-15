#!/usr/bin/env python3
"""Make an SDR working copy of an HDR recording (iPhones record HLG HDR by default).

  python3 to_sdr.py <raw video> <out.mov>

Why: HDR-tagged layers (BT.2020 + HLG/PQ) push HyperFrames into its HDR render path, which
drops the cut-out's alpha (no blur, no graphics behind the speaker) and renders ~6x slower.
Plain ffmpeg here has no zscale, so it cannot tone-map properly; this uses AVFoundation.

If the file is already SDR it prints SDR and writes nothing: keep using the original.
If it is HDR it writes a ProRes 422 SDR copy and prints the path. Cut (cut.py --final) and
matte from that copy; it is the "original" for the rest of the edit. The raw file is untouched.
"""
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
COOL = ["nice", "-n", "15", "taskpolicy", "-b"]
HDR_TRANSFERS = {"arib-std-b67": "HLG", "smpte2084": "PQ"}


def transfer(path):
    return subprocess.check_output(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
         "stream=color_transfer", "-of", "default=nw=1:nk=1", path], text=True).strip()


if len(sys.argv) != 3:
    sys.exit(__doc__)
src, dst = sys.argv[1], sys.argv[2]
trc = transfer(src)
if trc not in HDR_TRANSFERS:
    print(f"SDR ({trc or 'untagged'}): no conversion needed, use {src}")
    sys.exit(0)

binary = HERE / "bin" / "to_sdr"
if not binary.exists():
    subprocess.run(["bash", str(HERE / "setup.sh")], check=True)
print(f"HDR ({HDR_TRANSFERS[trc]}): tone-mapping to SDR Rec.709 ...")
Path(dst).parent.mkdir(parents=True, exist_ok=True)
subprocess.run(COOL + [str(binary), src, dst], check=True)
after = transfer(dst)
if after in HDR_TRANSFERS:
    sys.exit(f"still HDR after conversion ({after}); do not continue")
print(f"-> {dst} (SDR, {after})")
