import sys,numpy as np,time
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras,pose,paint
t=time.time()
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
rig=pose.auto_rig(m); base=paint.repaint(m)
p=pose.posar(m,{k:1e-6 for k in rig},rig=rig); im=paint.repaint(p)
d=(im!=base).any(-1); print('px distintos',int(d.sum()),'silueta polys',sum(1 for s in p['strokes'] if s['st']=='silueta'),round(time.time()-t))
np.save('/tmp/claude-0/s/554836258231/scratchpad/pz_d.npy',d)
