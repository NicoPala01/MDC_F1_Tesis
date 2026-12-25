from comun import *; from comun import _best; from concurrent.futures import ProcessPoolExecutor
A=[i for i,c in enumerate(COLS) if 'apex_speed' not in c]
def b(v,m,s):
    if m=='sin_apice': return best(v,2000,s)
    x=std(v); u,d,_=np.linalg.svd(x,full_matrices=False); q=int(np.searchsorted(np.cumsum(d**2)/np.sum(d**2),.8))+1
    return _best(np.ascontiguousarray((u*d)[:,:q]),2000,s)
def job(a):
    m,k,s=a; r=np.random.default_rng([k,s,9]); v=V[:,A] if m=='sin_apice' else V
    return b((perm,gauss,cop)[k](v,r),m,s)[0]
if __name__=='__main__':
    with ProcessPoolExecutor(4) as p:
        for m in ('componentes','sin_apice'):
            v=V[:,A] if m=='sin_apice' else V; o=b(v,m,0); print(m,round(o[0],3),o[1],[round(np.nanpercentile(list(p.map(job,[(m,k,s) for s in range(300)],chunksize=10)),95),3) for k in range(3)])
