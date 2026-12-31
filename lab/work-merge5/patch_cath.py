#!/usr/bin/env python3
"""Apply work-cathfm4 lane wiring to holopress6.c (asserted, atomic).
Cath lane shipped no patch script; this reproduces its holopress6.c
diff vs merge4 exactly (include, --only-cath, tournament candidate
after jcasc before photo, hdr19 decode). cath.inc.c is a lane input
file; its HP_MERGE4 enable is retargeted to HP_MERGE5 by
patch_merge5.py so plain/HP_MERGE4 stay byte-identical to merge4."""
import os
P = os.path.join(os.path.dirname(os.path.abspath(__file__)), "holopress6.c")
s = open(P).read()
orig = s

def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:80], s.count(old))
    s = s.replace(old, new)

rep('#include "cascade.inc.c"\n',
    '#include "cascade.inc.c"\n#include "cath.inc.c"\n')
rep('        int only_jcasc=0;\n',
    '        int only_jcasc=0, only_cath=0;\n')
rep('            if(!strcmp(argv[i],"--only-jcasc"))only_jcasc=1;\n',
    '            if(!strcmp(argv[i],"--only-jcasc"))only_jcasc=1;\n'
    '            if(!strcmp(argv[i],"--only-cath"))only_cath=1;\n')
rep('''        if(only_jcasc){
''',
    '''        if(only_cath){
            CathCfg cc=cath_cfg_env();
            size_t len=0; uint8_t *p=cath_encode_cfg(px,w,h,&cc,&len);
            if(!p){ fprintf(stderr,"only-cath bad cfg\\n"); return 2; }
            uint8_t hdr[9]={'H','P','6',19,(uint8_t)w,(uint8_t)(w>>8),
                            (uint8_t)h,(uint8_t)(h>>8),32};
            fwrite(hdr,1,9,stdout); fwrite(p,1,len,stdout);
            fprintf(stderr,"only-cath size %zu\\n",len+9);
            return 0;
        }
        if(only_jcasc){
''')
rep('''            vs2_enabled()||casc_enabled()||jcasc_enabled())){''',
    '''            vs2_enabled()||casc_enabled()||jcasc_enabled()||cath_enabled())){''')
# tournament candidate: after jcasc block, before photo gate
rep('''            if(hp_cand("photo")&&g_tier!=2&&''',
    '''            if(cath_enabled()&&g_tier!=2){
                /* spatial/joint cascade (work-cathfm4): gate like
                   jcasc (J-host scout + cascade trial close);
                   HP_CATH_NOGATE overrides, HP_CATH_GATE pct. */
                int gate_pct=hp_env_int("HP_CATH_GATE",8);
                size_t cur_best=cand&&cand_len<best_len?cand_len:best_len;
                size_t casc_len=g_jcasc_casc_len;
                int go=getenv("HP_CATH_NOGATE")!=NULL||
                       (g_casc_host_hint!=0&&casc_len&&
                        casc_len<=cur_best*(100+gate_pct)/100);
                fprintf(stderr,"cand cath gate casc=%zu cur=%zu go=%d\\n",
                        casc_len?casc_len+9:0,cur_best+9,go);
                if(go){
                    /* {joint_mask,setmax,spatial_mask,spatial_setmax,
                        casc_adapt,warm,host_adapt,prevmode,flags,key,
                        joint_adapt,flags2}; joint bits WN=1,N=2,W=4,
                        NE=8,NW=16,(N,NE)=32,(W,NW)=64,NN=128 */
                    static const CathCfg ctrials[]={
                        {14,32,0,16,3,1,4,1,1,4,4,0},  /* N+W+NE */
                        {71,32,0,16,3,1,4,1,1,4,4,0},  /* WN+N+W+(W,NW) */
                        {135,32,0,16,3,1,4,1,1,4,4,0}, /* WN+N+W+NN */
                    };
                    int ntr=g_tier==0?3:2;
                    if(getenv("HP_CATH_TRIALS"))
                        ntr=atoi(getenv("HP_CATH_TRIALS"));
                    if(ntr<0)ntr=0;
                    if(ntr>(int)(sizeof(ctrials)/sizeof(ctrials[0])))
                        ntr=sizeof(ctrials)/sizeof(ctrials[0]);
                    for(int ti=0;ti<ntr;ti++){
                        size_t len=0;
                        uint8_t *p=cath_encode_cfg(px,w,h,
                                                   &ctrials[ti],&len);
                        fprintf(stderr,"cand cath trial%d size=%zu\\n",
                                ti,p?len+9:0);
                        if(p&&(!cand||len<cand_len)){ free(cand);
                            cand=p; cand_len=len; cand_hdr3=19;
                            cand_hdr8=32; cand_name="cath"; }
                        else free(p);
                    }
                }
            }
            if(hp_cand("photo")&&g_tier!=2&&''')
rep('''        if(hdr[3]==14){ /* cascade in full Mode J (work-jcasc) */''',
    '''        if(hdr[3]==19){ /* spatial/joint cascade (work-cathfm4) */
            if(cath_decode(data,len,px,w,h)){
                fprintf(stderr,"cath decode failed\\n"); return 1; }
            fwrite(px,4,n,stdout); return 0;
        }
        if(hdr[3]==14){ /* cascade in full Mode J (work-jcasc) */''')

assert s != orig
tmp = P + ".tmp"
open(tmp, "w").write(s)
os.replace(tmp, P)
print("patched cath", len(orig), "->", len(s))
