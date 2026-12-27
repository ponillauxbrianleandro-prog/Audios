import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from scipy import ndimage as ndi
from kernel_ai.character.replica import seer
from kernel_ai.style import transferir as T, descriptores as D, trazos as Z
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); ym=seer.see(y).char_mask; rY=D.retenidos(y,ym)
x=seer.see(np.asarray(Image.open(F+'img3_pixel_soldado_logo.jpg').convert('RGB'))); k=T.escala_para(x,ym)
img,m,_=T.pintar_en_estilo_de(x,y,ym,k=k,suavizado=0.7)
for am,sg in ((0,1),(0.8,1.5),(1.6,1.5),(1.6,3.0)):
    f=img.astype(np.float32); bl=np.stack([ndi.gaussian_filter(f[...,c],sg) for c in range(3)],-1)
    sh=np.clip(f+am*(f-bl),0,255).astype(np.uint8); sh=np.where(m[...,None],sh,img)
    r=D.retenidos(sh,m); out,tr=Z.pintar_por_trazos(sh,m,tamanos=(6,3,2,1,1)); r2=D.retenidos(out,m)
    print('unsharp',am,sg,'pre dist',round(D.distancia_retenidos(r,rY),3),'p90',round(r['grad_p90'],3),'→ trazos dist',round(D.distancia_retenidos(r2,rY),3),'p90',round(r2['grad_p90'],3),'coh',round(r2['coherencia'],2),'pend',round(r2['pendiente_espectral'],2),flush=True)
