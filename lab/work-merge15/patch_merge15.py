#!/usr/bin/env python3
"""Merge15 wiring (candidate only): merge14 base (HP_MERGE14=1
implies flatclose implies merge13, hdr36, archive 4,345,848,
fastdec round-2 exact trim engine) + tempgen gated trials
(work-tempgen/patch_tempgen.py, unchanged trial set).
Finding (work-tempgen): temperature bit alone (cfg12 bit4)
hurts every screened non-flatclose class (0/143); temperature
+ APM-both-off + clamp x2 (cfg12=27), plus OLS-shift bit
(cfg12=59) on cathedral/ui winner cfg T8, wins cathedral
deco/coffer/crypt/mirror, flat-ui-12, flat-art-13 (T7+c27)
and flat-logo-11 (T6+c59): archive 4,344,545 (-1,303).
No format change: cfg12=27/59 is hdr36 (flatclose signaling,
bit4 temp, bits0-1 APM-off, bit3 clamp, bit5 OLS); flatclose
/ merge14 decoder already decodes it.
Trials (HP_TEMPGEN=1, archive, after flatclose trials, exact
abort vs min(best,host_limit), min-selection never-worse;
gate: completed bitmix best whose hdr is not already 36 --
temperature not yet applied to the incumbent):
  T8+cfg12=59, T7+cfg12=27, T6+cfg12=59.
Host: HP_MERGE15=1 implies HP_TEMPGEN=1 + HP_MERGE14=1;
HP_TEMPGEN=1 implies HP_MERGE14=1 + HP_FLATCLOSE=1, which
implies HP_MERGE13=1 -> holes3+merge12 chain. Explicit lane
env wins at every step (e.g. HP_MERGE15=1 HP_TEMPGEN=0 =
merge14; HP_MERGE15=1 HP_MERGE14=0 HP_FLATCLOSE=0
HP_MERGE13=1 = merge13 trials + tempgen gate).
Creator: Joshua Garrett Watts / Holowatts. Clean-room; no
fm4/PAQ/libjxl/AGPL/GPL/Grok code."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))
def load(n): return open(os.path.join(BASE, n)).read()
def save(n, s):
    tmp = os.path.join(BASE, n + ".tmp"); open(tmp, "w").write(s)
    os.replace(tmp, os.path.join(BASE, n)); print("patched", n, len(s))
def rep(s, old, new, cnt=1):
    assert s.count(old) == cnt, (old[:90], s.count(old))
    return s.replace(old, new)

s = load("bitmix.inc.c")
s = rep(s, """    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}""",
"""    /* tempgen added trials (HP_TEMPGEN=1 only; hdr36 cfg12=27
       = temperature + APM-both-off + clamp x2 (+OLS bit on
       T8) on T8/T7/T6 winner cfgs, exact abort, min-selection
       never-worse; gate: completed best not already hdr36).
       Temperature alone (cfg12=16) lost on every screened
       class; the combo wins cathedral deco/coffer/crypt/
       mirror, flat-ui-12, flat-art-13, flat-logo-11
       (work-tempgen screen-*.jsonl). Merge15 wires these
       trials onto the merge14 engine unchanged. */
    if(use3&&merge12&&best&&best_hdr!=36
       &&getenv("HP_TEMPGEN")&&atoi(getenv("HP_TEMPGEN"))){
        static const int trials_tg[][12]={
            {13,15,255,0,201,66,42,239,241,27,0,59},
            {1,15,255,0,9,224,42,239,40,19,0,27},
            {13,15,255,64,73,194,42,255,241,27,0,59},
        };
        for(int t=0;t<3;t++){
            size_t len=0;
            uint8_t *p=bitmix_encode_cfg(px,w,h,
                trials_tg[t][0],trials_tg[t][1],trials_tg[t][2],
                trials_tg[t][3],trials_tg[t][4],trials_tg[t][5],
                trials_tg[t][6],trials_tg[t][7],trials_tg[t][8],
                trials_tg[t][9],trials_tg[t][10],trials_tg[t][11],
                mask,best&&(!host_limit||best_len<host_limit)
                     ?best_len:host_limit,&len,0);
            fprintf(stderr,"cand bitmix tempgen trial%d size=%zu\\n",
                    t,p?len+9:0);
            if(p&&len<best_len){ free(best); best=p; best_len=len;
                best_hdr=36; }
            else free(p);
        }
    }
    *out_len=best_len;
    if(hdr3)*hdr3=best_hdr;
    return best;
}""")
save("bitmix.inc.c", s)

h = load("holopress6.c")
h = rep(h, """    /* merge14: HP_MERGE14=1 = flatclose (hdr36 archive trials)""",
"""    /* merge15: HP_MERGE15=1 = tempgen gated archive trials
       (cfg12=27/59, temperature+APM-off+clamp on T8/T7/T6)
       + merge14. Explicit lane env values win. */
    if(getenv("HP_MERGE15")&&atoi(getenv("HP_MERGE15"))){
        if(!getenv("HP_TEMPGEN")) setenv("HP_TEMPGEN","1",1);
        if(!getenv("HP_MERGE14")) setenv("HP_MERGE14","1",1);
    }
    /* tempgen: HP_TEMPGEN=1 = merge14/flatclose + cfg12=27
       archive trials. Explicit lane env wins. */
    if(getenv("HP_TEMPGEN")&&atoi(getenv("HP_TEMPGEN"))){
        if(!getenv("HP_MERGE14")) setenv("HP_MERGE14","1",1);
        if(!getenv("HP_FLATCLOSE")) setenv("HP_FLATCLOSE","1",1);
    }
    /* merge14: HP_MERGE14=1 = flatclose (hdr36 archive trials)""")
save("holopress6.c", h)
print("merge15 patched ok")
