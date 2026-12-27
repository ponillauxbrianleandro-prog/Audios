import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import extras,pose,paint
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); fd=pose.fondo_pintada(m)
base=np.asarray(Image.open('/tmp/claude-0/s/554836258231/scratchpad/pz3_base.png'))
for nm,a in (("c0",{k:1e-6 for k in rig}),("a18",{"manga_derecha":18,"manga_izquierda":-18})):
    p=pose.posar(m,a,rig=rig,fondo=fd); im=paint.repaint(p); dd=(im!=base).any(-1); print(nm,int(dd.sum()),flush=True)
    if nm=="c0": continue
    ys,xs=np.nonzero(dd); y0,y1,x0,x1=ys.min()-20,ys.max()+20,xs.min()-20,xs.max()+20
    Image.fromarray(np.kron(np.concatenate([base[y0:y1,x0:x1],im[y0:y1,x0:x1]],1),np.ones((2,2,1),np.uint8))).save(f'/tmp/claude-0/s/554836258231/scratchpad/pz7_{nm}.png')
