import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); fd=pose.fondo_pintada(m)
base=np.asarray(Image.open('/tmp/claude-0/s/554836258231/scratchpad/pz3_base.png'))
p=pose.posar(m,{"manga_derecha":25},rig=rig,fondo=fd)
im=np.asarray(Image.open('/tmp/claude-0/s/554836258231/scratchpad/pz7_m25.png'))
# recompute crop origin
dd=None
own,strokes=paint.visible_owners(p,'personaje')
sub=(base.shape)
# find origin using diff of base vs repaint is slow; use mask bbox of manga region instead
mk=pose.mascaras(m)['manga_derecha']; ys,xs=np.nonzero(mk); print('manga bbox',ys.min(),ys.max(),xs.min(),xs.max())
from collections import Counter
# wedge pixels = flat: pixels in own whose owner is poly or partes
c=Counter()
for y in range(own.shape[0]):
    for x in range(own.shape[1]):
        i=own[y,x]
        if i>=0 and strokes[i]['st'] in('partes','silueta','volumen') :
            c[(strokes[i]['st'],strokes[i]['t'],strokes[i]['p'] if strokes[i]['t']=='poly' else '-')]+=1
print(c.most_common(12))
ys,xs=np.nonzero(np.array([[ (own[y,x]>=0 and strokes[own[y,x]]['st']=='partes') for x in range(own.shape[1])] for y in range(own.shape[0])]))
print('partes visible bbox',ys.min(),ys.max(),xs.min(),xs.max(), len(ys))
msk=np.zeros(own.shape,bool); msk[ys,xs]=True
print('in manga mask',(msk&mk).sum(),'outside',(msk&~mk).sum())
# which part region do they belong to
for n,r in pose.mascaras(m).items(): print(n,int((msk&r).sum()))
pp=[s for s in p['strokes'] if s['l']=='personaje' and s['st']=='partes' and s['t']=='brush']
po=[s for s in m['strokes'] if s['l']=='personaje' and s['st']=='partes' and s['t']=='brush']
print(len(pp),len(po), len(fd['_ocultas']))
ks={(s['l'],s['st'],s.get('z',0),s.get('o',0)) for s in po}; print(len(ks), sum(1 for k in ks if k in fd['_ocultas']))
mov=[s for s in pp if s['p'] not in [t['p'] for t in po]]; print('moved partes',len(mov))
print(list(pose.partes_de_trazos(m))[:3], set(x for x in pose.partes_de_trazos(m)))
