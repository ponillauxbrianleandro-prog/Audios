import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
a=seer.see(np.asarray(Image.open(F+'img1_pixel_vaquera.jpg').convert('RGB'))); b,_=vestir.vestir(a)
for pf in ('inflado','antropometrico'):
    m,ex=capas.construir(b,perfil=pf); r=capas.barrido_de_poses(m,ex)
    print(pf,{k:v for k,v in r.items() if not isinstance(v,(list,dict))})
