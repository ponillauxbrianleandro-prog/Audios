import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras,pose,paint
for f in ('img1_vaquera','img3_soldado'):
    m=extras._cargar(f'/home/user/Audios/demo/replica/{f}.replica.json')
    rig=pose.auto_rig(m); base=paint.repaint(m)
    p=pose.posar(m,{k:1e-6 for k in rig},rig=rig); im=paint.repaint(p)
    print(f,'px distintos',int((im!=base).any(-1).sum()),'strokes',len(m['strokes']),len(p['strokes']))
    p0=pose.posar(m,{k:1e-6 for k in rig},rig=rig,rellenar=False); print(' sin rellenar',int((paint.repaint(p0)!=base).any(-1).sum()))
