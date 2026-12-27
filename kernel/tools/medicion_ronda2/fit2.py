import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer,extras
from kernel_ai.style import descriptores as D
d='/tmp/claude-0/s/554836258231/scratchpad/'
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); ym=seer.see(y).char_mask
ref=np.asarray(Image.open(d+'fit_ref.png')); rep=np.asarray(Image.open(d+'fit_rep.png')); mk=np.load(d+'fit_mask.npy')
rY,rR,rP=D.retenidos(y,ym),D.retenidos(rep,mk),D.retenidos(ref,mk)
print('retenida: pre-fit→Y',round(D.distancia_retenidos(rP,rY),3),'repintado→Y',round(D.distancia_retenidos(rR,rY),3))
print({k:(round(rP[k],3),round(rR[k],3),round(rY[k],3)) for k in rY})
