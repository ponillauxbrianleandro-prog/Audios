import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras,pose,paint,vector
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
fd=pose.fondo_pintada(m); pt=fd['_pintado']; print('pintado',pt.sum(), pt.shape)
sil=np.zeros(pt.shape,bool)
for s in m['strokes']:
    if s['l']=='personaje' and s['st']=='silueta': sil|=vector.fill_rings(s['r'],pt.shape[1],pt.shape[0])
print('sil',sil.sum(),'sil&~pintado',(sil&~pt).sum())
rig=pose.auto_rig(m); mk=pose.mascaras(m)['manga_derecha']; print('manga',mk.sum(),'unpainted in manga',(mk&~pt).sum(), 'in rig',list(rig)[:12])
p=pose.posar(m,{"manga_derecha":25},rig=rig,fondo=fd)
print(sum(1 for s in p['strokes'] if s['p']=='fondo'), sum(1 for s in p['strokes'] if s['st']=='silueta'))
