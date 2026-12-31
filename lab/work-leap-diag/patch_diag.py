#!/usr/bin/env python3
"""Diag instrumentation patch for copied merge8 source (work-leap-diag/src).
Adds HP_DIAG bit metering: classes 0 other,1 literal,2 token/match,
3 side/tile/mode,4 valueset/joint,5 covered-literal,6 escape-flag.
Meter = sum -log2(p_bit) at arithmetic coder (pre-adapt prob), so
class bytes sum to stream bytes up to coder flush (~5B). No format
change; inert without HP_DIAG. Asserted replacements, atomic writes."""
import os
BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")

def patch(fname, pairs):
    p = os.path.join(BASE, fname)
    s = open(p).read()
    for old, new in pairs:
        assert s.count(old) == 1, (fname, old[:80], s.count(old))
        s = s.replace(old, new)
    tmp = p + ".tmp"
    open(tmp, "w").write(s)
    os.replace(tmp, p)
    print("patched", fname, len(pairs))

DIAG = r'''
/* ---- leap-diag metering (copy only, HP_DIAG) ---- */
static double g_diag_bits[7]; static double g_diag_ch[4];
static int g_diag_class=0, g_diag_chcur=-1, g_diag_on=-1;
static int diag_on(void){ if(g_diag_on<0) g_diag_on=getenv("HP_DIAG")?1:0;
    return g_diag_on; }
static void diag_add(int p,int scale,int bit){
    if(!diag_on()) return;
    double pr=(double)p/scale; if(pr<1e-9)pr=1e-9; if(pr>1-1e-9)pr=1-1e-9;
    double b=-log2(bit?pr:1.0-pr);
    g_diag_bits[g_diag_class]+=b;
    if((g_diag_class==1||g_diag_class==5)&&g_diag_chcur>=0&&g_diag_chcur<4)
        g_diag_ch[g_diag_chcur]+=b; }
static void diag_reset(void){ memset(g_diag_bits,0,sizeof(g_diag_bits));
    memset(g_diag_ch,0,sizeof(g_diag_ch)); g_diag_class=0; g_diag_chcur=-1; }
static void diag_print(const char*tag,size_t size){
    if(!diag_on()) return;
    fprintf(stderr,"DIAG %s size=%zu other=%.1f lit=%.1f tok=%.1f side=%.1f "
        "vset=%.1f cov=%.1f esc=%.1f ch=%.1f,%.1f,%.1f,%.1f\n",tag,size,
        g_diag_bits[0]/8,g_diag_bits[1]/8,g_diag_bits[2]/8,g_diag_bits[3]/8,
        g_diag_bits[4]/8,g_diag_bits[5]/8,g_diag_bits[6]/8,
        g_diag_ch[0]/8,g_diag_ch[1]/8,g_diag_ch[2]/8,g_diag_ch[3]/8);
    diag_reset(); }
'''

patch("holopress6.c", [
    # diag globals + hook enc_bit (non-esc path; esc path metered in esc_mix_bit)
    ("HP_INLINE void enc_bit(Enc*e, uint16_t *prob, int bit){\n"
     "    if(g_jlm_meter){ double p=*prob/4096.0;\n"
     "        *g_jlm_meter+=-log2(bit?p:1.0-p); }\n"
     "    if(g_esc_on){ esc_bit_enc(e,prob,bit,g_adapt_shift,g_adapt_num,g_prob_floor); return; }",
     DIAG +
     "HP_INLINE void enc_bit(Enc*e, uint16_t *prob, int bit){\n"
     "    if(g_jlm_meter){ double p=*prob/4096.0;\n"
     "        *g_jlm_meter+=-log2(bit?p:1.0-p); }\n"
     "    if(g_esc_on){ esc_bit_enc(e,prob,bit,g_adapt_shift,g_adapt_num,g_prob_floor); return; }\n"
     "    diag_add(*prob,4096,bit);"),
    # ANS stats under HP_DIAG for any K (rANS hosts: flat2/fitpred/G)
    ('    if(getenv("HP_STATS")&&K==8) ans_stats(syms,nsym,hists,assign,Kc,extras,nextra);',
     '    if((getenv("HP_STATS")&&K==8)||getenv("HP_DIAG")) ans_stats(syms,nsym,hists,assign,Kc,extras,nextra);'),
    # only-pixbit isolation (copy only)
    ('            if(!strcmp(argv[i],"--only-fitpred"))only_fitpred=1;',
     '            if(!strcmp(argv[i],"--only-fitpred"))only_fitpred=1;\n'
     '            if(!strcmp(argv[i],"--only-pixbit"))only_pixbit=1;'),
])

# declare only_pixbit: find only_fitpred decl
s = open(os.path.join(BASE, "holopress6.c")).read()
import re
m = re.search(r"only_fitpred[=,;][^\n]*", s)
print("only_fitpred decl context:", [l for l in s.splitlines() if "only_fitpred" in l][:4])

# --- holopress6.c: only_pixbit decl + handler ---
patch("holopress6.c", [
    ("        int only_photo=0, only_fitpred=0;",
     "        int only_photo=0, only_fitpred=0, only_pixbit=0;"),
    ("        if(only_fitpred){",
     """        if(only_pixbit){
            int cfg=getenv("HP_PIXBIT_CFG")?atoi(getenv("HP_PIXBIT_CFG")):51;
            size_t len=0; uint8_t *p=pixbit_encode_cfg(px,w,h,cfg,0x3FFFFFu,&len);
            if(!p){ fprintf(stderr,"only-pixbit failed\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',25,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),1};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-pixbit cfg%d size %zu\\n",cfg,len+9);
            return 0;
        }
        if(only_fitpred){"""),
])

# --- mixg: meter hook + tagging in mix_encode_events ---
patch("mixg.inc.c", [
    ("static void mix_enc_bit(Enc*e,int p,int bit){\n    if(p<1)p=1; if(p>4095)p=4095;",
     "static void mix_enc_bit(Enc*e,int p,int bit){\n    if(p<1)p=1; if(p>4095)p=4095;\n    diag_add(p,4096,bit);"),
    # reset at start, token class default per event
    ("    MixState s; mix_state_init(&s,cfg,w,h);",
     "    diag_reset();\n    MixState s; mix_state_init(&s,cfg,w,h);"),
    ("        int tok=E->type;\n        double oc=0;",
     "        int tok=E->type;\n        double oc=0;\n        g_diag_class=2; g_diag_chcur=-1;"),
    # covered-literal residuals type4
    ("                    for(int ch=0;ch<NCH;ch++){\n                        int sign; mix_lit_residual_s(&s,cfg,g->planes,w,h,i,ch,&sign);",
     "                    for(int ch=0;ch<NCH;ch++){\n                        g_diag_class=5; g_diag_chcur=ch;\n                        int sign; mix_lit_residual_s(&s,cfg,g->planes,w,h,i,ch,&sign);"),
    # covered type5/6
    ("                for(int ch=0;ch<NCH;ch++){\n                    int sign; mix_lit_residual_s(&s,cfg,g->planes,w,h,i,ch,&sign);",
     "                for(int ch=0;ch<NCH;ch++){\n                    g_diag_class=5; g_diag_chcur=ch;\n                    int sign; mix_lit_residual_s(&s,cfg,g->planes,w,h,i,ch,&sign);"),
    # literal: joint branch = vset, per-ch residual = lit
    ("            if(cfg->flags&128){",
     "            g_diag_class=4;\n            if(cfg->flags&128){"),
    ("            if(!joint_done) for(int ch=0;ch<NCH;ch++){\n                MixCtx c; mix_ctx_fill(&s,g->planes,w,h,i,ch,prev_r,2,&c);",
     "            if(!joint_done) for(int ch=0;ch<NCH;ch++){\n                g_diag_class=1; g_diag_chcur=ch;\n                MixCtx c; mix_ctx_fill(&s,g->planes,w,h,i,ch,prev_r,2,&c);"),
    # print at end with payload structure
    ("    memcpy(out+16+dict_len+tile_len+ad_len+rap_len,e.out,e.out_len);",
     "    if(diag_on()) fprintf(stderr,\"DIAGHDR mixg hdr16 dict=%zu tile=%zu adapter=%zu rap=%zu stream=%zu\\n\",dict_len,tile_len,ad_len,rap_len,e.out_len);\n"
     "    diag_print(\"mixg\",total+9);\n"
     "    memcpy(out+16+dict_len+tile_len+ad_len+rap_len,e.out,e.out_len);"),
])

# --- escmix: meter in esc_mix_bit; class by sym in esc_ans_build ---
patch("escmix.inc.c", [
    ("    if(p<1)p=1; if(p>4095)p=4095;\n    if(enc){\n        uint32_t bound=(enc->range>>12)*(uint32_t)p;",
     "    if(p<1)p=1; if(p>4095)p=4095;\n    if(enc) diag_add(p,4096,*bit);\n    if(enc){\n        uint32_t bound=(enc->range>>12)*(uint32_t)p;"),
    ("        free(init_raw); free(ones1); free(tot1); free(ones2); free(tot2);\n    }\n    Enc enc={0}; enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;\n    size_t ei=0;",
     "        free(init_raw); free(ones1); free(tot1); free(ones2); free(tot2);\n    }\n    Enc enc={0}; enc.range=0xFFFFFFFFu; enc.cache=0; enc.cache_len=1;\n    size_t ei=0;\n    diag_reset();"),
    ("        } else v=syms[i].sym;\n        esc_sym_value(&s,syms[i].ctx,&enc,NULL,&v);",
     "        } else v=syms[i].sym;\n"
     "        g_diag_class=syms[i].small<0?1:2; g_diag_chcur=-1;\n"
     "        esc_sym_value(&s,syms[i].ctx,&enc,NULL,&v);"),
    ('    if(getenv("HP_ESCMIX_DEBUG"))',
     '    if(diag_on()) fprintf(stderr,"DIAGHDR escmix hdr=%zu stream=%zu cache=%zu nsym=%zu\\n",hdr,enc.out_len,cache_len,nsym);\n'
     '    diag_print("escmix",total);\n'
     '    if(getenv("HP_ESCMIX_DEBUG"))'),
])

# --- cath: side modes, vset joint/spatial, lit sample ---
patch("cath.inc.c", [
    ("static void cath_modes_enc(CathState*s,Enc*ed){\n    int nm=cath_nmodes(&s->cfg),bits=nm>8?4:3;",
     "static void cath_modes_enc(CathState*s,Enc*ed){\n    g_diag_class=3; g_diag_chcur=-1;\n    int nm=cath_nmodes(&s->cfg),bits=nm>8?4:3;"),
    ("    CathState s; cath_init(&s,c,w,h,0);\n    size_t n=(size_t)w*h;",
     "    diag_reset();\n    CathState s; cath_init(&s,c,w,h,0);\n    size_t n=(size_t)w*h;"),
    ("    *out_len=ed.out_len+12;\n    return out;",
     "    if(diag_on()) fprintf(stderr,\"DIAGHDR cath hdr12 stream=%zu\\n\",ed.out_len);\n"
     "    diag_print(\"cath\",ed.out_len+12+9);\n"
     "    *out_len=ed.out_len+12;\n    return out;"),
    # joint hit branch
    ("            if(best_layer>=0&&best_total<esc_total){",
     "            g_diag_class=4; g_diag_chcur=-1;\n            if(best_layer>=0&&best_total<esc_total){"),
    # esc branch: flags then per-ch
    ("            } else {\n                s->stat_esc++;",
     "            } else {\n                g_diag_class=6;\n                s->stat_esc++;"),
    ("                for(int ch=0;ch<4;ch++){\n                    g_esc_sp_ch=ch;\n                    if(use_sp[ch]){",
     "                for(int ch=0;ch<4;ch++){\n                    g_esc_sp_ch=ch;\n                    g_diag_class=use_sp[ch]?4:1; g_diag_chcur=ch;\n                    if(use_sp[ch]){"),
])

# --- cascade: sample tagging (esc flag / vset index / literal residual) ---
patch("cascade.inc.c", [
    ("    int div=(mult>1&&!(r%mult));\n    g_adapt_shift=c->casc_adapt;\n"
     "    if(nonemptyE) casc_enc_bit(ed,&s->esc[0][eE],best==1,c);\n"
     "    if(best==1) casc_enc_exp(ed,s->tree[0]+(size_t)eE*24,bestidx+1,c);\n"
     "    else {\n"
     "        if(nonemptyC) casc_enc_bit(ed,&s->esc[1][eC],best==2,c);\n"
     "        if(best==2) casc_enc_exp(ed,s->tree[1]+(size_t)eC*24,bestidx+1,c);\n"
     "    }\n"
     "    g_adapt_shift=host_adapt;\n"
     "    if(best==0){ enc_residualD2(ed,P,m);",
     "    int div=(mult>1&&!(r%mult));\n    g_adapt_shift=c->casc_adapt;\n"
     "    g_diag_chcur=ch; g_diag_class=6;\n"
     "    if(nonemptyE) casc_enc_bit(ed,&s->esc[0][eE],best==1,c);\n"
     "    g_diag_class=4;\n"
     "    if(best==1) casc_enc_exp(ed,s->tree[0]+(size_t)eE*24,bestidx+1,c);\n"
     "    else {\n"
     "        g_diag_class=6;\n"
     "        if(nonemptyC) casc_enc_bit(ed,&s->esc[1][eC],best==2,c);\n"
     "        g_diag_class=4;\n"
     "        if(best==2) casc_enc_exp(ed,s->tree[1]+(size_t)eC*24,bestidx+1,c);\n"
     "    }\n"
     "    g_adapt_shift=host_adapt;\n"
     "    g_diag_class=1;\n"
     "    if(best==0){ enc_residualD2(ed,P,m);"),
    ("        g_adapt_shift=host_adapt;\n        enc_residualD2(ed,P,m);",
     "        g_adapt_shift=host_adapt;\n        g_diag_class=1; g_diag_chcur=ch;\n        enc_residualD2(ed,P,m);"),
])

# --- fitpred: tag esc/vset bits per ch; print structure at return ---
patch("fitpred.inc.c", [
    ("            if(out_len){\n                if(nonemptyE)\n                    casc_enc_bit(&ed,&cs->esc[0][eE],best==1,&cc);\n"
     "                if(best==1)\n                    casc_enc_exp(&ed,cs->tree[0]+(size_t)eE*24,\n                                 bestidx+1,&cc);\n"
     "                else {\n"
     "                    if(nonemptyC)\n                        casc_enc_bit(&ed,&cs->esc[1][eC],best==2,&cc);\n"
     "                    if(best==2)\n                        casc_enc_exp(&ed,cs->tree[1]+(size_t)eC*24,\n                                     bestidx+1,&cc);\n"
     "                }",
     "            if(out_len){\n                g_diag_chcur=ch; g_diag_class=6;\n                if(nonemptyE)\n                    casc_enc_bit(&ed,&cs->esc[0][eE],best==1,&cc);\n"
     "                g_diag_class=4;\n                if(best==1)\n                    casc_enc_exp(&ed,cs->tree[0]+(size_t)eE*24,\n                                 bestidx+1,&cc);\n"
     "                else {\n"
     "                    g_diag_class=6;\n                    if(nonemptyC)\n                        casc_enc_bit(&ed,&cs->esc[1][eC],best==2,&cc);\n"
     "                    g_diag_class=4;\n                    if(best==2)\n                        casc_enc_exp(&ed,cs->tree[1]+(size_t)eC*24,\n                                     bestidx+1,&cc);\n"
     "                }"),
    ("        size_t total=20+8+4+wzlen+4+ed.out_len+ans_len;",
     "        size_t total=20+8+4+wzlen+4+ed.out_len+ans_len;\n"
     "        if(diag_on()) fprintf(stderr,\"DIAGHDR fitpred hdr36 weights_z=%zu escstream=%zu ans=%zu\\n\",wzlen,ed.out_len,ans_len);\n"
     "        diag_print(\"fitpred-esc\",total+9);"),
])

# --- pixbit: stage-based class in pb_bit + print ---
patch("pixbit.inc.c", [
    ("    if(s->enc){\n        Enc*e=s->enc;\n        uint32_t bound=(e->range>>14)*(uint32_t)p;",
     "    if(s->enc){\n        if(stage<32){ g_diag_class=2; g_diag_chcur=-1; }\n"
     "        else if(stage<64){ g_diag_class=1; g_diag_chcur=(stage-32)/8; }\n"
     "        else { g_diag_class=1; g_diag_chcur=(stage-64)/16; }\n"
     "        diag_add(p,16384,*bit);\n"
     "        Enc*e=s->enc;\n        uint32_t bound=(e->range>>14)*(uint32_t)p;"),
    ("    size_t hdrlen=5+(size_t)nconst*2;",
     "    size_t hdrlen=5+(size_t)nconst*2;\n"
     "    if(diag_on()) fprintf(stderr,\"DIAGHDR pixbit hdr=%zu stream=%zu\\n\",hdrlen,enc.out_len);\n"
     "    diag_print(\"pixbit\",hdrlen+enc.out_len+9);"),
    ("    PbState *s=malloc(sizeof(PbState));\n    pb_state_init(s,w);\n    s->litres=cfg&1; s->mode=(cfg>>1)&3;\n    if(s->mode>2){ pb_state_free(s); free(s); return NULL; }",
     "    diag_reset();\n    PbState *s=malloc(sizeof(PbState));\n    pb_state_init(s,w);\n    s->litres=cfg&1; s->mode=(cfg>>1)&3;\n    if(s->mode>2){ pb_state_free(s); free(s); return NULL; }"),
])

# --- holes: print patch blob structure ---
patch("holes.inc.c", [
    ("    free(zb);\n    *out_len=len+5+bl;",
     "    if(diag_on()) fprintf(stderr,\"DIAGHDR holes wrap5 patchblob=%zu patchblob_raw=%zu host=%zu\\n\",bl,blob_len,len);\n"
     "    free(zb);\n    *out_len=len+5+bl;"),
])
print("all diag patches applied")

# --- cascade D host print (alpha2) [applied in second pass] ---
# patch("cascade.inc.c", [
#   reset+print in casc_encode_d, side class around d_choose_modes ])
