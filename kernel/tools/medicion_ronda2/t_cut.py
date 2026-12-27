import sys
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character import cutout
u8=np.asarray(Image.open('tests/fixtures/refs_usuario/img2_realista_revolver.jpg').convert('RGB'))
c=cutout.cutout(u8)
print(c.method,c.confidence,c.warnings,c.mask.shape,(c.mask>0.5).mean())
m=(c.mask*255).astype(np.uint8)
Image.fromarray(np.concatenate([u8,np.stack([m]*3,-1)],1)).save('/tmp/claude-0/s/554836258231/scratchpad/cut_real.png')
