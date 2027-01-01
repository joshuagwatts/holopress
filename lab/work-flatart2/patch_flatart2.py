#!/usr/bin/env python3
"""Flatart2 added archive trials on merge11 bitmix.inc.c
(md5 bcfd6ebb...). Trial-list only: no format change (hdr31/32,
cfg10 already signaled), decoder unchanged, plain/merge10/fast
paths untouched. Added after merge11's 5 trials, exact-abort +
tournament min => never-worse size vs merge11 by construction.
  fh-xf2        2,11,253,0,9,64,36,255,104,255  (FH stack, xf2
                raw G,R,B transform; flat-art-1 315,878)
  t1bias-xf3-hw 3,15,255,0,9,224,42,239,40,3    (bias729+hashwide
                on rich trial, xf3; flat-art-13 32,752)
  t2bias-hw     13,15,255,64,73,194,42,255,241,3 (bias729+hashwide
                on idcode trial; helix 55,537, curved 59,498)
  t3bias-xf3-hw 15,15,255,0,201,66,42,239,241,3 (bias729+hashwide,
                xf3; flat-ui-12 75,443, mirror 52,076)
Creator: Joshua Garrett Watts / Holowatts. Clean-room fixed-point;
no fm4/PAQ/libjxl/AGPL/GPL/Grok code."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
s = open(os.path.join(BASE, "bitmix.inc.c")).read()
old = """    static const int trials3[][10]={
        {1,15,255,0,9,64,36,255,104,0},
        {1,15,255,0,9,224,42,239,40,0},
        {13,15,255,64,73,194,42,255,241,0},
        {13,15,255,0,201,66,42,239,241,0},
        {1,11,253,0,9,64,36,255,104,255},
    };"""
new = """    static const int trials3[][10]={
        {1,15,255,0,9,64,36,255,104,0},
        {1,15,255,0,9,224,42,239,40,0},
        {13,15,255,64,73,194,42,255,241,0},
        {13,15,255,0,201,66,42,239,241,0},
        {1,11,253,0,9,64,36,255,104,255},
        /* work-flatart2 added trials (bias729+hashwide cfg10=3,
           xf transform diversity; tournament-only, exact abort) */
        {2,11,253,0,9,64,36,255,104,255},
        {3,15,255,0,9,224,42,239,40,3},
        {13,15,255,64,73,194,42,255,241,3},
        {15,15,255,0,201,66,42,239,241,3},
    };"""
assert s.count(old) == 1, s.count(old)
s = s.replace(old, new)
tmp = os.path.join(BASE, "bitmix.inc.c.tmp")
open(tmp, "w").write(s)
os.replace(tmp, os.path.join(BASE, "bitmix.inc.c"))
print("flatart2 trials patched ok", len(s))
