#!/usr/bin/env python3
"""Kodak2 ctx round 2: modes 25-30,32-36,38-42 from ctxest.py
exploration on tune dumps (same numbering). Asserted, atomic."""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(BASE, "photo.inc.c"); s = open(p).read()
if "case 42:" in s:
    print("already"); sys.exit(0)
def rep(old, new):
    global s
    assert s.count(old) == 1, old[:70]
    s = s.replace(old, new)
rep("""        case 13: case 14: case 15: case 16: case 17: case 18:
        case 19: case 20: case 21: case 22: case 23: case 24: {""",
"""        case 13: case 14: case 15: case 16: case 17: case 18:
        case 19: case 20: case 21: case 22: case 23: case 24:
        case 25: case 26: case 27: case 28: case 29: case 30:
        case 32: case 33: case 34: case 35: case 36: case 38:
        case 39: case 40: case 41: case 42: {""")
rep("""            default: o->ctxbase=((act8*4+ph_bk4(prev))*8+ph_bk8(mx))*2+(o->sign>0); break;""",
"""            case 24: o->ctxbase=((act8*4+ph_bk4(prev))*8+ph_bk8(mx))*2+(o->sign>0); break;
            case 25: o->ctxbase=(o->act*4+ph_bk4(prev))*8+ph_bk8(mx); break;
            case 26: o->ctxbase=(act8*8+ph_bk8(prev))*8+ph_bk8(mx); break;
            case 27: o->ctxbase=((act8*7+sp)*8+ph_bk8(mx))*2+(lb>=4); break;
            case 28: o->ctxbase=(act4*7+sp)*8+ph_bk8(mx); break;
            case 29: o->ctxbase=((act8*4+ph_bk4(prev))*8+ph_bk8(mx))*3+dir; break;
            case 30: o->ctxbase=(ph_bk8(sabs/2)*7+sp)*4+ph_bk4(mx); break;
            case 32: o->ctxbase=((act8*4+ph_bk4(prev))*8+ph_bk8(mx))*2+(sr>0); break;
            case 33: o->ctxbase=((act8*4+ph_bk4(prev))*8+ph_bk8(mx))*2+(lb>=4); break;
            case 34: o->ctxbase=(lb*8+act8)*4+ph_bk4(mx); break;
            case 35: o->ctxbase=((act8*7+sp)*4+ph_bk4(mx))*4+ph_bk4(prev2); break;
            case 36: o->ctxbase=((act8*4+ph_bk4(prev))*4+ph_bk4(mx))*4+ph_bk4(prev2); break;
            case 38: o->ctxbase=(act8*8+ph_bk8(mx))*8+ph_bk8(sabs/2); break;
            case 39: o->ctxbase=(act8*7+sp)*4+ph_bk4(mx); break;
            case 40: o->ctxbase=((act8*7+sp)*8+ph_bk8(mx))*2+(o->sign>0); break;
            case 41: o->ctxbase=((act8*7+sp)*8+ph_bk8(mx))*3+dir; break;
            default: o->ctxbase=(o->act*7+sp)*8+ph_bk8(mx); break; /* 42 */""")
rep("""        case 24: return 8*4*8*2;
        default: return 16*4*4;""",
"""        case 24: return 8*4*8*2;
        case 25: return 16*4*8;
        case 26: return 8*8*8;
        case 27: return 8*7*8*2;
        case 28: return 4*7*8;
        case 29: return 8*4*8*3;
        case 30: return 8*7*4;
        case 32: return 8*4*8*2;
        case 33: return 8*4*8*2;
        case 34: return 8*8*4;
        case 35: return 8*7*4*4;
        case 36: return 8*4*4*4;
        case 38: return 8*8*8;
        case 39: return 8*7*4;
        case 40: return 8*7*8*2;
        case 41: return 8*7*8*3;
        case 42: return 16*7*8;
        default: return 16*4*4;""")
rep("||c.dirsplit>1||c.ctxmode>24||c.signflip>1",
    "||c.dirsplit>1||c.ctxmode>42||c.ctxmode==31||c.ctxmode==37||c.signflip>1")
tmp = p + ".tmp"; open(tmp, "w").write(s); os.replace(tmp, p)
print("patched ctx2")
