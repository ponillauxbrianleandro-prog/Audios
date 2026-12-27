import sys, os, tempfile
os.environ['KERNEL_HOME']=tempfile.mkdtemp()
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.library import Library
from kernel_ai.character import seeing
lib=Library()
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
for n in ('img1_pixel_vaquera.jpg','img3_pixel_soldado_logo.jpg'):
    cid=lib.create(n[:6])['id']; lib.add_image(cid, open(R+n,'rb').read())
    sn=seeing.see(lib,cid,1,640)
    print(n, sn.rgb.shape, 'pixel',sn.pixel, 'kind',sn.kind, 'excluded',[(e['name'],e['reason'][:40],round(e['frac'],3)) for e in sn.excluded], 'mask frac',float((sn.mask>0.5).mean()), 'bg',sn.bg_color)
    Image.fromarray((np.clip(sn.rgb,0,1)*255).astype(np.uint8)).save(f'/tmp/claude-0/s/554836258231/scratchpad/see_{n[:4]}_rgb.png')
    Image.fromarray(((sn.mask>0.5)*255).astype(np.uint8)).save(f'/tmp/claude-0/s/554836258231/scratchpad/see_{n[:4]}_mask.png')
