#!/usr/bin/env python3
"""Lane C: beautiful-tier grain strength + alpha options, measured.
Creator: Joshua Garrett Watts / Holowatts. Candidate/lab only.
EVERY row here is visually lossless, NOT lossless. Exact tiers untouched.
Extends lane_d_bench.py / RESULTS2.md (same sources, same metric lessons:
trim both branches; VP9 alpha decoded with libvpx-vp9; alpha scored as
alpha-plane PSNR + composite-over-black AND over-white PSNR/SSIM, hidden
RGB under full transparency does not count).
Sources: footage-test/src.mp4 3840x2160 HLG 60fps 12f (x264 tonemapped SDR,
x265/AV1 HLG 10-bit -- x264 is a different domain, do not cross-compare);
alpha-test/alpha_src.mov 1920x1080 ProRes4444 24f; real-frames/*.png
4-frame sequences (distinct stills, intra-heavy, NOT comparable to clips).
PSNR/SSIM vs grainy source penalizes grain synthesis by construction.
Resumable: rows already in bench-lane-c-results.json are skipped.
Encodes are deleted after measuring (bytes/enc_s/metrics kept).
Usage: lane_c_bench.py [substr,substr]  (filter by name substring)
"""
import json, os, re, subprocess, sys, time

ROOT = os.path.expanduser("~/workspace/holopress")
HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "lane-c-out"); os.makedirs(OUT, exist_ok=True)
FOOT = f"{ROOT}/footage-test/src.mp4"
ALPHA = f"{ROOT}/alpha-test/alpha_src.mov"
TONEMAP = ("zscale=t=linear:npl=100,format=gbrpf32le,zscale=p=bt709,"
           "tonemap=tonemap=hable:desat=0,zscale=t=bt709:m=bt709:r=tv,format=yuv420p")
HLG = ["-color_primaries", "bt2020", "-color_trc", "arib-std-b67", "-colorspace", "bt2020nc"]
JSON = os.path.join(HERE, "bench-lane-c-results.json")
results = json.load(open(JSON)) if os.path.exists(JSON) else {}
ONLY = sys.argv[1].split(",") if len(sys.argv) > 1 else None

def run(cmd):
    t = time.time(); r = subprocess.run(cmd, capture_output=True, text=True)
    return r, round(time.time() - t, 2)

def save():
    json.dump(results, open(JSON, "w"), indent=1)

def metric(dist, ref_args, frames, fps, dist_pre="", ref_pre="", decoder=None):
    out = {}
    for m in ("psnr", "ssim"):
        cmd = ["ffmpeg", "-v", "info"]
        if decoder: cmd += ["-c:v", decoder]
        cmd += ["-i", dist] + ref_args + ["-frames:v", str(frames), "-lavfi",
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

def enc(name, src_args, frames, args, ext, vf=None):
    out = f"{OUT}/{name}.{ext}"
    cmd = ["ffmpeg", "-y", "-v", "error"] + src_args + ["-frames:v", str(frames)]
    if vf and "[v]" in vf:
        cmd += ["-filter_complex", vf, "-map", "[v]"]
    elif vf:
        cmd += ["-map", "0:v:0", "-vf", vf]
    else:
        cmd += ["-map", "0:v:0"]
    r, s = run(cmd + args + [out])
    if r.returncode != 0:
        return {"name": name, "error": r.stderr[-400:]}
    return {"name": name, "bytes": os.path.getsize(out), "enc_s": s, "file": out}

def finish(section, row, keep=False):
    f = row.pop("file", None)
    if f and not keep and os.path.exists(f):
        os.remove(f)
    row["label"] = "visually lossless, NOT lossless"
    results.setdefault(section, [])
    results[section] = [r for r in results[section] if r["name"] != row["name"]] + [row]
    print(json.dumps(row), flush=True); save()

def done(section, name):
    if ONLY and not any(o in name for o in ONLY):
        return True
    return any(r["name"] == name and "error" not in r
               for r in results.get(section, []))

# ---------------- footage grain strength (12f) ----------------
F = 12
def av1g(g, denoise=None):
    p = f"film-grain={g}" + (f":film-grain-denoise={denoise}" if denoise is not None else "")
    return ["-c:v", "libsvtav1", "-crf", "24", "-preset", "8",
            "-svtav1-params", p, "-pix_fmt", "yuv420p10le"] + HLG
X264 = ["-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p"]
X265 = ["-c:v", "libx265", "-crf", "20", "-preset", "medium",
        "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1"] + HLG
foot = [
    # AV1 film-grain strength sweep (0 and 16 already in RESULTS2)
    ("av1-crf24-p8-grain4", None, av1g(4), "format=yuv420p10le"),
    ("av1-crf24-p8-grain8", None, av1g(8), "format=yuv420p10le"),
    ("av1-crf24-p8-grain32", None, av1g(32), "format=yuv420p10le"),
    ("av1-crf24-p8-grain50", None, av1g(50), "format=yuv420p10le"),
    ("av1-crf24-p8-grain16-denoise0", None, av1g(16, 0), "format=yuv420p10le"),
    # x264 psy-rd / aq decomposition at CRF16 (baseline + tune grain in RESULTS2)
    ("x264-tm-crf16-psyrd0", TONEMAP, X264 + ["-psy-rd", "0:0"], TONEMAP),
    ("x264-tm-crf16-psyrd1.5", TONEMAP, X264 + ["-psy-rd", "1.5:0.25"], TONEMAP),
    ("x264-tm-crf16-aq0", TONEMAP, X264 + ["-aq-mode", "0"], TONEMAP),
    ("x264-tm-crf16-aq3", TONEMAP, X264 + ["-aq-mode", "3"], TONEMAP),
    ("x264-tm-crf20-tunegrain", TONEMAP,
     ["-c:v", "libx264", "-crf", "20", "-preset", "slow", "-tune", "grain",
      "-pix_fmt", "yuv420p"], TONEMAP),
    ("x264-tm-crf20-plain", TONEMAP,
     ["-c:v", "libx264", "-crf", "20", "-preset", "slow", "-pix_fmt", "yuv420p"], TONEMAP),
    # x265 psy-rd / aq decomposition at CRF20 (combo + tune grain in RESULTS2)
    ("x265-crf20-psyrd0", None, X265 + ["-x265-params", "psy-rd=0"], "format=yuv420p10le"),
    ("x265-crf20-psyrd2.5", None, X265 + ["-x265-params", "psy-rd=2.5"], "format=yuv420p10le"),
    ("x265-crf20-aq0", None, X265 + ["-x265-params", "aq-mode=0"], "format=yuv420p10le"),
    ("x265-crf20-aq3", None, X265 + ["-x265-params", "aq-mode=3"], "format=yuv420p10le"),
    ("x265-crf20-aq4", None, X265 + ["-x265-params", "aq-mode=4"], "format=yuv420p10le"),
]
for name, vf, args, ref_pre in foot:
    if done("footage", name): continue
    row = enc(name, ["-i", FOOT], F, args, "mp4", vf=vf)
    if "error" not in row:
        row.update(metric(row["file"], ["-i", FOOT], F, 60, ref_pre=ref_pre))
    finish("footage", row)

# ---------------- alpha options (24f) ----------------
A = 24
COMP_B = "format=bgra,premultiply=inplace=1,format=yuv420p"
COMP_W = ("format=bgra,negate=negate_alpha=0,premultiply=inplace=1,"
          "negate=negate_alpha=0,format=yuv420p")
def alpha_metric(dist, ref_args, frames, fps, dist_pre="", decoder=None):
    out = {}
    pre = (dist_pre + "," if dist_pre else "")
    a = metric(dist, ref_args, frames, fps, decoder=decoder,
               dist_pre=pre + "format=bgra,extractplanes=a,format=gray",
               ref_pre="format=bgra,extractplanes=a,format=gray")
    out["alpha_psnr"] = a.get("psnr")
    for tag, comp in (("black", COMP_B), ("white", COMP_W)):
        c = metric(dist, ref_args, frames, fps, decoder=decoder,
                   dist_pre=pre + comp, ref_pre=comp)
        out[f"comp_{tag}_psnr"] = c.get("psnr")
        out[f"comp_{tag}_ssim"] = c.get("ssim")
    return out

STACK = ("[0:v]format=bgra,split[c][a];[c]format={p}[top];"
         "[a]extractplanes=a,format=gray,format={p}[bot];[top][bot]vstack[v]")
UNSTACK = ("split[t][b];[t]crop=1920:1080:0:0,format=bgra[c];"
           "[b]crop=1920:1080:0:1080,format=gray[al];[c][al]alphamerge")
STACK_PREMUL = ("[0:v]format=bgra,split[c][a];[c]premultiply=inplace=1,format=yuv420p[top];"
                "[a]extractplanes=a,format=gray,format=yuv420p[bot];[top][bot]vstack[v]")
# NOTE: ffmpeg unpremultiply reconstruction is broken here (no-codec
# premultiply->unpremultiply roundtrip scored PSNR 32). Premul rows are
# scored by direct composite math instead: comp-black = top half,
# comp-white = clip(top + 255 - matte) via geq (geq WRAPS >255 without
# the min(255,...) clip -- that wrap alone faked a 25 dB comp-white).
UNSTACK_PREMUL = "PREMUL"
def alpha_metric_premul(dist, ref_args, frames, fps):
    out = {}
    a = metric(dist, ref_args, frames, fps,
               dist_pre="crop=1920:1080:0:1080,format=gray",
               ref_pre="format=bgra,extractplanes=a,format=gray")
    out["alpha_psnr"] = a.get("psnr")
    c = metric(dist, ref_args, frames, fps,
               dist_pre="crop=1920:1080:0:0,format=yuv420p", ref_pre=COMP_B)
    out["comp_black_psnr"] = c.get("psnr"); out["comp_black_ssim"] = c.get("ssim")
    geq = ("format=bgra,geq="
           "r='min(255,r(X,Y)+255-r(X,Y+1080))':"
           "g='min(255,g(X,Y)+255-r(X,Y+1080))':"
           "b='min(255,b(X,Y)+255-r(X,Y+1080))':a=255,"
           "crop=1920:1080:0:0,format=yuv420p")
    w = metric(dist, ref_args, frames, fps, dist_pre=geq, ref_pre=COMP_W)
    out["comp_white_psnr"] = w.get("psnr"); out["comp_white_ssim"] = w.get("ssim")
    return out
SBS = ("[0:v]format=bgra,split[c][a];[c]format=yuv420p[left];"
       "[a]extractplanes=a,format=gray,format=yuv420p[right];[left][right]hstack[v]")
UNSBS = ("split[l][r];[l]crop=1920:1080:0:0,format=bgra[c];"
         "[r]crop=1920:1080:1920:0,format=gray[al];[c][al]alphamerge")

def vp9(crf, extra=None):
    return (["-c:v", "libvpx-vp9", "-crf", str(crf), "-b:v", "0",
             "-pix_fmt", "yuva420p"] + (extra or []))
def sx264(crf):
    return ["-c:v", "libx264", "-crf", str(crf), "-preset", "slow", "-pix_fmt", "yuv420p"]
def sx265(crf):
    return ["-c:v", "libx265", "-crf", str(crf), "-preset", "medium",
            "-pix_fmt", "yuv420p10le", "-tag:v", "hvc1"]
def sav1(crf):
    return ["-c:v", "libsvtav1", "-crf", str(crf), "-preset", "8", "-pix_fmt", "yuv420p10le"]

alpha = [
    # VP9 alpha CRF sweep extension (12/18/24 in RESULTS2) + speed knob
    ("vp9-alpha-crf6", None, vp9(6), "webm", "", "libvpx-vp9"),
    ("vp9-alpha-crf30", None, vp9(30), "webm", "", "libvpx-vp9"),
    ("vp9-alpha-crf36", None, vp9(36), "webm", "", "libvpx-vp9"),
    ("vp9-alpha-crf18-cpu2", None, vp9(18, ["-cpu-used", "2"]), "webm", "", "libvpx-vp9"),
    ("vp9-alpha-crf18-cpu4", None, vp9(18, ["-cpu-used", "4"]), "webm", "", "libvpx-vp9"),
    # stacked CRF sweeps + stacked AV1 (new) + premultiplied + side-by-side
    ("stacked-x264-crf12", STACK.format(p="yuv420p"), sx264(12), "mp4", UNSTACK, None),
    ("stacked-x264-crf20", STACK.format(p="yuv420p"), sx264(20), "mp4", UNSTACK, None),
    ("stacked-x264-crf24", STACK.format(p="yuv420p"), sx264(24), "mp4", UNSTACK, None),
    ("stacked-x265-crf16", STACK.format(p="yuv420p10le"), sx265(16), "mp4", UNSTACK, None),
    ("stacked-x265-crf24", STACK.format(p="yuv420p10le"), sx265(24), "mp4", UNSTACK, None),
    ("stacked-av1-crf20-p8", STACK.format(p="yuv420p10le"), sav1(20), "mp4", UNSTACK, None),
    ("stacked-av1-crf24-p8", STACK.format(p="yuv420p10le"), sav1(24), "mp4", UNSTACK, None),
    ("stacked-av1-crf28-p8", STACK.format(p="yuv420p10le"), sav1(28), "mp4", UNSTACK, None),
    ("stackedpremul-x264-crf16", STACK_PREMUL, sx264(16), "mp4", UNSTACK_PREMUL, None),
    ("stackedpremul-x264-crf20", STACK_PREMUL, sx264(20), "mp4", UNSTACK_PREMUL, None),
    ("sbs-x264-crf16", SBS, sx264(16), "mp4", UNSBS, None),
]
for name, vf, args, ext, pre, dec in alpha:
    if done("alpha", name): continue
    row = enc(name, ["-i", ALPHA], A, args, ext, vf=vf)
    if "error" not in row:
        if pre == "PREMUL":
            row.update(alpha_metric_premul(row["file"], ["-i", ALPHA], A, 24))
        else:
            row.update(alpha_metric(row["file"], ["-i", ALPHA], A, 24,
                                    dist_pre=pre, decoder=dec))
    finish("alpha", row)

# ---- alpha bitrate split: two-stream x264, independent color/matte CRF ----
def track_bytes(path):
    r, _ = run(["ffprobe", "-v", "error", "-show_entries", "packet=stream_index,size",
                "-of", "csv=p=0", path])
    tot = {}
    for line in r.stdout.splitlines():
        if "," in line:
            i, s = line.split(",")[:2]
            tot[int(i)] = tot.get(int(i), 0) + int(s)
    return tot

for c_crf, m_crf in [(16, 12), (16, 20), (16, 28), (16, 36), (20, 16), (12, 24), (20, 28)]:
    name = f"split-x264-color{c_crf}-matte{m_crf}"
    if done("alpha_split", name): continue
    out = f"{OUT}/{name}.mp4"
    r, s = run(["ffmpeg", "-y", "-v", "error", "-i", ALPHA, "-frames:v", str(A),
                "-filter_complex",
                "[0:v]format=bgra,split[c][a];[c]format=yuv420p[col];"
                "[a]extractplanes=a,format=gray,format=yuv420p[mat]",
                "-map", "[col]", "-map", "[mat]",
                "-c:v:0", "libx264", "-crf:v:0", str(c_crf), "-preset:v:0", "slow",
                "-c:v:1", "libx264", "-crf:v:1", str(m_crf), "-preset:v:1", "slow",
                "-pix_fmt", "yuv420p", out])
    if r.returncode != 0:
        finish("alpha_split", {"name": name, "error": r.stderr[-400:]}); continue
    tb = track_bytes(out)
    recon = f"{OUT}/{name}-recon.mkv"
    run(["ffmpeg", "-y", "-v", "error", "-i", out, "-frames:v", str(A),
         "-filter_complex",
         "[0:v:0]format=bgra[c];[0:v:1]format=gray[al];[c][al]alphamerge,format=bgra[v]",
         "-map", "[v]", "-c:v", "ffv1", "-pix_fmt", "bgra", recon])
    row = {"name": name, "bytes": os.path.getsize(out), "enc_s": s,
           "color_track_bytes": tb.get(0), "matte_track_bytes": tb.get(1),
           "file": out}
    row.update(alpha_metric(recon, ["-i", ALPHA], A, 24))
    os.remove(recon)
    finish("alpha_split", row)

# ---------------- real-frames stills (4f sequences) ----------------
RF_A = ["-framerate", "24", "-i", f"{ROOT}/real-frames/alpha-%d.png"]
RF_F = ["-framerate", "24", "-i", f"{ROOT}/real-frames/footage-%d.png"]
UNSTACK_RF = UNSTACK  # alpha stills are also 1920x1080
rf_alpha = [
    ("rf-vp9-alpha-crf18", None, vp9(18), "webm", "", "libvpx-vp9"),
    ("rf-vp9-alpha-crf30", None, vp9(30), "webm", "", "libvpx-vp9"),
    ("rf-stacked-x264-crf16", STACK.format(p="yuv420p"), sx264(16), "mp4", UNSTACK_RF, None),
    ("rf-stacked-av1-crf24-p8", STACK.format(p="yuv420p10le"), sav1(24), "mp4", UNSTACK_RF, None),
]
for name, vf, args, ext, pre, dec in rf_alpha:
    if done("realframes_alpha", name): continue
    row = enc(name, RF_A, 4, args, ext, vf=vf)
    if "error" not in row:
        row.update(alpha_metric(row["file"], RF_A, 4, 24, dist_pre=pre, decoder=dec))
    finish("realframes_alpha", row)

def rf_av1(g):
    a = ["-c:v", "libsvtav1", "-crf", "24", "-preset", "8", "-pix_fmt", "yuv420p10le"]
    if g: a += ["-svtav1-params", f"film-grain={g}:film-grain-denoise=1"]
    return a
rf_foot = [
    ("rf-av1-crf24-p8-grain0", "format=yuv420p10le", rf_av1(0)),
    ("rf-av1-crf24-p8-grain8", "format=yuv420p10le", rf_av1(8)),
    ("rf-av1-crf24-p8-grain32", "format=yuv420p10le", rf_av1(32)),
    ("rf-x264-crf16-plain", "format=yuv420p",
     ["-c:v", "libx264", "-crf", "16", "-preset", "slow", "-pix_fmt", "yuv420p"]),
    ("rf-x264-crf16-tunegrain", "format=yuv420p",
     ["-c:v", "libx264", "-crf", "16", "-preset", "slow", "-tune", "grain",
      "-pix_fmt", "yuv420p"]),
]
for name, vf, args in rf_foot:
    if done("realframes_footage", name): continue
    row = enc(name, RF_F, 4, args, "mp4", vf=vf)
    if "error" not in row:
        row.update(metric(row["file"], RF_F, 4, 24, ref_pre=vf))
    finish("realframes_footage", row)

print("DONE")
