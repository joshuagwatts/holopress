#!/usr/bin/env python3
"""Generate flat-art-1 screening specs. Creator: Joshua Garrett Watts / Holowatts."""
import sys
WIN=[2,15,253,0,9,64,36,159,248,191,29,7]
TRIALS3=[
 [1,15,255,0,9,64,36,255,104,0],
 [1,15,255,0,9,224,42,239,40,0],
 [13,15,255,64,73,194,42,255,241,0],
 [13,15,255,0,201,66,42,239,241,0],
 [1,11,253,0,9,64,36,255,104,255],
 [1,15,255,0,9,224,42,239,40,18],
 [13,15,255,64,73,194,42,255,241,27],
 [1,15,255,0,9,224,42,239,40,19],
 [13,15,255,0,201,66,42,239,241,27],
 [2,11,253,0,9,64,36,255,104,255],
]
def emit(label,cfg,item="flat-art-1"):
    print(f"{label}:{item}:{','.join(map(str,cfg))}")
mode=sys.argv[1]
if mode=="apmoff-trials":
    for i,t in enumerate(TRIALS3):
        for c11 in (0,29):
            for c12 in (3,1,2,7):
                emit(f"t{i}-c11_{c11}-c12_{c12}",t+[c11,c12])
elif mode=="win-neigh1":
    # cfg12 all, cfg11 predmode+ toggles, cfg10 toggles, cfg9, cfg8
    for c12 in range(16):
        c=WIN.copy();c[11]=c12;emit(f"win-c12_{c12}",c)
    for pm in range(8):
        c=WIN.copy();c[10]=(WIN[10]&31)|(pm<<5);emit(f"win-pred{pm}",c)
    for b in range(5):
        c=WIN.copy();c[10]=WIN[10]^(1<<b);emit(f"win-c11tog{b}",c)
    for b in range(8):
        c=WIN.copy();c[9]=WIN[9]^(1<<b);emit(f"win-c10tog{b}",c)
    for ap in range(4):
        c=WIN.copy();c[8]=(WIN[8]&252)|ap;emit(f"win-adapt{ap}",c)
    for b in (2,3):
        c=WIN.copy();c[8]=WIN[8]^(1<<b);emit(f"win-c9tog{b}",c)
    for o in range(8):
        c=WIN.copy();c[7]=(WIN[7]&31)|(o<<5);emit(f"win-ord{o}",c)
    for ctx in (0,1,3,7,11,15,19,23,27,31):
        c=WIN.copy();c[7]=(WIN[7]&224)|ctx;emit(f"win-ctx{ctx}",c)
elif mode=="win-neigh2":
    # cfg..cfg7 field sweeps
    for v in range(4):
        c=WIN.copy();c[0]=(WIN[0]&252)|v;emit(f"win-xf{v}",c)
    for b in range(2,8):
        c=WIN.copy();c[0]=WIN[0]^(1<<b);emit(f"win-cfgtog{b}",c)
    for v in (0,1,2,3,7,11,15,19,23,27,31,47,63,79,95,111,127,143,159,175,191,207,223,239,255):
        c=WIN.copy();c[1]=v;emit(f"win-cfg2_{v}",c)
    for v in (0,127,191,223,239,247,251,252,253,254,255):
        c=WIN.copy();c[2]=v;emit(f"win-cfg3_{v}",c)
    for v in (0,1,2,3,4,5,6,7,8,16,24,32,64,96,128):
        c=WIN.copy();c[3]=v;emit(f"win-cfg4_{v}",c)
    for b in range(8):
        c=WIN.copy();c[4]=WIN[4]^(1<<b);emit(f"win-cfg5tog{b}",c)
    for b in range(8):
        c=WIN.copy();c[5]=WIN[5]^(1<<b);emit(f"win-cfg6tog{b}",c)
    for v in range(0,64,2):
        c=WIN.copy();c[6]=v;emit(f"win-cfg7_{v}",c)
