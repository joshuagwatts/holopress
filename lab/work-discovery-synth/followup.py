#!/usr/bin/env python3
"""Post-hoc verification for lane C (labelled post-hoc; gate already run).
1) Parse cathedral program from results.json, recompute full per-item H
   independently (validate()) vs MED/GAP/LS-lite.
2) Stronger baselines on cathedral: regime LS (per channel x act8),
   hand-simple program (med3 extrapolation + 3/4,3/8 prevres scaling).
3) Per-channel H breakdown cathedral (synth vs LS).
4) Transfer: cathedral program on other classes' items (sample H vs LS).
5) Roundtrip cathedral held items (helix, mirror) SHA-256.
6) Global per-channel GP program (pooled train items, all classes).
Creator: Joshua Garrett Watts / Holowatts."""
import json, os, re, numpy as np
import synth as S

BASE = os.path.dirname(os.path.abspath(__file__))
res = json.load(open(os.path.join(BASE, "results.json")))

def parse(s):
    toks = re.findall(r"[A-Za-z0-9_]+|[(),]", s)
    pos = [0]
    def rec():
        t = toks[pos[0]]; pos[0] += 1
        if pos[0] < len(toks) and toks[pos[0]] == "(":
            pos[0] += 1; args = [rec()]
            while toks[pos[0]] == ",":
                pos[0] += 1; args.append(rec())
            assert toks[pos[0]] == ")"; pos[0] += 1
            return tuple([t] + args)
        return ("leaf", S.LEAF_NAMES.index(t))
    tree = rec(); assert pos[0] == len(toks), s
    return tree

def parse_multi(prog):
    return [parse(p.strip()) for p in prog.split(" | ")]

out = {}
cath_trees = parse_multi(res["classes"]["cathedral"]["program"])
assert " | ".join(S.tstr(t) for t in cath_trees) == res["classes"]["cathedral"]["program"]
print("parsed cathedral program OK:", res["classes"]["cathedral"]["program"], flush=True)

train, held = S.CLASSES["cathedral"]
items = train + held
ls_w = {n: S.ls_fit(S.sample_item(n)) for n in items}
print("LS weights (Q8) per item ch0/ch1/ch2:")
for n in items:
    print(" ", n, [ls_w[n][c].tolist() for c in range(3)], flush=True)

# regime LS: per channel x act8
def regime_fit(d, ridge=10.0):
    X = np.concatenate([d["leaves"][:, :12].astype(np.float64),
                        np.ones((len(d["actual"]), 1))], axis=1)
    y = (d["actual"] - d["med"]).astype(np.float64)
    Wq = np.zeros((4, 8, 13), np.int64)
    for c in range(4):
        for a in range(8):
            m = (d["ch"] == c) & (d["actb"] == a)
            if m.sum() < 50: continue
            Xc, yc = X[m], y[m]
            A = Xc.T @ Xc + ridge * np.eye(13) * max(1, len(yc) // 1000)
            A[12, 12] -= ridge * max(1, len(yc) // 1000)
            try: w = np.linalg.solve(A, Xc.T @ yc)
            except np.linalg.LinAlgError: w = np.zeros(13)
            Wq[c, a] = np.round(w * 256).astype(np.int64)
    return Wq
def regime_pred(d, Wq):
    X = np.concatenate([d["leaves"][:, :12].astype(np.int64),
                        np.ones((len(d["actual"]), 1), np.int64)], axis=1)
    corr = np.zeros(len(d["actual"]), np.int64)
    for c in range(4):
        for a in range(8):
            m = (d["ch"] == c) & (d["actb"] == a)
            if m.any(): corr[m] = (X[m] @ Wq[c, a] + 128) >> 8
    return np.clip(d["med"].astype(np.int64) + corr, 0, 255).astype(np.int16)
reg_w = {n: regime_fit(S.sample_item(n)) for n in items}

L = S.L
hand = [("med3", ("add", L("eW"), L("dWW")), ("add", L("eN"), L("dNN")), L("zero")),
        ("avg", L("prevres"), ("shr1", L("prevres"))),
        ("shr1", ("sub", L("prevres"), ("shr2", L("prevres")))),
        L("zero")]
preds = {"med": lambda d, n: d["med"],
         "ls": lambda d, n: S.ls_pred(d, ls_w[n]),
         "ls_regime8": lambda d, n: regime_pred(d, reg_w[n]),
         "hand": lambda d, n: S.prog_pred_multi(hand, d),
         "synth": lambda d, n: S.prog_pred_multi(cath_trees, d)}
val = S.validate(items, preds)
for k in preds:
    print(f"cath full {k:12s} H={val[k][0]:.5f} per-item "
          + str({n: round(v[0], 4) for n, v in val[k][2].items()}), flush=True)
out["cathedral_verify"] = {k: {"H": val[k][0],
    "per_item": {n: v[0] for n, v in val[k][2].items()}} for k in preds}
out["cathedral_ls_weights_q8"] = {n: ls_w[n].tolist() for n in items}

# per-channel H on pooled cathedral sample
ds = {n: S.sample_item(n) for n in items}
pooled = S.pool([ds[n] for n in items])
# LS pooled needs per-item; compute residuals per item then pool by channel
def pooled_resid(fn):
    return np.concatenate([ds[n]["actual"] - fn(ds[n], n) for n in items])
resids = {"med": pooled_resid(lambda d, n: d["med"]),
          "ls": pooled_resid(lambda d, n: S.ls_pred(d, ls_w[n])),
          "ls_regime8": pooled_resid(lambda d, n: regime_pred(d, reg_w[n])),
          "hand": pooled_resid(lambda d, n: S.prog_pred_multi(hand, d)),
          "synth": pooled_resid(lambda d, n: S.prog_pred_multi(cath_trees, d))}
out["cathedral_per_channel_H_sample"] = {}
for k, r in resids.items():
    hs = []
    for c in range(4):
        m = pooled["ch"] == c
        sub = {"ctx511": pooled["actb"][m].astype(np.int32) * 511 + 255}
        hs.append(S.entropy_fast(sub, r[m]))
    out["cathedral_per_channel_H_sample"][k] = hs
    print(f"per-channel H {k:12s}", [round(x, 4) for x in hs], flush=True)

# transfer to other classes (sample, per item, synth-cath vs LS vs MED)
out["transfer_cathedral_program"] = {}
for cls, (tr, hd) in S.CLASSES.items():
    if cls == "cathedral": continue
    for n in tr + hd:
        d = S.sample_item(n)
        w = S.ls_fit(d)
        row = {"med": S.entropy_fast(d, d["actual"] - d["med"]),
               "ls": S.entropy_fast(d, d["actual"] - S.ls_pred(d, w)),
               "synth_cath": S.entropy_fast(d, d["actual"] - S.prog_pred_multi(cath_trees, d))}
        out["transfer_cathedral_program"][n] = row
        print(f"transfer {n:28s}", {k: round(v, 4) for k, v in row.items()}, flush=True)

# roundtrip held cathedral items with kept program
out["roundtrip"] = {}
for n in held:
    rt = S.roundtrip(n, cath_trees)
    out["roundtrip"][n] = rt
    print("roundtrip", rt, flush=True)

# global program
gitems = [n for tr, _ in S.CLASSES.values() for n in tr]
gds = {n: S.sample_item(n, cap_px=8000) for n in gitems}
gpool = S.pool([gds[n] for n in gitems])
gtrees, gfit, geval, _ = S.gp_search_multi(gpool, seed=999)
out["global"] = {"program": " | ".join(S.tstr(t) for t in gtrees),
                 "nodes": int(sum(S.tsize(t) for t in gtrees)),
                 "gp_evals": geval, "train_fitness_mean_ch": gfit}
print("global", out["global"], flush=True)
# global program sample H per class train items vs LS (sample)
out["global_sample_H"] = {}
for cls, (tr, hd) in S.CLASSES.items():
    for n in tr:
        d = S.sample_item(n); w = S.ls_fit(d)
        out["global_sample_H"][n] = {
            "ls": S.entropy_fast(d, d["actual"] - S.ls_pred(d, w)),
            "global_synth": S.entropy_fast(d, d["actual"] - S.prog_pred_multi(gtrees, d))}
        print(f"global-sample {n:28s}", {k: round(v, 4) for k, v in out["global_sample_H"][n].items()}, flush=True)

res["followup"] = out
json.dump(res, open(os.path.join(BASE, "results.json"), "w"), indent=1, default=str)
print("done")
