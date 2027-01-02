#!/usr/bin/env python3
"""Encode with classical HoloPress and the neural photo mode; keep the smaller stream.

Neural mode is HP10: magic HP10, then the HN1 payload from hpneural, then the
classical stream is discarded when the neural stream is smaller. Decode accepts
HP4-HP9 through the classical decoder and HP10 through hpneural.
"""
import argparse, os, struct, subprocess, sys, tempfile, time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

def run(cmd, data):
    r = subprocess.run(cmd, input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    return r

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("mode", choices=["e", "d"])
    ap.add_argument("w", nargs="?", type=int)
    ap.add_argument("h", nargs="?", type=int)
    ap.add_argument("--model", default=os.path.join(ROOT, "models", "hp_neural_base.bin"))
    ap.add_argument("--classical", default=os.path.join(ROOT, "holopress"))
    ap.add_argument("--neural", default=os.path.join(ROOT, "hpneural"))
    ap.add_argument("--fit-steps", type=int, default=20)
    ap.add_argument("--no-fit", action="store_true")
    args = ap.parse_args()
    raw = sys.stdin.buffer.read()
    if args.mode == "d":
        if raw.startswith(b"HP10"):
            model = args.model
            r = run([args.neural, "d", model], raw[4:])
            sys.stdout.buffer.write(r.stdout)
            sys.stderr.buffer.write(r.stderr)
            sys.exit(r.returncode)
        r = run([args.classical, "d"], raw)
        sys.stdout.buffer.write(r.stdout)
        sys.stderr.buffer.write(r.stderr)
        sys.exit(r.returncode)

    w, h = args.w, args.h
    t0 = time.time()
    classical = run([args.classical, "e", str(w), str(h)], raw)
    if classical.returncode != 0:
        sys.stderr.buffer.write(classical.stderr)
        sys.exit(classical.returncode)
    best = classical.stdout
    note = f"classical {len(best)}"
    opaque = all(raw[i] == 255 for i in range(3, len(raw), 4))
    if opaque and os.path.exists(args.model) and os.path.exists(args.neural):
        adapter = None
        if not args.no_fit:
            with tempfile.TemporaryDirectory() as td:
                img = os.path.join(td, "im.rgba")
                ad = os.path.join(td, "adapter.bin")
                open(img, "wb").write(raw)
                fit = subprocess.run([
                    sys.executable, os.path.join(ROOT, "tools", "hp_neural_train.py"), "fit",
                    "--image", img, "--w", str(w), "--h", str(h),
                    "--steps", str(args.fit_steps), "--out", ad,
                ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
                if fit.returncode == 0 and os.path.exists(ad):
                    adapter = ad
                    neural = run([args.neural, "e", str(w), str(h), args.model, ad], raw)
                else:
                    neural = run([args.neural, "e", str(w), str(h), args.model], raw)
                # verify with the C decoder before accepting the neural stream
                if neural.returncode == 0:
                    dec = run([args.neural, "d", args.model], neural.stdout)
                    if dec.returncode == 0 and dec.stdout == raw:
                        cand = b"HP10" + neural.stdout
                        note += f" neural {len(cand)}"
                        if len(cand) < len(best):
                            best = cand
                    else:
                        note += " neural-verify-failed"
        else:
            neural = run([args.neural, "e", str(w), str(h), args.model], raw)
            if neural.returncode == 0:
                dec = run([args.neural, "d", args.model], neural.stdout)
                if dec.returncode == 0 and dec.stdout == raw:
                    cand = b"HP10" + neural.stdout
                    note += f" neural {len(cand)}"
                    if len(cand) < len(best):
                        best = cand
    sys.stderr.write(note + f" chosen {len(best)} {time.time()-t0:.2f}s\n")
    sys.stdout.buffer.write(best)

if __name__ == "__main__":
    main()
