import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
for nm in ('img1_pixel_vaquera.jpg',):
    a=seer.see(np.asarray(Image.open(F+nm).convert('RGB'))); b,_=vestir.vestir(a)
    for pf in ('inflado','antropometrico'):
        m,ex=capas.construir(b,perfil=pf); H=m.height if hasattr(m,'height') else 283
        ys=[v for p in m.parts for v in p.verts[:,1]]; H=max(ys)-min(ys)
        print(pf,{p.name:round(float(np.ptp(p.verts[:,2])/H),3) for p in m.parts if p.name in ex['huesos'] and p.name in('head','torso','thigh_L','shin_L','upperarm_L')})
