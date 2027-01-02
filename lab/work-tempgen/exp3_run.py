#!/usr/bin/env python3
"""Exp3 combo screening. Creator: Joshua Garrett Watts / Holowatts."""
import os,sys,subprocess,json
from concurrent.futures import ThreadPoolExecutor
STK="2,15,253,0,9,64,36,159,248,191,21,13"
WIN="2,15,253,0,9,64,36,159,248,191,29,7"
def R(label,env,cfg=STK): return (label,env,cfg)
ROWS=[
 R("temp64-48",{"HP_FCTEMP64":"48"}),R("temp64-52",{"HP_FCTEMP64":"52"}),
 R("temp64-54",{"HP_FCTEMP64":"54"}),R("temp64-56",{"HP_FCTEMP64":"56"}),
 R("temp64-58",{"HP_FCTEMP64":"58"}),R("temp64-60",{"HP_FCTEMP64":"60"}),
 R("temp56+apmprev",{"HP_FCTEMP64":"56","HP_FCAPMCTX":"1"}),
 R("temp56+ols10",{"HP_FCTEMP64":"56","HP_FCOLS":"10"}),
 R("temp56+smap-1",{"HP_FCTEMP64":"56","HP_FCSMAP":"-1"}),
 R("temp56+wctxcopy",{"HP_FCTEMP64":"56","HP_FCWCTXCOPY":"1"}),
 R("temp56+onlylit",{"HP_FCTEMP64":"56","HP_FCAPMONLYLIT":"1"}),
 R("combo1",{"HP_FCTEMP64":"56","HP_FCAPMCTX":"1","HP_FCOLS":"10",
             "HP_FCSMAP":"-1","HP_FCWCTXCOPY":"1","HP_FCAPMONLYLIT":"1"}),
 R("apmprevfine",{"HP_FCAPMCTX":"2"}),R("apmprevact",{"HP_FCAPMCTX":"3"}),
 R("apmprevch",{"HP_FCAPMCTX":"5"}),
 R("smap-2",{"HP_FCSMAP":"-2"}),R("smap-1-stk",{"HP_FCSMAP":"-1"}),
 R("logitclip1024",{"HP_FCLOGITCLIP":"1024"}),
 R("logitclip768",{"HP_FCLOGITCLIP":"768"}),
 R("logitclip1536",{"HP_FCLOGITCLIP":"1536"}),
 R("wdecay10",{"HP_FCWDECAY":"10"}),R("wdecay12",{"HP_FCWDECAY":"12"}),
 R("wdecay14",{"HP_FCWDECAY":"14"}),
 R("modelclip512",{"HP_FCMODELCLIP":"512"}),
 R("modelclip768",{"HP_FCMODELCLIP":"768"}),
 R("tempcopy56",{"HP_FCTEMPCOPY":"56"}),R("templit56",{"HP_FCTEMPLIT":"56"}),
 R("tempnon56",{"HP_FCTEMPNON":"56"}),
 R("temp-win56",{"HP_FCTEMP64":"56"},WIN),
]
if __name__=="__main__":
    out=sys.argv[1]; item=sys.argv[2] if len(sys.argv)>2 else "flat-art-1"
    rows=ROWS
    if len(sys.argv)>3:  # json file of [label,env,cfg]
        rows=[tuple(r) for r in json.load(open(sys.argv[3]))]
    def run_one(row):
        label,envd,cfg=row
        env=dict(os.environ,NODEC="1",BMH="bmh-exp3",**envd)
        subprocess.run([sys.executable,"sweep.py","1",out,
                        f"{label}:{item}:{cfg}"],env=env,check=False)
    with ThreadPoolExecutor(max_workers=4) as ex:
        list(ex.map(run_one,rows))
