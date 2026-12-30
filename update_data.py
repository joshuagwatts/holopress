#!/usr/bin/env python3
"""Regenerate data.json for the HoloPress progress page.

Usage: rerun hpbench.py in ~/workspace/holopress, then run this, then push.
Floor estimates: photo/noise have model floors (see REPORT.md); other
classes use best-measured-size as the floor estimate (true entropy floor
is lower and unknown — the page says so). Video full-clip numbers are
manual entries from REPORT.md (v9), updated when re-measured.
Creator: Joshua Garrett Watts / Holowatts.

2026-12-30 overrides (below) layer newer hash-PASS measurements on top of
the hpbench cross-test: Mode D+ merged into holopress6 (fast tier), the
archive tier (tournament vs the vendored fm4 engine, Apache-2.0; measured
so far only on cathedral6 / alpha-1 / footage-3), hpG grain video, and the
audio prototype. Classes not re-measured keep their hpbench numbers and
are labelled as such on the page. Alpha-2/alpha-4 and footage-1/2/4 were
re-measured with the merged fast tier for this update (hash PASS), so the
alpha and grain classes stay complete 4-frame classes, never partial.
"""
import json, os, datetime

HERE = os.path.dirname(os.path.abspath(__file__))
CROSS = os.path.join(HERE, "..", "results-cross.json")

# Model entropy floors (bytes), from REPORT.md. None = best-known.
MODEL_FLOORS = {
    "photo": (113800, "model floor: iid noise sigma6 alone is ~113.8 KB"),
    "noise": (589824, "model floor: raw bytes; noise has no structure to remove"),
}

LABELS = {
    "gradient": "Smooth gradients",
    "photo": "Photo-like images",
    "flat": "Flat shapes / graphics",
    "noise": "Pure noise (worst case)",
    "shader/cathedral": "Shader / cathedral art (Joshua's content)",
    "alpha-synthetic": "Alpha images (synthetic)",
    "alpha-vj": "Alpha VJ frames (real, exact)",
    "grain-camera": "4K grain footage frames",
}

def main():
    d = json.load(open(CROSS))
    classes = {}
    for item in d["results"]:
        if item["kind"] != "image":
            continue
        cls = item["class"]
        c = classes.setdefault(cls, {"hp": 0, "best_comp": None, "comp_name": None,
                                     "webp": 0, "webp_fail": False, "cjxl": 0, "items": 0})
        c["items"] += 1
        for name, r in item["codecs"].items():
            if "bytes" not in r:
                continue
            if name.startswith("holopress") and "exact" in name and r.get("exact_pass"):
                c["hp"] += r["bytes"]
            elif name == "WebP lossless":
                if r.get("exact_pass"):
                    c["webp"] += r["bytes"]
                else:
                    c["webp_fail"] = True
            elif name == "cjxl e9" and r.get("exact_pass"):
                c["cjxl"] += r["bytes"]
            if not name.startswith("holopress") and r.get("exact_pass"):
                if c["best_comp"] is None:
                    c["best_comp"] = 0
                # per-item best competitor summed below via separate pass
        # best exact competitor per item
        best = min((r["bytes"] for n, r in item["codecs"].items()
                    if not n.startswith("holopress") and r.get("exact_pass") and "bytes" in r),
                   default=None)
        if best:
            c["best_comp"] = (c["best_comp"] or 0) + best

    rows = []
    for cls, c in classes.items():
        if not c["hp"]:
            continue
        if cls in MODEL_FLOORS:
            floor, floor_note = MODEL_FLOORS[cls]
        else:
            floor = min(c["hp"], c["best_comp"] or c["hp"])
            floor_note = "floor estimate = best size anyone has measured here; true floor is lower"
        rows.append({
            "id": cls, "label": LABELS.get(cls, cls), "items": c["items"],
            "holopress": c["hp"], "best_competitor": c["best_comp"],
            "webp": c["webp"] or None, "webp_exact_fail": c["webp_fail"],
            "cjxl": c["cjxl"] or None,
            "floor": floor, "floor_note": floor_note,
        })
    # --- 2026-12-30 newer measurements (all hash PASS, exact) ---
    # Fast tier = holopress6 with Mode D+ merged. Archive tier = tournament
    # vs vendored fm4 engine (Apache-2.0), measured only where noted; it is
    # a size tier (decode is minutes on big frames), never the edit tier.
    by_id = {r["id"]: r for r in rows}
    c = by_id["shader/cathedral"]
    c["holopress"] = 384899            # archive tier, all 6 pieces
    c["floor"] = 384899
    c["floor_note"] = ("archive tier (fm4 engine) on all 6 pieces; fast tier alone "
                       "428,429 B. Floor = best measured; true floor is lower")
    a = by_id["alpha-vj"]
    # alpha-1 archive 229,762 (beats cjxl 230,995); alpha-2/3/4 fast tier
    # Mode D+ 225,122 / 306,201 / 250,940 vs cjxl 215,648 / 289,370 / 238,396.
    a["holopress"] = 229762 + 225122 + 306201 + 250940
    a["floor"] = 229762 + 215648 + 289370 + 238396   # per-frame best measured
    a["floor_note"] = ("per-frame best measured. Alpha-1 archive tier 229,762 B beats "
                       "cjxl 230,995 B; alpha-2/3/4 fast tier (Mode D+) 225,122 / "
                       "306,201 / 250,940 B vs cjxl 215,648 / 289,370 / 238,396 B. "
                       "Archive tier not yet run on alpha-2/3/4; true floor is lower")
    g = by_id["grain-camera"]
    # footage-3 archive 4,256,153 (fast 4,483,503) vs cjxl 4,179,538;
    # footage-1/2/4 fast tier re-measured (hash PASS) 9,435,879 / 4,484,628 /
    # 4,542,669 vs cjxl 8,907,548 / 4,164,041 / 4,194,614.
    g["holopress"] = 9435879 + 4484628 + 4256153 + 4542669
    g["floor"] = 8907548 + 4164041 + 4179538 + 4194614  # per-frame best = cjxl total
    g["floor_note"] = ("per-frame best measured (cjxl on all four). Footage-3 archive "
                       "tier 4,256,153 B (fast tier 4,483,503 B) vs cjxl 4,179,538 B; "
                       "footage-1/2/4 fast tier (Mode D+) re-measured 9,435,879 / "
                       "4,484,628 / 4,542,669 B. Archive tier not yet run on "
                       "footage-1/2/4; true floor is lower")
    rows.sort(key=lambda r: (r["holopress"] - r["floor"]) / r["floor"])

    data = {
        "creator": "Joshua Garrett Watts / Holowatts",
        "updated": datetime.date.today().isoformat(),
        "bench_finished": "2026-12-30 (hpbench cross-test + Mode D+ / archive-tier / "
                          "grain-video / audio-prototype re-measures, hash PASS)",
        "image_classes": rows,
        "video": [
            {"id": "alpha-video", "label": "Alpha VJ video, full clip 250 frames exact",
             "holopress": 66285868, "best_competitor": 79409634, "competitor_name": "FFV1",
             "floor": 66285868,
             "floor_note": "floor estimate = best measured (HoloPress v9, hash PASS); true floor lower"},
            {"id": "grain-video", "label": "4K grain video, 8 frames exact",
             "holopress": 58310474, "best_competitor": 71639232, "competitor_name": "FFV1",
             "floor": 58310474,
             "floor_note": "hpG grain config, hash PASS; earlier 89.3 MB run was wrong "
                           "dimensions fed to the encoder (resolved). Floor = best "
                           "measured; true floor is lower"},
        ],
        # Audio: prototype measured, but NO main bar yet — honest call.
        # The fm4 gap-to-best-known denominator exists only on caveated
        # files (sketch is dual-mono, footage-aac is AAC-decoded) and there
        # is no true-stereo / 24-bit master in the corpus yet, so a headline
        # AUDIO bar would overclaim. Numbers live here + Goal 3 card.
        "audio": {
            "status": "prototype measured; no main bar yet",
            "summary": "Prototype beats FLAC-12 on 8 of 10 corpus files (hash PASS); "
                       "fm4 audio mode is still the bar to chase.",
            "rows": [
                {"label": "sketch (dual-mono WAV, 63.8 s)", "holopress": 2957583,
                 "flac12": 3253356, "best_known": 2883865, "best_known_name": "fm4 audio"},
                {"label": "footage-aac (AAC-decoded ambient, 18.0 s)", "holopress": 1200841,
                 "flac12": 1205250, "best_known": 1126760, "best_known_name": "fm4 audio"},
            ],
            "caveats": "Exact = vs decoded PCM. Sketch is dual-mono (L==R), footage-aac "
                       "is AAC-decoded; no true-stereo or 24-bit master measured yet, "
                       "so no headline AUDIO bar until that corpus exists.",
        },
        "journey": [
            {"label": "IMAGES \u2014 shader/cathedral art, 6 pieces", "raw": 3110400,
             "raw_note": "raw pixels", "competitor": 474580,
             "competitor_name": "WebP lossless", "holopress": 384899},
            {"label": "VIDEO \u2014 alpha VJ clip, 250 frames", "raw": 2073600000,
             "raw_note": "raw pixels", "competitor": 79409634,
             "competitor_name": "FFV1", "holopress": 66285868},
        ],
        "speed": [
            {"label": "Video decode, 1080p alpha", "value": "7.9 fps", "note": "single thread; edit tier needs faster"},
            {"label": "Image decode, 1080p alpha frame", "value": "~0.25-0.30 s", "note": "about WebP speed, faster than cjxl"},
            {"label": "Image encode, 1080p alpha frame (fast tier)", "value": "~2 s", "note": "full sweep is minutes; fast tier is the practical one"},
            {"label": "Video encode, 250-frame alpha clip", "value": "~4 min", "note": "archive tier, not realtime"},
            {"label": "Image archive tier decode (fm4 engine)", "value": "minutes on big frames",
             "note": "alpha-1 ~110 s, footage-3 ~256 s decode — size tier, not edit tier; fast tier is the practical one"},
            {"label": "Audio prototype decode", "value": "36-74x realtime",
             "note": "encode ~1.4x realtime on sketch; FLAC-12 encode is far faster"},
        ],
    }
    out = os.path.join(HERE, "data.json")
    json.dump(data, open(out, "w"), indent=1)
    print("wrote", out)
    for r in rows:
        gap = (r["holopress"] - r["floor"]) / r["floor"] * 100
        print(f'{r["id"]:16s} hp={r["holopress"]:>10,} floor={r["floor"]:>10,} gap={gap:+.1f}% comp={r["best_competitor"]}')

if __name__ == "__main__":
    main()
