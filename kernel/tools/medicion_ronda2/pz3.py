import sys,numpy as np,time
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); t=time.time(); fd=pose.fondo_pintada(m); print('fondo',round(time.time()-t))
base=paint.repaint(m)
for nm,a in (("m25",{"manga_derecha":25}),("18",{"manga_derecha":18,"manga_izquierda":-18})):
    p=pose.posar(m,a,rig=rig,fondo=fd); im=paint.repaint(p); Image.fromarray(im).save(f'/tmp/claude-0/s/554836258231/scratchpad/pz3_{nm}.png')
    print(nm,int((im!=base).any(-1).sum()))
Image.fromarray(base).save('/tmp/claude-0/s/554836258231/scratchpad/pz3_base.png')
p=pose.posar(m,{k:1e-6 for k in rig},rig=rig,fondo=fd); im=paint.repaint(p); print('cero forzada',int((im!=base).any(-1).sum()))
