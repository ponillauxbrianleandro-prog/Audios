import sys,time
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import pintado, paint
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver'
u8=np.asarray(Image.open(R+'.jpg').convert('RGB')); m=np.load('/tmp/claude-0/s/554836258231/scratchpad/mask1.npy')
y0,y1,x0,x1=250,408,380,540
img=np.ascontiguousarray(u8[y0:y1,x0:x1]); mk=np.ascontiguousarray(m[y0:y1,x0:x1])
er=() if sys.argv[1]=='0' else pintado.EDGE_REPEATS
t=time.time(); model,h=pintado.fit(img,mk,edge_repeats=er)
out=paint.repaint(model); f=pintado.measure(out,img,mk)
print('borde',sys.argv[1],f['personaje'],'n',len(model['strokes']),'%.0fs'%(time.time()-t))
