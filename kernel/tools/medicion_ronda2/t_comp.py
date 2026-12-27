import sys
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from kernel_ai.character.replica import seer
S='/tmp/claude-0/s/554836258231/scratchpad'
u8=np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img3_pixel_soldado_logo.jpg').convert('RGB'))
bg=seer.background_mask(u8); fg=~bg
lab,n=ndi.label(fg,structure=np.ones((3,3),int))
areas=ndi.sum(fg,lab,range(1,n+1))
order=np.argsort(-areas)[:8]
objs=ndi.find_objects(lab); print([(int(i+1),int(areas[i]),(objs[i][1].start,objs[i][1].stop,objs[i][0].start,objs[i][0].stop)) for i in order])
rng=np.random.default_rng(1); cols=rng.integers(40,255,(n+1,3)).astype(np.uint8); cols[0]=0
Image.fromarray(np.concatenate([u8,cols[lab]],1)).save(S+'/comp_sol.png')
