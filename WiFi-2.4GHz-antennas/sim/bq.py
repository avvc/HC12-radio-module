import numpy as np, sys
from nec import *
def refl(m,ny,nz,Ry,Rz,x=0.0,r=0.0005):
    ys=np.linspace(-Ry/2,Ry/2,ny); zs=np.linspace(-Rz/2,Rz/2,nz)
    for z in zs:
        for a,b in zip(ys[:-1],ys[1:]): m.wire((x,a,z),(x,b,z),r,seg=1)
    for y in ys:
        for a,b in zip(zs[:-1],zs[1:]): m.wire((x,y,a),(x,y,b),r,seg=1)
def biquad(q,S,n=1,R=(0.12,0.12),r=0.00075,g=0.002):
    """n=1 biquad, n=2 double biquad (4 diamonds in a row along y)"""
    m=Model(); D=q*np.sqrt(2)
    refl(m,int(R[0]/0.01)+1,int(R[1]/0.01)+1,R[0],R[1])
    x=S
    for side in (-1,1):
        # path from T1 (0,+g/2) outward along top arms, back along bottom arms to T2
        pts_top=[(0,g/2)]; pts_bot=[(0,-g/2)]
        yc=0
        for k in range(n):
            y0=side*k*D
            pts_top+= [(y0+side*D/2, D/2),(y0+side*D,0)]
            pts_bot+= [(y0+side*D/2,-D/2),(y0+side*D,0)]
        # top path ends at outermost corner, bottom path too -> they meet there
        for P in (pts_top,pts_bot):
            for a,b in zip(P[:-1],P[1:]): m.wire((x,a[0],a[1]),(x,b[0],b[1]),r,dl=0.003)
    m.ex=m.wire((x,0,-g/2),(x,0,g/2),r,seg=1)
    return m
if __name__=="__main__":
    n=int(sys.argv[1]); R=(0.12,0.12) if n==1 else (0.12,0.23)
    for q in [0.029,0.030,0.031]:
        for S in [0.013,0.015,0.017]:
            m=biquad(q,S,n,R=(R[1],R[0]) if n==2 else R)
            F,Z,G=parse(m.run((2.30e9,2.60e9,7)))
            print(f"q={q*1e3:.1f} S={S*1e3:.0f} ", " ".join(f"{f:.0f}:{s:.0f}dB/{z.real:.0f}{z.imag:+.0f}j/{g}" for f,s,z,g in zip(F,s11(Z),Z,G)))
