#!/usr/bin/env python3
"""Kodak4 patch: archive-only extra xf trial(s) for the kodak3
(hdr27) tournament trial, on pristine merge8 copies
(holopress6.c.orig + mixg.inc.c.orig -> holopress6.c + mixg.inc.c).
Asserted hunks, atomic writes. Creator: Joshua Garrett Watts /
Holowatts. Clean-room integer; no fm4/PAQ/libjxl/GPL/AGPL/Grok code.

Merge8 state: archive mixg runs 4 trials (xf0, xf1, xf0-weighted
flags100, xf2; 3 passes) but the kodak3 trial clamps mixg's best
xf to 0/1 (xf2 best -> trial at xf0) with flags96, one trial,
4 passes. Kodak4 (HP_KODAK4=1, archive tier only) appends extra
ext2/4-pass trial(s) at other xf/flags combos and min-selects;
the original merge8 trial always runs first, so the candidate is
never worse than merge8 by construction. No format change: extra
trials emit ordinary hdr27 payloads (xf/flags already in payload),
merge8 decoder reads them. Plain / HP_MERGE8-only / fast / edit
encode byte-identical to merge8.

Modes (HP_KODAK4_MODE scout override; default from tune screen):
 1 true-best: extra trial at mixg's actual best (xf,flags) when
   that differs from the clamped merge8 trial.
 2 second-xf: extra trial at 1-xf0.
 3 xf sweep: extra trials at every xf in {0,1,2} not already run.
 4 scout-gated sweep: extra trial per (xf,flags) in
   {(0,96),(1,96),(2,96),(0,100)} not already run, spent only
   when that combo's ext0 mixg trial size is within
   HP_KODAK4_GATE permille (default K4_DEFAULT_GATE) of mixg's
   best trial size. Combos mixg did not run (cpugate/grayscale
   skip) are never spent.
"""
import os

K4_DEFAULT_MODE = 4
K4_DEFAULT_GATE = 2  # permille over mixg best ext0 trial size (tune screen)

def patch(path, hunks):
    src = open(path).read()
    for old, new in hunks:
        assert src.count(old) == 1, (path, old[:80], src.count(old))
        src = src.replace(old, new)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(src)
    os.replace(tmp, path)
    print("patched", path)

# ---- holopress6.c: trial-info globals + hook save/restore ----
patch("holopress6.c", [
    ("""static _Thread_local int g_mix_best_xf=-1;
static _Thread_local size_t g_mix_len=0;""",
     """static _Thread_local int g_mix_best_xf=-1;
static _Thread_local size_t g_mix_len=0;
/* kodak4: per-trial mixg record (xf/flags/payload len) for the
   archive extra-xf scout gate; written by mix_encode, read only
   by the HP_KODAK4 path, size-neutral otherwise. */
static _Thread_local int g_mix_best_flags=96;
static _Thread_local int g_mix_ntrial=0;
static _Thread_local int g_mix_trial_xf[4]={0,0,0,0};
static _Thread_local int g_mix_trial_flags[4]={0,0,0,0};
static _Thread_local size_t g_mix_trial_len[4]={0,0,0,0};"""),
    ("""                if(go){
                    size_t len=0;
                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    uint8_t *p=k3_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;""",
     """                if(go){
                    size_t len=0;
                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    int sv_bf=g_mix_best_flags,sv_nt=g_mix_ntrial;
                    int sv_tx[4],sv_tf[4]; size_t sv_tl[4];
                    memcpy(sv_tx,g_mix_trial_xf,sizeof(sv_tx));
                    memcpy(sv_tf,g_mix_trial_flags,sizeof(sv_tf));
                    memcpy(sv_tl,g_mix_trial_len,sizeof(sv_tl));
                    uint8_t *p=k3_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;
                    g_mix_best_flags=sv_bf; g_mix_ntrial=sv_nt;
                    memcpy(g_mix_trial_xf,sv_tx,sizeof(sv_tx));
                    memcpy(g_mix_trial_flags,sv_tf,sizeof(sv_tf));
                    memcpy(g_mix_trial_len,sv_tl,sizeof(sv_tl));"""),
])

# ---- mixg.inc.c: record trials + kodak4 extra trials in k3_encode ----
patch("mixg.inc.c", [
    ("""    uint8_t *best=NULL; size_t best_len=0;
    /* cpugate: exact grayscale => xf0/xf1 planes identical""",
     """    uint8_t *best=NULL; size_t best_len=0;
    g_mix_ntrial=0; /* kodak4 trial record, this mix_encode call */
    /* cpugate: exact grayscale => xf0/xf1 planes identical"""),
    ("""        size_t len=0;
        uint8_t *p=mix_encode_cfg(px,w,h,c,&len);
        fprintf(stderr,"cand mixg trial%d xf%d tp%d size=%zu\\n",
                ti,c->xf,c->tilepred,p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            g_mix_best_xf=c->xf; }""",
     """        size_t len=0;
        uint8_t *p=mix_encode_cfg(px,w,h,c,&len);
        fprintf(stderr,"cand mixg trial%d xf%d tp%d size=%zu\\n",
                ti,c->xf,c->tilepred,p?len+9:0);
        if(p&&g_mix_ntrial<4){ int q=g_mix_ntrial++;
            g_mix_trial_xf[q]=c->xf; g_mix_trial_flags[q]=c->flags;
            g_mix_trial_len[q]=len; }
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len;
            g_mix_best_xf=c->xf; g_mix_best_flags=c->flags; }"""),
])

old_k3 = open("mixg.inc.c").read()
start = old_k3.index("/* kodak3 tournament trial:")
end = old_k3.index("static int mix_decode")
old_block = old_k3[start:end]
assert "k3_encode" in old_block and old_block.count("mix_encode(px") == 1

new_block = """/* kodak3 tournament trial: ext bits from HP_KODAK3_EXT (default set
   by lane results), xf = mixg best xf (+ optional second xf).
   kodak4: HP_KODAK4=1 + archive tier appends extra xf/flags
   trial(s) (modes in patch_kodak4.py header); the merge8 trial
   always runs first and min-selection keeps the result
   never-worse than merge8. Extra trials are ordinary hdr27
   payloads; no format change. */
#ifndef K4_DEFAULT_MODE
#define K4_DEFAULT_MODE %d
#endif
#ifndef K4_DEFAULT_GATE
#define K4_DEFAULT_GATE %d
#endif
static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len){
    int ext=hp_env_int("HP_KODAK3_EXT",K3_DEFAULT_EXT);
    int nxf=hp_env_int("HP_KODAK3_XF",1);
    int kpasses=hp_env_int("HP_KODAK3_PASSES",K3_DEFAULT_PASSES);
    int kflags=hp_env_int("HP_KODAK3_FLAGS",K3_DEFAULT_FLAGS);
    int xf0=g_mix_best_xf>=0&&g_mix_best_xf<=1?g_mix_best_xf:0;
    /* snapshot mixg trial record before our own mix_encode calls
       overwrite it; restored at exit (hook also save/restores). */
    int snap_bx=g_mix_best_xf,snap_bf=g_mix_best_flags;
    int snap_nt=g_mix_ntrial; size_t snap_ml=g_mix_len;
    int snap_tx[4],snap_tf[4]; size_t snap_tl[4];
    memcpy(snap_tx,g_mix_trial_xf,sizeof(snap_tx));
    memcpy(snap_tf,g_mix_trial_flags,sizeof(snap_tf));
    memcpy(snap_tl,g_mix_trial_len,sizeof(snap_tl));
    /* trial list: merge8 base trial(s) first, kodak4 extras after */
    int txf[8],tfl[8],nt=0;
    txf[nt]=xf0; tfl[nt++]=kflags;
    if(nxf>=2){ txf[nt]=1-xf0; tfl[nt++]=kflags; }
    int k4=getenv("HP_KODAK4")&&atoi(getenv("HP_KODAK4"))&&
           hp_tier_env()==0;
    if(k4){
        int mode=hp_env_int("HP_KODAK4_MODE",K4_DEFAULT_MODE);
        int gate=hp_env_int("HP_KODAK4_GATE",K4_DEFAULT_GATE);
        static const int cand[4][2]={{0,96},{1,96},{2,96},{0,100}};
        for(int ci=0;ci<4&&nt<8;ci++){
            int cx=cand[ci][0],cf=cand[ci][1],want=0;
            if(mode==1) want=(cx==snap_bx&&cf==snap_bf);
            else if(mode==2) want=(cx==1-xf0&&cf==kflags);
            else if(mode==3) want=(cf==kflags);
            else if(mode==4){
                /* scout: spend only if this combo's ext0 mixg
                   trial ran and landed within gate permille of
                   mixg's best trial; unrun combos never spend. */
                for(int q=0;q<snap_nt;q++)
                    if(snap_tx[q]==cx&&snap_tf[q]==cf&&snap_ml&&
                       snap_tl[q]<=(snap_ml*(size_t)(1000+gate))/1000)
                        want=1;
            }
            if(!want) continue;
            int dup=0;
            for(int q=0;q<nt;q++) if(txf[q]==cx&&tfl[q]==cf) dup=1;
            if(!dup){ txf[nt]=cx; tfl[nt++]=cf; }
        }
        fprintf(stderr,"cand kodak4 mode%%d gate%%d trials%%d snap_bx%%d"
                " snap_bf%%d snap_nt%%d\\n",mode,gate,nt,snap_bx,snap_bf,
                snap_nt);
    }
    uint8_t *best=NULL; size_t best_len=0;
    for(int t=0;t<nt;t++){
        size_t len=0;
        /* reuse mix_encode single-trial path via env cfg */
        char buf[96];
        snprintf(buf,sizeof(buf),"%%d,0,1,128,10,0,16,65535,1,0,1,%%d,%%d",
                 txf[t],tfl[t],ext);
        const char *sv=getenv("HP_MIXG_CFG");
        char svbuf[128]={0}; if(sv)snprintf(svbuf,sizeof(svbuf),"%%s",sv);
        const char *svp=getenv("HP_MIXG_PASSES");
        char svpbuf[32]={0}; if(svp)snprintf(svpbuf,sizeof(svpbuf),"%%s",svp);
        setenv("HP_MIXG_CFG",buf,1);
        if(kpasses>0){ char pb[16]; snprintf(pb,sizeof(pb),"%%d",kpasses);
                       setenv("HP_MIXG_PASSES",pb,1); }
        uint8_t *p=mix_encode(px,w,h,&len);
        if(sv)setenv("HP_MIXG_CFG",svbuf,1); else unsetenv("HP_MIXG_CFG");
        if(kpasses>0){ if(svp)setenv("HP_MIXG_PASSES",svpbuf,1);
                       else unsetenv("HP_MIXG_PASSES"); }
        fprintf(stderr,"cand %%s trial xf%%d flags%%d ext%%d size=%%zu\\n",
                t<(nxf>=2?2:1)?"kodak3":"kodak4",txf[t],tfl[t],ext,
                p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    g_mix_best_xf=snap_bx; g_mix_best_flags=snap_bf;
    g_mix_ntrial=snap_nt; g_mix_len=snap_ml;
    memcpy(g_mix_trial_xf,snap_tx,sizeof(snap_tx));
    memcpy(g_mix_trial_flags,snap_tf,sizeof(snap_tf));
    memcpy(g_mix_trial_len,snap_tl,sizeof(snap_tl));
    *out_len=best_len;
    return best; }

""" % (K4_DEFAULT_MODE, K4_DEFAULT_GATE)

src = open("mixg.inc.c").read()
assert src.count(old_block) == 1
src = src.replace(old_block, new_block)
tmp = "mixg.inc.c.tmp"
with open(tmp, "w") as f:
    f.write(src)
os.replace(tmp, "mixg.inc.c")
print("patched mixg.inc.c k3_encode (kodak4)")
