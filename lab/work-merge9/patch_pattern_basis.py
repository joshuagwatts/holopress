#!/usr/bin/env python3
"""Pattern-basis lane (merge9 renumber hdr29, internal ext256; lane hdr28/ext128): merge8 base.c + *.inc.c.orig ->
holopress6.c + mixg.inc.c (+ pattern.inc.c verbatim lane file).
Asserted hunks, atomic writes. Creator: Joshua Garrett Watts /
Holowatts. Clean-room; no fm4/PAQ/libjxl/GPL/AGPL/Grok code."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(path, hunks):
    s = open(path).read()
    for old, new in hunks:
        assert s.count(old) == 1, (path, old[:90], s.count(old))
        s = s.replace(old, new)
    tmp = path + ".tmp"
    with open(tmp, "w") as f: f.write(s)
    os.replace(tmp, path)
    print("patched", os.path.basename(path), len(hunks), "hunks")

H = []
# forward decls
H.append((
"static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len);",
"static uint8_t *k3_encode(uint32_t*px,int w,int h,size_t*out_len);\n"
"static uint8_t *pb_encode(uint32_t*px,int w,int h,size_t*out_len);"))
# pb_predict forward + tentative globals before predict_at
H.append((
"static int predict_at(int pred,int ch,const int16_t*pl,int w,int x,int y){\n"
"    int v[6]; wp_neigh(pl,w,x,y,v);",
"static _Thread_local int g_pb_want,g_pb_k,g_pb_dir;\n"
"static int pb_predict(int id,int ch,int16_t**planes,const int16_t*pl,\n"
"                      int w,int h,int x,int y);\n"
"static int predict_at(int pred,int ch,const int16_t*pl,int w,int x,int y){\n"
"    if(pred>=22) return pb_predict(pred,ch,NULL,pl,w,0,x,y);\n"
"    int v[6]; wp_neigh(pl,w,x,y,v);"))
# include pattern module after predict_at
H.append((
"/* distance classes: 0:1 1:w-1 2:w 3:w+1 4:other(slot+extra) */",
'#include "pattern.inc.c"\n\n'
"/* distance classes: 0:1 1:w-1 2:w 3:w+1 4:other(slot+extra) */"))
# g_prep tile scoring: stride + candidate list incl PB/dir
H.append((
"        double *score=calloc((size_t)tw*th*4*24,sizeof(double));",
"        double *score=calloc((size_t)tw*th*4*64,sizeof(double));"))
H.append((
"""        if(tp_n>19)tp_n=19;
        for(size_t i=0;i<n;i+=g_fast?4:1){""",
"""        if(tp_n>19)tp_n=19;
        int cand[64],ncand=0;
        double pb_pen=hp_env_int("HP_PB_PEN",0)/1000.0;
        for(int p=0;p<tp_n;p++){
            if((p==15||p==16)&&!g_wp_tile) continue;
            if(p==17&&!g_rap_want) continue;
            if(p==18&&!g_wp21_want) continue;
            cand[ncand++]=p==14?17:p==15?18:p==16?19:p==17?20:p==18?21:p;
        }
        if(g_pb_want){
            for(int k=0;k<g_pb_k;k++) cand[ncand++]=22+k;
            if(g_pb_dir) for(int d=54;d<=61;d++) cand[ncand++]=d;
        }
        for(size_t i=0;i<n;i+=g_fast?4:1){"""))
H.append((
"""                for(int p=0;p<tp_n;p++){
                    int res=pl[i]-predict_at(p==14?17:p==15?18:p==16?19:p==17?20:p==18?21:p,ch,pl,w,x,y);
                    int mm=res>=0?res*2:-res*2-1;
                    score[(t*4+(g_tilepred_ch?ch:0))*24+p]+= mm<2048?stab[mm]:1.0+1.2*(31-__builtin_clz((unsigned)mm));
                }""",
"""                for(int ci=0;ci<ncand;ci++){
                    int pid=cand[ci];
                    int res=pl[i]-(pid>=22?pb_predict(pid,ch,g->planes,pl,w,h,x,y)
                                          :predict_at(pid,ch,pl,w,x,y));
                    int mm=res>=0?res*2:-res*2-1;
                    score[(t*4+(g_tilepred_ch?ch:0))*64+pid]+= (mm<2048?stab[mm]:1.0+1.2*(31-__builtin_clz((unsigned)mm)))
                        +(pid>=22?pb_pen:0);
                }"""))
H.append((
"""                int bp=0; for(int p=1;p<tp_n;p++){
                    if((p==15||p==16)&&!g_wp_tile) continue;
                    if(p==17&&!g_rap_want) continue;
                    if(p==18&&!g_wp21_want) continue;
                    if(score[(t*4+cc)*24+p]<score[(t*4+cc)*24+bp]) bp=p; }
                g_tilemap[t*nch2+cc]=(uint8_t)(bp==14?17:bp==15?18:bp==16?19:bp==17?20:bp==18?21:bp);""",
"""                int bp=cand[0]; for(int ci=1;ci<ncand;ci++){
                    if(score[(t*4+cc)*64+cand[ci]]<score[(t*4+cc)*64+bp])
                        bp=cand[ci]; }
                g_tilemap[t*nch2+cc]=(uint8_t)bp;"""))
# m refill with planes-aware PB
H.append((
"""                int sign; context_of(a,b,c,d,&sign);
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                int res=(pl[i]-predict_at(p,ch,pl,w,x,y))*sign;
                g->m[i*4+ch]=res>=0?res*2:-res*2-1;""",
"""                int sign; context_of(a,b,c,d,&sign);
                int e2=y>1?pl[i-2*w]:b, f2=x>1?pl[i-2]:a;
                int res=(pl[i]-(p>=22?pb_predict(p,ch,g->planes,pl,w,h,x,y)
                                     :predict_at(p,ch,pl,w,x,y)))*sign;
                g->m[i*4+ch]=res>=0?res*2:-res*2-1;"""))
# only-mixg hdr: handled by patch_merge9.py (g_mix_last_ext)
# tournament hook after kodak3, before longmatch
H.append((
"""            if(lm_enabled()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_LM_GATE",35);""",
"""            if(getenv("HP_PATTERN_BASIS")&&atoi(getenv("HP_PATTERN_BASIS"))&&g_tier==0){
                /* pattern basis (hdr29): mixg host + per-tile fitted
                   classes / directional preds; min wins, never-worse
                   vs merge8. Spend gate: mixg ran and is within
                   HP_PB_GATEPCT of cur best. */
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_PB_GATEPCT",2);
                int go=getenv("HP_PB_FORCE")!=NULL||
                       (g_mix_len&&n>=65536&&n<=4194304&&
                        cur_best*4>=n&&
                        g_mix_len<=cur_best*(100+gate_pct)/100);
                fprintf(stderr,"cand pattern-basis gate cur=%zu mixg=%zu go=%d\\n",
                        cur_best+9,g_mix_len?g_mix_len+9:0,go);
                if(go){
                    size_t len=0;
                    int sv_xf=g_mix_best_xf; size_t sv_ml=g_mix_len;
                    uint8_t *p=pb_encode(px,w,h,&len);
                    g_mix_best_xf=sv_xf; g_mix_len=sv_ml;
                    fprintf(stderr,"cand pattern-basis size=%zu\\n",p?len+9:0);
                    hp_prof("cand-pattern");
                    if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                        cand_len=len; cand_hdr3=29; cand_hdr8=1;
                        cand_name="pattern-basis"; }
                    else free(p);
                }
            }
            if(lm_enabled()&&g_tier!=2){
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                int gate_pct=hp_env_int("HP_LM_GATE",35);"""))
# decoder hdr29 before hdr27
H.append((
"""        if(hdr[3]==27){ /* kodak3 mixg ext (work-kodak3) */""",
"""        if(hdr[3]==29){ /* pattern basis mixg ext256 (work-pattern-basis) */
            if(mix_decode(data,len,px,w,h)){
                fprintf(stderr,"pattern decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==27){ /* kodak3 mixg ext (work-kodak3) */"""))

M = []
# cfg valid ext bit128
M.append((
"           c->ext>=0&&c->ext<256&&",
"           c->ext>=0&&c->ext<512&&"))
M.append((
"/* kodak3 ext bits (payload byte15, hdr27): 1 extra property models,",
"/* pattern-basis ext bit256 internal (hdr29; payload byte15 low bits only): per-tile fitted classes + directional\n"
"   preds (pattern.inc.c). kodak3 ext bits (payload byte15, hdr27):\n"
"   1 extra property models,"))
# mix_pred_val PB routing (planes-aware, cross terms exact)
M.append((
"""    if((c->flags&4)) return mix_weighted_pred(planes,w,h,i,ch,a,b,cc,d);
    if(pid==21&&s) return mix_wp21_pred(s,ch,a,b,cc,d,e2,f2);""",
"""    if((c->flags&4)) return mix_weighted_pred(planes,w,h,i,ch,a,b,cc,d);
    if(pid>=22) return pb_predict(pid,ch,planes,planes[ch],w,h,x,y);
    if(pid==21&&s) return mix_wp21_pred(s,ch,a,b,cc,d,e2,f2);"""))
# payload: PB blob section replaces raw tilemap when ext256
M.append((
"""    size_t tile_len=cfg->tilepred?(size_t)tw*th*((cfg->ext&16)?4:1):0;
    size_t ad_len=cfg->adapter?32:0;
    size_t rap_len=(cfg->ext&4)?256:0;
    size_t dict_len=(cfg->flags&512)?(size_t)(1+g_lm_ndict*4):0;
    size_t total=16+dict_len+tile_len+ad_len+rap_len+e.out_len;""",
"""    size_t tile_len=cfg->tilepred?(size_t)tw*th*((cfg->ext&16)?4:1):0;
    size_t ad_len=cfg->adapter?32:0;
    size_t rap_len=(cfg->ext&4)?256:0;
    size_t dict_len=(cfg->flags&512)?(size_t)(1+g_lm_ndict*4):0;
    /* pattern blob: [flag][u32 stored][u32 raw][data]; raw =
       [K][mode|cross<<2|dir<<3][K*48B weights][tilemap] */
    uint8_t *pb_sec=NULL; size_t pb_sec_len=0;
    if(cfg->ext&256){
        size_t raw_len=2+(size_t)g_pb_k*48+tile_len;
        uint8_t *raw=malloc(raw_len? raw_len:1);
        raw[0]=(uint8_t)g_pb_k;
        raw[1]=(uint8_t)(g_pb_mode|(g_pb_cross<<2)|(g_pb_dir<<4));
        size_t op=2;
        for(int k=0;k<g_pb_k;k++)for(int ch=1;ch<4;ch++){
            for(int j=0;j<14;j++) raw[op++]=(uint8_t)(int8_t)g_pb_w[k][ch][j];
            raw[op++]=g_pb_w[k][ch][14]&0xFF;
            raw[op++]=(g_pb_w[k][ch][14]>>8)&0xFF; }
        if(tile_len) memcpy(raw+op,g_tilemap,tile_len);
        const uint8_t *data=raw; size_t data_len=raw_len; int flag=0;
        uint8_t *zb=NULL;
        if(hp_env_int("HP_PB_TMAP",1)){
            size_t zcap=ZSTD_compressBound(raw_len);
            zb=malloc(zcap);
            size_t zl=ZSTD_compress(zb,zcap,raw,raw_len,19);
            if(!ZSTD_isError(zl)&&zl<raw_len){
                data=zb; data_len=zl; flag=1; }
        }
        pb_sec_len=9+data_len;
        pb_sec=malloc(pb_sec_len);
        pb_sec[0]=(uint8_t)flag;
        uint32_t v=(uint32_t)data_len; memcpy(pb_sec+1,&v,4);
        v=(uint32_t)raw_len; memcpy(pb_sec+5,&v,4);
        memcpy(pb_sec+9,data,data_len);
        fprintf(stderr,"cand pattern-basis blob raw=%zu stored=%zu "
                "tilemap=%zu weights=%zu K=%d zstd=%d\\n",
                raw_len,pb_sec_len,tile_len,(size_t)g_pb_k*48,
                g_pb_k,flag);
        free(zb); free(raw);
    }
    size_t tile_sec=(cfg->ext&256)?pb_sec_len:tile_len;
    size_t total=16+dict_len+tile_sec+ad_len+rap_len+e.out_len;"""))
M.append((
"""    if(tile_len) memcpy(out+16+dict_len,g_tilemap,tile_len);
    if(ad_len){ uint8_t*q=out+16+dict_len+tile_len;""",
"""    if(cfg->ext&256) memcpy(out+16+dict_len,pb_sec,pb_sec_len);
    else if(tile_len) memcpy(out+16+dict_len,g_tilemap,tile_len);
    free(pb_sec);
    if(ad_len){ uint8_t*q=out+16+dict_len+tile_sec;"""))
M.append((
"    if(rap_len){ uint8_t*q=out+16+dict_len+tile_len+ad_len;",
 "    if(rap_len){ uint8_t*q=out+16+dict_len+tile_sec+ad_len;"))
M.append((
"    memcpy(out+16+dict_len+tile_len+ad_len+rap_len,e.out,e.out_len);",
 "    memcpy(out+16+dict_len+tile_sec+ad_len+rap_len,e.out,e.out_len);"))
# mix_encode_cfg: fit before prep, compact after
M.append((
"""    g_tilech_want=(cfg.ext&16)?1:0;
    g_tilesz=(cfg.ext&32)?16:32; g_tilesz_lock=(cfg.ext&32)?1:0;
    int sv_fast=g_fast;""",
"""    g_tilech_want=(cfg.ext&16)?1:0;
    g_tilesz=(cfg.ext&32)?16:32; g_tilesz_lock=(cfg.ext&32)?1:0;
    g_pb_want=(cfg.ext&256)?1:0;
    if(g_pb_want){
        int16_t *pl[NCH]; size_t nn=(size_t)w*h;
        for(int c=0;c<NCH;c++) pl[c]=malloc((nn?nn:1)*2);
        for(size_t i=0;i<nn;i++) px_to_planes_x(px[i],pl,i,cfg.xf);
        pb_fit(pl,w,h);
        for(int c=0;c<NCH;c++) free(pl[c]);
    }
    int sv_fast=g_fast;"""))
M.append((
"""    GPrep g; g_prep(&g,px,w,h);
    g_fast=sv_fast;""",
"""    GPrep g; g_prep(&g,px,w,h);
    g_fast=sv_fast;
    if(g_pb_want&&g_tilepred){
        /* compact used PB classes to 22..22+ku-1, reorder weights */
        int remap[PB_MAXK]; for(int k=0;k<PB_MAXK;k++) remap[k]=-1;
        int ku=0;
        for(size_t q=0;q<g_tilemap_len;q++){
            int tp=g_tilemap[q];
            if(tp>=22&&tp<22+g_pb_k&&remap[tp-22]<0)
                remap[tp-22]=ku++;
        }
        static _Thread_local int nw[PB_MAXK][4][PB_NF];
        memset(nw,0,sizeof(nw));
        for(int k=0;k<g_pb_k;k++) if(remap[k]>=0)
            memcpy(nw[remap[k]],g_pb_w[k],sizeof(nw[0]));
        memcpy(g_pb_w,nw,sizeof(nw));
        for(size_t q=0;q<g_tilemap_len;q++){
            int tp=g_tilemap[q];
            if(tp>=22&&tp<22+g_pb_k) g_tilemap[q]=(uint8_t)(22+remap[tp-22]);
        }
        fprintf(stderr,"cand pattern-basis classes used=%d/%d\\n",ku,g_pb_k);
        g_pb_k=ku;
    }"""))
# mix_encode save/restore PB globals
M.append((
"""    int sv_tilesz=g_tilesz,sv_wpt=g_wp_tile,sv_rap=g_rap_want,
        sv_wp21=g_wp21_want,sv_tch=g_tilech_want,sv_tlock=g_tilesz_lock;""",
"""    int sv_tilesz=g_tilesz,sv_wpt=g_wp_tile,sv_rap=g_rap_want,
        sv_wp21=g_wp21_want,sv_tch=g_tilech_want,sv_tlock=g_tilesz_lock;
    int sv_pbw=g_pb_want,sv_pbk=g_pb_k,sv_pbm=g_pb_mode,
        sv_pbc=g_pb_cross,sv_pbd=g_pb_dir;
    static _Thread_local int sv_pb_weights[PB_MAXK][4][PB_NF];
    memcpy(sv_pb_weights,g_pb_w,sizeof(sv_pb_weights));"""))
M.append((
"""    g_tilesz=sv_tilesz; g_wp_tile=sv_wpt; g_rap_want=sv_rap;
    g_wp21_want=sv_wp21; g_tilech_want=sv_tch; g_tilesz_lock=sv_tlock;""",
"""    g_tilesz=sv_tilesz; g_wp_tile=sv_wpt; g_rap_want=sv_rap;
    g_wp21_want=sv_wp21; g_tilech_want=sv_tch; g_tilesz_lock=sv_tlock;
    g_pb_want=sv_pbw; g_pb_k=sv_pbk; g_pb_mode=sv_pbm;
    g_pb_cross=sv_pbc; g_pb_dir=sv_pbd;
    memcpy(g_pb_w,sv_pb_weights,sizeof(sv_pb_weights));"""))
# pb_encode after k3_encode (anchor: mix_decode start)
M.append((
"static int mix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){",
"""/* pattern tournament trial: mixg cfg ext256|32|2 (WP + fitted classes),
   xf = mixg best xf + alternate (true-cost min), passes scout. */
static uint8_t *pb_encode(uint32_t*px,int w,int h,size_t*out_len){
    int ext=hp_env_int("HP_PB_EXT",290);
    int nxf=hp_env_int("HP_PB_XF",1); /* merge9: measured isolation form */
    int passes=hp_env_int("HP_PB_PASSES",2); /* merge9: isolation passes */
    int flags=hp_env_int("HP_PB_FLAGS",96);
    int xf0=g_mix_best_xf>=0&&g_mix_best_xf<=2?g_mix_best_xf:0;
    int xfs[3]={xf0,xf0==1?0:1,2};
    uint8_t *best=NULL; size_t best_len=0;
    for(int t=0;t<nxf&&t<3;t++){
        if(t&&xfs[t]==xfs[0]) continue;
        char buf[96];
        snprintf(buf,sizeof(buf),"%d,0,1,128,10,0,16,65535,1,0,1,%d,%d",
                 xfs[t],flags,ext);
        const char *sv=getenv("HP_MIXG_CFG");
        char svbuf[128]={0}; if(sv)snprintf(svbuf,sizeof(svbuf),"%s",sv);
        const char *svp=getenv("HP_MIXG_PASSES");
        char svpbuf[32]={0}; if(svp)snprintf(svpbuf,sizeof(svpbuf),"%s",svp);
        setenv("HP_MIXG_CFG",buf,1);
        if(passes>0){ char pb[16]; snprintf(pb,sizeof(pb),"%d",passes);
                      setenv("HP_MIXG_PASSES",pb,1); }
        size_t len=0;
        uint8_t *p=mix_encode(px,w,h,&len);
        if(sv)setenv("HP_MIXG_CFG",svbuf,1); else unsetenv("HP_MIXG_CFG");
        if(passes>0){ if(svp)setenv("HP_MIXG_PASSES",svpbuf,1);
                      else unsetenv("HP_MIXG_PASSES"); }
        fprintf(stderr,"cand pattern-basis trial xf%d ext%d size=%zu\\n",
                xfs[t],ext,p?len+9:0);
        if(p&&(!best||len<best_len)){ free(best); best=p; best_len=len; }
        else free(p);
    }
    *out_len=best_len;
    return best; }

static int mix_decode(const uint8_t*data,size_t len,uint32_t*px,int w,int h){"""))
# mix_decode PB blob parse
M.append((
"""    if(len<16+dict_len+tile_len+ad_len+rap_len) return 1;""",
"""    size_t pb_sec_len=0; uint8_t *pb_raw=NULL; size_t pb_raw_len=0;
    if(cfg.ext&256){
        if(len<16+dict_len+9) return 1;
        const uint8_t*sec=data+16+dict_len;
        int flag=sec[0]; if(flag>1) return 1;
        uint32_t slen,rawlen;
        memcpy(&slen,sec+1,4); memcpy(&rawlen,sec+5,4);
        if(rawlen<2||rawlen>2+32*48+tile_len) return 1;
        if(len<16+dict_len+9+(size_t)slen) return 1;
        pb_raw=malloc(rawlen);
        if(flag){
            size_t dl=ZSTD_decompress(pb_raw,rawlen,sec+9,slen);
            if(ZSTD_isError(dl)||dl!=rawlen){ free(pb_raw); return 1; }
        } else {
            if(slen!=rawlen){ free(pb_raw); return 1; }
            memcpy(pb_raw,sec+9,rawlen);
        }
        pb_raw_len=rawlen; pb_sec_len=9+(size_t)slen;
        g_pb_k=pb_raw[0]; g_pb_mode=pb_raw[1]&3;
        g_pb_cross=(pb_raw[1]>>2)&3; g_pb_dir=(pb_raw[1]>>4)&1;
        if(g_pb_k>PB_MAXK||g_pb_mode>2||g_pb_cross>2||
           pb_raw_len!=2+(size_t)g_pb_k*48+tile_len){
            free(pb_raw); return 1; }
        memset(g_pb_w,0,sizeof(g_pb_w));
        size_t op=2;
        for(int k=0;k<g_pb_k;k++)for(int ch=1;ch<4;ch++){
            for(int j=0;j<14;j++) g_pb_w[k][ch][j]=(int8_t)pb_raw[op++];
            g_pb_w[k][ch][14]=(int16_t)(pb_raw[op]|(pb_raw[op+1]<<8));
            op+=2; }
        g_pb_want=1;
    }
    size_t tile_sec=(cfg.ext&256)?pb_sec_len:tile_len;
    if(len<16+dict_len+tile_sec+ad_len+rap_len){ free(pb_raw); return 1; }"""))
M.append((
"""    if(tile_len){ g_tilemap=malloc(tile_len);
        memcpy(g_tilemap,data+16+dict_len,tile_len); g_tilemap_len=tile_len;
        for(size_t q=0;q<tile_len;q++){ int tp=g_tilemap[q];
            if(tp>17&&!((tp<=19&&(cfg.ext&2))||(tp==20&&(cfg.ext&4))||
                        (tp==21&&(cfg.ext&64)))) return 1; } }""",
"""    if(tile_len){ g_tilemap=malloc(tile_len);
        if(cfg.ext&256)
            memcpy(g_tilemap,pb_raw+2+(size_t)g_pb_k*48,tile_len);
        else memcpy(g_tilemap,data+16+dict_len,tile_len);
        g_tilemap_len=tile_len;
        for(size_t q=0;q<tile_len;q++){ int tp=g_tilemap[q];
            if(tp>17&&!((tp<=19&&(cfg.ext&2))||(tp==20&&(cfg.ext&4))||
                        (tp==21&&(cfg.ext&64))||
                        ((cfg.ext&256)&&tp>=22&&tp<22+g_pb_k)||
                        ((cfg.ext&256)&&g_pb_dir&&tp>=54&&tp<=61))){
                free(pb_raw); return 1; } } }
    free(pb_raw);"""))
M.append((
"    if(ad_len){ const uint8_t*q=data+16+dict_len+tile_len;",
 "    if(ad_len){ const uint8_t*q=data+16+dict_len+tile_sec;"))
M.append((
"    if(rap_len){ const uint8_t*q=data+16+dict_len+tile_len+ad_len;",
 "    if(rap_len){ const uint8_t*q=data+16+dict_len+tile_sec+ad_len;"))
M.append((
"""    Dec d; dec_init(&d,data+16+dict_len+tile_len+ad_len+rap_len,
                    len-16-dict_len-tile_len-ad_len-rap_len);""",
"""    Dec d; dec_init(&d,data+16+dict_len+tile_sec+ad_len+rap_len,
                    len-16-dict_len-tile_sec-ad_len-rap_len);"""))

if __name__ == "__main__":
    patch(os.path.join(BASE, "holopress6.c"), H)
    patch(os.path.join(BASE, "mixg.inc.c"), M)
