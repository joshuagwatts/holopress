#!/usr/bin/env python3
"""Merge5 wiring on top of alpha2+fitpred+cath+profile+scout patches.

- HP_MERGE5=1 implies HP_MERGE4=1 (unless explicitly set) and enables
  fitpred (hdr18) / cath (hdr19) / alpha2 (hdr20) + scout level 2
  (hp_scout2 in patch_scout.py). Lane-alone gates HP_FITPRED=1 /
  HP_CATH=1 / HP_ALPHA2=1 still work; explicit =0 wins over MERGE5.
  Plain and HP_MERGE4-only encode byte-identical to merge4: new
  candidates are MERGE5-gated (lanes originally keyed on HP_MERGE4,
  retargeted here), scout gates are off, alpha2 coder arithmetic is
  identity at floor16/num1, fitpred photo extensions never emit in
  Mode P, and the scout tilegate/plain-cascade reorder is made
  conditional so merge4 tournament order (and tie-breaking) is
  preserved exactly when scout is off.
- Scout gate for the new fitpred trial: skip const-alpha items
  (fitpred lane measured const-alpha never wins 3/3: footage/photo/
  cathedral; win class is varying-alpha palette-ish RGB). Skipping a
  new trial can never regress vs merge4; HP_FP_NOGATE overrides.
  Cath keeps its lane gate (J hint + cascade within 8%); alpha2
  keeps D-hint gate. HP_PROFILE labels for the three new candidates.
Asserted hunks, atomic writes."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))

def patch(fname, pairs):
    p = os.path.join(BASE, fname)
    s = open(p).read()
    for old, new in pairs:
        assert s.count(old) == 1, (fname, old[:80], s.count(old))
        s = s.replace(old, new)
    tmp = p + ".tmp"
    open(tmp, "w").write(s)
    os.replace(tmp, p)
    print("patched", fname)

TG = '''                    if(tilegate_enabled()){
                        g_tg_flat2_len=flat2_cand_len;
                        g_tg_cur_best=cur_best;
                        size_t len=0;
                        uint8_t *p=tilegate_encode(px,w,h,&len);
                        fprintf(stderr,"cand tilegate size=%zu\\n",p?len+9:0); hp_prof("cand-tilegate");
                        @@TGEXTRA@@if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=16; cand_hdr8=32;
                            cand_name="tilegate"; }
                        else free(p);
                    }
'''
PLAIN = '''                    if(!tg_replace){
                        size_t len=0;
                        uint8_t *p=cascade_encode(px,w,h,&len);
                        g_jcasc_casc_len=p?len:0;
                        fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0); hp_prof("cand-casc");
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=12; cand_hdr8=0;
                            cand_name="casc"; }
                        else free(p);
                    }
'''
patch("holopress6.c", [
    # HP_MERGE5 implies HP_MERGE4 (explicit HP_MERGE4 wins)
    ('''int main(int argc,char**argv){
    if(argc<2){ fprintf(stderr,"usage: holopress6 e W H [--tier=archive|fast|edit] | d\\n"); return 1; }''',
     '''int main(int argc,char**argv){
    if(argc<2){ fprintf(stderr,"usage: holopress6 e W H [--tier=archive|fast|edit] | d\\n"); return 1; }
    /* merge5: HP_MERGE5=1 = merge4 lanes + fitpred/cath/alpha2 +
       scout level 2 (HP_SCOUT2 overrides). Explicit HP_MERGE4 wins. */
    if(getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"))&&
       !getenv("HP_MERGE4")) setenv("HP_MERGE4","1",1);'''),
    # scout tilegate reorder -> conditional (merge4 order when off)
    ('''                    /* scout2: tilegate first; plain cascade is never
                       family-best when tilegate+cascgctx/jcasc run
                       (corpus), skip it and gate jcasc on tg length */
                    int scout_cascskip=hp_scout_gate("CASCSKIP",1)&&
                        tilegate_enabled()&&!tg_replace;
''' + TG.replace("@@TGEXTRA@@","if(scout_cascskip) g_jcasc_casc_len=p?len:0;\n                        ") +
     '''                    if(!tg_replace&&!scout_cascskip){
                        size_t len=0;
                        uint8_t *p=cascade_encode(px,w,h,&len);
                        g_jcasc_casc_len=p?len:0;
                        fprintf(stderr,"cand casc size=%zu\\n",p?len+9:0); hp_prof("cand-casc");
                        if(p&&(!cand||len<cand_len)){ free(cand); cand=p;
                            cand_len=len; cand_hdr3=12; cand_hdr8=0;
                            cand_name="casc"; }
                        else free(p);
                    }
''',
     '''                    /* scout2: tilegate first + skip plain cascade
                       (never family-best when tilegate+cascgctx/jcasc
                       run, corpus; jcasc gated on tg length).
                       Merge5: reorder only when scout gate is on, so
                       scout-off tournament order/ties = merge4 exact. */
                    int scout_cascskip=hp_scout_gate("CASCSKIP",1)&&
                        tilegate_enabled()&&!tg_replace;
                    if(scout_cascskip){
''' + TG.replace("@@TGEXTRA@@","g_jcasc_casc_len=p?len:0;\n                        ") +
     '''                    } else {
''' + PLAIN + TG.replace("@@TGEXTRA@@","") +
     '''                    }
'''),
    # GGATE/GSWEEP -> turbo-only: scout G pre-runs perturb shared
    # encoder state (color cache/globals) and regressed measured
    # items (flat-ui-12 fast +25,251B via cap64 pre-run; flat-shapes
    # archive +1B via GSWEEP mtf leak, fixed in patch_scout2 but
    # archive GSWEEP was never corpus-measured). Opt-in via
    # HP_SCOUT2=3 or HP_SCOUT2_GGATE=1 / HP_SCOUT2_GSWEEP=1.
    ('''int scout_ggate=hp_mode('G')&&hp_scout_gate("GGATE",1)&&''',
     '''int scout_ggate=hp_mode('G')&&hp_scout_gate("GGATE",3)&&'''),
    ('''if(hp_scout_gate("GSWEEP",2)&&g_g_sweep_hint){''',
     '''if(hp_scout_gate("GSWEEP",3)&&g_g_sweep_hint){'''),
    # fitpred const-alpha scout gate + profile label
    ('''                int go=getenv("HP_FP_NOGATE")!=NULL||
                       cur_best*(g_tier==0?4:2)>n;
                fprintf(stderr,"cand fitpred gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);''',
     '''                int go=getenv("HP_FP_NOGATE")!=NULL||
                       cur_best*(g_tier==0?4:2)>n;
                /* merge5 scout gate: fitpred win class is varying-
                   alpha palette-ish RGB; const-alpha measured never
                   wins (footage/photo/cathedral). HP_FP_NOGATE
                   overrides. Skipping a new trial cannot regress
                   vs merge4 (its candidates remain). */
                if(go&&!getenv("HP_FP_NOGATE")&&const_alpha(px,n)>=0){
                    go=0;
                    fprintf(stderr,"scout2 fitpred skip const-alpha\\n"); }
                fprintf(stderr,"cand fitpred gate cur=%zu n=%zu go=%d\\n",
                        cur_best+9,n,go);'''),
    ('''                    fprintf(stderr,"cand fitpred size=%zu\\n",p?len+9:0);''',
     '''                    fprintf(stderr,"cand fitpred size=%zu\\n",p?len+9:0); hp_prof("cand-fitpred");'''),
    ('''                        fprintf(stderr,"cand cath trial%d size=%zu\\n",
                                ti,p?len+9:0);''',
     '''                        fprintf(stderr,"cand cath trial%d size=%zu\\n",
                                ti,p?len+9:0); hp_prof("cand-cath-trial");'''),
    ('''                    fprintf(stderr,"cand alpha2 size=%zu\\n",
                            p?len+9:0);''',
     '''                    fprintf(stderr,"cand alpha2 size=%zu\\n",
                            p?len+9:0); hp_prof("cand-alpha2");'''),
])

patch("fitpred.inc.c", [
    ('''    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"fitpred")!=NULL;''',
     '''    if(getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"))) return 1;
    const char*c=getenv("HP_CAND");
    return c&&strstr(c,"fitpred")!=NULL;'''),
])
patch("cath.inc.c", [
    ('''    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"cath")!=NULL;''',
     '''    if(getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"))) return 1;
    const char *c=getenv("HP_CAND");
    return c&&strstr(c,"cath")!=NULL;'''),
])
patch("cascade.inc.c", [
    ('''static int alpha2_enabled(void){
    const char*e=getenv("HP_ALPHA2");
    return e&&atoi(e)!=0;
}''',
     '''static int alpha2_enabled(void){
    const char*e=getenv("HP_ALPHA2");
    if(e) return atoi(e)!=0;
    return getenv("HP_MERGE5")&&atoi(getenv("HP_MERGE5"));
}'''),
])
print("done")
