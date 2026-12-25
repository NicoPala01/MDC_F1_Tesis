"""K-means rápido para 20 pilotos y los tres nulos. Mismas reglas que scripts/perfiles_pilotos_2025.py."""
import numpy as np, pandas as pd
from numba import njit
from scipy.stats import norm, rankdata
import os; CSV=os.environ.get('PERFILES','docs/perfiles_pilotos_2025/perfiles.csv')  # tabla del repositorio, tres decimales
df=pd.read_csv(CSV).sort_values('Driver').reset_index(drop=True)
COLS=list(df.columns[4:]); V=df[COLS].to_numpy(float); TEAM=df.Team.to_numpy(); NAMES=df.Driver.to_numpy()
S=np.cov(V,rowvar=False)
@njit(cache=True)
def km(x,k,n_init,seed):
    np.random.seed(seed); n,p=x.shape; bl=np.zeros(n,np.int64); bi=np.inf
    for _ in range(n_init):
        c=np.empty((k,p)); c[0]=x[np.random.randint(n)]; d=np.full(n,np.inf)
        for j in range(1,k):
            for i in range(n):
                s=0.0
                for q in range(p): s+=(x[i,q]-c[j-1,q])**2
                if s<d[i]: d[i]=s
            r=np.random.random()*d.sum(); a=0.0; h=n-1
            for i in range(n):
                a+=d[i]
                if a>=r: h=i; break
            c[j]=x[h]
        l=np.full(n,-1)
        for it in range(100):
            ch=False; ine=0.0
            for i in range(n):
                b=np.inf; w=0
                for j in range(k):
                    s=0.0
                    for q in range(p): s+=(x[i,q]-c[j,q])**2
                    if s<b: b=s; w=j
                if l[i]!=w: l[i]=w; ch=True
                ine+=b
            if not ch: break
            for j in range(k):
                m=0; t=np.zeros(p)
                for i in range(n):
                    if l[i]==j: m+=1; t+=x[i]
                if m>0: c[j]=t/m
        if ine<bi-1e-10: bi=ine; bl=l.copy()
    return bl,bi
@njit(cache=True)
def sil(x,l,k):
    n=len(l); sz=np.bincount(l,minlength=k); tot=0.0
    for i in range(n):
        m=np.zeros(k)
        for j in range(n): m[l[j]]+=np.sqrt(((x[i]-x[j])**2).sum())
        if sz[l[i]]==1: continue
        a=m[l[i]]/(sz[l[i]]-1); b=np.inf
        for g in range(k):
            if g!=l[i] and sz[g]>0 and m[g]/sz[g]<b: b=m[g]/sz[g]
        tot+=(b-a)/max(a,b)
    return tot/n
@njit(cache=True)
def _best(x,n_init,seed):
    bs=np.nan; bk=0; bl=np.zeros(len(x),np.int64)
    for k in range(2,7):
        l,_=km(x,k,n_init,seed+k)
        if np.bincount(l,minlength=k).min()<3: continue
        s=sil(x,l,k)
        if bk==0 or s>bs: bs=s;bk=k;bl=l
    return bs,bk,bl
def std(v):
    s=v.std(0); return (v-v.mean(0))/np.where(s>1e-12,s,1)
def best(v,n_init=500,seed=0): return _best(std(v),n_init,seed)
def perm(v,r): return np.column_stack([r.permutation(c) for c in v.T])
def gauss(v,r): return r.multivariate_normal(v.mean(0),np.cov(v,rowvar=False),len(v))
def cop(v,r):
    """Igual que gaussian_copula_draw del repo: correlación de puntajes normales y marginal empírica."""
    v=np.asarray(v,float); n=len(v); z=norm.ppf(np.apply_along_axis(rankdata,0,v)/(n+1)); c=np.corrcoef(z,rowvar=False)
    w,q=np.linalg.eigh((c+c.T)/2); d=r.standard_normal((n,v.shape[1]))*np.sqrt(np.clip(w,0,None))@q.T
    u=norm.cdf(d); return np.column_stack([np.sort(v[:,j])[np.clip(np.floor(u[:,j]*n).astype(int),0,n-1)] for j in range(v.shape[1])])
