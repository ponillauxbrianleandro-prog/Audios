import sys,json,time
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import pintado, paint
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver'
u8=np.asarray(Image.open(R+'.jpg').convert('RGB'))
m=np.load('/tmp/claude-0/s/554836258231/scratchpad/mask1.npy')
fe=int(sys.argv[1])
y0,y1,x0,x1=90,260,440,610
img=np.ascontiguousarray(u8[y0:y1,x0:x1]); mk=np.ascontiguousarray(m[y0:y1,x0:x1])
t=time.time(); model,h=pintado.fit(img,mk,feather=fe)
out=paint.repaint(model); f=pintado.measure(out,img,mk)
print('feather',fe,f['personaje'],'n',len(model['strokes']),'%.0fs'%(time.time()-t))
