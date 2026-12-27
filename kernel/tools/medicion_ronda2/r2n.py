import sys,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/554836258231/scratchpad'); sys.path.insert(0,'/home/user/Audios/kernel')
from r2m import *
a=load('img1_pixel_vaquera.jpg'); s=load('img3_pixel_soldado_logo.jpg'); b,_=V.vestir(a)
n=V.novedad(b,[a,s]); print({k:(v if k not in('paleta',) else {kk:vv for kk,vv in v.items()}) for k,v in n.items() if k in ('iou_con_cada_original','paleta','ok')})
c=V.novedad(V.solo_recoloreado(a),[a,s]); print('control',c['ok_forma'],c['ok_paleta'],c['ok_partes'])
# corrida 3 celdas
m=D._layer(a).idx>=0; sh=np.roll(m,3,axis=1); print('A corrida 3', V.iou_alineada(m,sh))
Lb=D._layer(b); ub,cb=np.unique(Lb.idx[Lb.idx>=0],return_counts=True)
lb=V._lab_pal(b.palette)[ub]; La=D._layer(a); lo=V._lab_pal(a.palette)[np.unique(La.idx[La.idx>=0])]
d=np.linalg.norm(lb[:,None]-lo[None],axis=2).min(1)
print('compartidos',(d<2.5).sum(),'de',len(ub),' celdas',cb[d<2.5].sum(),'de',cb.sum())
nm=list(b.part_names); P=b.parts
for u,dd,c in zip(ub,d,cb):
    if dd<2.5:
        pp=np.bincount(P[(Lb.idx==u)&(P>=0)],minlength=len(nm)); print(b.palette[u],np.round(V._lab_pal(b.palette)[u],0),int(c),nm[int(pp.argmax())])
ra,rs,rb=D.reservados(a),D.reservados(s),D.reservados(b)
print('R2-A',round(D.distancia_reservados(rb,ra),3),'A-S',round(D.distancia_reservados(ra,rs),3),'R2-S',round(D.distancia_reservados(rb,rs),3))
print({k:(round(ra[k],1),round(rb[k],1),round(rs[k],1)) for k in ra})
