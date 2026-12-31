#!/usr/bin/env python3
"""work-merge7 wiring, applied last in regen chain after escmix
(hdr22) -> kodak2 (photo ctx25/29/42) -> longmatch -> cpugate.

- HP_MERGE7=1 implies HP_MERGE6 + HP_ESCMIX + HP_LONGMATCH +
  HP_KODAK2 + HP_CPUGATE unless explicitly set (explicit off wins,
  same convention as HP_MERGE6). Plain / HP_MERGE6-only encode stays
  byte-identical to merge6 (compat-checked): every lane is env-gated
  and cpugate/kodak2/esc/lm code is inert without its env.
- Longmatch hdr22 collides with escmix hdr22: renumbered to hdr23
  (hdr[8]=1 guard kept; payload subformat byte unchanged).
- Tournament order: flat2 pool (incl. lm vars 121/124, hdr23) ->
  ... -> mixg (hdr21) -> mixg-lm (hdr23) -> search (cpugate-skipped
  when mixg on) -> escmix (hdr22, re-runs winning host) -> final
  min-selection. Never-worse vs merge6 by min-selection, subject to
  cpugate gates not skipping a merge6 winner (corpus/Kodak checked).
- Escmix flat2 host guard: if the flat2 pool winner is an lm var
  (>=121) its payload needs the hdr23 decoder (per-pixel MTF +
  rect patches); esc host13 would decode it wrong, so esc flat2
  is skipped then (also under HP_ESCMIX_HOSTS / HP_ESCMIX_FULL).
- Overlap cpugate x longmatch (measured, accepted): cpugate GGATE
  skips Mode G on >1MP items whose cap64 scout loses, leaving
  ansG_len a sentinel, so mixg and mixg-lm gates stay shut there;
  flat2-lm (in the flat2 pool) is unaffected. Flat-art-1 fast
  therefore ties merge6 363,130 instead of the lm lane's 362,634
  (its mixg-lm trial also needs mixg's best-xf, which the cpugate
  MIXG 12% gate skipped). A cap64-proxy lm gate was tried in
  smoke: lm ran but with xf0 (364,420, still rejected) and
  screenshot-1 fast CPU went 21.3 -> 69.0 for no bytes, so it was
  reverted. HP_CPUGATE=0 recovers the lm win (compat-checked).
- Kodak2 excluded from edit tier (esc/lm already are), so edit
  stays merge6-identical apart from cpugate spend gates.
Asserted, atomic."""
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
    print("patched", fname, len(pairs), "hunks")

patch("holopress6.c", [
    # HP_MERGE7 env implication, before HP_MERGE6 -> HP_MERGE5
    ("""    /* merge6: HP_MERGE6=1 = merge5 + mixg hdr21 + search deep
       trials (decode2 opts always on, size-neutral). Explicit
       HP_MERGE5/HP_MIXG/HP_SEARCH values win over HP_MERGE6. */""",
     """    /* merge7: HP_MERGE7=1 = merge6 + escmix hdr22 + longmatch
       hdr23 + kodak2 photo contexts + cpugate spend gates.
       Explicit HP_MERGE6/HP_ESCMIX/HP_LONGMATCH/HP_KODAK2/
       HP_CPUGATE values win over HP_MERGE7. */
    if(getenv("HP_MERGE7")&&atoi(getenv("HP_MERGE7"))){
        if(!getenv("HP_MERGE6")) setenv("HP_MERGE6","1",1);
        if(!getenv("HP_ESCMIX")) setenv("HP_ESCMIX","1",1);
        if(!getenv("HP_LONGMATCH")) setenv("HP_LONGMATCH","1",1);
        if(!getenv("HP_KODAK2")) setenv("HP_KODAK2","1",1);
        if(!getenv("HP_CPUGATE")) setenv("HP_CPUGATE","1",1);
    }
    /* merge6: HP_MERGE6=1 = merge5 + mixg hdr21 + search deep
       trials (decode2 opts always on, size-neutral). Explicit
       HP_MERGE5/HP_MIXG/HP_SEARCH values win over HP_MERGE6. */"""),
    # longmatch renumber hdr22 -> hdr23 (escmix keeps hdr22)
    ("""/* ---- long-match lane (work-longmatch, hdr22) ----""",
     """/* ---- long-match lane (work-longmatch, hdr23 in merge7;
   lane hdr22 collided with escmix hdr22) ----"""),
    ("""/* hdr22 sub0 wrapper: [0]=0 [1]=patchflag(0 none,1 raw,2 zstd)""",
     """/* hdr23 sub0 wrapper: [0]=0 [1]=patchflag(0 none,1 raw,2 zstd)"""),
    ("""                        if(!cand||len<cand_len){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=22; cand_hdr8=1;
                            cand_name="longmatch-flat2"; } else free(p);""",
     """                        if(!cand||len<cand_len){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=23; cand_hdr8=1;
                            cand_name="longmatch-flat2"; } else free(p);"""),
    ("""                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=22; cand_hdr8=1;
                        cand_name="longmatch"; }""",
     """                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=23; cand_hdr8=1;
                        cand_name="longmatch"; }"""),
    ("""            if(!p){ fprintf(stderr,"only-longmatch failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',22,(uint8_t)w,(uint8_t)(w>>8),""",
     """            if(!p){ fprintf(stderr,"only-longmatch failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',23,(uint8_t)w,(uint8_t)(w>>8),"""),
    ("""        if(hdr[3]==22){ /* long-match (work-longmatch) */""",
     """        if(hdr[3]==23){ /* long-match (work-longmatch, merge7) */"""),
    # escmix flat2 guard vs lm vars (pool winner + full re-search)
    ("""                fprintf(stderr,"cand escmix gate cur=%zu winner=%d go=%d \"""",
     """                /* merge7: esc host13 cannot decode an lm flat2 var
                   (per-pixel MTF / rect patches live in hdr23) */
                if(g_flat2_best_var>=121) want_flat2=0;
                fprintf(stderr,"cand escmix gate cur=%zu winner=%d go=%d \""""),
    ("""                        else { fvar=g_flat2_best_var;
                               p=flat2_encode_var(px,w,h,fvar,&len); }
                        fprintf(stderr,"cand escmix flat2 var%d size=%zu\\n",""",
     """                        else { fvar=g_flat2_best_var;
                               p=flat2_encode_var(px,w,h,fvar,&len); }
                        if(p&&fvar>=121){ free(p); p=NULL; }
                        fprintf(stderr,"cand escmix flat2 var%d size=%zu\\n","""),
])

patch("photo.inc.c", [
    # kodak2 out of edit tier (esc/lm already tier-excluded)
    ("""    PhPrep preps[6]; int k2=hp_kodak2();""",
     """    PhPrep preps[6]; int k2=hp_kodak2()&&g_tier!=2;"""),
])
print("merge7 wiring ok")
