import numpy as np, re, json
from bq import biquad
from yagi import build
from nec import parse, s11
def pattern(m,f=2.442e9):
    d=m.deck((f,f,1),rp=False).replace("EN","RP 0 1 361 1000 90 0 0 1\nRP 0 361 1 1000 0 0 1 0\nEN")
    out=m.run(None,extra=d)
    blks=out.split("RADIATION PATTERNS")[1:]
    def g(b): return np.array([float(x) for x in re.findall(r"^\s+[-\d.]+\s+[-\d.]+\s+[-\d.]+\s+[-\d.]+\s+([-\d.]+)\s",b,re.M)])
    az=g(blks[0]); el=g(blks[1])   # az: phi 0..360 at theta 90 ; el: theta 0..360 at phi 0
    return az,el
def bw(gv,center):
    n=len(gv)-1; gmax=gv[center]
    i=center
    while gv[i%n]>gmax-3: i+=1
    j=center
    while gv[j%n]>gmax-3: j-=1
    return (i-j-1)
if __name__ == "__main__":
    r={}
    p=json.load(open("yagi_p.json"))
    cases={"yagi":build(p)[0],"bq":biquad(0.0309,0.012,1,R=(0.12,0.12)),"bq14":biquad(0.0309,0.014,1,R=(0.12,0.12)),"dbq":biquad(0.0306,0.012,2,R=(0.235,0.13)),"dbq11":biquad(0.0306,0.011,2,R=(0.235,0.13))}
    for k,m in cases.items():
        az,el=pattern(m)
        F,Z,G=parse(m.run((2.40e9,2.4835e9,4)))
        print(k,"G0=%.2f azBW=%d elBW(theta)=%d FB=%.1f"%(az[0],bw(az,0),bw(el,90),az[0]-az[180]),"S11:",np.round(s11(Z),1),"G:",G)
        np.save(f"pat_{k}.npy",np.vstack([az,el]))
