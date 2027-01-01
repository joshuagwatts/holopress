#!/usr/bin/env python3
"""Merge12 on merge11+bitmixlite sources (patch_lite.py output).

HP_MERGE12=1 (opt-in; unset/0 = byte-identical merge11 plain,
merge10 and merge11 paths, compat-verified):
  archive: merge11 5 trials + 5 added tournament trials, deduped
    from work-holes2 level2 (4) + work-flatart2 (1 of 4 kept).
    Kept, in order (exact-abort limit tightens as trials run):
      5 T1 cfg10=18  1,15,255,0,9,224,42,239,40,18   screenshot
      6 T2 cfg10=27  13,15,255,64,73,194,42,255,241,27 helix
      7 T1 cfg10=19  1,15,255,0,9,224,42,239,40,19   flat-art-13
      8 T3 cfg10=27  13,15,255,0,201,66,42,239,241,27 mirror/ui
      9 fh-xf2       2,11,253,0,9,64,36,255,104,255  flat-art-1
    Dropped as family-overlap duplicates (flatart2 cfg10=3
    bias729+hashwide trials): t2bias-hw (same T2 base as trial6,
    cfg10 3 subset of 27; loses helix 55,537 vs 55,484, wins only
    curved by 11 B measured), t1bias-xf3-hw (trial7 beats it on
    its win item flat-art-13 32,731 vs 32,752; trial5 wins
    screenshot), t3bias-xf3-hw (trial8 beats it on both its win
    items mirror 51,855 vs 52,076, flat-ui-12 74,976 vs 75,443).
    fh-xf2 kept despite flat-art-1-only evidence (-3,149 there):
    no other trial covers raw-transform saturated flat art, and
    it runs LAST so exact-abort vs the tightest incumbent bounds
    its waste on gray/photo classes where it loses badly.
    CPU gate (work-holes2, load-bearing): added trials run only
    if at least one merge11 trial 0-4 completed vs the host
    limit (t==5 && !best -> break). Every measured holes2/
    flatart2 win had a completed trial 0-4. No extra scout:
    a feature threshold fit on fh-xf2's single win item would
    be overfit; gate + last-place abort is the measured price
    control. Missed-win risk on unseen classes where 0-4 all
    abort but an added trial would win: accepted, stated;
    never-worse vs merge11 holds by min-selection regardless.
    No format change: hdr31/32 + cfg10 already signal all
    added trials; merge11 decoder reads merge12 archive files.
  fast: bitmixlite hdr33 trial (work-bitmixlite, unchanged)
    via HP_MERGE12 implying HP_BITMIXLITE=1 + HP_MERGE11=1
    (explicit lane env values win, house pattern). hdr33 is
    the one new format; merge11 decoder clean-rejects it.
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

# ---- bitmix.inc.c: added archive trials + CPU gate ----
s = load("bitmix.inc.c")
s = rep(s, """        {1,11,253,0,9,64,36,255,104,255},
    };""",
"""        {1,11,253,0,9,64,36,255,104,255},
        /* merge12 added trials (HP_MERGE12=1 only; deduped
           holes2 level2 + flatart2 fh-xf2 last, see
           patch_merge12.py): screenshot/helix/flat13/mirror-ui
           cfg10 stacks, then fh-xf2 raw-transform flat trial */
        {1,15,255,0,9,224,42,239,40,18},
        {13,15,255,64,73,194,42,255,241,27},
        {1,15,255,0,9,224,42,239,40,19},
        {13,15,255,0,201,66,42,239,241,27},
        {2,11,253,0,9,64,36,255,104,255},
    };""")
s = rep(s, """    int ntr=use3?(int)(sizeof(trials3)/sizeof(trials3[0]))
                :(int)(sizeof(trials)/sizeof(trials[0]));""",
"""    int merge12=getenv("HP_MERGE12")&&atoi(getenv("HP_MERGE12"));
    int ntr=use3?(merge12?(int)(sizeof(trials3)/sizeof(trials3[0])):5)
                :(int)(sizeof(trials)/sizeof(trials[0]));""")
s = rep(s, """    for(int t=0;t<nt;t++){
        size_t len=0;""",
"""    for(int t=0;t<nt;t++){
        /* merge12 CPU gate (holes2): added trials only refine a
           competitive bitmix host -- if trials 0-4 all exact-
           aborted vs the host limit, skip 5+ (photo/alpha/
           footage classes; every measured added-trial win had
           a completed trial 0-4). Never-worse unaffected. */
        if(t==5&&use3&&merge12&&!best) break;
        size_t len=0;""")
save("bitmix.inc.c", s)

# ---- holopress6.c: HP_MERGE12 implies merge11 + bitmixlite ----
s = load("holopress6.c")
s = rep(s, """    if(getenv("HP_MERGE11")&&atoi(getenv("HP_MERGE11"))){
        if(!getenv("HP_BITMIX3")) setenv("HP_BITMIX3","1",1);""",
"""    /* merge12: HP_MERGE12=1 = merge11 + deduped holes2/flatart2
       archive trials (bitmix.inc.c, CPU-gated) + bitmixlite
       hdr33 fast trial. Explicit lane env values win. */
    if(getenv("HP_MERGE12")&&atoi(getenv("HP_MERGE12"))){
        if(!getenv("HP_MERGE11")) setenv("HP_MERGE11","1",1);
        if(!getenv("HP_BITMIXLITE")) setenv("HP_BITMIXLITE","1",1);
    }
    if(getenv("HP_MERGE11")&&atoi(getenv("HP_MERGE11"))){
        if(!getenv("HP_BITMIX3")) setenv("HP_BITMIX3","1",1);""")
save("holopress6.c", s)
print("merge12 patched ok")
