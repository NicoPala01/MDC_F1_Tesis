import sys,json,time; from comun import *; from concurrent.futures import ProcessPoolExecutor
NI=5000
def null(a):
    kind,seed=a; r=np.random.default_rng([kind,seed])
    v=perm(V,r) if kind==0 else gauss(V,r) if kind==1 else cop(V,r)
    return best(v,NI,seed)[0]
o=np.argsort(TEAM,kind='stable'); P=V[o].reshape(-1,2,16); H=(P[:,0]-P[:,1])/2
def mirror(s):
    h=np.random.default_rng([46,s]).multivariate_normal(np.zeros(16),H.T@H/len(H),len(H)); return best(np.vstack([h,-h]),NI,s)[0]
def ag(x,n): n=n[np.isfinite(n)]; return dict(p95=round(float(np.percentile(n,95)),4),mediana=round(float(np.median(n)),4),p=round(float((1+(n>=x).sum())/(1+len(n))),4),n=len(n))
def coin(l,r,n=200000):
    l=np.asarray(l)[o]; ob=int((l[0::2]==l[1::2]).sum()); i=np.argsort(r.random((n,20)),axis=1); m=l[i]; s=(m[:,0::2]==m[:,1::2]).sum(1)
    return ob,round(float(s.mean()),2),float((1+(s>=ob).sum())/(n+1))
if __name__=='__main__':
    from sklearn.cluster import KMeans; from sklearn.metrics import silhouette_score
    X=std(V); out={}
    for k in range(2,7):
        l,i=km(X,k,5000,1); print(k,'inercia',round(i,3),'sklearn 1000',round(KMeans(k,n_init=1000,random_state=3).fit(X).inertia_,3),'tam',np.bincount(l),'sil',round(sil(X,l,k),4),round(silhouette_score(X,l),4))
    from collections import Counter
    runs=[best(V,NI,s) for s in range(0,1000,10)]; print('100 semillas, 5000 reinicios',Counter((r[1],round(r[0],4)) for r in runs))
    runs=[best(V,20,s) for s in range(0,1000,10)]; c=Counter((r[1],coin(r[2],np.random.default_rng(1),2000)[0]) for r in runs); print('100 semillas, 20 reinicios (k, equipos juntos)',c)
    s,k,l=best(V,NI,0); r=np.random.default_rng(1); out['reparto']=dict(silueta=s,k=k,grupos=[sorted(NAMES[l==g]) for g in range(k)],equipos_juntos=coin(l,r)); print(out['reparto'])
    print('partidos',[t for t in sorted(set(TEAM)) if len(set(l[TEAM==t]))>1])
    # sin grupos
    D=np.sqrt(((X[:,None]-X[None])**2).sum(-1)); f=D[o[0::2],o[1::2]]; ob=f.mean(); idx=o[np.argsort(r.random((100000,20)),axis=1)]; ns=D[idx[:,0::2],idx[:,1::2]].mean(1)
    out['distancia']=dict(companeros=ob,azar=ns.mean(),p=float((1+(ns<=ob).sum())/100001)); print(out['distancia'])
    print({TEAM[o[2*i]]:(round(f[i],2), round(np.mean([(D[a][[j for j in range(20) if j not in(a,b)]]>D[a,b]).mean() for a,b in ((o[2*i],o[2*i+1]),(o[2*i+1],o[2*i]))]),2)) for i in range(10)})
    t=time.time()
    with ProcessPoolExecutor(4) as p:
        for j,n in enumerate(('permutacion','gaussiano','copula')): out[n]=ag(s,np.array(list(p.map(null,[(j,q) for q in range(1000)],chunksize=25)))); print(n,out[n],round(time.time()-t))
        ds,dk,_=best(np.vstack([H,-H]),NI,0); out['sin_equipo']=dict(silueta=ds,k=dk,**ag(ds,np.array(list(p.map(mirror,range(1000),chunksize=25))))); print('sin equipo',out['sin_equipo'],round(time.time()-t))
    json.dump(out,open('reparto.json','w'),indent=1,default=lambda z:z.item() if hasattr(z,'item') else list(z))
