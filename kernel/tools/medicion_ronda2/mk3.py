import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from pathlib import Path
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.character import gltf
from kernel_ai.style import vestir
a=seer.see(np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg').convert('RGB'))); b,_=vestir.vestir(a)
m,ex=capas.construir(b,perfil=sys.argv[1]); gltf.export(m,Path(sys.argv[2]),unlit=False,frames=2,actions=("natural",))
