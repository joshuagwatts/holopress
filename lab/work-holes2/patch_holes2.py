#!/usr/bin/env python3
"""Holes2: merge11 bitmix.inc.c -> +2 archive tournament trials
(HP_HOLES2=1; without it byte-identical merge11 trial set).
HP_HOLES2=1 (hole trials): T1 + cfg10=18 (hash-wide +
copy-ext 84-87, no bias729 -- bias729 loses on screenshot)
and T2 + cfg10=27 (bias729 + hash-wide + copy-ext 80-83 +
copy-ext 84-87). HP_HOLES2=2 adds control-proven family
trials T1 + cfg10=19 and T3 + cfg10=27. hdr32/cfg10 in
merge11; no format change. Exact-abort + min-selection =>
never-worse vs merge11 by construction.
Creator: Joshua Garrett Watts / Holowatts."""
import hashlib, sys
src = open("bitmix.inc.c").read()
print("in md5", hashlib.md5(src.encode()).hexdigest())
old = """        {1,11,253,0,9,64,36,255,104,255},
    };"""
new = """        {1,11,253,0,9,64,36,255,104,255},
        /* holes2 added trials (HP_HOLES2=1 only): screenshot
           T1+cfg10=18, helix T2+cfg10=27; RESULTS.md */
        {1,15,255,0,9,224,42,239,40,18},
        {13,15,255,64,73,194,42,255,241,27},
        {1,15,255,0,9,224,42,239,40,19},
        {13,15,255,0,201,66,42,239,241,27},
    };"""
assert src.count(old) == 1
src = src.replace(old, new)
old2 = """    int ntr=use3?(int)(sizeof(trials3)/sizeof(trials3[0]))
                :(int)(sizeof(trials)/sizeof(trials[0]));"""
new2 = """    int holes2=getenv("HP_HOLES2")?atoi(getenv("HP_HOLES2")):0;
    int ntr=use3?(holes2>=2?(int)(sizeof(trials3)/sizeof(trials3[0]))
                   :holes2==1?7:5)
                :(int)(sizeof(trials)/sizeof(trials[0]));"""
assert src.count(old2) == 1
src = src.replace(old2, new2)
old3 = """    for(int t=0;t<nt;t++){
        size_t len=0;"""
new3 = """    for(int t=0;t<nt;t++){
        /* holes2 gate: added trials only refine a competitive
           bitmix host -- if trials 0-4 all exact-aborted vs the
           host limit, skip 5+ (photo/alpha/footage classes;
           every measured holes2 win had a completed trial 0-4).
           Min-selection vs merge11 is unaffected. */
        if(t==5&&use3&&holes2&&!best) break;
        size_t len=0;"""
assert src.count(old3) == 1
src = src.replace(old3, new3)
open("bitmix.inc.c", "w").write(src)
print("out md5", hashlib.md5(src.encode()).hexdigest())
