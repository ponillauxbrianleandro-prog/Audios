import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir
from scipy import ndimage as ndi
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
TABLA={'head':1.10,'upperarm':1.0,'forearm':0.90,'thigh':0.95,'shin':1.0}
def razones(perfil):
    a=seer.see(np.asarray(Image.open(F+'img1_pixel_vaquera.jpg').convert('RGB'))); b,_=vestir.vestir(a)
    m,ex=capas.construir(b,perfil=perfil); out={}
    for p in m.parts:
        if p.name not in ex['huesos']: continue
        mk=ex['_masks'][p.name]; rmax=ndi.distance_transform_edt(np.pad(mk,1)).max()
        zp=np.ptp(p.verts[:,2]); out[p.name]=round(float(zp/(2*rmax)),2)
    return out
for pf in ('inflado','antropometrico'): print(pf,razones(pf))
