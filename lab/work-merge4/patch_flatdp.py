#!/usr/bin/env python3
"""flatdp patch (merge4 chain step 1): flat2.inc.c.orig + dp_block.c
-> flat2.inc.c, then splice into CURRENT holopress6.c (regen.sh
seeds it from base.c = work-merge3 holopress6.c). DP default sets
are gated to HP_MERGE4=1 or HP_FLATDP=1 (HP_FLATDP_OFF=1 forces
greedy) so plain/HP_MERGE3-only encode is merge3-identical;
--only-flat2 DP vars remain available for isolation.
Asserts every hunk; atomic writes; re-runnable from pristine copies.
DP vars 111..120 (base 74,101,100,103,43,20,44,103+VM,20+LZ,74+delta),
stream stored under base var id: no format change, merge3 decoder reads
DP files. Also fixes flat2 delta-table bug (learned deltas were never
copied into deltas[][]; delta vars transmitted uninitialized bytes --
hash-exact only because decoder used the same transmitted table)."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))

def save(name, s):
    tmp = os.path.join(BASE, name + ".tmp")
    open(tmp, "w").write(s); os.replace(tmp, os.path.join(BASE, name))

s = open(os.path.join(BASE, "flat2.inc.c.orig")).read()
dp = open(os.path.join(BASE, "dp_block.c")).read()

def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:90], s.count(old))
    s = s.replace(old, new)

# 1. insert DP block before variant-id comment
rep("/* variant ids:", dp + "\n/* variant ids:")
# 2. variant comment
rep("""   109 =96 pal16384   110 =74 pal16384 */""",
"""   109 =96 pal16384   110 =74 pal16384
   111 =74+DP  112 =101+DP  113 =100+DP  114 =103+DP  115 =43+DP
   116 =20+DP  117 =44+DP   118 =103+DP+VM(no MTF offer)
   119 =20+DP+LZ(no MTF offer)  120 =74+DP+delta palette
   DP vars store the base var id in the stream (no format change). */""")
# 3. var mapping at encode_var entry
rep("""static uint8_t *flat2_encode_var(uint32_t*px,int w,int h,int var,size_t*out_len){
    size_t n=(size_t)w*h;""",
"""static uint8_t *flat2_encode_var(uint32_t*px,int w,int h,int var,size_t*out_len){
    size_t n=(size_t)w*h;
    int var_in=var, dp=0, dp_vm=0, dp_lz=0, dp_delta=0;
    if(var>=111){ /* flatdp: map to base var, stream keeps base id */
        static const int dpbase[]={74,101,100,103,43,20,44,103,20,74};
        if(var>120) return NULL;
        dp=1; var=dpbase[var-111];
        dp_vm=(var_in==118); dp_lz=(var_in==119); dp_delta=(var_in==120);
        if(getenv("HP_FLATDP_VM"))dp_vm=atoi(getenv("HP_FLATDP_VM"));
        if(getenv("HP_FLATDP_LZ"))dp_lz=atoi(getenv("HP_FLATDP_LZ"));
        if(getenv("HP_FLATDP_DELTA"))dp_delta=atoi(getenv("HP_FLATDP_DELTA"));
    }""")
# 4. delta: learn for DP delta; greedy must not use DP-only delta;
#    fix uninitialized delta table copy bug
rep("""    int use_delta=(var==29||var==35||var==40||var==41||var==50||var==51||var==58||var==59||var==88||var==90||var==91);""",
"""    int use_delta=(var==29||var==35||var==40||var==41||var==50||var==51||var==58||var==59||var==88||var==90||var==91)||dp_delta;""")
rep("""            ndelta=nd<63?nd:63;
            free(de);""",
"""            ndelta=nd<63?nd:63;
            for(int k2=0;k2<ndelta;k2++) memcpy(deltas[k2],&de[k2].k,4);
            free(de);""")
rep("""                if(use_delta&&ndelta&&(!delta_lit_only||idx[i]==0xFFFF)){""",
"""                if(use_delta&&!dp_delta&&ndelta&&(!delta_lit_only||idx[i]==0xFFFF)){""")
# 5. ctx refactor: greedy + decoder share f2_ctx_of (exact same formula)
ctx_old = """        int prev0=(prevtok==0||prevtok==8)?1:0;
        int ctx;
        if(var==28) ctx=eq6;
        else if(var==31||var==74||var==98||var==99||var==100||var==101||var==102||var==105||var==107||var==110) ctx=((eq6*4)+prevtok)*3+aclass;
        else if(var==96||var==109){ int gd=a==0xFFFF||bb==0xFFFF?99:abs(a-bb);
            int gb=gd==0?0:gd==1?1:gd<=4?2:3;
            ctx=((eq6*4)+prevtok)*4+gb; }
        else if((var>=47&&var<=55)||var==60||var==61) ctx=eq6*2+prev0;
        else if(var==71||var==93) ctx=(((eq6*3)+aclass)*2+prev0)*2+((x==0||y==0)?1:0);
        else if(var==72||var==94||var==104||var==106||var==108){ int lr=0; while(x>lr&&lr<8&&idx[i-1-lr]==a)lr++;
            int lb=lr==0?0:lr==1?1:lr<=3?2:lr<=7?3:4;
            ctx=(eq6*3+aclass)*5+lb; }
        else if(var==73||var==103){ int gd=a==0xFFFF||bb==0xFFFF?99:abs(a-bb);
            int gb=gd==0?0:gd==1?1:gd<=4?2:3;
            ctx=(eq6*3+aclass)*4+gb; }
        else if(var==75||var==95){ int eq8=eq6|((a==nn)?64:0)|((bb==ww)?128:0);
            ctx=eq8*2+prev0; }
        else if(var==76){ int cand6[6]={a,bb,c,d,ww,nn}; int distinct=0;
            for(int k=0;k<6;k++){ int seen=0;
                for(int j=0;j<k;j++) if(cand6[j]==cand6[k])seen=1;
                if(!seen)distinct++; }
            int db=distinct<=1?0:distinct==2?1:distinct==3?2:3;
            ctx=(eq6*3+aclass)*4+db; }
        else ctx=((eq6*3)+aclass)*2+prev0;"""
rep(ctx_old,
    "        int ctx=f2_ctx_of(var,eq6,aclass,prevtok,x,y,a,bb,c,d,ww,nn,idx,i,w);",
    cnt=2)
# 5b. adaptive K sweep when DP (K64 measured win on screenshot/logo-10,
#     loss on flat-shapes/art-13 blob overhead; small n keeps old sweep)
rep("""    static const int Ks_big[]={8,16};
    static const int Ks_all[]={4,8,16,32};
    const int *Ks=n>8000000?Ks_big:Ks_all;
    int nk=n>8000000?2:4;""",
"""    static const int Ks_big[]={8,16};
    static const int Ks_all[]={4,8,16,32};
    const int *Ks=n>8000000?Ks_big:Ks_all;
    int nk=n>8000000?2:4;""")
# 6. greedy ans_build capture + DP iterations, min-blob kept
rep("""    uint8_t *best=NULL; size_t best_len=0;
    for(int k=0;k<nk;k++){
        size_t len; uint8_t *p=ans_build(b.s,b.n,rc,F2_NCTX,alpha,
                                          NULL,0,b.e,b.ne,cs,cslen,Ks[k],&len);
        if(!best||len<best_len){ free(best); best=p; best_len=len; } else free(p);
    }
    g_palette=0;""",
"""    uint8_t *best=NULL; size_t best_len=0;
    AnsCosts greedy_ac; memset(&greedy_ac,0,sizeof(greedy_ac));
    int have_gac=0;
    for(int k=0;k<nk;k++){
        size_t len; AnsCosts ac_tmp; memset(&ac_tmp,0,sizeof(ac_tmp));
        uint8_t *p=ans_build_c(b.s,b.n,rc,F2_NCTX,alpha,
                               NULL,0,b.e,b.ne,cs,cslen,Ks[k],&len,
                               dp?&ac_tmp:NULL);
        if(!best||len<best_len){ free(best); best=p; best_len=len;
            f2dp_free_ac(&greedy_ac); greedy_ac=ac_tmp; have_gac=dp;
        } else { free(p); f2dp_free_ac(&ac_tmp); }
    }
    if(!g_flat2_gate_len||best_len<g_flat2_gate_len)
        g_flat2_gate_len=best_len;
    if(dp){
        const char *cseq=getenv("HP_FLATDP_COSTSEQ");
        if(!cseq||!cseq[0])cseq=g_tier==0?"0101":g_tier==1?"01":"0";
        int iter=hp_env_int("HP_FLATDP_ITER",(int)strlen(cseq));
        if(iter<1)iter=1; if(iter>6)iter=6;
        int cmode_fix=hp_env_int("HP_FLATDP_COST",-1);
        double t_dp0=now_s();
        double M=hp_env_int("HP_FLATDP_M",16);
        int use_run=hp_env_int("HP_FLATDP_RUN",1);
        int use_lit=hp_env_int("HP_FLATDP_LIT",1);
        int mtf_offer=(dp_vm||dp_lz)?0:hp_env_int("HP_FLATDP_MTF",64);
        F2DP *pre=f2dp_prep(px,idx,w,h,var,use_delta,ndelta,deltas,
                             dp_vm,dp_lz);
        double t_prep=now_s();
        int cmode0=cmode_fix>=0?cmode_fix:cseq[0]-'0';
        float *cost=f2dp_costs(res_cnt,have_gac?&greedy_ac:NULL,cmode0,M);
        double greedy_est=0;
        for(size_t q=0;q<b.n;q++)
            greedy_est+=cost[(size_t)b.s[q].ctx*256+b.s[q].sym];
        for(size_t q=0;q<b.ne;q++)greedy_est+=b.e[q].nbits;
        uint64_t prev_hash=0;
        for(int it=0;it<iter;it++){
            int cmode=cmode_fix>=0?cmode_fix
                      :cseq[it%(int)strlen(cseq)]-'0';
            double t_it0=now_s();
            F2Buf db={0}; int *drc=calloc((size_t)F2_NCTX*256,4);
            double est=0; long tc[13];
            uint64_t hh=f2dp_run(pre,cost,px,idx,w,h,var,mtf_offer,
                                 use_run,dp_vm,dp_lz,use_lit,
                                 &db,drc,&est,tc);
            int dalpha=db.maxsym+1;
            if(dalpha<16)dalpha=16; if(dalpha>256)dalpha=256;
            int *drcp=drc;
            if(dalpha<256){
                drcp=calloc((size_t)F2_NCTX*dalpha,4);
                for(int c2=0;c2<F2_NCTX;c2++)
                    memcpy(drcp+(size_t)c2*dalpha,drc+(size_t)c2*256,
                           sizeof(int)*dalpha);
            }
            double t_run=now_s();
            uint8_t *dbest=NULL; size_t dbest_len=0;
            AnsCosts dac; memset(&dac,0,sizeof(dac)); int have_dac=0;
            static const int Ks_mid_big[]={32,64};
            static const int Ks_mid_small[]={8,16};
            static const int Ks_fin_big[]={16,32,64};
            const int *dKs=Ks; int dnk=nk;
            if(!getenv("HP_FLAT2_K")){
                if(it+1<iter){ dKs=n>=500000?Ks_mid_big:Ks_mid_small; dnk=2; }
                else if(n>=500000&&n<=8000000){ dKs=Ks_fin_big; dnk=3; }
            }
            for(int k=0;k<dnk;k++){
                size_t len; AnsCosts ac_tmp; memset(&ac_tmp,0,sizeof(ac_tmp));
                uint8_t *p=ans_build_c(db.s,db.n,drcp,F2_NCTX,dalpha,
                                       NULL,0,db.e,db.ne,cs,cslen,dKs[k],
                                       &len,dp?&ac_tmp:NULL);
                if(!dbest||len<dbest_len){ free(dbest); dbest=p;
                    dbest_len=len; f2dp_free_ac(&dac); dac=ac_tmp;
                    have_dac=1;
                } else { free(p); f2dp_free_ac(&ac_tmp); }
            }
            fprintf(stderr," flatdp var%d base%d iter%d cost%d M%.0f "
                    "estB=%.0f greedyEstB=%.0f blob=%zu greedy=%zu "
                    "tok neigh%ld mtf%ld ires%ld lit%ld run%ld vm%ld "
                    "lz%ld delta%ld\\n",
                    var_in,var,it,cmode,M,est/8,greedy_est/8,dbest_len,
                    best_len,tc[0]+tc[1]+tc[2]+tc[3]+tc[4]+tc[5],tc[10],
                    tc[6],tc[7],tc[8],tc[9],tc[11],tc[12]);
            if(dbest&&dbest_len<best_len){ free(best); best=dbest;
                best_len=dbest_len; } else free(dbest);
            free(db.s); free(db.e); if(drcp!=drc)free(drcp);
            if(hh==prev_hash){ f2dp_free_ac(&dac); free(drc); break; }
            prev_hash=hh;
            if(getenv("HP_FLATDP_TIME"))
                fprintf(stderr," flatdp-time var%d iter%d prep=%.2f "
                        "run=%.2f ans=%.2f\\n",var_in,it,t_prep-t_dp0,
                        t_run-t_it0,now_s()-t_run);
            if(it+1<iter){ free(cost);
                int cmode_next=cmode_fix>=0?cmode_fix
                    :cseq[(it+1)%(int)strlen(cseq)]-'0';
                cost=f2dp_costs(drc,have_dac?&dac:NULL,cmode_next,M); }
            f2dp_free_ac(&dac); free(drc);
        }
        free(cost); f2dp_free(pre);
    }
    f2dp_free_ac(&greedy_ac);
    g_palette=0;""")
# 6b. flat2_encode resets gate len
rep("""static uint8_t *flat2_encode(uint32_t*px,int w,int h,size_t*out_len,int*var_out){
    size_t n=(size_t)w*h;""",
"""static uint8_t *flat2_encode(uint32_t*px,int w,int h,size_t*out_len,int*var_out){
    size_t n=(size_t)w*h;
    g_flat2_gate_len=0;""")
# 7. default variant sets: DP replaces its base var (DP blob <= base
#    blob by construction); HP_FLATDP_OFF restores merge3 sets
rep("""    static const int defvars[]={20,43,44,74,100,101,103};
    static const int fastvars[]={20,43,74,101,103};
    static const int editvars[]={43,74,103};
    static const int bigvars[]={20,43};
    static const int allvars[]={20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,83,84,86,87,88,90,91,93,94,95,96,98,99,100,101,102,103,104,105,106,107,108,109,110};
    const int *vars=defvars; int nv=7;
    if(getenv("HP_FLAT2_ALL")){ vars=allvars; nv=79; }
    else if(n>8000000){ vars=bigvars; nv=2; }
    else if(g_tier==1){ vars=fastvars; nv=5; }
    else if(g_tier==2){ vars=editvars; nv=3; }
    if(only>=0){ vars=allvars; nv=79; }""",
"""    static const int defvars[]={20,43,44,111,112,113,114};
    static const int fastvars[]={20,43,111,112,114};
    static const int editvars[]={43,111,114};
    static const int olddef[]={20,43,44,74,100,101,103};
    static const int oldfast[]={20,43,74,101,103};
    static const int oldedit[]={43,74,103};
    static const int bigvars[]={20,43};
    static const int allvars[]={20,21,22,23,24,25,26,27,28,29,30,31,32,33,34,35,36,37,38,39,40,41,42,43,44,45,46,47,48,49,50,51,52,53,54,55,56,57,58,59,60,61,62,63,64,65,66,67,68,69,70,71,72,73,74,75,76,83,84,86,87,88,90,91,93,94,95,96,98,99,100,101,102,103,104,105,106,107,108,109,110,111,112,113,114,115,116,117,118,119,120};
    int dp_off=(getenv("HP_FLATDP_OFF")&&atoi(getenv("HP_FLATDP_OFF")))||
        !((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
          (getenv("HP_FLATDP")&&atoi(getenv("HP_FLATDP"))));
    const int *vars=dp_off?olddef:defvars; int nv=7;
    if(getenv("HP_FLAT2_ALL")){ vars=allvars; nv=91; }
    else if(n>8000000){ vars=bigvars; nv=2; }
    else if(g_tier==1){ vars=dp_off?oldfast:fastvars; nv=5; }
    else if(g_tier==2){ vars=dp_off?oldedit:editvars; nv=3; }
    if(only>=0){ vars=allvars; nv=91; }""")
rep("""        if(only<0&&var==44&&g_flat2_uniq_hint>0&&g_flat2_uniq_hint<=4096""",
"""        if(only<0&&(var==44||var==117)&&g_flat2_uniq_hint>0&&g_flat2_uniq_hint<=4096""")
save("flat2.inc.c", s)

# 8. tournament gates see greedy flat2 length (never-worse construction)
#    (applied to src after splice below)
# splice into current holopress6.c
src = open(os.path.join(BASE, "holopress6.c")).read()
start = src.index("/* ---------- flat2 mode")
end = src.index("static int hp_cand")
src = src[:start] + s + "\n" + src[end:]
def srep(old,new,cnt=1):
    global src
    assert src.count(old)==cnt,(old[:80],src.count(old))
    src=src.replace(old,new)
srep("""                size_t limit=best_len;
                if(cand&&cand_len<limit) limit=cand_len;""",
"""                size_t limit=best_len;
                if(cand){ size_t adj=flat2_gate_adjust(cand_len,best_len);
                    if(adj<limit) limit=adj; }""")
srep("""            g_vs2_best_hint=cand&&cand_len<best_len?cand_len:best_len;""",
"""            { size_t adj=cand?flat2_gate_adjust(cand_len,best_len):best_len;
              g_vs2_best_hint=adj<best_len?adj:best_len; }""")
srep("""                if(go&&!getenv("HP_CASC_NOGATE")&&flat2_cand_len&&
                   flat2_cand_len<=cur_best) go=0;""",
"""                if(go&&!getenv("HP_CASC_NOGATE")&&g_flat2_gate_len&&
                   g_flat2_gate_len<=flat2_gate_adjust(
                       cand?cand_len:best_len,best_len)) go=0;""")
save("holopress6.c", src)
print("flatdp patched ok, flat2.inc.c", len(s), "holopress6.c", len(src))
