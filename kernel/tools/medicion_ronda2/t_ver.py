import sys
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer, train, verify
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
n='img1_pixel_vaquera.jpg'
u8=np.asarray(Image.open(R+n).convert('RGB'))
m,h,s=train.fit(u8,seer.see(u8))
v=verify.verify(m,R+n); print('real',v['ok'],v['scan'],v['runs'])
for nm,src in (('lee archivo',verify.CHEAT_LEE_ARCHIVO),('io.open',verify.CHEAT_SIN_IMPORTS_PROHIBIDOS)):
    v=verify.verify(m,R+n,sources={'paint.py':src}); print(nm,v['ok'],[x['what'] for x in v['scan']],{k:x[:12] for k,x in v['runs'].items()})
