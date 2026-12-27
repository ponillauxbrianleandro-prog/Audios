import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.character import mesh3d
from kernel_ai.style import vestir
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
a=seer.see(np.asarray(Image.open(F+'img1_pixel_vaquera.jpg').convert('RGB'))); b,_=vestir.vestir(a)
ims=[]
for pf in ('inflado','antropometrico'):
    m,ex=capas.construir(b,perfil=pf); T=mesh3d.matrices(m,{}) if False else capas.matrices(m,{},ex)
    row=[]
    for yaw in (0,45,90):
        rgb,al=mesh3d.render(m,T,size=(300,330),yaw=yaw,mode="3d2d")[:2] if False else (None,None)
    ims.append(m)
print('ok')
import inspect; print(inspect.signature(mesh3d.render))
