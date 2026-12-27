import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import silueta
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver'
u8=np.asarray(Image.open(R+'.jpg').convert('RGB')); sk=json.load(open(R+'.boceto.json'))
m,info=silueta.refine(u8,sk); print(info)
sm=silueta.sketch_mask(sk,(u8.shape[1],u8.shape[0]))
o=u8.copy(); o[m&~sm]=[255,0,0]; o[sm&~m]=[0,0,255]
edge=m^__import__('scipy.ndimage',fromlist=['x']).binary_erosion(m); o[edge]=[255,255,0]
Image.fromarray(o).resize((1468,816),Image.NEAREST).save('/tmp/claude-0/s/554836258231/scratchpad/sil.png')
np.save('/tmp/claude-0/s/554836258231/scratchpad/sil_mask.npy',m)
