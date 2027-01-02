#!/usr/bin/env python3
"""Merge16 integration on pristine merge15 copies (regen.sh restores).

Order: timeoutfix -> gradfix -> photoalpha -> merge16 deltas.
- timeoutfix (patch_timeoutfix.py): esc registry fix ALWAYS ON
  (no format change); HP_TIMEOUTFIX=1 budget/scout/proj-abort opt-in.
- gradfix (patch_gradfix.py + gradfix.inc.c): hdr39 smooth-gradient.
- photoalpha (patch_photoalpha.py): appended trials; its alpha-route
  hdr39 RENUMBERED to hdr40 here (gradfix keeps hdr39).
- merge16 deltas: HP_MERGE16=1 implies HP_GRADFIX=1 + HP_PHOTOALPHA=1
  + HP_MERGE15=1 (explicit lane env wins; HP_TIMEOUTFIX NOT implied,
  it stays opt-in so merge16 size tournament is never-worse by
  construction modulo the esc bug fix). HP_TIMEOUTFIX=1 implies
  HP_MERGE15=1. When timeoutfix+merge16 both on, budget gets a
  dev-tuned allowance for the appended gradfix/photoalpha trials and
  those trials are budget-gated (gradfix scout-pass exempt: it is
  the gradient winner and its cost is trial-capped).
Creator: Joshua Garrett Watts / Holowatts. Clean-room."""
import os, subprocess, sys
BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)
for script in ('patch_timeoutfix.py', 'patch_gradfix.py',
               'patch_photoalpha.py'):
    subprocess.run([sys.executable, script], check=True)

s = open('holopress6.c').read()
def rep(old, new, cnt=1):
    global s
    assert s.count(old) == cnt, (old[:90], s.count(old))
    s = s.replace(old, new)

# --- photoalpha hdr39 -> hdr40 (gradfix keeps 39) ---
rep('/* ---- work-photoalpha: alpha-route hdr39 + photo extra trials ---- */',
    '/* ---- work-photoalpha: alpha-route hdr40 (renumbered in merge16;\n'
    '   gradfix owns hdr39) + photo extra trials ---- */')
rep('''   Returns wrapped payload (hdr39) or NULL (gate closed / no win''',
    '''   Returns wrapped payload (hdr40) or NULL (gate closed / no win''')
rep('''                        cand_len=len;cand_hdr3=39;cand_hdr8=1;
                        cand_name="photoalpha-route"; }''',
    '''                        cand_len=len;cand_hdr3=40;cand_hdr8=1;
                        cand_name="photoalpha-route"; }''')
rep('''        if(hdr[3]==39){ /* photoalpha alpha-route wrapper */''',
    '''        if(hdr[3]==40){ /* photoalpha alpha-route wrapper (merge16 renumber) */''')
rep('''    /* photoalpha: HP_PHOTOALPHA=1 = merge15 + alpha-route hdr39''',
    '''    /* photoalpha: HP_PHOTOALPHA=1 = merge15 + alpha-route hdr40''')

# --- merge16 / timeoutfix env implications (before gradfix block) ---
rep('''    if(getenv("HP_GRADFIX")&&atoi(getenv("HP_GRADFIX"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }''',
    '''    /* merge16: HP_MERGE16=1 = gradfix hdr39 + photoalpha (route
       hdr40) + merge15. HP_TIMEOUTFIX (budget/scout) stays opt-in:
       merge16 alone is the size tournament, never-worse by
       construction modulo the always-on esc registry fix.
       Explicit lane env values win at every step. */
    if(getenv("HP_MERGE16")&&atoi(getenv("HP_MERGE16"))){
        if(!getenv("HP_GRADFIX")) setenv("HP_GRADFIX","1",1);
        if(!getenv("HP_PHOTOALPHA")) setenv("HP_PHOTOALPHA","1",1);
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    if(getenv("HP_TIMEOUTFIX")&&atoi(getenv("HP_TIMEOUTFIX"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }
    if(getenv("HP_GRADFIX")&&atoi(getenv("HP_GRADFIX"))){
        if(!getenv("HP_MERGE15")) setenv("HP_MERGE15","1",1);
    }''')

# --- budget allowance when merge16 trials ride on timeoutfix ---
# hp_budget_init is called from main after env implications? No:
# implications run at main start, budget_init after hp_tier_setup,
# so HP_MERGE16 is visible. Allowance dev-tuned (see RESULTS.md):
# archive +8.0 + n*8e-5 (deadline 26.4 @256^2; +6.0+n*6e-5 left
# photo-dev-000/048 archive exhausted before photoalpha trials),
# fast +3.0 + n*3e-5 on top of timeoutfix
# defaults, only when HP_MERGE16=1 and no explicit HP_BUDGET_CPU.
rep('''    double b=e?atof(e):(hp_tier_env()==1?1.5+(double)n*6e-5
                        :hp_tier_env()==2?0:4.0+(double)n*1.4e-4);''',
    '''    double b=e?atof(e):(hp_tier_env()==1?1.5+(double)n*6e-5
                        :hp_tier_env()==2?0:4.0+(double)n*1.4e-4);
    if(!e&&b>0&&getenv("HP_MERGE16")&&atoi(getenv("HP_MERGE16")))
        b+=hp_tier_env()==1?3.0+(double)n*3e-5:8.0+(double)n*8e-5;''')

# --- budget-gate appended trials under HP_TIMEOUTFIX ---
# gradfix: scout-pass exempt (gradient winner, trial-capped cost);
# HP_GF_NOGATE forcing still budget-gated.
rep('''                int go=getenv("HP_GF_NOGATE")!=NULL||
                    (n<=4000000&&cur_best>n/16&&gradfix_scout(px,w,h));''',
    '''                int gf_scout=n<=4000000&&cur_best>n/16&&
                    gradfix_scout(px,w,h);
                int go=getenv("HP_GF_NOGATE")!=NULL||gf_scout;
                if(go&&!gf_scout&&hp_budget_exceeded("gradfix",0))
                    go=0;''')
# photoalpha: gate each appended family; min-selection unchanged.
rep('''                    if(bmmask&&cur_best*2<=n*5&&n<=16000000)
                    for(int t=0;t<6;t++){''',
    '''                    if(bmmask&&cur_best*2<=n*5&&n<=16000000)
                    for(int t=0;t<6;t++){
                        if(hp_budget_exceeded("photoalpha-bm",0))break;''')
rep('''                if(const_alpha(px,n)>=0&&cur_best>n&&
                   hp_env_int("HP_PA_FP",1)){''',
    '''                if(const_alpha(px,n)>=0&&cur_best>n&&
                   hp_env_int("HP_PA_FP",1)&&
                   !hp_budget_exceeded("photoalpha-fitpred",0)){''')
rep('''                if(const_alpha(px,n)<0){
                    size_t len=0;
                    uint8_t*p=pa_alpha_route(px,w,h,cur_best,&len);''',
    '''                if(const_alpha(px,n)<0&&
                   !hp_budget_exceeded("photoalpha-route",0)){
                    size_t len=0;
                    uint8_t*p=pa_alpha_route(px,w,h,cur_best,&len);''')
# route gate above breaks the else (photo trials) pairing: restore by
# making photo branch key on const-alpha, not on route-gate outcome.
rep('''                } else {
                    int mask=hp_env_int("HP_PA_PHOTO",5120); /* bits10+12 */''',
    '''                }
                if(const_alpha(px,n)>=0){
                    int mask=hp_env_int("HP_PA_PHOTO",5120); /* bits10+12 */''')
rep('''                        for(int bit=0;bit<13;bit++){
                            if(!(mask&(1<<bit)))continue;''',
    '''                        for(int bit=0;bit<13;bit++){
                            if(!(mask&(1<<bit)))continue;
                            if(hp_budget_exceeded("photoalpha-photo",0))
                                break;''')

# photoalpha fitpred trial: fp_encode crashes/OOMs on tiny images
# (compat 1x1/3x2, merge16 only; merge15 fitpred family is gated
# away from tiny). Gate n>=16384; dev/curated sizes unaffected.
rep('''                   hp_env_int("HP_PA_FP",1)&&''',
    '''                   hp_env_int("HP_PA_FP",1)&&n>=16384&&''')

# harness.c (bitmix-only) needs timeoutfix stubs: scout/budget off
h = open('harness.c').read()
anchor = '#include "bitmix.inc.c"'
assert h.count(anchor) == 1
h = h.replace(anchor, '''/* merge16: timeoutfix hooks stubbed off in bitmix harness */
static int hp_timeoutfix(void){ return 0; }
static int hp_budget_exceeded(const char*w,double r){
    (void)w; (void)r; return 0; }
static int hp_proj_abort(size_t o,size_t d,size_t t,size_t l){
    (void)o; (void)d; (void)t; (void)l; return 0; }
''' + anchor)
with open('harness.c.tmp', 'w') as f:
    f.write(h)
os.replace('harness.c.tmp', 'harness.c')

# bitmix trial loops reserve 25% of budget for appended
# gradfix/photoalpha trials when merge16 rides on timeoutfix
# (dev-tuned: without it bitmix scout consumed the whole budget
# and photoalpha archive wins were budget-skipped).
bm = open('bitmix.inc.c').read()
for site in ('bitmix-scout-trial', 'bitmix-trial',
             'bitmix-holes3', 'bitmix-flatclose', 'bitmix-tempgen'):
    old = f'hp_budget_exceeded("{site}",0)'
    assert bm.count(old) == 1, (site, bm.count(old))
    bm = bm.replace(old, f'hp_budget_exceeded("{site}",'
                    '(getenv("HP_MERGE16")&&atoi(getenv("HP_MERGE16"))'
                    '?0.25:0))')
with open('bitmix.inc.c.tmp', 'w') as f:
    f.write(bm)
os.replace('bitmix.inc.c.tmp', 'bitmix.inc.c')

tmp = 'holopress6.c.tmp'
with open(tmp, 'w') as f:
    f.write(s)
os.replace(tmp, 'holopress6.c')
print('patched merge16 deltas')
