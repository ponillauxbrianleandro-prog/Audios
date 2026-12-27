import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.character import mesh3d
from kernel_ai.style import vestir
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
a=seer.see(np.asarray(Image.open(F+'img1_pixel_vaquera.jpg').convert('RGB'))); b,_=vestir.vestir(a)
for pf in ('inflado','antropometrico'):
    m,ex=capas.construir(b,perfil=pf); T0=capas.matrices(m,{},ex)
    r,al=mesh3d.render(m,T0,size=(220,300),offset=(0,0),yaw=90,mode="3d2d",supersample=2)
    ys=np.nonzero((al>.5).any(1))[0]; H=ys.max()-ys.min()+1
    out=[]
    for t in (.05,.15,.30,.45,.60,.75,.90):
        y=int(ys.min()+t*H); xs=np.nonzero(al[y]>.5)[0]; out.append(round((xs.max()-xs.min()+1)/H,3) if len(xs) else 0)
    print(pf,'prof/altura en bandas 5..90%',out)
    T=capas.matrices(m,capas.pose_relativa(m,{}),ex); pen=capas.penetraciones(m,T,ex); print('  reposo',{k:v for k,v in pen.items() if not k.startswith('_')} if isinstance(pen,dict) else pen)
