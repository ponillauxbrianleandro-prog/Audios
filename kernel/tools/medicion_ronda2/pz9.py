import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
fd=pose.fondo_pintada(m); print(len(fd['_ocultas']))
pv=[s for s in m['strokes'] if s['l']=='personaje' and s['st'] in('partes','volumen')]
print(len(pv)); print(pv[0])
own,strokes=paint.visible_owners(m,'personaje'); vis=np.bincount(own[own>=0],minlength=len(strokes))
import collections
print(collections.Counter((s['st'],s['t']) for s in strokes))
print([ (strokes[i]['st'],int(vis[i]), round(paint.stroke_length(strokes[i]['p'])*strokes[i]['w']/10),strokes[i]['w']) for i in range(len(strokes)) if strokes[i]['st']=='partes'][:15])
