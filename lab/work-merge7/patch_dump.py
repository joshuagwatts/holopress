#!/usr/bin/env python3
"""Screening-only residual/property dump (env HP_KODAK2_DUMP=path,
forced-cfg branch). Not used by tournament encode; decode untouched.
Columns int16: ch,r,sign,act,prev_abs,mx,sr,lb,dir,wr,nr,sabs,prev2_abs,base"""
import os, sys
BASE = os.path.dirname(os.path.abspath(__file__))
p = os.path.join(BASE, "photo.inc.c"); s = open(p).read()
if "HP_KODAK2_DUMP" in s:
    print("already"); sys.exit(0)
old = """    if(present){
        PhPrep p; ph_prepare(px,w,h,&ec,&p);"""
new = """    if(present){
        PhPrep p; ph_prepare(px,w,h,&ec,&p);
        if(getenv("HP_KODAK2_DUMP")){
            FILE*df=fopen(getenv("HP_KODAK2_DUMP"),"wb");
            size_t nn=(size_t)w*h;
            for(size_t i=0;i<nn;i++){ int x=(int)(i%w),y=(int)(i/w);
              for(int ch=0;ch<4;ch++){
                if(p.const_mask&(1<<ch))continue;
                PhPx o; ph_pixel(&ec,p.planes,ch?p.res[ch-1]:NULL,
                    p.res[ch],p.medres[ch],ch>1?p.res[ch-2]:NULL,
                    w,h,x,y,ch,&o);
                int16_t*pl=p.planes[ch];
                int W=x?pl[i-1]:0,N=y?pl[i-w]:0,NW=(x&&y)?pl[i-w-1]:0;
                int dh=abs(W-NW),dv=abs(N-NW);
                int wr=0,nr=0,sabs=0,mx=0;
                wr=x?abs(p.res[ch][i-1]):0; nr=y?abs(p.res[ch][i-w]):0;
                sabs=wr+nr+((x&&y)?abs(p.res[ch][i-w-1]):0)
                    +((y&&x+1<w)?abs(p.res[ch][i-w+1]):0);
                mx=wr>nr?wr:nr;
                if(x&&y&&abs(p.res[ch][i-w-1])>mx)mx=abs(p.res[ch][i-w-1]);
                if(y&&x+1<w&&abs(p.res[ch][i-w+1])>mx)mx=abs(p.res[ch][i-w+1]);
                int16_t row[14]={(int16_t)ch,p.res[ch][i],
                    (int16_t)o.sign,(int16_t)o.act,
                    (int16_t)(ch?p.res[ch-1][i]<0?-p.res[ch-1][i]:p.res[ch-1][i]:0),
                    (int16_t)mx,
                    (int16_t)(ch?p.res[ch-1][i]:0),
                    (int16_t)ph_lb(&ec,ch,o.base),
                    (int16_t)(dh>dv*2?0:dv>dh*2?1:2),
                    (int16_t)wr,(int16_t)nr,(int16_t)sabs,
                    (int16_t)(ch>1?abs(p.res[ch-2][i]):0),
                    (int16_t)o.base};
                fwrite(row,2,14,df);
              } }
            fclose(df);
        }"""
assert s.count(old) == 1
s = s.replace(old, new)
tmp = p + ".tmp"; open(tmp, "w").write(s); os.replace(tmp, p)
print("patched dump")
