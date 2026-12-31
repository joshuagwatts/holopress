#!/usr/bin/env python3
"""Add HP_PROFILE=1 process-CPU checkpoints (stderr 'prof <label> <delta_s>').
Default off: no behavior/size change. Idempotent-ish: asserts anchors."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(fname, pairs):
    p = os.path.join(BASE, fname)
    s = open(p).read()
    for old, new in pairs:
        if new in s:
            continue
        assert old in s, (fname, old[:80])
        assert s.count(old) == 1, (fname, "multi", old[:80], s.count(old))
        s = s.replace(old, new)
    tmp = p + ".tmp"
    open(tmp, "w").write(s)
    os.replace(tmp, p)
    print("patched", fname)

# helper after hp_env_int definition search anchor: use g_tier decl? helper must
# be visible in vs2/cascade/photo includes: vs2 included line ~2930, cascade 5164,
# photo 6367. Put helper right before vs2 include.
patch("holopress6.c", [
    ('static double now_s(void){ struct timespec ts; clock_gettime(CLOCK_MONOTONIC,&ts); return ts.tv_sec+ts.tv_nsec*1e-9; }',
     '''static double now_s(void){ struct timespec ts; clock_gettime(CLOCK_MONOTONIC,&ts); return ts.tv_sec+ts.tv_nsec*1e-9; }
/* scout2 profile: process CPU checkpoints, HP_PROFILE=1 only */
static double hp_prof_last=-1;
static void hp_prof(const char*label){
    if(!getenv("HP_PROFILE")) return;
    struct timespec ts; clock_gettime(CLOCK_PROCESS_CPUTIME_ID,&ts);
    double now=ts.tv_sec+ts.tv_nsec*1e-9;
    if(hp_prof_last>=0)
        fprintf(stderr,"prof %s %.3f\\n",label,now-hp_prof_last);
    hp_prof_last=now;
}'''),
    # D trials
    ('        if(hp_mode(\'d\')) d_buf[0]=d_encode_cfg(px,w,h,&d_cfgs[0],0,&d_len[0]);\n        else d_len[0]=(size_t)-1/2;',
     '        hp_prof("start");\n        if(hp_mode(\'d\')){ d_buf[0]=d_encode_cfg(px,w,h,&d_cfgs[0],0,&d_len[0]); }\n        hp_prof("D-orig");\n        if(!hp_mode(\'d\')) d_len[0]=(size_t)-1/2;'),
    ('        if(dplus_on&&hp_mode(\'a\')) d_buf[1]=d_encode_cfg(px,w,h,&d_cfgs[1],1,&d_len[1]);\n        else d_len[1]=(size_t)-1/2;',
     '        if(dplus_on&&hp_mode(\'a\')){ d_buf[1]=d_encode_cfg(px,w,h,&d_cfgs[1],1,&d_len[1]); }\n        hp_prof("Dplus-alpha");\n        if(!(dplus_on&&hp_mode(\'a\'))) d_len[1]=(size_t)-1/2;'),
    ('        if(dplus_on&&hp_mode(\'f\')) d_buf[2]=d_encode_cfg(px,w,h,&d_cfgs[2],1,&d_len[2]);\n        else d_len[2]=(size_t)-1/2;',
     '        if(dplus_on&&hp_mode(\'f\')){ d_buf[2]=d_encode_cfg(px,w,h,&d_cfgs[2],1,&d_len[2]); }\n        hp_prof("Dplus-footage");\n        if(!(dplus_on&&hp_mode(\'f\'))) d_len[2]=(size_t)-1/2;'),
    # base modes: B/C/E/F/G/P boundaries (labels = phase just finished)
    ('        size_t ansG_len=0; uint8_t *ansG=hp_mode(\'G\')?g_encode(px,w,h,&ansG_len):NULL;',
     '        hp_prof("modes-AE-B-C-EF");\n        size_t ansG_len=0; uint8_t *ansG=hp_mode(\'G\')?g_encode(px,w,h,&ansG_len):NULL;\n        hp_prof("mode-G");'),
    ('        size_t ansP_len=0; uint8_t *ansP=hp_mode(\'P\')?palette_encode(px,w,h,&ansP_len):NULL;',
     '        size_t ansP_len=0; uint8_t *ansP=hp_mode(\'P\')?palette_encode(px,w,h,&ansP_len):NULL;\n        hp_prof("mode-P");'),
    # candidates
    ('                vs_cand_len=p?len:0;',
     '                vs_cand_len=p?len:0; hp_prof("cand-vs");'),
    ('            g_flat2_uniq_hint=probe?uniq_np:-1;',
     '            g_flat2_uniq_hint=probe?uniq_np:-1; hp_prof("uniq-probe");'),
    ('''                fprintf(stderr,"cand pal size=%zu\\n",p?len+9:0);''',
     '''                fprintf(stderr,"cand pal size=%zu\\n",p?len+9:0); hp_prof("cand-pal");'''),
    ('''                fprintf(stderr,"cand flat size=%zu var%d\\n",p?len+9:0,fvar);''',
     '''                fprintf(stderr,"cand flat size=%zu var%d\\n",p?len+9:0,fvar); hp_prof("cand-flat");'''),
    ('''                    fprintf(stderr,"cand flat2 size=%zu var%d\\n",p?len+9:0,fvar);''',
     '''                    fprintf(stderr,"cand flat2 size=%zu var%d\\n",p?len+9:0,fvar); hp_prof("cand-flat2");'''),
    ('''                    fprintf(stderr,"cand recomp size=%zu\\n",p?len+9:0);''',
     '''                    fprintf(stderr,"cand recomp size=%zu\\n",p?len+9:0); hp_prof("cand-recomp");'''),
    ('''                    fprintf(stderr,"cand cjxl size=%zu\\n",p?len+9:0);''',
     '''                    fprintf(stderr,"cand cjxl size=%zu\\n",p?len+9:0); hp_prof("cand-cjxl");'''),
    ('''                        fprintf(stderr,"cand gctx cfg=%s size=%zu\\n",
                                tok,p?len+9:0);''',
     '''                        fprintf(stderr,"cand gctx cfg=%s size=%zu\\n",
                                tok,p?len+9:0); hp_prof("cand-gctx");'''),
    ('''                fprintf(stderr,"cand vs2 size=%zu\\n",p?len+9:0);''',
     '''                fprintf(stderr,"cand vs2 size=%zu\\n",p?len+9:0); hp_prof("cand-vs2");'''),
    ('''                        fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0);''',
     '''                        fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0); hp_prof("cand-casc");'''),
    ('''                        fprintf(stderr,"cand tilegate size=%zu\\n",p?len+9:0);''',
     '''                        fprintf(stderr,"cand tilegate size=%zu\\n",p?len+9:0); hp_prof("cand-tilegate");'''),
    ('''                    fprintf(stderr,"cand cascgctx size=%zu\\n",
                            p?len+9:0);''',
     '''                    fprintf(stderr,"cand cascgctx size=%zu\\n",
                            p?len+9:0); hp_prof("cand-cascgctx");'''),
    ('''                        fprintf(stderr,"cand jcasc trial%d prev%d mask%d xf%d hyst%d key%d adapt%d asplit%d warm%d xfs%d size=%zu\\n",
                                ti,t[0],t[1],t[2],t[3],t[4],t[6],t[7],
                                t[8],t[9],p?len+9:0);''',
     '''                        fprintf(stderr,"cand jcasc trial%d prev%d mask%d xf%d hyst%d key%d adapt%d asplit%d warm%d xfs%d size=%zu\\n",
                                ti,t[0],t[1],t[2],t[3],t[4],t[6],t[7],
                                t[8],t[9],p?len+9:0); hp_prof("cand-jcasc-trial");'''),
    ('''                    fprintf(stderr,"cand photo size=%zu\\n",p?len+9:0);''',
     '''                    fprintf(stderr,"cand photo size=%zu\\n",p?len+9:0); hp_prof("cand-photo");'''),
    # flat2 var loop + img3 cfg loop + flat var loop (HP_DEBUG sizes already)
    ('''        size_t len; uint8_t *p=flat2_encode_var(px,w,h,var,&len);
        if(!p)continue;
        if(getenv("HP_DEBUG")) fprintf(stderr," flat2 cand var%d %zu\\n",var,len);''',
     '''        size_t len; uint8_t *p=flat2_encode_var(px,w,h,var,&len);
        { char lb[32]; snprintf(lb,sizeof(lb),"flat2-var%d",var); hp_prof(lb); }
        if(!p)continue;
        fprintf(stderr," flat2 cand var%d %zu\\n",var,len+9);'''),
    ('''        size_t len; uint8_t *p=img3_encode_d(px,w,h,mask,cfgs[k],param,&len);
        fprintf(stderr,"img3 mask=%d cfg=%d len=%zu\\n",mask,cfgs[k],len+9);''',
     '''        size_t len; uint8_t *p=img3_encode_d(px,w,h,mask,cfgs[k],param,&len);
        { char lb[32]; snprintf(lb,sizeof(lb),"img3-m%d-cfg%d",mask,cfgs[k]); hp_prof(lb); }
        fprintf(stderr,"img3 mask=%d cfg=%d len=%zu\\n",mask,cfgs[k],len+9);'''),
    ('''        size_t len; uint8_t *p=flat_encode_var(px,w,h,var,&len);
        if(!p) continue;
        if(getenv("HP_DEBUG")) fprintf(stderr," flat cand var%d %zu\\n",var,len);''',
     '''        size_t len; uint8_t *p=flat_encode_var(px,w,h,var,&len);
        { char lb[32]; snprintf(lb,sizeof(lb),"flat-var%d",var); hp_prof(lb); }
        if(!p) continue;
        fprintf(stderr," flat cand var%d %zu\\n",var,len+9);'''),
])

patch("vs2.inc.c", [
    ('''            fprintf(stderr,"cand vs2 cfg o%d k%d set%d tile%d upd%d gctx%d size=%zu\\n",
                    cfgs[i].order,cfgs[i].key,cfgs[i].setmax,cfgs[i].tile,
                    cfgs[i].upd_lit,cfgs[i].gctx,len+9);''',
     '''            fprintf(stderr,"cand vs2 cfg o%d k%d set%d tile%d upd%d gctx%d size=%zu\\n",
                    cfgs[i].order,cfgs[i].key,cfgs[i].setmax,cfgs[i].tile,
                    cfgs[i].upd_lit,cfgs[i].gctx,len+9);
            { char lb[40]; snprintf(lb,sizeof(lb),"vs2-o%d-g%d",cfgs[i].order,cfgs[i].gctx); hp_prof(lb); }'''),
])

patch("cascade.inc.c", [
    ('''        fprintf(stderr,"cand casc host%d key%d size=%zu\\n",
                casc_trial_cfgs[k].host,casc_trial_cfgs[k].key,
                p?len+9:0);''',
     '''        fprintf(stderr,"cand casc host%d key%d size=%zu\\n",
                casc_trial_cfgs[k].host,casc_trial_cfgs[k].key,
                p?len+9:0);
        { char lb[32]; snprintf(lb,sizeof(lb),"casc-host%d",casc_trial_cfgs[k].host); hp_prof(lb); }'''),
    ('''        fprintf(stderr,"cand cascgctx gctx%d size=%zu\\n",
                c.gctx,p?len+9:0);''',
     '''        fprintf(stderr,"cand cascgctx gctx%d size=%zu\\n",
                c.gctx,p?len+9:0);
        { char lb[32]; snprintf(lb,sizeof(lb),"cascgctx-%d",c.gctx); hp_prof(lb); }'''),
    ('''        fprintf(stderr,"cand tilegate host%d key%d size=%zu\\n",
                casc_trial_cfgs[k].host,casc_trial_cfgs[k].key,
                p?len+9:0);''',
     '''        fprintf(stderr,"cand tilegate host%d key%d size=%zu\\n",
                casc_trial_cfgs[k].host,casc_trial_cfgs[k].key,
                p?len+9:0);
        { char lb[32]; snprintf(lb,sizeof(lb),"tilegate-host%d",casc_trial_cfgs[k].host); hp_prof(lb); }'''),
])

patch("photo.inc.c", [
    ('''        ph_prepare(px,w,h,&base,&preps[i]);''',
     '''        ph_prepare(px,w,h,&base,&preps[i]);
        { char lb[32]; snprintf(lb,sizeof(lb),"photo-prep-xf%d",base.xf); hp_prof(lb); }'''),
    ('''        ph_prepare(px,w,h,&base,&preps[nxf]);''',
     '''        ph_prepare(px,w,h,&base,&preps[nxf]); hp_prof("photo-prep-feat20");'''),
    ('''        fprintf(stderr,"cand photo size=%zu xf%d ctx%d sf%d bias%d\\n",
                out?len+9:0,sc[i].c.xf,sc[i].c.ctxmode,
                sc[i].c.signflip,sc[i].c.bias);''',
     '''        fprintf(stderr,"cand photo size=%zu xf%d ctx%d sf%d bias%d\\n",
                out?len+9:0,sc[i].c.xf,sc[i].c.ctxmode,
                sc[i].c.signflip,sc[i].c.bias); hp_prof("photo-finish");'''),
])
print("done")
