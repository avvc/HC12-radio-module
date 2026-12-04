import numpy as np, scipy.sparse as sp, scipy.sparse.linalg as spl, sys
def cap(wstrip, H=1.6, er=4.4, sub_w=30.0, L=80.0, d=0.1, er_on=True):
    nx=ny=int(L/d)+1
    eps=np.ones((ny,nx))
    xs=np.arange(nx)*d-L/2; ys=np.arange(ny)*d-L/2
    # substrate occupies y in [-H,0], x in [-sub_w/2, sub_w/2]; cells (j,i) span node j..j+1
    if er_on:
        yc=(ys[:-1]+ys[1:])/2; xc=(xs[:-1]+xs[1:])/2
        m=(yc[:,None]>-H)&(yc[:,None]<0)&(abs(xc[None,:])<sub_w/2)
        eps[:-1,:-1][m]=er
    idx=np.arange(nx*ny).reshape(ny,nx)
    cond=-np.ones((ny,nx),int); cond[0,:]=cond[-1,:]=cond[:,0]=cond[:,-1]=-2
    j0=int(round((0-ys[0])/d)); cond[j0,abs(xs)<=wstrip/2+1e-9]=0
    def ce(j,i,dirn):
        # average of the two cells adjacent to edge
        if dirn=='h': a=[eps[jj,i] for jj in (j-1,j) if 0<=jj<ny-1 and i<nx-1]
        else: a=[eps[j,ii] for ii in (i-1,i) if 0<=ii<nx-1 and j<ny-1]
        return sum(a)/len(a) if a else 1
    r=[];c=[];v=[]
    for j in range(ny):
        for i in range(nx):
            n=idx[j,i]
            if i+1<nx:
                e=ce(j,i,'h'); m=idx[j,i+1]; r+=[n,n,m,m]; c+=[n,m,m,n]; v+=[e,-e,e,-e]
            if j+1<ny:
                e=ce(j,i,'v'); m=idx[j+1,i]; r+=[n,n,m,m]; c+=[n,m,m,n]; v+=[e,-e,e,-e]
    K=sp.csr_matrix((v,(r,c)),shape=(nx*ny,)*2)
    f=cond.ravel()
    free=f==-1; s=f==0
    Vs=np.zeros(nx*ny); Vs[s]=1
    Kff=K[free][:,free].tocsc(); rhs=-K[free][:,~free]@Vs[~free]
    V=Vs.copy(); V[free]=spl.spsolve(Kff,rhs)
    return V@(K@V)
if __name__=="__main__":
 for w,sw in [(2,30),(2,60),(3,30),(1.5,30)]:
    a=cap(w,sub_w=sw); b=cap(w,sub_w=sw,er_on=False)
    print(f"w={w} sub={sw}: eeff={a/b:.3f}  VF={np.sqrt(b/a):.3f}")
