import sys,numpy as np,time
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import transferir as T, descriptores as D, trazos as Z
d='/tmp/claude-0/s/554836258231/scratchpad/'
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); ym=seer.see(y).char_mask; rY=D.retenidos(y,ym)
for nm in ('img3_pixel_soldado_logo.jpg','img1_pixel_vaquera.jpg'):
    x=seer.see(np.asarray(Image.open(F+nm).convert('RGB'))); k=T.escala_para(x,ym)
    L=D._layer(x); pal=np.array([[int(h[i:i+2],16) for i in (1,3,5)] for h in x.palette],np.uint8); r=np.zeros(L.idx.shape+(3,),np.uint8); r[L.idx>=0]=pal[L.idx[L.idx>=0]]; up=np.kron(r,np.ones((k,k,1),np.uint8)); mu=np.kron(L.idx>=0,np.ones((k,k),bool))
    img,m,_=T.pintar_en_estilo_de(x,y,ym,k=k,suavizado=k/5); out,tr=Z.pintar_por_trazos(img,m,tamanos=(6,3,2,1,1))
    rX,rP,rT=D.retenidos(up,mu),D.retenidos(img,m),D.retenidos(out,m)
    print(nm[:4],'k',k,'X→Y',round(D.distancia_retenidos(rX,rY),3),'estadístico→Y',round(D.distancia_retenidos(rP,rY),3),'trazos→Y',round(D.distancia_retenidos(rT,rY),3),'trazos',len(tr),flush=True)
    print({q:(round(rX[q],3),round(rT[q],3),round(rY[q],3)) for q in rY},flush=True)
    Image.fromarray(out).save(d+f'tz4_{nm[:4]}.png')
