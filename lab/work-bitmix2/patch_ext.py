#!/usr/bin/env python3
"""work-bitmix2 ext levers: applied after patch_bitmix2.py.
Extended payload header: cfg5 copyorder field ==5 (unused in old
payloads) signals a cfg7 byte after cfg6, before mask. cfg7:
 bit0 predsel (adaptive predictor selection by per-ch/act EMA
   over MED,W,N,NW,NE,succ,match), bits1-2 wshminus count
   (mixer weight lr that many shifts faster), bits3-4 tabminus
   count (model table adaptation that many shifts faster),
 bits5-7 actual copyorder. cfg7==0 => old format byte-identical.
(olsdirect/vote8/olsact16/residbp measured losers, removed.)
Creator: Joshua Garrett Watts / Holowatts."""
import os
BASE=os.path.dirname(os.path.abspath(__file__))
s=open(os.path.join(BASE,"bitmix.inc.c")).read()
def rep(old,new,cnt=1):
    global s
    assert s.count(old)==cnt,(old[:90],s.count(old))
    s=s.replace(old,new)

rep("    int palmode, olsx, mixx, rich, copyx;",
"""    int palmode, olsx, mixx, rich, copyx;
    int predsel, apmrate;
    int predema[4][16][7];""")
rep("    int16_t olsw[4][8][12];","    int16_t olsw[4][16][12];")
rep("    s->idmapsz=8192; s->idmapmask=8191;",
"""    s->idmapsz=8192; s->idmapmask=8191;
    for(int c=0;c<4;c++)for(int a=0;a<16;a++)for(int k=0;k<7;k++)
        s->predema[c][a][k]=256;""")
rep("    { int sv=s->rate; s->rate=1; /* APM sh=3: dense contexts */",
    "    { int sv=s->rate; s->rate=s->apmrate; /* APM adaptation */")
# predsel: insert after actclass computation
rep("""                s->actclass=act==0?0:act<=4?1:act<=16?2:act<=48?3:
                            act<=128?4:act<=320?5:act<=768?6:7;""",
"""                s->actclass=act==0?0:act<=4?1:act<=16?2:act<=48?3:
                            act<=128?4:act<=320?5:act<=768?6:7;
                int predcand[7]={med,Wv[ch],Nv[ch],NWv[ch],NEv[ch],
                                 Sv[ch],Mv[ch]};
                int predavail[7]={1,x>0,y>0,x&&y,y>0,
                                  s->succ_hit[0],s->match_len>0};
                if(s->predsel){
                    int bk=0,be=1<<30;
                    for(int k=0;k<7;k++) if(predavail[k]){
                        int e=s->predema[ch][s->actclass][k];
                        if(e<be){ be=e; bk=k; } }
                    med=predcand[bk]; s->med=med;
                    taps[0]=Wv[ch]-med; taps[1]=Nv[ch]-med;
                    taps[2]=NWv[ch]-med; taps[3]=NEv[ch]-med;
                    taps[4]=WWv[ch]-med; taps[5]=NNv[ch]-med;
                    if(s->olsx){ taps[6]=WWWv[ch]-med;
                        taps[7]=NNNv[ch]-med;
                        taps[9]=s->succ_hit[0]?Sv[ch]-med:0;
                        taps[10]=s->match_len>0?Mv[ch]-med:0; } }""")
rep("""                    rcur[x*4+ch]=(int16_t)err;""",
"""                    if(s->predsel) for(int k=0;k<7;k++)
                        if(predavail[k]){
                            int e=vals[ch]-predcand[k];
                            if(e<0)e=-e;
                            int *em=&s->predema[ch][s->actclass][k];
                            *em+=((e<<4)-*em)>>5; }
                    rcur[x*4+ch]=(int16_t)err;""")
# apply_cfg cfg7
rep("""static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6){""",
"""static void bm_apply_cfg(BmState*s,int cfg,int cfg2,int cfg3,int cfg4,
                         int cfg5,int cfg6,int cfg7){""")
rep("    s->copyorder=cfg5&7; s->possrc=(cfg5>>3)&1;",
"""    s->copyorder=cfg7?(cfg7>>5)&7:cfg5&7; s->possrc=(cfg5>>3)&1;
    s->predsel=cfg7&1;
    s->wshift-=((cfg7>>1)&3);
    s->rate-=((cfg7>>3)&3);
    s->apmrate=1;""")
rep("    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6);",
    "    bm_apply_cfg(s,cfg,cfg2,cfg3,cfg4,cfg5,cfg6,cfg7);",cnt=2)
# encode_cfg signature + header
rep("""static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  unsigned mask,size_t*out_len){""",
"""static uint8_t *bitmix_encode_cfg(uint32_t*px,int w,int h,int cfg,int cfg2,
                                  int cfg3,int cfg4,int cfg5,int cfg6,
                                  int cfg7,unsigned mask,size_t*out_len){""")
rep("""    size_t hdrlen=11+(size_t)nconst*2;
    uint8_t *out=malloc(hdrlen+enc.out_len);
    out[0]=(uint8_t)cfg; out[1]=(uint8_t)cfg2;
    out[2]=(uint8_t)cfg3; out[3]=(uint8_t)cfg4;
    out[4]=(uint8_t)cfg5; out[5]=(uint8_t)cfg6;
    memcpy(out+6,&s->mask,4);
    int cm=0; for(int c=0;c<4;c++) if(s->constch[c]) cm|=1<<c;
    out[10]=(uint8_t)cm;
    size_t o=11;""",
"""    size_t hdrlen=(cfg7?12:11)+(size_t)nconst*2;
    uint8_t *out=malloc(hdrlen+enc.out_len);
    out[0]=(uint8_t)cfg; out[1]=(uint8_t)cfg2;
    out[2]=(uint8_t)cfg3; out[3]=(uint8_t)cfg4;
    out[4]=(uint8_t)(cfg7?((cfg5&~7)|5):cfg5);
    out[5]=(uint8_t)cfg6;
    size_t mb=6;
    if(cfg7) out[mb++]=(uint8_t)cfg7;
    memcpy(out+mb,&s->mask,4);
    int cm=0; for(int c=0;c<4;c++) if(s->constch[c]) cm|=1<<c;
    out[mb+4]=(uint8_t)cm;
    size_t o=mb+5;""")
# decode header
rep("""    int cfg=data[0], cfg2=data[1], cfg3=data[2], cfg4=data[3],
        cfg5=data[4], cfg6=data[5];""",
"""    int cfg=data[0], cfg2=data[1], cfg3=data[2], cfg4=data[3],
        cfg5=data[4], cfg6=data[5];
    int cfg7=0; size_t mb=6;
    if((cfg5&7)==5){ if(len<12) return 1; cfg7=data[6]; mb=7; }""")
rep("    memcpy(&s->mask,data+6,4);","    memcpy(&s->mask,data+mb,4);")
rep("""    int cm=data[10]&15;
    size_t o=11;""",
"""    int cm=data[mb+4]&15;
    size_t o=mb+5;""")
rep('    int nt=hp_env_int("HP_BITMIX_TRIALS",6);\n    if(nt>6)nt=6;',
    '    int nt=hp_env_int("HP_BITMIX_TRIALS",8);\n    if(nt>8)nt=8;')
# env cfg 7th value + trials cfg7 column
rep("""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6);
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,mask,out_len); }""",
"""        int cfg=0,cfg2=0,cfg3=255,cfg4=0,cfg5=0,cfg6=0,cfg7=0;
        sscanf(getenv("HP_BITMIX_CFG"),"%d,%d,%d,%d,%d,%d,%d",
               &cfg,&cfg2,&cfg3,&cfg4,&cfg5,&cfg6,&cfg7);
        return bitmix_encode_cfg(px,w,h,cfg,cfg2,cfg3,cfg4,cfg5,
                                 cfg6,cfg7,mask,out_len); }""")
rep("""    static const int trials[][6]={
        {76,13,255,0,73,2},
        {76,13,255,0,73,0},
        {92,13,255,0,73,2},
        {80,13,255,0,41,0},
        {81,13,255,0,41,0},
        {77,13,255,0,73,2},
    };""",
"""    /* work-bitmix2 trial set (measured, sweep-trials1.log):
       lit mixx+wsh1 / lit olsx+mixx+wsh1+tab1 / idcode
       mixx+wsh1+tab1 / idcode copyx / lit xf0 mixx+wsh1 /
       old lit / old idcode / lit olsx+wsh1 */
    static const int trials[][7]={
        {1,15,255,32,9,64,34},
        {1,15,255,32,9,96,42},
        {13,15,255,32,73,66,42},
        {13,15,255,32,201,66,42},
        {0,15,255,32,9,64,34},
        {81,13,255,0,41,0,0},
        {76,13,255,0,73,0,0},
        {1,15,255,32,9,32,34},
    };""")
rep("""        uint8_t *p=bitmix_encode_cfg(px,w,h,trials[t][0],trials[t][1],
                                     trials[t][2],trials[t][3],
                                     trials[t][4],trials[t][5],
                                     mask,&len);""",
"""        uint8_t *p=bitmix_encode_cfg(px,w,h,trials[t][0],trials[t][1],
                                     trials[t][2],trials[t][3],
                                     trials[t][4],trials[t][5],
                                     trials[t][6],mask,&len);""")
rep("""        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d "
                "size=%zu\\n",t,trials[t][0],trials[t][1],
                trials[t][2],trials[t][3],trials[t][4],trials[t][5],
                p?len+9:0);""",
"""        fprintf(stderr,"cand bitmix trial%d cfg%d,%d,%d,%d,%d,%d,%d "
                "size=%zu\\n",t,trials[t][0],trials[t][1],
                trials[t][2],trials[t][3],trials[t][4],trials[t][5],
                trials[t][6],p?len+9:0);""")

tmp=os.path.join(BASE,"bitmix.inc.c.tmp")
open(tmp,"w").write(s); os.replace(tmp,os.path.join(BASE,"bitmix.inc.c"))
print("patched ext ok",len(s))
