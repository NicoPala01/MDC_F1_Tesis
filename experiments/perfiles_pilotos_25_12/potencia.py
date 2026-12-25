"""Qué puede detectar la prueba: la simulación del repo, recalculando los nulos en cada temporada simulada."""
import sys,json; from comun import *; from concurrent.futures import ProcessPoolExecutor
NI,NN,NS=100,100,200; L=np.linalg.cholesky(S+1e-9*np.eye(16))
def job(a):
    g,d,s=a; r=np.random.default_rng([47,g,int(d*10),s]); v=r.multivariate_normal(np.zeros(16),S,20)
    u=r.standard_normal(16); v=v+d*np.outer(np.arange(20)%g,L@(u/np.linalg.norm(u))); o=best(v,NI,s)[0]
    n=np.array([best(gauss(v,r),NI,s+j)[0] for j in range(NN)])
    return g,d,o>0.2883,o>np.nanpercentile(n,95)
if __name__=='__main__':
    C=[(2,0),(2,4),(2,6),(2,8),(2,12),(2,20),(3,4),(3,6),(3,8),(3,12),(3,20)]
    with ProcessPoolExecutor(4) as p: R=pd.DataFrame(p.map(job,[(g,d,s) for g,d in C for s in range(NS)],chunksize=5),columns=['grupos','desvios','umbral_fijo','gaussiano_recalculado'])
    t=R.groupby(['grupos','desvios']).mean(); print(t); t.to_csv('potencia_rehecha.csv')
