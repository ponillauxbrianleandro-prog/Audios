import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import transferir as T, descriptores as D
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); ym=seer.see(y).char_mask
rY=D.retenidos(y,ym); print('Y',{k:round(v,3) for k,v in rY.items()})
def plano(seen):
    L=D._layer(seen); pal=np.array([[int(h[i:i+2],16) for i in (1,3,5)] for h in seen.palette],np.uint8); r=np.zeros(L.idx.shape+(3,),np.uint8); r[L.idx>=0]=pal[L.idx[L.idx>=0]]
    return np.kron(r,np.ones((8,8,1),np.uint8)),np.kron(L.idx>=0,np.ones((8,8),bool))
for nm in ('img3_pixel_soldado_logo.jpg','img1_pixel_vaquera.jpg'):
    x=seer.see(np.asarray(Image.open(F+nm).convert('RGB'))); up,mu=plano(x); img,m,_=T.pintar_en_estilo_de(x,y,ym)
    rX,rN=D.retenidos(up,mu),D.retenidos(img,m)
    # control: grano blanco con los mismos cuantiles de luz que el resultado
    rng=np.random.default_rng(3); g=img.astype(np.float32).mean(-1); vals=np.sort(g[m]); ruido=rng.standard_normal(m.sum()); orden=np.argsort(np.argsort(ruido)); blanco=img.copy().astype(np.float32); 
    L=np.zeros(m.shape,np.float32); L[m]=vals[orden]; sc=np.where(g>0,L/np.maximum(g,1),1)[...,None]; blanco=np.where(m[...,None],np.clip(img*np.where(m,L/np.maximum(g,1),1)[...,None],0,255),img).astype(np.uint8)
    rB=D.retenidos(blanco,m)
    print(nm,'retenida X→Y',round(D.distancia_retenidos(rX,rY),3),'nuevo→Y',round(D.distancia_retenidos(rN,rY),3),'blanco→Y',round(D.distancia_retenidos(rB,rY),3))
    print({k:(round(rX[k],3),round(rN[k],3),round(rY[k],3)) for k in rY})
