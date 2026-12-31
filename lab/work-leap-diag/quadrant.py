#!/usr/bin/env python3
"""Measured independent-quadrant oracle: encode 4 quadrants with
merge8 fast (hp6diag, no HP_DIAG), sum vs whole-image fast size.
Pessimistic oracle: pays 4 headers + loses cross-boundary context/
matches, so sum<whole => per-tile mode headroom at least that;
sum>whole is inconclusive (upper bound not established)."""
import os, sys, json, hashlib, subprocess, time
from concurrent.futures import ThreadPoolExecutor
BASE = os.path.dirname(os.path.abspath(__file__)); HP = os.path.dirname(BASE)
sys.path.insert(0, BASE)
from diag import load
WHOLE_FAST = {"cathedral-nave-mirror": 54807, "cathedral-nave-helix": 63180,
              "alpha-photo": 155675, "photo-ish": 117033, "screenshot-1": 278644,
              "flat-art-1": 358052, "flat-logo-3": 23417, "alpha-1": 228675}
def enc(w, h, rgba):
    env = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    env.update({"HP_MERGE8": "1", "HP_TIER": "fast"})
    r = subprocess.run([os.path.join(BASE, "hp6diag"), "e", str(w), str(h)],
                       input=rgba, capture_output=True, env=env, timeout=3600)
    assert r.returncode == 0, r.stderr[-300:]
    hdr = r.stdout[3] if len(r.stdout) > 3 else -1
    env2 = {k: v for k, v in os.environ.items() if not k.startswith("HP_")}
    r2 = subprocess.run([os.path.join(BASE, "hp6diag"), "d"], input=r.stdout,
                        capture_output=True, env=env2, timeout=3600)
    assert hashlib.sha256(r2.stdout).digest() == hashlib.sha256(rgba).digest()
    return len(r.stdout), hdr
def one(name):
    w, h, rgba = load(name)
    quads = []
    for qy in range(2):
        for qx in range(2):
            x0, x1 = qx * w // 2, (qx + 1) * w // 2
            y0, y1 = qy * h // 2, (qy + 1) * h // 2
            buf = b"".join(rgba[(y * w + x0) * 4:(y * w + x1) * 4] for y in range(y0, y1))
            quads.append((x1 - x0, y1 - y0, buf))
    with ThreadPoolExecutor(max_workers=4) as ex:
        res = list(ex.map(lambda q: enc(*q), quads))
    total = sum(r[0] for r in res)
    print(name, "quad_sum", total, "whole_fast", WHOLE_FAST[name],
          "diff_pct", round(100 * (total / WHOLE_FAST[name] - 1), 2),
          "quad_hdrs", [r[1] for r in res], "quad_sizes", [r[0] for r in res], flush=True)
    return {"item": name, "quad_sum": total, "whole_fast": WHOLE_FAST[name],
            "diff_pct": 100 * (total / WHOLE_FAST[name] - 1),
            "quad_hdrs": [r[1] for r in res], "quad_sizes": [r[0] for r in res]}
if __name__ == "__main__":
    items = sys.argv[1].split(",")
    out = [one(i) for i in items]
    json.dump(out, open(os.path.join(BASE, "quadrant.json"), "w"), indent=1)
