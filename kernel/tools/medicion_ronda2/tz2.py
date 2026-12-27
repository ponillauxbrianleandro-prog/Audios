import sys,numpy as np,time
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import transferir as T, descriptores as D, trazos as Z
d='/tmp/claude-0/s/554836258231/scratchpad/'
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); ym=seer.see(y).char_mask
x=seer.see(np.asarray(Image.open(F+'img3_pixel_soldado_logo.jpg').convert('RGB'))); rY=D.retenidos(y,ym)
for sv in (3.2,1.5,0.6):
    img,m,_=T.pintar_en_estilo_de(x,y,ym,suavizado=sv)
    out,tr=Z.pintar_por_trazos(img,m)
    rP,rT=D.retenidos(img,m),D.retenidos(out,m)
    print(sv,'pre→Y',round(D.distancia_retenidos(rP,rY),3),'trazos→Y',round(D.distancia_retenidos(rT,rY),3),'coh',round(rP['coherencia'],2),round(rT['coherencia'],2),'p90',round(rT['grad_p90'],3),'pend',round(rT['pendiente_espectral'],2),len(tr),flush=True)
    Image.fromarray(out).save(d+f'tz2_{sv}.png')
