import subprocess, tempfile, os, re, numpy as np
class Model:
    def __init__(s): s.w=[]; s.tag=0; s.ex=None
    def wire(s,p1,p2,r,seg=None,dl=0.004):
        p1=np.array(p1,float);p2=np.array(p2,float);L=np.linalg.norm(p2-p1)
        if seg is None: seg=max(1,int(np.ceil(L/dl)))
        s.tag+=1; s.w.append((s.tag,seg,p1,p2,r)); return s.tag,seg
    def deck(s,freqs,rp=True):
        L=["CM py","CE"]
        for t,n,a,b,r in s.w: L.append(f"GW {t} {n} {a[0]:.6f} {a[1]:.6f} {a[2]:.6f} {b[0]:.6f} {b[1]:.6f} {b[2]:.6f} {r:.6f}")
        L.append("GE 0")
        L.append("PT -1 0 0 0");L.append(f"EX 0 {s.ex[0]} {s.ex[1]} 0 1 0")
        f0,f1,nf=freqs
        L.append(f"FR 0 {nf} 0 0 {f0/1e6:.4f} {((f1-f0)/max(nf-1,1))/1e6:.4f}")
        if rp: L.append("RP 0 1 1 1000 90 0 1 1")   # theta=90, phi=0: +x boresight
        L.append("EN")
        return "\n".join(L)+"\n"
    def run(s,freqs,rp=True,extra=None):
        d=tempfile.mkdtemp(dir='.')
        open(f"{d}/m.nec","w").write(s.deck(freqs,rp) if extra is None else extra)
        subprocess.run(["nec2c","-i","m.nec","-o","m.out"],check=True,capture_output=True,cwd=d)
        out=open(f"{d}/m.out").read(); os.system(f"rm -rf {d}")
        return out
def parse(out):
    Z=[]
    for blk in out.split("ANTENNA INPUT PARAMETERS")[1:]:
        v=blk.splitlines()[3].split(); Z.append(float(v[6])+1j*float(v[7]))
    F=[float(x) for x in re.findall(r"FREQUENCY\s*:\s*([\d.E+]+)\s*MHz",out)]
    G=[]
    for blk in out.split("RADIATION PATTERNS")[1:]:
        m=re.search(r"^\s+90\.00\s+0\.00\s+([-\d.]+)\s+([-\d.]+)\s+([-\d.]+)",blk,re.M)
        G.append(float(m.group(3)) if m else None)
    return np.array(F),np.array(Z),G
def s11(Z,z0=50): return 20*np.log10(abs((Z-z0)/(Z+z0)))
