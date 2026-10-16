#!/usr/bin/env python3
"""Turn the trimmed clip into the layers the edit needs.

  $PY matte.py <trimmed.mp4> --out edit/layers [--engine hybrid|rvm|vision] [--blur 18]

Writes into --out:
  matte.mp4       white = person (the matte actually used)
  cutout.webm     the person only, transparent background (VP9 + alpha; Chrome and HyperFrames
                  play it). Graphics go BETWEEN background.mp4 and this.
  background.mp4  the whole frame blurred, with audio. With the sharp cutout.webm on top it
                  reads as portrait mode. --blur 0 = plain copy.
  matte_rvm.mp4, matte_vision.mp4   the raw mattes, reused while the input is unchanged.

Engines (compared on a real iPhone talking head, 2026-10):
  hybrid (default)  Robust Video Matting's alpha (keeps flyaway hair and beard edges, steadier
                    from frame to frame), multiplied by a widened Vision person mask so RVM
                    cannot pull in dark background objects next to the head. ~17 fps.
  rvm               RVM alone: finest edges, but can leak background objects that touch the person.
  vision            macOS Vision person segmentation alone: tight, clips fine hair, no model needed.
Input must be SDR (to_sdr.py first for iPhone HDR).
"""
import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import BIN, COOL, MODELS, is_hdr, run_setup, video_info  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("video")
ap.add_argument("--out", required=True)
ap.add_argument("--engine", default="hybrid", choices=["hybrid", "rvm", "vision"])
ap.add_argument("--quality", default="balanced", choices=["fast", "balanced", "accurate"],
                help="Vision quality level")
ap.add_argument("--gate", type=int, default=16, help="hybrid: px RVM may reach past the Vision mask")
ap.add_argument("--blur", type=float, default=18)
ap.add_argument("--decontaminate", action="store_true",
                help="colour the cut-out's edges with RVM's foreground estimate instead of the original pixels, so "
                     "no tint of the old room survives around hair (use when the background is replaced)")
ap.add_argument("--choke", type=int, default=0,
                help="pull the cut-out edge in by about N px and soften it: removes the light halo of the old "
                     "room around hair when the background is replaced (2-3 is typical; 0 keeps every hair)")
args = ap.parse_args()

video = Path(args.video)
if is_hdr(video):
    sys.exit(f"{video} is HDR. HDR layers make HyperFrames drop the cut-out's alpha.\n"
             "Run to_sdr.py on the raw file, cut from that copy, then matte the new trim.")
W, H, FPS, _ = video_info(video)
out = Path(args.out)
out.mkdir(parents=True, exist_ok=True)
RVM_MODEL = MODELS / "rvm_mobilenetv3_fp32.onnx"
if not (BIN / "person_matte").exists() or (args.engine != "vision" and not RVM_MODEL.exists()):
    run_setup()


def fresh(p):
    return p.exists() and p.stat().st_mtime >= video.stat().st_mtime


def vision_matte():
    p = out / "matte_vision.mp4"
    if not fresh(p):
        print("vision matte ...", flush=True)
        subprocess.run(COOL + [str(BIN / "person_matte"), str(video), str(p), args.quality], check=True)
    return p


def rvm_matte():
    p, fp = out / "matte_rvm.mp4", out / "fgr_rvm.mp4"
    if fresh(p) and (fresh(fp) or not args.decontaminate):
        return p
    import numpy as np
    import onnxruntime as ort
    so = ort.SessionOptions()
    so.intra_op_num_threads = 4                   # CPU was faster than CoreML for this model
    sess = ort.InferenceSession(str(RVM_MODEL), so, providers=["CPUExecutionProvider"])
    dr = np.array([min(1.0, max(0.1, 480 / max(W, H)))], np.float32)
    dec = subprocess.Popen(COOL + ["ffmpeg", "-v", "error", "-i", str(video), "-map", "0:v:0",
                                   "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc = subprocess.Popen(COOL + ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "gray",
                                   "-s", f"{W}x{H}", "-r", FPS, "-i", "-", "-c:v", "libx264",
                                   "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", str(p)], stdin=subprocess.PIPE)
    fenc = subprocess.Popen(COOL + ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
                                    "-s", f"{W}x{H}", "-r", FPS, "-i", "-", "-c:v", "libx264", "-preset", "veryfast",
                                    "-crf", "14", "-pix_fmt", "yuv420p", str(fp)], stdin=subprocess.PIPE) if args.decontaminate else None
    rec = [np.zeros([1, 1, 1, 1], np.float32)] * 4
    n, size = 0, W * H * 3
    print("rvm matte ...", flush=True)
    while True:
        buf = dec.stdout.read(size)
        if len(buf) < size:
            break
        x = np.frombuffer(buf, np.uint8).reshape(H, W, 3).transpose(2, 0, 1)[None].astype(np.float32) / 255
        fgr, pha, *rec = sess.run(None, {"src": x, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2],
                                       "r4i": rec[3], "downsample_ratio": dr})
        enc.stdin.write((pha[0, 0] * 255 + 0.5).clip(0, 255).astype(np.uint8).tobytes())
        if fenc:
            fenc.stdin.write((fgr[0].transpose(1, 2, 0) * 255 + 0.5).clip(0, 255).astype(np.uint8).tobytes())
        n += 1
        if n % 150 == 0:
            print(f"  rvm {n} frames", flush=True)
    enc.stdin.close()
    if fenc:
        fenc.stdin.close()
        fenc.wait()
    if enc.wait() or dec.wait():
        sys.exit("rvm matte: ffmpeg failed")
    return p


matte = out / "matte.mp4"
ff = COOL + ["ffmpeg", "-y", "-v", "error", "-threads", "4"]
if args.engine == "vision":
    subprocess.run(ff + ["-i", str(vision_matte()), "-vf", "format=gray,tmix=frames=3,gblur=sigma=2",
                         "-c:v", "libx264", "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", str(matte)], check=True)
elif args.engine == "rvm":
    subprocess.run(["cp", str(rvm_matte()), str(matte)], check=True)
else:
    r, v = rvm_matte(), vision_matte()
    grow = "dilation," * max(1, round(args.gate / 4))   # each pass at 1/4 size = 4 px at full size
    gate = (f"[1:v]format=gray,scale={W // 4}:{H // 4},{grow}scale={W}:{H},gblur=sigma={args.gate / 2}[g];"
            "[0:v]format=gray[r];[r][g]blend=all_mode=multiply,format=gray")
    subprocess.run(ff + ["-i", str(r), "-i", str(v), "-filter_complex", gate, "-c:v", "libx264",
                         "-preset", "veryfast", "-crf", "12", "-pix_fmt", "yuv420p", str(matte)], check=True)

print("cutout + background ...", flush=True)
ff2 = ff + ["-i", str(video), "-i", str(matte)]
colour = out / "fgr_rvm.mp4" if args.decontaminate and args.engine != "vision" else video
ffc = ff + ["-i", str(colour), "-i", str(matte)]
edge = "format=gray" + (",erosion" * args.choke + f",gblur=sigma={0.6 + 0.4 * args.choke}" if args.choke else "")
subprocess.run(ffc + ["-filter_complex", f"[1:v]{edge}[m];[0:v][m]alphamerge,format=yuva420p[o]",
                      "-map", "[o]", "-an", "-c:v", "libvpx-vp9", "-b:v", "0", "-crf", "24",
                      # realtime/8: same picture (SSIM 0.989 vs good/4) at ~6x the speed on E-cores
                      "-row-mt", "1", "-tile-columns", "2", "-deadline", "realtime", "-cpu-used", "8",
                      "-auto-alt-ref", "0",
                      "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
                      str(out / "cutout.webm")], check=True)
bg = f"[0:v]gblur=sigma={args.blur}[o]" if args.blur > 0 else "[0:v]null[o]"
subprocess.run(ff2 + ["-filter_complex", bg, "-map", "[o]", "-map", "0:a?", "-c:v", "h264_videotoolbox",
                      "-q:v", "75", "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "copy",
                      str(out / "background.mp4")],
               check=True)
print(f"-> {out}/matte.mp4 ({args.engine}), cutout.webm, background.mp4")
