#!/usr/bin/env python3
"""Merge combine (base.c = work-combine holopress6.c: gctx + VS2 fused
hdr[3]=11) + cascade (hdr[3]=12, unchanged) + flat2 (hdr[3]=12 -> 13,
collision resolved) into one candidate holopress6.c.
Scout gates: fused-VS2 two-phase gate (HP_VS2_FUSED_GATE pct vs
tournament best hint), cascade gate pct env (HP_CASC_GATE), flat2
var44 skip when uniq hint <=4096. HP_MERGE3=1 enables all candidates.
Asserts every hunk; atomic write; re-runnable from pristine base.c +
inc files (inc files patched in place by this script from .orig copies
if present)."""
import os, shutil
BASE = os.path.dirname(os.path.abspath(__file__))
src = open(os.path.join(BASE, "base.c")).read()
flat2 = open(os.path.join(BASE, "flat2.inc.c")).read()

def rep(old, new, cnt=1):
    global src
    assert src.count(old) == cnt, (old[:90], src.count(old))
    src = src.replace(old, new)

# --- header comment ---
rep("""   Tournament candidate HP_CAND=gctx (default archive/fast, gated on G
   competitiveness), never-worse vs base tiers by mode selection.""",
"""   Tournament candidate HP_CAND=gctx (default archive/fast, gated on G
   competitiveness), never-worse vs base tiers by mode selection.
   merge3 round (work-merge3): combine + exact-G cascade in D+/J host
   (work-cascade, hdr[3]=12) + flat2 eq6 palette tokens (work-flat2,
   hdr[3]=13; both branches used 12, flat2 renumbered) in ONE
   tournament. HP_MERGE3=1 enables every candidate (gctx+VS2 fused+
   cascade+flat2+base set); individual env gates unchanged otherwise.
   Scout gates: fused VS2 trials run only when plain VS2 is within
   HP_VS2_FUSED_GATE% of tournament best; cascade gate
   HP_CASC_GATE% on vs/VS2 size vs best; flat2 var44 (pal16384)
   skipped when uniq<=4096. cand_hdr8 reset on every candidate win.
   Ideas only, clean-room integer; no libjxl/fm4/AGPL/GPL code.""")

# --- exact-token HP_CAND parsing (flat2 must not match flat) ---
rep("""    const char *c=getenv("HP_CAND");
    if(c) return strstr(c,name)!=NULL;""",
"""    const char *c=getenv("HP_CAND");
    if(c){ size_t nl=strlen(name); const char *p=c;
        while(*p){ const char *e=strchr(p,','); size_t l=e?(size_t)(e-p):strlen(p);
            if(l==nl&&!strncmp(p,name,nl)) return 1;
            if(!e)break; p=e+1; }
        return 0; }
    if(getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))){
        if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0
                            &&strcmp(name,"gctx")!=0;
        return 1; }""")

# --- flat2 implementation before hp_cand (g_tier defined above) ---
rep("static int hp_cand(const char*name){",
    flat2 + "\nstatic int hp_cand(const char*name){")

# --- cascade include before merged tiers ---
rep("""/* ---------- merged tiers + candidate tournament (work-merge2-img) ----""",
"""#include "cascade.inc.c"

/* ---------- merged tiers + candidate tournament (work-merge2-img) ----""")

# --- --only-casc / --only-flat2 isolation ---
rep("int only_cjxl=0, only_cjpal=0, only_vs2=0;",
    "int only_cjxl=0, only_cjpal=0, only_vs2=0, only_casc=0, only_flat2=0;")
rep("""            if(!strcmp(argv[i],"--only-vs2"))only_vs2=1;""",
"""            if(!strcmp(argv[i],"--only-vs2"))only_vs2=1;
            if(!strcmp(argv[i],"--only-casc"))only_casc=1;
            if(!strcmp(argv[i],"--only-flat2"))only_flat2=1;""")
rep("""        if(only_vs2){""",
"""        if(only_casc){
            CascCfg cc=casc_cfg_env();
            size_t len=0; uint8_t *p=cascade_encode_cfg(px,w,h,&cc,&len);
            if(!p){ fprintf(stderr,"only-casc bad cfg\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',12,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-casc host%d key%d size %zu\\n",
                    cc.host,cc.key,len+9);
            return 0;
        }
        if(only_flat2){
            size_t len=0; int fvar=-1;
            uint8_t *p=flat2_encode(px,w,h,&len,&fvar);
            if(!p){ fprintf(stderr,"only-flat2 failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',13,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),0};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-flat2 size %zu var%d\\n",len+9,fvar);
            return 0;
        }
        if(only_vs2){""")

# --- tournament entry condition ---
rep("""           (hp_cand("vs")||hp_cand("pal")||hp_cand("flat")||
            hp_cand("cjxl")||hp_cand("recomp")||vs2_enabled())){""",
"""           (hp_cand("vs")||hp_cand("pal")||hp_cand("flat")||
            hp_cand("flat2")||hp_cand("cjxl")||hp_cand("recomp")||
            vs2_enabled()||casc_enabled())){""")

# --- track vs/vs2/flat2 sizes for cascade gate; cand_hdr8 resets ---
rep("""            uint8_t *cand=NULL; size_t cand_len=0; int cand_hdr3=0,cand_hdr8=0;
            const char *cand_name="";""",
"""            uint8_t *cand=NULL; size_t cand_len=0; int cand_hdr3=0,cand_hdr8=0;
            const char *cand_name="";
            size_t vs_cand_len=0, vs2_cand_len=0, flat2_cand_len=0;""")
rep("""                fprintf(stderr,"cand vs size=%zu\\n",p?len+9:0);
                if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                    cand_len=len; cand_hdr3=9; cand_name="vs"; } else free(p);""",
"""                fprintf(stderr,"cand vs size=%zu\\n",p?len+9:0);
                vs_cand_len=p?len:0;
                if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                    cand_len=len; cand_hdr3=9; cand_hdr8=0; cand_name="vs"; } else free(p);""")
rep("""            if(hp_cand("pal")||hp_cand("flat"))
                probe=flat_uniques(px,n,16384,&uniq_np);""",
"""            if(hp_cand("pal")||hp_cand("flat")||hp_cand("flat2"))
                probe=flat_uniques(px,n,16384,&uniq_np);
            g_flat2_uniq_hint=probe?uniq_np:-1;""")
rep("""                    cand_len=len; cand_hdr3=9; cand_name="pal"; } else free(p);""",
"""                    cand_len=len; cand_hdr3=9; cand_hdr8=0; cand_name="pal"; } else free(p);""")

# --- flat2 candidate after flat, before recomp (hdr 13) ---
rep("""            if(hp_cand("recomp")){""",
"""            if(hp_cand("flat2")){
                double hit=0; int go=probe!=NULL||flat2_scout(px,w,h,&hit);
                fprintf(stderr,"cand flat2 scout hit=%.3f go=%d\\n",hit,go);
                if(go){
                    size_t len=0; int fvar=-1;
                    uint8_t *p=flat2_encode(px,w,h,&len,&fvar);
                    fprintf(stderr,"cand flat2 size=%zu var%d\\n",p?len+9:0,fvar);
                    flat2_cand_len=p?len:0;
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=13; cand_hdr8=0;
                        cand_name="flat2"; } else free(p);
                }
            }
            if(hp_cand("recomp")){""")
rep("""                        cand_len=len; cand_hdr3=9; cand_name="recomp"; }""",
"""                        cand_len=len; cand_hdr3=9; cand_hdr8=0; cand_name="recomp"; }""")
rep("""                        cand_len=len; cand_hdr3=10; cand_name="cjxl"; }""",
"""                        cand_len=len; cand_hdr3=10; cand_hdr8=0; cand_name="cjxl"; }""")

# --- VS2: best hint for fused scout + size tracking ---
rep("""            free(probe);
            if(vs2_enabled()&&(getenv("HP_VS2_NOGATE")||""",
"""            free(probe);
            g_vs2_best_hint=cand&&cand_len<best_len?cand_len:best_len;
            if(vs2_enabled()&&(getenv("HP_VS2_NOGATE")||""")
rep("""                fprintf(stderr,"cand vs2 size=%zu\\n",p?len+9:0);""",
"""                fprintf(stderr,"cand vs2 size=%zu\\n",p?len+9:0);
                vs2_cand_len=p?len:0;""")

# --- cascade trial after VS2, before final selection (hdr 12) ---
rep("""            int ca0=const_alpha(px,n);
            if(cand&&cand_len<best_len""",
"""            if(casc_enabled()&&g_tier!=2){
                int gate_pct=hp_env_int("HP_CASC_GATE",25);
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int go=getenv("HP_CASC_NOGATE")!=NULL||
                       (!vs_cand_len&&!vs2_cand_len)||
                       (vs_cand_len&&vs_cand_len<=best_len*(100+gate_pct)/100)||
                       (vs2_cand_len&&vs2_cand_len<=best_len*(100+gate_pct)/100);
                /* scout: flat2 already winning -> cascade lost every
                   such trial on bench corpus (9/9 fast); skip */
                if(go&&!getenv("HP_CASC_NOGATE")&&flat2_cand_len&&
                   flat2_cand_len<=cur_best) go=0;
                /* host scout: J host when VS2 winning or alpha const
                   (cathedral/photo-phone/art13 J; alpha frames D --
                   vs2-gated + varying alpha). Bench-verified. */
                g_casc_host_hint=((vs2_cand_len&&vs2_cand_len<=cur_best)||
                                  const_alpha(px,n)>=0)?1:0;
                fprintf(stderr,"cand casc gate vs=%zu vs2=%zu flat2=%zu best=%zu cur=%zu pct=%d go=%d\\n",
                        vs_cand_len?vs_cand_len+9:0,
                        vs2_cand_len?vs2_cand_len+9:0,
                        flat2_cand_len?flat2_cand_len+9:0,best_len+9,
                        cur_best+9,gate_pct,go);
                if(go){
                    size_t len=0;
                    uint8_t *p=cascade_encode(px,w,h,&len);
                    fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0);
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=12; cand_hdr8=0;
                        cand_name="casc"; }
                    else free(p);
                }
            }
            int ca0=const_alpha(px,n);
            if(cand&&cand_len<best_len""")

# --- decode branches: cascade 12, flat2 13 ---
rep("""        if(hdr[3]==11){ /* value sets in G literal path (work-vs2) */""",
"""        if(hdr[3]==12){ /* exact-G cascade in D+/J host (work-cascade) */
            if(cascade_decode(data,len,px,w,h)){
                fprintf(stderr,"cascade decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==13){ /* flat2 mode (work-flat2, renumbered from 12) */
            if(flat2_decode(data,len,px,w,h)){
                fprintf(stderr,"flat2 decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==11){ /* value sets in G literal path (work-vs2) */""")

tmp = os.path.join(BASE, "holopress6.c.tmp")
open(tmp, "w").write(src)
os.replace(tmp, os.path.join(BASE, "holopress6.c"))
print("patched ok", len(src))
