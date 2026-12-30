#!/usr/bin/env python3
"""Regenerate data.json for the HoloPress progress page.

Usage: rerun hpbench.py in ~/workspace/holopress, then run this, then push.
Floor estimates: photo/noise have model floors (see REPORT.md); other
classes use best-measured-size as the floor estimate (true entropy floor
is lower and unknown — the page says so). Video full-clip numbers are
manual entries from REPORT.md (v9), updated when re-measured.
Creator: Joshua Garrett Watts / Holowatts.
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
    rows.sort(key=lambda r: (r["holopress"] - r["floor"]) / r["floor"])

    data = {
        "creator": "Joshua Garrett Watts / Holowatts",
        "updated": datetime.date.today().isoformat(),
        "bench_finished": d["meta"].get("finished"),
        "image_classes": rows,
        "video": [
            {"id": "alpha-video", "label": "Alpha VJ video, full clip 250 frames exact",
             "holopress": 66285868, "best_competitor": 79409634, "competitor_name": "FFV1",
             "floor": 66285868,
             "floor_note": "floor estimate = best measured (HoloPress v9, hash PASS); true floor lower"},
            {"id": "grain-video", "label": "4K grain video, 8 frames (re-measuring: two runs disagree)",
             "holopress": 67170109, "best_competitor": 71639232, "competitor_name": "FFV1",
             "floor": 67170109,
             "floor_note": "hpbench run; earlier run measured 89.3 MB — discrepancy unresolved, treat as provisional"},
        ],
        "journey": [
            {"label": "IMAGES \u2014 shader/cathedral art, 6 pieces", "raw": 3110400,
             "raw_note": "raw pixels", "competitor": 474580,
             "competitor_name": "WebP lossless", "holopress": 428429},
            {"label": "VIDEO \u2014 alpha VJ clip, 250 frames", "raw": 2073600000,
             "raw_note": "raw pixels", "competitor": 79409634,
             "competitor_name": "FFV1", "holopress": 66285868},
        ],
        "speed": [
            {"label": "Video decode, 1080p alpha", "value": "7.9 fps", "note": "single thread; edit tier needs faster"},
            {"label": "Image decode, 1080p alpha frame", "value": "~0.25-0.30 s", "note": "about WebP speed, faster than cjxl"},
            {"label": "Image encode, 1080p alpha frame (fast tier)", "value": "~2 s", "note": "full sweep is minutes; fast tier is the practical one"},
            {"label": "Video encode, 250-frame alpha clip", "value": "~4 min", "note": "archive tier, not realtime"},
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
