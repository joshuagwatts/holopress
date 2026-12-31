#!/usr/bin/env python3
"""merge4 chain step 6: HP_MERGE4=1 enables all five lanes +
the merge3 tournament. Patches CURRENT holopress6.c,
cascade.inc.c, vs2.inc.c (after flatdp/jcasc/cascgctx/oracle/
tilegate/photo). Explicit lane gates still win over HP_MERGE4:
HP_JCASC=0 / HP_CASCGCTX=0 / HP_TILEGATE=0 / HP_PHOTO=0 /
HP_FLATDP_OFF=1 disable their lane; HP_CAND=<list> still
restricts hp_cand candidates. Plain and HP_MERGE3-only encode
are merge3-identical (flatdp/photo gated in their patches,
jcasc/cascgctx/tilegate env-gated as in their lanes).
Asserts every hunk, atomic writes."""
import os
BASE = os.path.dirname(os.path.abspath(__file__))


def patch_file(name, pairs):
    path = os.path.join(BASE, name)
    src = open(path).read()
    for old, new in pairs:
        assert src.count(old) == 1, (name, old[:90], src.count(old))
        src = src.replace(old, new)
    tmp = path + ".tmp"
    with open(tmp, "w") as f:
        f.write(src)
    os.replace(tmp, path)
    print("merge4 patched", name, len(src))


MERGE4 = '(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))'

patch_file("holopress6.c", [
    # header comment: merge4 map
    (r"""   integer; no AGPL/GPL/libjxl code. */""",
     r"""   integer; no AGPL/GPL/libjxl code.
   merge4 round (work-merge4): five 2026-12-30g lanes in ONE
   tournament on merge3. hdr[3]: 12 cascade (8B cfg), 13 flat2
   (flatdp DP tokens format-free, same hdr13 stream), 14 jcasc
   (8B cfg + Mode J), 15 cascgctx (9B cfg, byte8=gctx enum,
   D host only), 16 tilegate (12B cfg, hdr[8]=32), 17 photo
   Mode P. HP_MERGE4=1 + HP_TIER enables merge3 candidates +
   all five lanes; HP_MERGE3=1 plus a lane gate
   (HP_JCASC/HP_CASCGCTX/HP_TILEGATE/HP_PHOTO/HP_FLATDP=1)
   enables that lane alone. Tournament order: merge3 order
   through cascade, tilegate inside the cascade gate,
   cascgctx after it, then jcasc, then photo; min wins,
   never-worse vs merge3 by construction. Plain and
   HP_MERGE3-only encode byte-identical to merge3. */"""),
    # hp_cand: MERGE4 like MERGE3
    (r"""    if(getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))){
        if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0""",
     r"""    if((getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3")))||
       (getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))){
        if(g_tier==2) return strcmp(name,"vs")!=0&&strcmp(name,"cjxl")!=0"""),
    # jcasc_enabled: explicit HP_JCASC wins, else MERGE4
    (r"""static int jcasc_enabled(void){
    const char *e=getenv("HP_JCASC");
    if(e) return atoi(e)!=0;
    const char *c=getenv("HP_CAND");""",
     r"""static int jcasc_enabled(void){
    const char *e=getenv("HP_JCASC");
    if(e) return atoi(e)!=0;
    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;
    const char *c=getenv("HP_CAND");"""),
])

patch_file("holopress6.c", [
    # flatdp cascade-skip gate fix (found by merge4 smoke: mirror
    # fast regressed 63613 -> 65321 VS2). Lane condition
    # gate_len <= flat2_gate_adjust(cand,best) skips cascade
    # whenever greedy flat2 <= best, even when flat2 is not the
    # winning candidate (adjust raises a non-flat2 cand_len to
    # the greedy flat2 length). Skip only when flat2 is the
    # candidate and DP did not improve on greedy (then merge3
    # would skip exactly); DP-inactive keeps merge3 condition
    # verbatim. Otherwise run cascade: extra CPU, never worse.
    (r"""                if(go&&!getenv("HP_CASC_NOGATE")&&g_flat2_gate_len&&
                   g_flat2_gate_len<=flat2_gate_adjust(
                       cand?cand_len:best_len,best_len)) go=0;""",
     r"""                { int dp_active=
                      !(getenv("HP_FLATDP_OFF")&&
                        atoi(getenv("HP_FLATDP_OFF")))&&
                      ((getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4")))||
                       (getenv("HP_FLATDP")&&atoi(getenv("HP_FLATDP"))));
                  if(go&&!getenv("HP_CASC_NOGATE")&&g_flat2_gate_len&&
                     (!dp_active
                      ? (flat2_cand_len&&flat2_cand_len<=cur_best)
                      : (cand&&cand_hdr3==13&&
                         g_flat2_gate_len<=cand_len&&
                         g_flat2_gate_len<=best_len))) go=0; }"""),
    # host hint: DP flat2 win can mask merge3 cur_best; when vs2
    # sits between DP and greedy flat2 lengths the merge3 hint is
    # unknowable from cand alone -> trial both cascade hosts.
    (r"""                g_casc_host_hint=((vs2_cand_len&&vs2_cand_len<=cur_best)||
                                  const_alpha(px,n)>=0)?1:0;""",
     r"""                if(const_alpha(px,n)>=0) g_casc_host_hint=1;
                else if(cand&&cand_hdr3==13&&
                        g_flat2_gate_len>cand_len&&
                        vs2_cand_len>cand_len&&
                        vs2_cand_len<=g_flat2_gate_len&&
                        vs2_cand_len<=best_len)
                    g_casc_host_hint=-1; /* both hosts, see above */
                else g_casc_host_hint=
                    (vs2_cand_len&&vs2_cand_len<=cur_best)?1:0;"""),
    # both-host hint: cascgctx (D) and jcasc (J) gates must open
    (r"""                if(cascgctx_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint==0)){""",
     r"""                if(cascgctx_enabled()&&go&&
                   (getenv("HP_CASCGCTX_NOGATE")||
                    g_casc_host_hint<=0)){"""),
    (r"""                int go=getenv("HP_JCASC_NOGATE")!=NULL||
                       (g_casc_host_hint==1&&casc_len&&""",
     r"""                int go=getenv("HP_JCASC_NOGATE")!=NULL||
                       (g_casc_host_hint!=0&&casc_len&&"""),
])

patch_file("cascade.inc.c", [
    (r"""static int casc_enabled(void){
    if(getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))) return 1;""",
     r"""static int casc_enabled(void){
    if(getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))) return 1;
    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;"""),
    (r"""static int cascgctx_enabled(void){
    const char *e=getenv("HP_CASCGCTX");
    if(e) return atoi(e)!=0;
    const char *c=getenv("HP_CAND");""",
     r"""static int cascgctx_enabled(void){
    const char *e=getenv("HP_CASCGCTX");
    if(e) return atoi(e)!=0;
    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;
    const char *c=getenv("HP_CAND");"""),
    (r"""static int tilegate_enabled(void){
    const char *e=getenv("HP_TILEGATE");
    return e&&atoi(e)!=0;
}""",
     r"""static int tilegate_enabled(void){
    const char *e=getenv("HP_TILEGATE");
    if(e) return atoi(e)!=0;
    return getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"));
}"""),
])

patch_file("vs2.inc.c", [
    (r"""        int fv=fe?atoi(fe):(((getenv("HP_COMBINE")&&atoi(getenv("HP_COMBINE")))||
            (getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))))?1:0);""",
     r"""        int fv=fe?atoi(fe):(((getenv("HP_COMBINE")&&atoi(getenv("HP_COMBINE")))||
            (getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3")))||
            (getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))))?1:0);"""),
    (r"""static int vs2_enabled(void){
    if(getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))) return 1;""",
     r"""static int vs2_enabled(void){
    if(getenv("HP_MERGE3")&&atoi(getenv("HP_MERGE3"))) return 1;
    if(getenv("HP_MERGE4")&&atoi(getenv("HP_MERGE4"))) return 1;"""),
])
print("patched merge4 ok")
