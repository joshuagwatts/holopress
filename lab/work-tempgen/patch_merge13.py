#!/usr/bin/env python3
"""Merge13 wiring on holes3+fastdec13 sources.

HP_MERGE13=1 (host, opt-in) implies HP_HOLES3=1 + HP_MERGE12=1
(explicit lane env values win, house pattern), which in turn
implies HP_MERGE11=1 + HP_BITMIXLITE=1: archive = merge12
10 trials + 3 holes3 hdr35 trials (exact abort, gate: only
refine a completed merge12 best), fast = bitmixlite hdr33.
The fastdec exact decode optimizations are unconditional in
the engine (patch_fastdec13.py): encoded bytes and decoded
pixels are identical for every config, so plain / merge11 /
merge12 paths stay byte-identical to merge12 (compat13-
verified) while decoding faster; there is no env switch that
could change format semantics. hdr34/cfg11 + hdr35/cfg12 are
the only new formats vs merge12; merge12 decoder clean-
rejects them, merge11 decoder also clean-rejects hdr33.
Learned lane work-learn6 NOT merged (G1 causal retrain
failed; see RESULTS.md).
Creator: Joshua Garrett Watts / Holowatts. Clean-room
fixed-point; no fm4/PAQ/libjxl/AGPL/GPL/Grok code."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))

def load(name):
    return open(os.path.join(BASE, name)).read()

def save(name, s):
    tmp = os.path.join(BASE, name + ".tmp")
    open(tmp, "w").write(s)
    os.replace(tmp, os.path.join(BASE, name))
    print("patched", name, len(s))

def rep(s, old, new, cnt=1):
    assert s.count(old) == cnt, (old[:90], s.count(old))
    return s.replace(old, new)

s = load("holopress6.c")
s = rep(s, """    /* holes3: HP_HOLES3=1 = merge12 + 3 added archive""",
"""    /* merge13: HP_MERGE13=1 = holes3 archive trials (hdr35)
       + merge12 (hdr33 fast); fastdec exact opts are always
       on in the engine and byte-identical. Explicit lane
       env values win. */
    if(getenv("HP_MERGE13")&&atoi(getenv("HP_MERGE13"))){
        if(!getenv("HP_HOLES3")) setenv("HP_HOLES3","1",1);
        if(!getenv("HP_MERGE12")) setenv("HP_MERGE12","1",1);
    }
    /* holes3: HP_HOLES3=1 = merge12 + 3 added archive""")
save("holopress6.c", s)
print("merge13 patched ok")
