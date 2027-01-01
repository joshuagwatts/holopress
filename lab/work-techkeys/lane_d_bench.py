#!/usr/bin/env python3
"""Lane D: grain handling (footage) + alpha MP4 routes. Visually-lossless
tiers only here -- NOT lossless. Exact tiers unchanged in harness.py.
Footage: 12f native fps, 3840x2160 HLG. x264 tonemapped SDR (ref tonemapped);
x265/AV1 HLG 10-bit (ref = source HLG). PSNR/SSIM vs grainy source penalizes
denoise/regrain/grain-synthesis by construction (new grain != old grain
pixelwise) -- read size + SSIM + label together, Joshua's eye is final.
Alpha: 24f 1920x1080 ProRes4444 src (alpha avg ~41/255, mostly transparent).
Metric: alpha-plane PSNR + composite-over-black PSNR/SSIM (hidden RGB under
full transparency does not count -- it is invisible). VP9 alpha MUST be
decoded with libvpx-vp9; ffmpeg native vp9 decoder drops WebM alpha.
"""
import json, os, re, sys, subprocess, time

ROOT = os.path.expanduser("~/workspace/holopress")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "lane-d-out"); os.makedirs(OUT, exist_ok=True)
FOOT = f"{ROOT}/footage-test/src.mp4"
ALPHA = f"{ROOT}/alpha-test/alpha_src.mov"
TONEMAP = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
           "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
HLG = ["-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc"]
DENOISE = "hqdn3d=1.5:1:2:1.5"

def run(cmd):
    t = time.time(); r = subprocess.run(cmd, capture_output=True, text=True)
    return r, round(time.time() - t, 2)

def metric(dist, ref, frames, fps, dist_pre="", ref_pre="", decoder=None):
    """PSNR+SSIM, frame-index sync (harness lesson)."""
    out = {}
    for m in ("psnr", "ssim"):
        cmd = ["ffmpeg", "-v", "info"]
        if decoder: cmd += ["-c:v", decoder]
        cmd += ["-i", dist, "-i", ref, "-frames:v", str(frames), "-lavfi",
                # trim BOTH branches: without it framesync pairs the last dist
                # frame against ref frame N+1 (garbage pair, PSNR y 39->24.49)
                (f"[0:v]{dist_pre + ',' if dist_pre else ''}trim=end_frame={frames},settb=AVTB,setpts=N/({fps}*TB)[d];"
                 f"[1:v]{ref_pre + ',' if ref_pre else ''}trim=end_frame={frames},settb=AVTB,setpts=N/({fps}*TB)[r];"
                 f"[d][r]{m}"), "-f", "null", "-"]
        r, _ = run(cmd)
        for line in r.stderr.splitlines():
            if m.upper() in line and ("average" in line or "All" in line):
                s = line.strip().split("]")[-1].strip()
                mm = re.search(r"average:([\d.]+|inf)", s) or re.search(r"All:([\d.]+)", s)
                ym = re.search(r"\by:([\d.]+|inf)", s) or re.search(r"\bY:([\d.]+)", s)
                if mm: out[m] = float(mm.group(1)) if mm.group(1) != "inf" else "inf"
                if ym: out[m + "_y"] = float(ym.group(1)) if ym.group(1) != "inf" else "inf"
    return out

def enc(name, src, frames, args, ext, vf=None):
    out = f"{OUT}/{name}.{ext}"
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-map", "0:v:0",
           "-frames:v", str(frames)]
    if vf: cmd += ["-filter_complex", vf, "-map", "[v]"] if "[v]" in vf else ["-vf", vf]
    # filter_complex path already mapped; drop the plain map duplicate
    if vf and "[v]" in vf:
        cmd = ["ffmpeg", "-y", "-v", "error", "-i", src, "-frames:v", str(frames),
               "-filter_complex", vf, "-map", "[v]"]
    r, s = run(cmd + args + [out])
    if r.returncode != 0:
        return {"name": name, "error": r.stderr[-400:]}
    return {"name": name, "bytes": os.path.getsize(out), "enc_s": s, "file": out}

_p = os.path.join(os.path.dirname(os.path.abspath(__file__)), "bench-lane-d-results.json")
results = json.load(open(_p)) if os.path.exists(_p) else {"footage": [], "alpha": []}
def put(kind, row):
    results[kind] = [r for r in results[kind] if r["name"] != row["name"]] + [row]
def save():
    json.dump(results, open(os.path.join(os.path.dirname(__file__),
              "bench-lane-d-results.json"), "w"), indent=1)

# ---------------- footage: grain ----------------
F = 12
foot_variants = [
    # name, vf, args, ext, ref_pre
    ("x264-tm-crf16-slow", TONEMAP,
     ["-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p"], "mp4", TONEMAP),
    ("x264-tm-crf16-slow-tunegrain", TONEMAP,
     ["-c:v", "libx264", "-crf", "16", "-preset", "slow", "-tune", "grain",
      "-pix_fmt", "yuv420p"], "mp4", TONEMAP),
    ("x264-tm-crf18-slow-denoise-regrain", TONEMAP + f",{DENOISE},noise=alls=6:allf=t+u",
     ["-c:v", "libx264", "-crf", "18", "-preset", "slow", "-pix_fmt", "yuv420p"], "mp4", TONEMAP),
    ("x265-crf16-med", None,
     ["-c:v", "libx265", "-crf", "16", "-preset", "medium", "-pix_fmt", "yuv420p10le",
      "-tag:v", "hvc1"] + HLG, "mp4", "format=yuv420p10le"),
    ("x265-crf20-med", None,
     ["-c:v", "libx265", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p10le",
      "-tag:v", "hvc1"] + HLG, "mp4", "format=yuv420p10le"),
    ("x265-crf24-med", None,
     ["-c:v", "libx265", "-crf", "24", "-preset", "medium", "-pix_fmt", "yuv420p10le",
      "-tag:v", "hvc1"] + HLG, "mp4", "format=yuv420p10le"),
    ("x265-crf20-med-tunegrain", None,
     ["-c:v", "libx265", "-crf", "20", "-preset", "medium", "-tune", "grain",
      "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1"] + HLG, "mp4", "format=yuv420p10le"),
    ("x265-crf20-med-psy", None,
     ["-c:v", "libx265", "-crf", "20", "-preset", "medium",
      "-x265-params", "psy-rd=2.5:psy-rdoq=2.0:aq-mode=3",
      "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1"] + HLG, "mp4", "format=yuv420p10le"),
    ("x265-crf22-med-denoise", DENOISE,
     ["-c:v", "libx265", "-crf", "22", "-preset", "medium", "-pix_fmt", "yuv420p10le",
      "-tag:v", "hvc1"] + HLG, "mp4", "format=yuv420p10le"),
    ("x265-crf22-med-denoise-regrain", DENOISE + ",noise=alls=6:allf=t+u",
     ["-c:v", "libx265", "-crf", "22", "-preset", "medium", "-pix_fmt", "yuv420p10le",
      "-tag:v", "hvc1"] + HLG, "mp4", "format=yuv420p10le"),
    ("av1-crf20-p8", None,
     ["-c:v", "libsvtav1", "-crf", "20", "-preset", "8", "-pix_fmt", "yuv420p10le"] + HLG,
     "mp4", "format=yuv420p10le"),
    ("av1-crf24-p8", None,
     ["-c:v", "libsvtav1", "-crf", "24", "-preset", "8", "-pix_fmt", "yuv420p10le"] + HLG,
     "mp4", "format=yuv420p10le"),
    ("av1-crf28-p8", None,
     ["-c:v", "libsvtav1", "-crf", "28", "-preset", "8", "-pix_fmt", "yuv420p10le"] + HLG,
     "mp4", "format=yuv420p10le"),
    ("av1-crf24-p8-filmgrain16", None,
     ["-c:v", "libsvtav1", "-crf", "24", "-preset", "8",
      "-svtav1-params", "film-grain=16", "-pix_fmt", "yuv420p10le"] + HLG,
     "mp4", "format=yuv420p10le"),
    ("av1-crf24-p8-filmgrain16-denoise", None,
     ["-c:v", "libsvtav1", "-crf", "24", "-preset", "8",
      "-svtav1-params", "film-grain=16:film-grain-denoise=1",
      "-pix_fmt", "yuv420p10le"] + HLG, "mp4", "format=yuv420p10le"),
    ("av1-crf28-p8-filmgrain16-denoise", None,
     ["-c:v", "libsvtav1", "-crf", "28", "-preset", "8",
      "-svtav1-params", "film-grain=16:film-grain-denoise=1",
      "-pix_fmt", "yuv420p10le"] + HLG, "mp4", "format=yuv420p10le"),
    ("av1-crf24-p8-tune0", None,
     ["-c:v", "libsvtav1", "-crf", "24", "-preset", "8",
      "-svtav1-params", "tune=0", "-pix_fmt", "yuv420p10le"] + HLG,
     "mp4", "format=yuv420p10le"),
    ("av1-crf24-p6", None,
     ["-c:v", "libsvtav1", "-crf", "24", "-preset", "6", "-pix_fmt", "yuv420p10le"] + HLG,
     "mp4", "format=yuv420p10le"),
    ("av1-crf24-p6-filmgrain16-denoise", None,
     ["-c:v", "libsvtav1", "-crf", "24", "-preset", "6",
      "-svtav1-params", "film-grain=16:film-grain-denoise=1",
      "-pix_fmt", "yuv420p10le"] + HLG, "mp4", "format=yuv420p10le"),
]
ONLY = sys.argv[1].split(",") if len(sys.argv) > 1 else None
for name, vf, args, ext, ref_pre in foot_variants:
    if ONLY and not any(o in name for o in ONLY): continue
    row = enc(name, FOOT, F, args, ext, vf=vf)
    if "error" not in row:
        row.update(metric(row["file"], FOOT, F, 60, ref_pre=ref_pre))
    put("footage", row); print(json.dumps(row), flush=True); save()

# ---------------- alpha routes ----------------
A = 24
def alpha_metric(dist, dist_pre="", decoder=None):
    """alpha-plane PSNR + composite-over-black PSNR/SSIM."""
    out = {}
    a = metric(dist, ALPHA, A, 24,
               dist_pre=(dist_pre + "," if dist_pre else "") + "format=bgra,extractplanes=a,format=gray",
               ref_pre="format=bgra,extractplanes=a,format=gray", decoder=decoder)
    out["alpha_psnr"] = a.get("psnr")
    # composite over black: premultiply rgb by alpha
    c = metric(dist, ALPHA, A, 24,
               dist_pre=(dist_pre + "," if dist_pre else "") + "format=bgra,premultiply=inplace=1,format=yuv420p",
               ref_pre="format=bgra,premultiply=inplace=1,format=yuv420p", decoder=decoder)
    out["comp_black_psnr"] = c.get("psnr"); out["comp_black_psnr_y"] = c.get("psnr_y")
    out["comp_black_ssim"] = c.get("ssim")
    return out

alpha_variants = [
    # name, vf/filter_complex, args, ext, dist_pre_for_metric, decoder
    ("vp9-alpha-crf12", None,
     ["-c:v", "libvpx-vp9", "-crf", "12", "-b:v", "0", "-pix_fmt", "yuva420p"], "webm", "", "libvpx-vp9"),
    ("vp9-alpha-crf18", None,
     ["-c:v", "libvpx-vp9", "-crf", "18", "-b:v", "0", "-pix_fmt", "yuva420p"], "webm", "", "libvpx-vp9"),
    ("vp9-alpha-crf24", None,
     ["-c:v", "libvpx-vp9", "-crf", "24", "-b:v", "0", "-pix_fmt", "yuva420p"], "webm", "", "libvpx-vp9"),
    ("vp9-alpha444-crf18", None,
     ["-c:v", "libvpx-vp9", "-crf", "18", "-b:v", "0", "-profile:v", "1", "-pix_fmt", "yuva444p"], "webm", "", "libvpx-vp9"),
    ("prores4444", None,
     ["-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le"], "mov", "", None),
    ("x264-flat-crf16", None,
     ["-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p"], "mp4", "", None),
    # stacked alpha: color top (straight), alpha matte bottom, double height.
    # NOT native alpha: player shows both halves; needs unstack/shader.
    ("stacked-x264-crf16",
     "[0:v]format=bgra,split[c][a];[c]format=yuv420p[top];"
     "[a]extractplanes=a,format=gray,format=yuv420p[bot];[top][bot]vstack[v]",
     ["-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p"], "mp4",
     "split[top][bot];[top]crop=1920:1080:0:0,format=bgra[c];"
     "[bot]crop=1920:1080:0:1080,format=gray[al];[c][al]alphamerge", None),
    ("stacked-x265-crf20",
     "[0:v]format=bgra,split[c][a];[c]format=yuv420p10le[top];"
     "[a]extractplanes=a,format=gray,format=yuv420p10le[bot];[top][bot]vstack[v]",
     ["-c:v", "libx265", "-crf", "20", "-preset", "medium", "-pix_fmt", "yuv420p10le",
      "-tag:v", "hvc1"], "mp4",
     "split[top][bot];[top]crop=1920:1080:0:0,format=bgra[c];"
     "[bot]crop=1920:1080:0:1080,format=gray[al];[c][al]alphamerge", None),
]
for name, vf, args, ext, pre, dec in alpha_variants:
    if ONLY and not any(o in name for o in ONLY): continue
    row = enc(name, ALPHA, A, args, ext, vf=vf)
    if "error" not in row:
        # stacked pre is a graph fragment: [0:v]<pre>,format=... works in metric()
        row.update(alpha_metric(row["file"], dist_pre=pre, decoder=dec))
    put("alpha", row); print(json.dumps(row), flush=True); save()

if ONLY and not any(o in "twostream-x265-crf20" for o in ONLY):
    print("DONE"); sys.exit()
# two-stream MP4: x265 color track + x265 alpha-matte track (players show
# color only / ignore matte -- NOT native alpha, needs custom decode)
out = f"{OUT}/twostream-x265-crf20.mp4"
r, s = run(["ffmpeg", "-y", "-v", "error", "-i", ALPHA, "-frames:v", str(A),
            "-filter_complex",
            "[0:v]format=bgra,split[c][a];[c]format=yuv420p10le[col];"
            "[a]extractplanes=a,format=gray,format=yuv420p10le[mat]",
            "-map", "[col]", "-map", "[mat]",
            "-c:v", "libx265", "-crf", "20", "-preset", "medium",
            "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1", out])
row = {"name": "twostream-x265-crf20", "bytes": os.path.getsize(out) if r.returncode == 0 else None,
       "enc_s": s, "file": out}
if r.returncode != 0:
    row["error"] = r.stderr[-400:]
else:
    # reconstruct bgra from the two tracks, then alpha/comp metrics
    recon = f"{OUT}/twostream-recon.mkv"
    run(["ffmpeg", "-y", "-v", "error", "-i", out, "-frames:v", str(A),
         "-filter_complex",
         "[0:v:0]format=bgra[c];[0:v:1]format=gray[al];[c][al]alphamerge,format=bgra[v]",
         "-map", "[v]", "-c:v", "ffv1", "-pix_fmt", "bgra", recon])
    row.update(alpha_metric(recon))
put("alpha", row); print(json.dumps(row), flush=True); save()
print("DONE")
