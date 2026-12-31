#!/usr/bin/env python3
"""HoloPress leap gate 1: offline learned probability prototype.
Creator: Joshua Garrett Watts / Holowatts. Clean-room, numpy/PIL only.
Joint per-pixel MLP: causal features -> 2-comp logistic mixture per
subtract-green channel (G, R-G, B-G) over MED residuals, plus same-pixel
cross-channel residual correction. Train ONLY on Joshua's corpus-drive
photos + self-generated procedural tiles. Kodak = test only.
"""
import os, json, math, time, sys
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")
import numpy as np
from PIL import Image

ROOT = os.path.expanduser("~/workspace/holopress")
OUT = os.path.join(ROOT, "work-leap-learn")
TRAIN_FILES = ["photo-cover-1.jpg", "photo-phone-1.jpg", "photo-phone-2.jpg",
               "photo-phone-3.jpg", "photo-png-1.png"]   # Joshua's files
VAL_FILE = "photo-phone-4.jpg"                            # whole-image holdout
NF = 47

def load_rgb(path):
    im = Image.open(path).convert("RGB")
    return np.asarray(im).astype(np.uint8)

def to_transform(rgb):
    """rgb int16 HxWx3 -> T: G, R-G, B-G int16"""
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    return np.stack([g, r - g, b - g], axis=-1)

def med(a, b, c):
    # median(a, b, a+b-c) == clamp(a+b-c, min(a,b), max(a,b))
    return np.minimum(np.maximum(a + b - c, np.minimum(a, b)), np.maximum(a, b))

def features(T):
    """T int16 HxWx3 -> X float32 (H*W,47), R int16 (H*W,3) residuals vs MED.
    Neighbors edge-replicated (decoder-known)."""
    H, W, _ = T.shape
    P = np.pad(T, ((2, 2), (2, 2), (0, 0)), mode="edge").astype(np.int32)
    c  = P[2:2+H, 2:2+W]
    w  = P[2:2+H, 1:1+W];  n  = P[1:1+H, 2:2+W]
    nw = P[1:1+H, 1:1+W];  ne = P[1:1+H, 3:3+W]
    ww = P[2:2+H, 0:0+W];  nn = P[0:0+H, 2:2+W]
    pred = med(w, n, nw)
    res = c - pred
    # neighbor residuals: res at W,N,NW,NE,WW,NN via shifted res plane (edge pad)
    RP = np.pad(res, ((2, 2), (2, 2), (0, 0)), mode="edge")
    rw = RP[2:2+H, 1:1+W]; rn = RP[1:1+H, 2:2+W]
    rnw = RP[1:1+H, 1:1+W]; rne = RP[1:1+H, 3:3+W]
    rww = RP[2:2+H, 0:0+W]; rnn = RP[0:0+H, 2:2+W]
    def cl(a, s, m=3.0):
        return np.clip(a / s, -m, m).astype(np.float32)
    cols = []
    for ch in range(3):
        cols += [cl(w[..., ch]-pred[..., ch], 24), cl(n[..., ch]-pred[..., ch], 24),
                 cl(nw[..., ch]-pred[..., ch], 24), cl(ne[..., ch]-pred[..., ch], 24),
                 cl(rw[..., ch], 12), cl(rn[..., ch], 12),
                 cl(rnw[..., ch], 12), cl(rne[..., ch], 12),
                 cl(np.abs(w[..., ch]-nw[..., ch]), 24, 3),
                 cl(np.abs(n[..., ch]-nw[..., ch]), 24, 3),
                 cl(np.abs(ne[..., ch]-n[..., ch]), 24, 3)]
    act = (np.abs(rw) + np.abs(rn)).mean(axis=-1)
    cols += [cl(pred[..., 0]-127.5, 127.5, 1.2), cl(pred[..., 1], 96, 2),
             cl(pred[..., 2], 96, 2), cl(act, 12),
             cl(np.maximum(np.abs(rw[..., 0]), np.abs(rn[..., 0])), 12),
             (w[..., 0] == n[..., 0]).astype(np.float32),
             (w[..., 0] == nw[..., 0]).astype(np.float32),
             (w[..., 1] == n[..., 1]).astype(np.float32),
             np.broadcast_to((np.arange(W) == 0).astype(np.float32), (H, W)).copy(),
             np.broadcast_to((np.arange(H) == 0).astype(np.float32)[:, None], (H, W)).copy(),
             cl(rw[..., 0] + rn[..., 0], 24), cl(rww[..., 0] + rnn[..., 0], 24),
             cl(rw[..., 1] + rn[..., 1], 24), cl(rw[..., 2] + rn[..., 2], 24)]
    X = np.stack(cols, axis=-1).reshape(-1, NF).astype(np.float32)
    return X, res.reshape(-1, 3).astype(np.float32)

# ---------------- model ----------------
class Net:
    def __init__(self, H=80, seed=0, mixture=True):
        rng = np.random.default_rng(seed)
        self.H, self.mixture = H, mixture
        self.W1 = (rng.standard_normal((NF, H)) * math.sqrt(2/NF)).astype(np.float32)
        self.b1 = np.zeros(H, np.float32)
        self.W2 = (rng.standard_normal((H, H)) * math.sqrt(2/H)).astype(np.float32)
        self.b2 = np.zeros(H, np.float32)
        self.W3 = (rng.standard_normal((H, 15)) * 0.02).astype(np.float32)
        self.b3 = np.tile(np.array([0, 0.8, 0, 2.0, 1.0], np.float32), 3)
        self.extra = np.zeros(6, np.float32)  # cross-channel correction
        self.names = ["W1", "b1", "W2", "b2", "W3", "b3", "extra"]
    def params(self):
        return sum(getattr(self, n).size for n in self.names)
    def macs_px(self):
        return NF*self.H + self.H*self.H + self.H*15
    def forward(self, X):
        h1 = np.maximum(X @ self.W1 + self.b1, 0)
        h2 = np.maximum(h1 @ self.W2 + self.b2, 0)
        out = h2 @ self.W3 + self.b3
        return out, (X, h1, h2)
    def save(self, path):
        np.savez(path, H=self.H, mixture=self.mixture,
                 **{n: getattr(self, n) for n in self.names})
    @staticmethod
    def load(path):
        d = np.load(path)
        net = Net(int(d["H"]), mixture=bool(d["mixture"]))
        for n in net.names:
            setattr(net, n, d[n].astype(np.float32))
        return net

def sigmoid(x):
    return 1.0 / (1.0 + np.exp(-np.clip(x, -30, 30)))

def apply_extra(out, R, extra):
    """out (N,15) copy adjusted by same-pixel prev-channel residuals R (N,3).
    Returns adjusted out and helper arrays for grad."""
    o = out.copy()
    t0 = np.tanh(R[:, 0] / 6.0); t1 = np.tanh(R[:, 1] / 6.0)
    m0 = np.minimum(np.abs(R[:, 0]), 32) / 32.0
    m1 = np.minimum(np.abs(R[:, 1]), 32) / 32.0
    # ch1 = cols 5..9, ch2 = cols 10..14 ; mu cols +0,+2 ; logs +1,+3
    dmu1 = extra[0] * t0;            dls1 = extra[1] * m0
    dmu2 = extra[2] * t0 + extra[3] * t1
    dls2 = extra[4] * m0 + extra[5] * m1
    o[:, 5] += dmu1; o[:, 7] += dmu1; o[:, 6] += dls1; o[:, 8] += dls1
    o[:, 10] += dmu2; o[:, 12] += dmu2; o[:, 11] += dls2; o[:, 13] += dls2
    return o, (t0, t1, m0, m1)

def nll_and_grad_out(out, R, mixture=True):
    """Mean bits/subpixel and d(mean nll nats)/d out. out already extra-adjusted."""
    N = R.shape[0]
    o = out.reshape(N, 3, 5)
    r = R
    total_bits = 0.0
    gout = np.zeros_like(o)
    for ch in range(3):
        mu1 = np.clip(o[:, ch, 0], -64, 64); ls1 = np.clip(o[:, ch, 1], -1.5, 5.0)
        s1 = np.exp(ls1)
        a1 = (r[:, ch] + 0.5 - mu1) / s1; b1 = (r[:, ch] - 0.5 - mu1) / s1
        sa1, sb1 = sigmoid(a1), sigmoid(b1)
        p1 = np.maximum(sa1 - sb1, 1e-12)
        if mixture:
            mu2 = np.clip(o[:, ch, 2], -64, 64); ls2 = np.clip(o[:, ch, 3], -1.5, 5.0)
            s2 = np.exp(ls2)
            a2 = (r[:, ch] + 0.5 - mu2) / s2; b2 = (r[:, ch] - 0.5 - mu2) / s2
            sa2, sb2 = sigmoid(a2), sigmoid(b2)
            p2 = np.maximum(sa2 - sb2, 1e-12)
            w = sigmoid(o[:, ch, 4])
            p = w * p1 + (1 - w) * p2
        else:
            p = p1; w = np.ones_like(p1)
        # freq floor: mix with uniform over alphabet (~1021) at 2^-14 level
        p = np.maximum(p, 1.0 / 65536.0)
        total_bits += float(-np.log2(p).sum())
        dLdp = -1.0 / (p * 3 * N)          # mean nats per subpixel
        dsa1 = sa1 * (1 - sa1); dsb1 = sb1 * (1 - sb1)
        dp1_dmu = -(dsa1 - dsb1) / s1
        dp1_dls = -(a1 * dsa1 - b1 * dsb1)
        gout[:, ch, 0] = dLdp * w * dp1_dmu
        gout[:, ch, 1] = dLdp * w * dp1_dls
        if mixture:
            dsa2 = sa2 * (1 - sa2); dsb2 = sb2 * (1 - sb2)
            gout[:, ch, 2] = dLdp * (1 - w) * (-(dsa2 - dsb2) / s2)
            gout[:, ch, 3] = dLdp * (1 - w) * (-(a2 * dsa2 - b2 * dsb2))
            gout[:, ch, 4] = dLdp * (p1 - p2) * w * (1 - w)
    return total_bits / (3 * N), gout.reshape(N, 15)

def loss_grad(net, X, R):
    out, (x, h1, h2) = net.forward(X)
    oadj, (t0, t1, m0, m1) = apply_extra(out, R, net.extra)
    bits, gout = nll_and_grad_out(oadj, R, net.mixture)
    gextra = np.zeros(6, np.float32)
    gmu1 = gout[:, 5] + gout[:, 7]; gls1 = gout[:, 6] + gout[:, 8]
    gmu2 = gout[:, 10] + gout[:, 12]; gls2 = gout[:, 11] + gout[:, 13]
    gextra[0] = np.sum(gmu1 * t0); gextra[1] = np.sum(gls1 * m0)
    gextra[2] = np.sum(gmu2 * t0); gextra[3] = np.sum(gmu2 * t1)
    gextra[4] = np.sum(gls2 * m0); gextra[5] = np.sum(gls2 * m1)
    grads = {"extra": gextra, "W3": h2.T @ gout, "b3": gout.sum(0)}
    gh2 = (gout @ net.W3.T) * (h2 > 0)
    grads["W2"] = h1.T @ gh2; grads["b2"] = gh2.sum(0)
    gh1 = (gh2 @ net.W2.T) * (h1 > 0)
    grads["W1"] = x.T @ gh1; grads["b1"] = gh1.sum(0)
    return bits, grads

def eval_bits(net, X, R, chunk=65536):
    tot, n = 0.0, 0
    for i in range(0, len(X), chunk):
        out, _ = net.forward(X[i:i+chunk])
        oadj, _ = apply_extra(out, R[i:i+chunk], net.extra)
        bits, _ = nll_and_grad_out(oadj, R[i:i+chunk], net.mixture)
        tot += bits * 3 * len(X[i:i+chunk]); n += 3 * len(X[i:i+chunk])
    return tot / n

# ---------------- data ----------------
class Data:
    def __init__(self):
        self.train = [load_rgb(os.path.join(ROOT, "corpus-drive", f)) for f in TRAIN_FILES]
        self.val = load_rgb(os.path.join(ROOT, "corpus-drive", VAL_FILE))
        print("train px", [a.shape for a in self.train], "val", self.val.shape, flush=True)
    def tile(self, rng, size=192):
        if rng.random() < 0.15:
            return procedural(rng, size)
        img = self.train[rng.integers(len(self.train))]
        H, W = img.shape[:2]
        y = rng.integers(0, H - size); x = rng.integers(0, W - size)
        t = img[y:y+size, x:x+size].astype(np.int16)
        k = rng.integers(8)  # flips/transpose
        if k & 1: t = t[:, ::-1]
        if k & 2: t = t[::-1]
        if k & 4: t = np.transpose(t, (1, 0, 2))
        t = np.ascontiguousarray(t, dtype=np.float32)
        u = rng.random()
        if u < 0.12:      # blur
            t = (t + np.roll(t, 1, 0) + np.roll(t, -1, 0) +
                 np.roll(t, 1, 1) + np.roll(t, -1, 1)) / 5.0
        elif u < 0.22:    # sharpen
            blur = (np.roll(t, 1, 0) + np.roll(t, -1, 0) +
                    np.roll(t, 1, 1) + np.roll(t, -1, 1)) / 4.0
            t = t + 0.6 * (t - blur)
        if rng.random() < 0.25:  # gain
            t = t * rng.uniform(0.8, 1.2) + rng.uniform(-8, 8)
        sigma = rng.choice([0, 0, 0.5, 1.0, 1.5, 2.5, 4.0])
        if sigma > 0:
            t = t + rng.standard_normal(t.shape).astype(np.float32) * sigma
        return np.clip(np.round(t), 0, 255).astype(np.int16)
    def val_XR(self, noisy=False):
        rng = np.random.default_rng(123)
        Xs, Rs = [], []
        H, W = self.val.shape[:2]
        for (y, x) in [(0, 0), (H-384, W-384)]:
            t = self.val[y:y+384, x:x+384].astype(np.float32)
            if noisy:
                t = t + rng.standard_normal(t.shape).astype(np.float32) * 2.0
                t = np.clip(np.round(t), 0, 255)
            X, R = features(to_transform(t.astype(np.int16)))
            Xs.append(X); Rs.append(R)
        return np.concatenate(Xs), np.concatenate(Rs)

def procedural(rng, size):
    """Self-generated shader-like / fBm / shapes tile, RGB int16."""
    yy, xx = np.mgrid[0:size, 0:size].astype(np.float32) / size
    kind = rng.integers(4)
    chans = []
    for c in range(3):
        if kind == 0:  # fBm value noise
            img = np.zeros((size, size), np.float32); amp, tot = 1.0, 0.0
            for octv in range(6):
                g = 2 ** (octv + 1)
                grid = rng.standard_normal((g + 1, g + 1)).astype(np.float32)
                up = np.asarray(Image.fromarray(
                    ((grid - grid.min()) / (np.ptp(grid) + 1e-6) * 255).astype(np.uint8)
                ).resize((size, size), Image.BILINEAR), np.float32) / 255.0
                img += amp * up; tot += amp; amp *= 0.55
            chans.append(img / tot)
        elif kind == 1:  # sinusoidal interference (shader-like)
            f1, f2, ph = rng.uniform(2, 30, 3)
            chans.append(0.5 + 0.5 * np.sin(6.28 * (f1 * xx + f2 * yy) + ph +
                         2.0 * np.sin(6.28 * rng.uniform(1, 5) * yy)))
        elif kind == 2:  # smooth gradient + shapes
            img = rng.uniform(0, 1) * xx + rng.uniform(0, 1) * yy
            for _ in range(12):
                cy, cx, r = rng.uniform(0, 1, 3)
                img = np.where((yy - cy) ** 2 + (xx - cx) ** 2 < (r * 0.3) ** 2,
                               rng.uniform(0, 1), img)
            chans.append(img)
        else:  # stripes/checker + gradient
            f = rng.integers(4, 40)
            chans.append(0.5 + 0.4 * np.sign(np.sin(6.28 * f * (xx + rng.uniform(-.3, .3) * yy)))
                         + 0.2 * xx)
    base = rng.uniform(40, 200); span = rng.uniform(40, 160)
    rgb = np.stack(chans, -1) * span + base
    sigma = rng.choice([0, 0.5, 1.0, 2.0, 3.0])
    if sigma: rgb += rng.standard_normal(rgb.shape).astype(np.float32) * sigma
    return np.clip(np.round(rgb), 0, 255).astype(np.int16)

# ---------------- training ----------------
def train(data, budget_px, H=80, mixture=True, seed=0, lr=3e-3, tile=192, log=True):
    rng = np.random.default_rng(seed)
    net = Net(H, seed=seed, mixture=mixture)
    m = {n: np.zeros_like(getattr(net, n)) for n in net.names}
    v = {n: np.zeros_like(getattr(net, n)) for n in net.names}
    steps = max(1, budget_px // (tile * tile))
    t0 = time.time()
    for step in range(1, steps + 1):
        X, R = features(to_transform(data.tile(rng, tile)))
        bits, grads = loss_grad(net, X, R)
        # weight decay on matrices
        for n in ["W1", "W2", "W3"]:
            grads[n] = grads[n] + 1e-5 * getattr(net, n)
        gn = math.sqrt(sum(float((g ** 2).sum()) for g in grads.values()))
        scale = min(1.0, 5.0 / (gn + 1e-9))
        cur_lr = lr * (0.1 + 0.9 * 0.5 * (1 + math.cos(math.pi * step / steps)))
        for n in net.names:
            g = grads[n] * scale
            m[n] = 0.9 * m[n] + 0.1 * g
            v[n] = 0.999 * v[n] + 0.001 * g * g
            mh = m[n] / (1 - 0.9 ** step); vh = v[n] / (1 - 0.999 ** step)
            setattr(net, n, getattr(net, n) - cur_lr * mh / (np.sqrt(vh) + 1e-8))
        if log and (step % max(1, steps // 10) == 0 or step == 1):
            print(f"  step {step}/{steps} train_bits {bits:.4f} "
                  f"({time.time()-t0:.0f}s)", flush=True)
    return net, steps * tile * tile

def kodak_eval(net, names=None):
    per = {}
    for i in range(1, 25):
        name = f"kodim{i:02d}.png"
        if names and name not in names: continue
        rgb = load_rgb(os.path.join(ROOT, "work-kodak", "kodak", name))
        X, R = features(to_transform(rgb.astype(np.int16)))
        per[name] = eval_bits(net, X, R)
    vals = list(per.values())
    return float(np.mean(vals)), per   # equal size images: mean == overall

def classical_baseline(data):
    """MED + per-channel activity-bucket logistic scale fitted on train tiles."""
    rng = np.random.default_rng(7)
    # collect residuals + activity (feature 36 *12) from 40 train tiles
    Rs, acts = [], []
    for _ in range(40):
        X, R = features(to_transform(data.tile(rng, 256)))
        Rs.append(R); acts.append(X[:, 36] * 12)
    R = np.concatenate(Rs); act = np.concatenate(acts)
    edges = np.array([0, 0.5, 1, 1.5, 2, 3, 4, 6, 9, 13, 20, 1e9])
    bucket = np.searchsorted(edges, act) - 1
    scales = np.ones((3, len(edges) - 1))
    for ch in range(3):
        for b in range(len(edges) - 1):
            sel = R[bucket == b, ch]
            if len(sel) > 200:
                # fit logistic scale by grid on NLL
                cand = np.exp(np.linspace(-1, 4, 101))
                best = min(cand, key=lambda s: -np.log(np.maximum(
                    sigmoid((sel + .5) / s) - sigmoid((sel - .5) / s), 1e-12)).mean())
                scales[ch, b] = best
    def ev(rgb):
        X, R = features(to_transform(rgb.astype(np.int16)))
        act = X[:, 36] * 12
        bk = np.clip(np.searchsorted(edges, act) - 1, 0, len(edges) - 2)
        tot = 0.0
        for ch in range(3):
            s = scales[ch, bk]
            p = np.maximum(sigmoid((R[:, ch] + .5) / s) -
                           sigmoid((R[:, ch] - .5) / s), 1 / 65536)
            tot += float(-np.log2(p).sum())
        return tot / (3 * len(R))
    kod = [ev(load_rgb(os.path.join(ROOT, "work-kodak", "kodak", f"kodim{i:02d}.png")))
           for i in range(1, 25)]
    val = ev(data.val[:1024, :1024])
    return float(np.mean(kod)), float(val)

if __name__ == "__main__":
    stage = sys.argv[1] if len(sys.argv) > 1 else "smoke"
    if stage == "gradcheck":
        rng = np.random.default_rng(0)
        net = Net(16, seed=1)
        X = rng.standard_normal((64, NF)).astype(np.float32)
        R = rng.integers(-20, 21, (64, 3)).astype(np.float32)
        bits, grads = loss_grad(net, X, R)
        # numeric check few entries (loss in nats = bits*ln2)
        for name, idx in [("W1", (0, 0)), ("W2", (3, 5)), ("W3", (2, 7)),
                          ("b3", (6,)), ("extra", (0,)), ("extra", (3,))]:
            p = getattr(net, name); orig = p[idx]; eps = 1e-3
            p[idx] = orig + eps; b1, _ = loss_grad(net, X, R)
            p[idx] = orig - eps; b2, _ = loss_grad(net, X, R)
            p[idx] = orig
            num = (b1 - b2) * math.log(2) / (2 * eps)
            print(name, idx, "analytic", float(grads[name][idx]), "numeric", num)
    elif stage == "smoke":
        data = Data()
        net, seen = train(data, 192*192*30, H=80)
        Xv, Rv = data.val_XR()
        print("val bpsp", eval_bits(net, Xv, Rv), "params", net.params(),
              "macs/px", net.macs_px())

def run_train():
    data = Data()
    Xv, Rv = data.val_XR()
    Xvn, Rvn = data.val_XR(noisy=True)
    print("val px", len(Xv), flush=True)
    rng = np.random.default_rng(0)
    net = Net(80, seed=0, mixture=True)
    m = {n: np.zeros_like(getattr(net, n)) for n in net.names}
    v = {n: np.zeros_like(getattr(net, n)) for n in net.names}
    BATCH, TILE, STEPS = 16384, 256, 256
    ckpts = {16: "0.26M", 32: "0.52M", 64: "1.05M", 128: "2.10M", 256: "4.19M"}
    hist = []
    print("init val", eval_bits(net, Xv, Rv), flush=True)
    t0 = time.time(); ema = None
    for step in range(1, STEPS + 1):
        X, R = features(to_transform(data.tile(rng, TILE)))
        idx = rng.choice(len(X), BATCH, replace=False)
        X, R = X[idx], R[idx]
        bits, grads = loss_grad(net, X, R)
        ema = bits if ema is None else 0.95 * ema + 0.05 * bits
        for n in ["W1", "W2", "W3"]:
            grads[n] = grads[n] + 1e-5 * getattr(net, n)
        gn = math.sqrt(sum(float((g ** 2).sum()) for g in grads.values()))
        scale = min(1.0, 5.0 / (gn + 1e-9))
        lr = 3e-3 * (0.08 + 0.92 * 0.5 * (1 + math.cos(math.pi * step / STEPS)))
        for n in net.names:
            g = grads[n] * scale
            m[n] = 0.9 * m[n] + 0.1 * g
            v[n] = 0.999 * v[n] + 0.001 * g * g
            mh = m[n] / (1 - 0.9 ** step); vh = v[n] / (1 - 0.999 ** step)
            setattr(net, n, getattr(net, n) - lr * mh / (np.sqrt(vh) + 1e-8))
        if step % 16 == 0 or step == 1:
            print(f"step {step}/{STEPS} train_ema {ema:.4f} lr {lr:.2e} "
                  f"{time.time()-t0:.0f}s", flush=True)
        if step in ckpts:
            vb = eval_bits(net, Xv, Rv); vbn = eval_bits(net, Xvn, Rvn)
            net.save(os.path.join(OUT, f"ckpt_{ckpts[step]}.npz"))
            hist.append(dict(samples=step * BATCH, label=ckpts[step],
                             train_ema=ema, val_bpsp=vb, val_noisy_bpsp=vbn,
                             elapsed_s=time.time() - t0))
            print("CKPT", hist[-1], flush=True)
            json.dump(hist, open(os.path.join(OUT, "train_hist.json"), "w"), indent=1)
    print("done", time.time() - t0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "train":
    run_train()

def run_resume():
    """Resume from ckpt_2.10M after VM restart killed step ~208.
    Adam moments reset; LR cosine 1.6e-3 -> 2.4e-4 over 128 steps."""
    data = Data()
    Xv, Rv = data.val_XR(); Xvn, Rvn = data.val_XR(noisy=True)
    rng = np.random.default_rng(1000)
    net = Net.load(os.path.join(OUT, "ckpt_2.10M.npz"))
    m = {n: np.zeros_like(getattr(net, n)) for n in net.names}
    v = {n: np.zeros_like(getattr(net, n)) for n in net.names}
    BATCH, TILE, STEPS, BASE = 16384, 256, 128, 2097152
    ckpts = {64: "3.15M", 128: "4.19M"}
    hist = json.load(open(os.path.join(OUT, "train_hist.json")))
    t0 = time.time(); ema = None
    for step in range(1, STEPS + 1):
        X, R = features(to_transform(data.tile(rng, TILE)))
        idx = rng.choice(len(X), BATCH, replace=False)
        X, R = X[idx], R[idx]
        bits, grads = loss_grad(net, X, R)
        ema = bits if ema is None else 0.95 * ema + 0.05 * bits
        for n in ["W1", "W2", "W3"]:
            grads[n] = grads[n] + 1e-5 * getattr(net, n)
        gn = math.sqrt(sum(float((g ** 2).sum()) for g in grads.values()))
        scale = min(1.0, 5.0 / (gn + 1e-9))
        lr = 2.4e-4 + (1.6e-3 - 2.4e-4) * 0.5 * (1 + math.cos(math.pi * step / STEPS))
        for n in net.names:
            g = grads[n] * scale
            m[n] = 0.9 * m[n] + 0.1 * g
            v[n] = 0.999 * v[n] + 0.001 * g * g
            mh = m[n] / (1 - 0.9 ** step); vh = v[n] / (1 - 0.999 ** step)
            setattr(net, n, getattr(net, n) - lr * mh / (np.sqrt(vh) + 1e-8))
        if step % 16 == 0 or step == 1:
            print(f"resume step {step}/{STEPS} train_ema {ema:.4f} lr {lr:.2e} "
                  f"{time.time()-t0:.0f}s", flush=True)
        if step in ckpts:
            vb = eval_bits(net, Xv, Rv); vbn = eval_bits(net, Xvn, Rvn)
            net.save(os.path.join(OUT, f"ckpt_{ckpts[step]}.npz"))
            hist.append(dict(samples=BASE + step * BATCH, label=ckpts[step],
                             train_ema=ema, val_bpsp=vb, val_noisy_bpsp=vbn,
                             elapsed_s=None, resumed=True))
            print("CKPT", hist[-1], flush=True)
            json.dump(hist, open(os.path.join(OUT, "train_hist.json"), "w"), indent=1)
    print("done", time.time() - t0)

if __name__ == "__main__" and len(sys.argv) > 1 and sys.argv[1] == "resume":
    run_resume()
