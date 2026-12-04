import numpy as np, sys, json
from scipy.optimize import minimize
from nec import Model, parse, s11
import re
def build(p,nel=10,r=0.00075):
    lr,ld,s1,s2,l1,lN,sd=p
    m=Model(); xs=[0,s1]; ls=[lr,ld]
    nd=nel-2
    for k in range(nd):
        xs.append(s1+s2+k*sd); ls.append(l1+(lN-l1)*k/max(nd-1,1))
    for i,(x,l) in enumerate(zip(xs,ls)):
        seg=21 if i!=1 else 21
        t=m.wire((x,-l/2,0),(x,l/2,0),r,seg=seg)
        if i==1: m.ex=(t[0],11)
    return m,xs,ls
def ev(p,f0=2.37e9,f1=2.52e9,nf=6):
    m,_,_=build(p)
    d=m.deck((f0,f1,nf)).replace("RP 0 1 1 1000 90 0 1 1","RP 0 1 2 1000 90 0 1 180")
    out=m.run(None,extra=d)
    F,Z,_=parse(out)
    G=[];B=[]
    for blk in out.split("RADIATION PATTERNS")[1:]:
        G.append(float(re.search(r"^\s+90\.00\s+0\.00\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)",blk,re.M).group(3)))
        B.append(float(re.search(r"^\s+90\.00\s+180\.00\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)",blk,re.M).group(3)))
    return F,Z,np.array(G),np.array(B)
def cost(p):
    if min(p)<=0.005: return 1e3
    F,Z,G,B=ev(p)
    s=s11(Z); fb=G-B
    return -G.min() + 2*np.sum(np.maximum(0,s+14)) + 0.5*np.sum(np.maximum(0,15-fb))
if __name__=="__main__":
    p0=np.array([0.060,0.0565,0.025,0.012,0.053,0.049,0.030])
    print("start",cost(p0))
    r=minimize(cost,p0,method="Nelder-Mead",options=dict(maxiter=900,xatol=2e-5,fatol=1e-3,initial_simplex=None))
    p=r.x; F,Z,G,B=ev(p)
    print("cost",r.fun); print("p(mm)",np.round(p*1e3,2).tolist())
    for f,z,s,g,b in zip(F,Z,s11(Z),G,B): print("%.0f Z=%.0f%+.0fj S11=%.1f G=%.2f FB=%.1f"%(f,z.real,z.imag,s,g,g-b))
    json.dump(p.tolist(),open("yagi_p.json","w"))
