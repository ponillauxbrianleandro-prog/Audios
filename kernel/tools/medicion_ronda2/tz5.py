import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import transferir as T, descriptores as D, trazos as Z
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); ym=seer.see(y).char_mask; rY=D.retenidos(y,ym)
x=seer.see(np.asarray(Image.open(F+'img3_pixel_soldado_logo.jpg').convert('RGB'))); k=T.escala_para(x,ym)
for sv in (1.4,0.7):
    img,m,_=T.pintar_en_estilo_de(x,y,ym,k=k,suavizado=sv)
    for um in (6.0,3.0):
        out,tr=Z.pintar_por_trazos(img,m,tamanos=(6,3,2,1,1),umbral=um)
        r=D.retenidos(out,m); rp=D.retenidos(img,m)
        print('sv',sv,'umbral',um,'dist',round(D.distancia_retenidos(rp,rY),3),'→',round(D.distancia_retenidos(r,rY),3),'coh',round(rp['coherencia'],2),round(r['coherencia'],2),'p90',round(rp['grad_p90'],3),round(r['grad_p90'],3),'pend',round(r['pendiente_espectral'],2),len(tr),flush=True)
