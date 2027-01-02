# Existing merge13/flatclose archive bitmix tournament trials.
# T0-T9 = trials3 (merge12 set, cfg..cfg10); H0-H2 = holes3
# (cfg..cfg12); F0/F1 = H0/H1+temp already in flatclose.
# Temp variant = cfg12|16 (bit4, logit*38/64), hdr36.
# Creator: Joshua Garrett Watts / Holowatts.
TRIALS = {
 "T0":[1,15,255,0,9,64,36,255,104,0],
 "T1":[1,15,255,0,9,224,42,239,40,0],
 "T2":[13,15,255,64,73,194,42,255,241,0],
 "T3":[13,15,255,0,201,66,42,239,241,0],
 "T4":[1,11,253,0,9,64,36,255,104,255],
 "T5":[1,15,255,0,9,224,42,239,40,18],
 "T6":[13,15,255,64,73,194,42,255,241,27],
 "T7":[1,15,255,0,9,224,42,239,40,19],
 "T8":[13,15,255,0,201,66,42,239,241,27],
 "T9":[2,11,253,0,9,64,36,255,104,255],
 "H0":[0,207,255,0,9,160,42,143,40,18,1,10],
 "H1":[13,15,191,64,73,226,42,155,241,31,61,11],
 "H2":[2,15,253,0,9,64,36,159,248,191,29,7],
}
def cfg12(c):
    c=list(c)+[0]*(12-len(c)); return c
def base_cfg(name): return ",".join(map(str,cfg12(TRIALS[name])))
def temp_cfg(name):
    c=cfg12(TRIALS[name]); c[11]|=16; return ",".join(map(str,c))
NEW_TEMP = [f"T{i}" for i in range(10)]+["H2"]  # H0/H1 temp = F0/F1 exist
