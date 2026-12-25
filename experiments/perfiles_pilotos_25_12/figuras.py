import json,matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from matplotlib.colors import LinearSegmentedColormap as LC; from comun import *
import matplotlib.font_manager as fm
plt.rcParams.update({'font.family':'sans-serif','font.sans-serif':['Inter','Liberation Sans','Arial','DejaVu Sans'],'font.size':11,'figure.facecolor':'#fcfcfb','axes.facecolor':'#fcfcfb'})
G=json.load(open('reparto.json'))['reparto']['grupos']; G=[G[2],G[1],G[0]]; X=pd.DataFrame(std(V),index=NAMES,columns=COLS); T=dict(zip(NAMES,TEAM)); sh=lambda t:{'Red Bull Racing':'Red Bull','Haas F1 Team':'Haas'}.get(t,t)
fam=[('Rodar sin\npedales','coast_frac','LMR'),('Freno\nsostenido','trail_brake_frac','LMR'),('Punto de\nfrenada','brake_point_rel','LM'),('Velocidad\nde ápice','apex_speed_rel','LMR'),('Acelerador\na fondo','full_throttle_frac','LMR'),('Rapidez al\nacelerar','throttle_attack','LM')]
pre=dict(L='slow__',M='medium__',R='fast__'); cm=LC.from_list('d',['#1a5aad','#86b6ef','#eeeeec','#f0a184','#b9401a'])
fig,ax=plt.subplots(figsize=(9.6,8)); x=0; y=0; gy=.65; xt=[];rows=[];pos=[]
for g in G:
    for d in sorted(g,key=lambda d:(sh(T[d]),d)): rows.append((d,y)); y+=1
    pos.append((y-len(g)/2-.5,)); y+=gy
for n,m,l in fam:
    x0=x
    for c in l:
        for d,yy in rows: ax.add_patch(plt.Rectangle((x+.02,yy+.03-.5),.96,.94,color=cm((np.clip(X.loc[d,pre[c]+m],-2.5,2.5)+2.5)/5),lw=0))
        ax.text(x+.5,y-gy+.05,c,ha='center',va='center'); x+=1
    ax.text((x0+x)/2,-.75,n,ha='center',va='bottom'); x+=.18
for d,yy in rows: ax.text(-.12,yy,f'{d}  {sh(T[d])}',ha='right',va='center')
for i,(p,) in enumerate(pos): ax.text(x+.2,p,f'Grupo {i+1}',rotation=270,va='center',ha='center',color='#52514e')
ax.set_xlim(-.1,x+.4); ax.set_ylim(y-gy+1.3,-1.9); ax.axis('off'); ax.text(x/2,y-gy+.95,'Tipo de curva: L lenta, M media, R rápida',ha='center',va='center',color='#52514e')
cb=fig.colorbar(plt.cm.ScalarMappable(plt.Normalize(-2.5,2.5),cm),ax=ax,orientation='horizontal',fraction=.03,pad=.02,aspect=45); cb.outline.set_visible(False); cb.set_ticks([-2,-1,0,1,2]); cb.set_label('Desvíos respecto de la media de los 20 pilotos',color='#52514e')
fig.savefig('fig51.png',dpi=150,bbox_inches='tight'); plt.close()
Z=std(V); u,s,_=np.linalg.svd(Z,full_matrices=False); pc=u*s; ev=s**2/sum(s**2); print('varianza',ev[:2].round(3))
i=lambda d:list(NAMES).index(d)
if pc[i('STR'),0]>0: pc[:,0]*=-1
if pc[i('VER'),1]>0: pc[:,1]*=-1
fig,ax=plt.subplots(figsize=(8.4,6.4)); ax.grid(color='#e1e0d9'); ax.set_axisbelow(True)
for k,t in enumerate(sorted(set(TEAM))):
    a=pc[TEAM==t]; ax.plot(a[:,0],a[:,1],color='#898781',lw=1.8,label='Compañeros de equipo' if k==0 else None,zorder=2)
h=[]
for g,(m,c) in enumerate((('o','#2a78d6'),('s','#eb6834'),('^','#1baf7a'))):
    q=[i(d) for d in G[g]]; ax.scatter(pc[q,0],pc[q,1],marker=m,c=c,s=75,edgecolor='#fcfcfb',lw=1.2,zorder=3,label=f'Grupo {g+1}')
off={'TSU':(-24,-13),'ALO':(8,8),'HAD':(-30,8),'LAW':(8,8),'ALB':(-30,-3),'HUL':(-30,-3),'BEA':(8,-13),'GAS':(8,-12),'NOR':(-32,-3),'PIA':(-26,-15),'ANT':(6,9)}
for n,p in zip(NAMES,pc): ax.annotate(n,p[:2],xytext=off.get(n,(8,7)),textcoords='offset points',fontsize=10.5)
hh,ll=ax.get_legend_handles_labels(); o=[1,2,3,0]; ax.legend([hh[j] for j in o],[ll[j] for j in o],ncol=4,loc='lower left',bbox_to_anchor=(0,1),frameon=False,handletextpad=.4)
for e in ('top','right'): ax.spines[e].set_visible(False)
for e in ('left','bottom'): ax.spines[e].set_color('#c3c2b7')
ax.tick_params(colors='#52514e',length=0); ax.set_xlabel(f'Componente 1 ({ev[0]*100:.0f} % de la varianza)',color='#52514e'); ax.set_ylabel(f'Componente 2 ({ev[1]*100:.0f} %)',color='#52514e')
fig.savefig('fig52.png',dpi=150,bbox_inches='tight')
