#!/usr/bin/env python3
"""Merge9 wiring (work-merge9, 2026-12-31). Creator: Joshua Garrett
Watts / Holowatts. Clean-room integer; no fm4/PAQ/libjxl/AGPL/GPL/
Grok code. Applied last in the chain (pixbit2 -> jlm2 -> hostcost
-> kodak4 -> pattern-ctx -> pattern-basis -> merge9) on merge8 base.

Wiring decisions (overlaps):
- HP_MERGE9=1 implies HP_MERGE8 + HP_HOSTCOST + HP_KODAK4 +
  HP_PIXBIT2 + HP_JLM2 + HP_PATTERN_CTX + HP_PATTERN_BASIS;
  explicit lane env values (incl. 0) win. Plain / HP_MERGE8-only
  encode byte-identical to merge8 (compat-checked).
- pattern-ctx (hdr28, ext128/var1) folds into the kodak3 trial by
  REPLACEMENT (lane recommendation): base trial ext|128,
  flags|(var<<13), same trial count/passes. Kodak4 archive extra
  trials stay plain ext2/hdr27 candidates min-selected alongside,
  preserving the kodak4 lane gains exactly (flat-ui-12 xf2, Kodak
  held near-tie flip) whatever pattern does at those xf.
- pattern-basis renumbered hdr29 / internal ext256 (payload byte15
  carries low bits 32|2; hdr29 reconstructs ext256 at decode),
  archive-only tournament trial after kodak3, gate mixg within 2%
  of cur best, n 64K..4M (lane gate; lane code default read 3%
  archive, lane RESULTS text 2% archive -- merge9 uses 2%).
  Fast tier excluded: lane fast form was never screened and is
  poor fast-tier CPU economics; archive isolation was the measured
  form, so the trial defaults to that form (1 xf = mixg best,
  2 passes; lane tournament defaults 2 xf x 4 passes archive were
  unmeasured and cost flat-art-13 archive 115.8 vs 34.0 enc_cpu
  for a pixbit-rejected trial in the first merge9 bench) plus a
  >=2bpp spend gate (cur_best*4>=n: fitted classes pay on the
  literal-heavy photo class, Kodak/helix; low-bpp flat class is
  pixbit/flat2 territory). Basis hook save/restores kodak4 trial
  record + g_mix_last_ext so lm/escmix downstream see merge8 state.
- hostcost x jlm2: hostcost adapt/K trials reuse the jlm2 plan
  (fctx6 + DP retune) in the jlm slot and run plain-J trials in
  the cj slot; base jlm2 trial always runs first, min-selection.
- pixbit2 gate unchanged; its exact early-abort threshold is the
  updated cur_best (pattern/basis wins only tighten it, exact).
Asserted hunks, atomic writes."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(path, hunks):
    src = open(path).read()
    for old, new in hunks:
        assert src.count(old) == 1, (path, old[:80], src.count(old))
        src = src.replace(old, new)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(src)
    os.replace(tmp, path)
    print("patched", os.path.basename(path), len(hunks), "hunks")

patch(os.path.join(BASE, "holopress6.c"), [
# merge9 globals
("""static _Thread_local size_t g_mix_trial_len[4]={0,0,0,0};""",
 """static _Thread_local size_t g_mix_trial_len[4]={0,0,0,0};
/* merge9: hdr of winning k3 trial (27 kodak3/kodak4, 28 pattern-ctx),
   ext of winning mix_encode trial (only-mixg hdr), decode hdr for
   ext256 reconstruction (hdr29 pattern-basis). */
static _Thread_local int g_k3_hdr3=27;
static _Thread_local int g_mix_last_ext=0;
static _Thread_local int g_mix_hdr3=0;"""),
# HP_MERGE9 expansion before merge8 block
("""    /* merge8: HP_MERGE8=1 = merge7 + jlm hdr24 + pixbit hdr25 +""",
 """    /* merge9: HP_MERGE9=1 = merge8 + hostcost (J adapt/K trials) +
       kodak4 (archive extra-xf) + pixbit2 (cfg subset/abort) +
       jlm2 (fctx6) + pattern-ctx (hdr28, kodak3-trial replacement)
       + pattern-basis (hdr29, archive-only). Explicit lane env
       values win over HP_MERGE9. */
    if(getenv("HP_MERGE9")&&atoi(getenv("HP_MERGE9"))){
        if(!getenv("HP_MERGE8")) setenv("HP_MERGE8","1",1);
        if(!getenv("HP_HOSTCOST")) setenv("HP_HOSTCOST","1",1);
        if(!getenv("HP_KODAK4")) setenv("HP_KODAK4","1",1);
        if(!getenv("HP_PIXBIT2")) setenv("HP_PIXBIT2","1",1);
        if(!getenv("HP_JLM2")) setenv("HP_JLM2","1",1);
        if(!getenv("HP_PATTERN_CTX")) setenv("HP_PATTERN_CTX","1",1);
        if(!getenv("HP_PATTERN_BASIS")) setenv("HP_PATTERN_BASIS","1",1);
    }
    /* merge8: HP_MERGE8=1 = merge7 + jlm hdr24 + pixbit hdr25 +"""),
# kodak3 tournament: hdr from winning trial
("""                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=27; cand_hdr8=1;
                        cand_name="kodak3"; }""",
 """                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=g_k3_hdr3; cand_hdr8=1;
                        cand_name=g_k3_hdr3==28?"pattern-ctx":"kodak3"; }"""),
# basis hook: full state save/restore
("""                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    uint8_t *p=pb_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;""",
 """                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    int sv_bf=g_mix_best_flags,sv_nt=g_mix_ntrial;
                    int sv_le=g_mix_last_ext,sv_k3h=g_k3_hdr3;
                    int sv_tx[4],sv_tf[4]; size_t sv_tl[4];
                    memcpy(sv_tx,g_mix_trial_xf,sizeof(sv_tx));
                    memcpy(sv_tf,g_mix_trial_flags,sizeof(sv_tf));
                    memcpy(sv_tl,g_mix_trial_len,sizeof(sv_tl));
                    uint8_t *p=pb_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;
                    g_mix_best_flags=sv_bf; g_mix_ntrial=sv_nt;
                    g_mix_last_ext=sv_le; g_k3_hdr3=sv_k3h;
                    memcpy(g_mix_trial_xf,sv_tx,sizeof(sv_tx));
                    memcpy(g_mix_trial_flags,sv_tf,sizeof(sv_tf));
                    memcpy(g_mix_trial_len,sv_tl,sizeof(sv_tl));"""),
# only-mixg hdr from winning ext (basis ext256 not in payload byte)
("""            uint8_t hdr[9]={'H','P','6',(uint8_t)((p[15]&128)?28:p[15]?27:21),(uint8_t)w,(uint8_t)(w>>8),""",
 """            uint8_t hdr[9]={'H','P','6',(uint8_t)((g_mix_last_ext&256)?29:(g_mix_last_ext&128)?28:g_mix_last_ext?27:21),(uint8_t)w,(uint8_t)(w>>8),"""),
# decode dispatch: record hdr for ext reconstruction
("""        if(hdr[3]==29){ /* pattern basis mixg ext256 (work-pattern-basis) */
            if(mix_decode(data,len,px,w,h)){""",
 """        if(hdr[3]==29){ /* pattern basis mixg ext256 (work-pattern-basis) */
            g_mix_hdr3=29;
            if(mix_decode(data,len,px,w,h)){"""),
("""        if(hdr[3]==28){ /* pattern-ctx mixg ext128 (work-pattern-ctx) */
            if(mix_decode(data,len,px,w,h)){""",
 """        if(hdr[3]==28){ /* pattern-ctx mixg ext128 (work-pattern-ctx) */
            g_mix_hdr3=28;
            if(mix_decode(data,len,px,w,h)){"""),
("""        if(hdr[3]==27){ /* kodak3 mixg ext (work-kodak3) */
            if(mix_decode(data,len,px,w,h)){""",
 """        if(hdr[3]==27){ /* kodak3 mixg ext (work-kodak3) */
            g_mix_hdr3=27;
            if(mix_decode(data,len,px,w,h)){"""),
])

patch(os.path.join(BASE, "mixg.inc.c"), [
# winning ext record
("""        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            g_mix_best_xf=c->xf; g_mix_best_flags=c->flags; }""",
 """        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            g_mix_best_xf=c->xf; g_mix_best_flags=c->flags;
            g_mix_last_ext=c->ext; }"""),
# k3 trial list: pattern-ctx replacement base, plain kodak4 extras
("""    int txf[8],tfl[8],nt=0;
    txf[nt]=xf0; tfl[nt++]=kflags;
    if(nxf>=2){ txf[nt]=1-xf0; tfl[nt++]=kflags; }""",
 """    int txf[8],tfl[8],text[8],thdr[8],nt=0;
    /* merge9 pattern-ctx replacement: base trial(s) carry ext128 /
       var<<13 (hdr28) when HP_PATTERN_CTX=1; kodak4 extras below
       stay plain ext/hdr27 min-selected candidates. */
    int patctx=getenv("HP_PATTERN_CTX")&&atoi(getenv("HP_PATTERN_CTX"));
    int pext=patctx?(ext|128):ext;
    int pflags=patctx?(kflags|((hp_env_int("HP_PATTERN_VAR",1)&7)<<13))
                      :kflags;
    g_k3_hdr3=27;
    txf[nt]=xf0; tfl[nt]=pflags; text[nt]=pext; thdr[nt++]=patctx?28:27;
    if(nxf>=2){ txf[nt]=1-xf0; tfl[nt]=pflags; text[nt]=pext;
                thdr[nt++]=patctx?28:27; }"""),
("""            if(!dup){ txf[nt]=cx; tfl[nt++]=cf; }""",
 """            if(!dup){ txf[nt]=cx; tfl[nt]=cf; text[nt]=ext;
                      thdr[nt++]=27; }"""),
("""                 txf[t],tfl[t],ext);""",
 """                 txf[t],tfl[t],text[t]);"""),
("""        fprintf(stderr,"cand %s trial xf%d flags%d ext%d size=%zu\\n",
                t<(nxf>=2?2:1)?"kodak3":"kodak4",txf[t],tfl[t],ext,
                p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }""",
 """        fprintf(stderr,"cand %s trial xf%d flags%d ext%d size=%zu\\n",
                t<(nxf>=2?2:1)?(thdr[t]==28?"pattern-ctx":"kodak3")
                               :"kodak4",txf[t],tfl[t],text[t],
                p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            g_k3_hdr3=thdr[t]; }"""),
# decode: hdr29 reconstructs internal ext256
("""    cfg.wsh=data[12]; cfg.flags=data[13]|(data[14]<<8); cfg.ext=data[15];""",
 """    cfg.wsh=data[12]; cfg.flags=data[13]|(data[14]<<8); cfg.ext=data[15];
    if(g_mix_hdr3==29) cfg.ext|=256; /* merge9 pattern-basis */"""),
])

patch(os.path.join(BASE, "pattern.inc.c"), [
("""/* ---------- pattern basis / per-tile fitted transform
   (work-pattern-basis, hdr[3]=28, mixg ext bit 128) ----------""",
 """/* ---------- pattern basis / per-tile fitted transform
   (work-pattern-basis; merge9 hdr[3]=29, internal mixg ext bit 256,
   payload byte15 carries low bits 32|2) ----------"""),
])
print("patch_merge9 applied")
