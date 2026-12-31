#!/usr/bin/env python3
"""Train the HoloPress neural photo base model and fit per-image adapters.

The integer C codec is the source of truth. This script writes weight files
that src/hp_neural.c loads. CUDA is used when torch.cuda.is_available().
"""
import argparse, os, struct, subprocess, sys
import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

HIDDEN, STATE, FEAT = 32, 8, 16

def device():
    return torch.device("cuda" if torch.cuda.is_available() else "cpu")

class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.l1 = nn.Linear(FEAT, HIDDEN)
        self.l2 = nn.Linear(HIDDEN + STATE * 4, HIDDEN)
        self.heads = nn.ModuleList([nn.Linear(HIDDEN, 2) for _ in range(3)])
        # rank-2 adapter on layer 2, fitted per image and stored in the stream
        self.a = nn.Parameter(torch.zeros(HIDDEN, 2))
        self.b = nn.Parameter(torch.zeros(2, HIDDEN + STATE * 4))
        self.head_bias = nn.Parameter(torch.zeros(3, 2))

    def forward_pixel(self, feat, neigh_states):
        h1 = torch.sigmoid(self.l1(feat))
        inp = torch.cat([h1, neigh_states], dim=-1)
        h2 = torch.sigmoid(self.l2(inp) + (inp @ self.b.t()) @ self.a.t())
        outs = [head(h2) + self.head_bias[c] for c, head in enumerate(self.heads)]
        return h2, outs

def med(a, b, c):
    mn, mx = min(a, b), max(a, b)
    if c >= mx: return mn
    if c <= mn: return mx
    return a + b - c

def features(im, x, y, ch):
    h, w, _ = im.shape
    def p(xx, yy, cc):
        if xx < 0 or yy < 0 or xx >= w: return 0
        return int(im[yy, xx, cc])
    W = p(x-1, y, ch) if x else 0
    N = p(x, y-1, ch) if y else 0
    NW = p(x-1, y-1, ch) if x and y else 0
    NE = p(x+1, y-1, ch) if y and x+1 < w else N
    WW = p(x-2, y, ch) if x > 1 else W
    NN = p(x, y-2, ch) if y > 1 else N
    return [
        W, N, NW, NE, WW, NN, med(W, N, NW),
        W-NW, N-NW, N-NE,
        p(x, y, 0) if ch > 0 else 0,
        p(x, y, 1) if ch > 1 else 0,
        p(x-1, y, 0) if ch > 0 and x else 0,
        p(x, y-1, 0) if y else 0,
        ch, (x*3+y) & 255,
    ]

def image_loss(net, im, dev, max_pixels=4096):
    h, w, _ = im.shape
    states = torch.zeros(h, w, STATE, device=dev)
    loss = 0.0
    n = 0
    step = max(1, (h*w)//max_pixels)
    for y in range(h):
        for x in range(w):
            if ((y*w+x) % step) != 0:
                # still update state cheaply with zeros so later pixels see a state
                continue
            neigh = []
            for xx, yy in ((x-1,y),(x,y-1),(x-1,y-1),(x+1,y-1)):
                if 0 <= xx < w and 0 <= yy < h:
                    neigh.append(states[yy, xx])
                else:
                    neigh.append(torch.zeros(STATE, device=dev))
            ns = torch.cat(neigh)
            last_h = None
            for ch in range(3):
                feat = torch.tensor(features(im, x, y, ch), dtype=torch.float32, device=dev) / 255.0
                h2, outs = net.forward_pixel(feat, ns)
                last_h = h2
                base = features(im, x, y, ch)[6]
                mean = base + outs[ch][0] * 16.0
                scale = F.softplus(outs[ch][1]) + 0.5
                target = torch.tensor(float(im[y, x, ch]), device=dev)
                # discretized logistic nll, tails ignored for training speed
                loss = loss + 0.5 * ((target - mean) / scale) ** 2 + torch.log(scale)
                n += 1
            if last_h is not None:
                states[y, x] = last_h[:STATE].detach()
    return loss / max(n, 1)

def q8(t, scale=32.0):
    q = torch.clamp(torch.round(t.detach().cpu() * scale), -127, 127).to(torch.int8)
    return q.numpy()

def export_base(net, path):
    # Match C load order. Float weights are scaled into int8; biases stay int32.
    w1 = q8(net.l1.weight)
    b1 = torch.round(net.l1.bias.detach().cpu() * 32).to(torch.int32).numpy()
    w2 = q8(net.l2.weight)
    b2 = torch.round(net.l2.bias.detach().cpu() * 32).to(torch.int32).numpy()
    wh = np.stack([q8(h.weight) for h in net.heads], axis=0)
    bh = np.stack([torch.round(h.bias.detach().cpu() * 256).to(torch.int32).numpy() for h in net.heads], axis=0)
    with open(path, "wb") as f:
        f.write(w1.tobytes()); f.write(b1.tobytes())
        f.write(w2.tobytes()); f.write(b2.tobytes())
        f.write(wh.tobytes()); f.write(bh.tobytes())

def export_adapter(net, path):
    a = q8(net.a, 32)
    b = q8(net.b, 32)
    hb = torch.round(net.head_bias.detach().cpu() * 256).to(torch.int16).numpy()
    with open(path, "wb") as f:
        f.write(a.tobytes()); f.write(b.tobytes()); f.write(hb.tobytes())

def load_rgba(path, w, h):
    raw = np.fromfile(path, np.uint8)
    return raw.reshape(h, w, 4)

def train(args):
    dev = device()
    print("device", dev, flush=True)
    net = Net().to(dev)
    opt = torch.optim.Adam([p for n,p in net.named_parameters() if n not in ("a","b","head_bias")], lr=1e-3)
    images = []
    for spec in args.images:
        path, w, h = spec.split(":")
        images.append(load_rgba(path, int(w), int(h)))
    if not images:
        raise SystemExit("no training images")
    for step in range(args.steps):
        im = images[step % len(images)]
        # random crop keeps CPU training bounded
        h, w, _ = im.shape
        ch, cw = min(64, h), min(64, w)
        y0 = 0 if h==ch else np.random.randint(0, h-ch+1)
        x0 = 0 if w==cw else np.random.randint(0, w-cw+1)
        crop = im[y0:y0+ch, x0:x0+cw]
        loss = image_loss(net, crop, dev, max_pixels=512)
        opt.zero_grad(); loss.backward(); opt.step()
        if step % 20 == 0:
            print(f"step {step} loss {float(loss):.4f}", flush=True)
    export_base(net, args.out)
    print("wrote", args.out, flush=True)

def fit(args):
    dev = device()
    print("device", dev, flush=True)
    net = Net().to(dev)
    # start adapter at zero; base weights stay frozen
    for n,p in net.named_parameters():
        p.requires_grad = n in ("a", "b", "head_bias")
    im = load_rgba(args.image, args.w, args.h)
    opt = torch.optim.Adam([net.a, net.b, net.head_bias], lr=args.lr)
    for step in range(args.steps):
        loss = image_loss(net, im, dev, max_pixels=args.pixels)
        opt.zero_grad(); loss.backward(); opt.step()
        if step % 10 == 0:
            print(f"fit {step} loss {float(loss):.4f}", flush=True)
    export_adapter(net, args.out)
    print("wrote", args.out, flush=True)

def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    t = sub.add_parser("train")
    t.add_argument("--images", nargs="+", required=True, help="path:W:H")
    t.add_argument("--steps", type=int, default=200)
    t.add_argument("--out", required=True)
    f = sub.add_parser("fit")
    f.add_argument("--image", required=True)
    f.add_argument("--w", type=int, required=True)
    f.add_argument("--h", type=int, required=True)
    f.add_argument("--steps", type=int, default=40)
    f.add_argument("--pixels", type=int, default=1024)
    f.add_argument("--lr", type=float, default=1e-2)
    f.add_argument("--out", required=True)
    args = ap.parse_args()
    if args.cmd == "train": train(args)
    else: fit(args)

if __name__ == "__main__":
    main()
