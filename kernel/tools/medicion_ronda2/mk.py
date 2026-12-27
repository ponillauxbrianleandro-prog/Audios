import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.character import gltf
from kernel_ai.style import vestir
a=seer.see(np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg').convert('RGB')))
b,_=vestir.vestir(a); m,ex=capas.construir(b)
from pathlib import Path
gltf.export(m,Path('/tmp/claude-0/s/554836258231/scratchpad/gp/solido_pbr.glb'),unlit=False,frames=2,actions=("natural",))
print('ok')
