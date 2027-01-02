#!/usr/bin/env python3
"""Tempgen lane on flatclose sources (bitmix.inc.c + holopress6.c
copies in this dir; flatclose dir untouched).
Finding: temperature bit alone (cfg12 bit4) hurts every screened
non-flatclose class; temperature + APM-both-off + clamp x2
(cfg12=27), plus OLS-shift bit (cfg12=59) on cathedral/ui
winner cfg T8, wins cathedral deco/coffer/crypt/mirror,
flat-ui-12, flat-art-13 (T7+c27) and flat-logo-11 (T6+c59).
No format change: cfg12=27 is hdr36 (flatclose signaling,
bit4 temp, bits0-1 APM-off, bit3 clamp); flatclose decoder
already decodes it.
Trials (HP_TEMPGEN=1, archive, after flatclose trials, exact
abort vs min(best,host_limit), min-selection never-worse;
gate: completed bitmix best whose hdr is not already 36 --
temperature not yet applied to the incumbent):
  T8+cfg12=59, T7+cfg12=27, T6+cfg12=59.
HP_TEMPGEN=1 implies HP_FLATCLOSE=1 (explicit lane env wins).
Creator: Joshua Garrett Watts / Holowatts."""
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
       (work-tempgen screen-*.jsonl). */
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
h = rep(h, """    /* flatclose: HP_FLATCLOSE=1 = merge13 + hdr36 archive
       trials (cfg12 bits4-7). Explicit lane env wins. */""",
"""    /* tempgen: HP_TEMPGEN=1 = flatclose + cfg12=27 archive
       trials (temperature+APM-off+clamp on T8/T7/T6). Explicit
       lane env wins. */
    if(getenv("HP_TEMPGEN")&&atoi(getenv("HP_TEMPGEN"))){
        if(!getenv("HP_FLATCLOSE")) setenv("HP_FLATCLOSE","1",1);
    }
    /* flatclose: HP_FLATCLOSE=1 = merge13 + hdr36 archive
       trials (cfg12 bits4-7). Explicit lane env wins. */""")
save("holopress6.c", h)
print("tempgen patched ok")
