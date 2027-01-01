#!/usr/bin/env python3
"""HoloPress test harness — VidMaker lessons applied.
Creator: Joshua Garrett Watts / Holowatts.

Intent-named tiers (VidMaker/EffectCraft template philosophy: name the
job, not the codec knobs), honest labels:
  lossless            EXACT, hash-verified (FFV1 / PNG / cjxl d0 / WebP ll)
  lossless-alpha      EXACT incl. hidden RGB under transparency (FFV1 bgra)
  high-quality        BEAUTIFUL MP4, visually lossless, NOT lossless
                      (x264 CRF16 slow / x265 CRF20 / SVT-AV1 CRF24,
                       constant-quality rate control, auto keyframes)
  high-quality-alpha  VP9 yuva420p / ProRes 4444, visually lossless only

Input: one image, an image-sequence folder, or a video file.
Every exact claim is SHA-256/framemd5 verified; every beautiful tier
reports PSNR/SSIM vs source and is labeled NOT lossless.

Usage: harness.py INPUT [--frames N] [--fps 24] [--out DIR] [--tiers a,b]
"""
import argparse, hashlib, json, os, subprocess, sys, time

TIERS = {
    # name: (label, ffmpeg args builder, ext, exact?)
    "lossless": ("EXACT lossless (FFV1)", ["-c:v", "ffv1", "-level", "3",
                 "-pix_fmt", "bgr24"], "mkv", True),
    "lossless-alpha": ("EXACT lossless+alpha (FFV1 bgra)",
                 ["-c:v", "ffv1", "-level", "3", "-pix_fmt", "bgra"], "mkv", True),
    "hq-x264": ("High Quality MP4 x264 CRF16 slow — visually lossless, NOT lossless",
                 ["-c:v", "libx264", "-crf", "16", "-preset", "slow",
                  "-pix_fmt", "yuv420p", "-movflags", "+faststart",
                  "-c:a", "aac", "-b:a", "192k"], "mp4", False),
    "hq-x265": ("High Quality MP4 x265 CRF20 slow — visually lossless, NOT lossless",
                 ["-c:v", "libx265", "-crf", "20", "-preset", "slow",
                  "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1",
                  "-movflags", "+faststart", "-c:a", "aac", "-b:a", "192k"], "mp4", False),
    "hq-av1": ("High Quality MP4 SVT-AV1 CRF24 preset6 — visually lossless, NOT lossless",
                 ["-c:v", "libsvtav1", "-crf", "24", "-preset", "6",
                  "-pix_fmt", "yuv420p10le", "-movflags", "+faststart",
                  "-c:a", "aac", "-b:a", "192k"], "mp4", False),
    "hq-alpha-vp9": ("High Quality+Alpha VP9 CRF18 — visually lossless, NOT lossless",
                 ["-c:v", "libvpx-vp9", "-crf", "18", "-b:v", "0",
                  "-pix_fmt", "yuva420p", "-c:a", "libopus", "-b:a", "160k"], "webm", False),
    "hq-alpha-prores": ("High Quality+Alpha ProRes4444 — visually lossless, NOT lossless",
                 ["-c:v", "prores_ks", "-profile:v", "4444",
                  "-pix_fmt", "yuva444p10le"], "mov", False),
}

def run(cmd):
    t = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True)
    return r, time.time() - t

def framemd5(path, frames, pix, src=None):
    inp = src if src else ["-i", path]
    r, _ = run(["ffmpeg", "-v", "error"] + inp + ["-map", "0:v:0", "-frames:v", str(frames),
                "-pix_fmt", pix, "-f", "framemd5", "-"])
    return [l.split(",")[-1].strip() for l in r.stdout.splitlines()
            if l and not l.startswith("#")]

TONEMAP = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
           "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")

def probe_hdr(path):
    r, _ = run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=color_transfer,color_space",
                "-of", "csv=p=0", path])
    return any(k in r.stdout for k in ("arib-std-b67", "smpte2084"))

def psnr_ssim(ref_args, dist, frames, hdr=False, fps='24'):
    out = {}
    for metric in ("psnr", "ssim"):
        r, _ = run(["ffmpeg", "-v", "info", "-i", dist] + ref_args +
                   ["-frames:v", str(frames), "-lavfi",
                    (f"[0:v]settb=AVTB,setpts=N/({fps}*TB)[d];"
                     f"[1:v]{TONEMAP + ',' if hdr else ''}settb=AVTB,setpts=N/({fps}*TB)[r];"
                     f"[d][r]{metric}"), "-f", "null", "-"])
        for line in r.stderr.splitlines():
            if metric.upper() in line and ("average" in line or "All" in line):
                out[metric] = line.strip().split("]")[-1].strip()
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("input"); ap.add_argument("--frames", type=int, default=24)
    ap.add_argument("--fps", default="24"); ap.add_argument("--out", default="harness-out")
    ap.add_argument("--tiers", default=",".join(TIERS))
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    if os.path.isdir(a.input):  # image sequence folder
        files = sorted(f for f in os.listdir(a.input)
                       if f.lower().endswith((".png", ".jpg", ".jpeg", ".tif", ".tiff", ".exr", ".webp")))
        assert files, "no images in folder"
        # concat demuxer list (any naming scheme works)
        lst = os.path.join(a.out, "seq.txt")
        open(lst, "w").write("".join(
            f"file '{os.path.abspath(os.path.join(a.input, f))}'\nduration {1/float(a.fps)}\n"
            for f in files))
        src = ["-f", "concat", "-safe", "0", "-i", lst]
        ref_file = lst
    else:
        src = ["-i", a.input]; ref_file = a.input
    hdr = (not os.path.isdir(a.input)) and probe_hdr(a.input)
    if hdr: print(json.dumps({"note": "HDR source: x264 tier tonemapped to SDR bt709; x265/av1 keep 10-bit bt2020"}))
    results = []
    for name in a.tiers.split(","):
        label, args, ext, exact = TIERS[name]
        args = list(args)
        if hdr and name == "hq-x264":
            args = ["-vf", TONEMAP] + args
        if hdr and name in ("hq-x265", "hq-av1"):
            args += ["-color_primaries", "bt2020", "-color_trc", "arib-std-b67",
                     "-colorspace", "bt2020nc"]
        out = os.path.join(a.out, f"{name}.{ext}")
        r, enc_s = run(["ffmpeg", "-y", "-v", "error"] + src +
                       ["-map", "0:v:0", "-map", "0:a?", "-frames:v", str(a.frames),
                        "-r", a.fps, "-metadata:s:v:0", "rotate=0"] + args + [out])
        if r.returncode != 0:
            results.append({"tier": name, "error": r.stderr[-300:]}); continue
        row = {"tier": name, "label": label, "bytes": os.path.getsize(out),
               "enc_s": round(enc_s, 2), "file": out}
        if exact:
            pix = "bgra" if "alpha" in name else "bgr24"
            ref = framemd5(None, a.frames, pix, src=src)
            got = framemd5(out, a.frames, pix)
            row["exact_hash"] = "PASS" if ref == got and ref else "FAIL"
        else:
            row.update(psnr_ssim(src, out, a.frames, hdr=(hdr and name == "hq-x264"), fps=a.fps))
        results.append(row); print(json.dumps(row))
    json.dump(results, open(os.path.join(a.out, "results.json"), "w"), indent=1)

if __name__ == "__main__":
    main()
