#!/usr/bin/env python3
"""work-merge6 wiring: HP_MERGE6=1 enables merge5 + mixg (hdr21) +
search (WP-in-G deep trials); decode2 opts are always on (size-neutral,
byte-identical encode at merge5 env), rANS lanes (HP_LANES) and G
mixer (HP_GMIX) stay env-gated scout per lane verdicts. Explicit
HP_MIXG=0 / HP_SEARCH=0 / HP_MERGE5=0 win over HP_MERGE6.
Tournament order: ... fitpred -> mixg -> search -> final. Mixg runs
first so its flat-ui-12 win (archive 88,587) raises search's gap
above its spend threshold (search alone: 101,039) -- overlap resolved
by min-selection + gate, no search CPU spent there.
Asserted, atomic. Applied last in regen chain."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(fname, pairs):
    p = os.path.join(BASE, fname)
    s = open(p).read()
    for old, new in pairs:
        assert s.count(old) == 1, (fname, s.count(old), old[:100])
        s = s.replace(old, new)
    open(p + ".tmp", "w").write(s)
    os.replace(p + ".tmp", p)
    print("patched", fname)

# main: HP_MERGE6 implies HP_MERGE5 (which implies HP_MERGE4 + scout2
# + fitpred/cath/alpha2 enables) unless explicitly set.
patch("holopress6.c", [
    ("""    /* merge5: HP_MERGE5=1 = merge4 lanes + fitpred/cath/alpha2 +
       scout level 2 (HP_SCOUT2 overrides). Explicit HP_MERGE4 wins. */
    if(getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"))&&
       !getenv("HP_MERGE4")) setenv("HP_MERGE4","1",1);""",
     """    /* merge6: HP_MERGE6=1 = merge5 + mixg hdr21 + search deep
       trials (decode2 opts always on, size-neutral). Explicit
       HP_MERGE5/HP_MIXG/HP_SEARCH values win over HP_MERGE6. */
    if(getenv("HP_MERGE6")&&atoi(getenv("HP_MERGE6"))&&
       !getenv("HP_MERGE5")) setenv("HP_MERGE5","1",1);
    /* merge5: HP_MERGE5=1 = merge4 lanes + fitpred/cath/alpha2 +
       scout level 2 (HP_SCOUT2 overrides). Explicit HP_MERGE4 wins. */
    if(getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"))&&
       !getenv("HP_MERGE4")) setenv("HP_MERGE4","1",1);"""),
    # search enable: explicit HP_SEARCH wins, else HP_MERGE6
    ("""static int hp_search(void){ const char*e=getenv("HP_SEARCH");
    return e&&atoi(e)!=0; }""",
     """static int hp_search(void){ const char*e=getenv("HP_SEARCH");
    if(e) return atoi(e)!=0;
    e=getenv("HP_MERGE6"); return e&&atoi(e)!=0; }"""),
])

# mixg enable: explicit HP_MIXG wins, else HP_MERGE6, else HP_CAND
patch("mixg.inc.c", [
    ("""static int mix_enabled(void){
    const char *e=getenv("HP_MIXG");
    if(e) return atoi(e)!=0;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"mixg")!=NULL; }""",
     """static int mix_enabled(void){
    const char *e=getenv("HP_MIXG");
    if(e) return atoi(e)!=0;
    e=getenv("HP_MERGE6");
    if(e&&atoi(e)!=0) return 1;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"mixg")!=NULL; }"""),
])
print("merge6 wiring ok")
