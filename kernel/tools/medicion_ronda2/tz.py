import sys,numpy as np,time
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import transferir as T, descriptores as D, trazos as Z
d='/tmp/claude-0/s/554836258231/scratchpad/'
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); ym=seer.see(y).char_mask
ref=np.asarray(Image.open(d+'fit_ref.png')); mk=np.load(d+'fit_mask.npy')
t=time.time(); out,tr=Z.pintar_por_trazos(ref,mk); print('trazos',len(tr),round(time.time()-t))
Image.fromarray(out).save(d+'tz_out.png')
rY=D.retenidos(y,ym); rP=D.retenidos(ref,mk); rT=D.retenidos(out,mk)
print('retenida pre→Y',round(D.distancia_retenidos(rP,rY),3),'por trazos→Y',round(D.distancia_retenidos(rT,rY),3))
print({k:(round(rP[k],3),round(rT[k],3),round(rY[k],3)) for k in rY})
