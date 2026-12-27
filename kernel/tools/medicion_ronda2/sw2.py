import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import transferir as T, descriptores as D
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); sy=seer.see(y); ym=sy.char_mask
dY=D.pintado({"strokes":[]},y,ym)
def desc(img,m): d=D.pintado({"strokes":[]},img,m); return {k:d[k] for k in T.CLAVES_RASTER}
dYr={k:dY[k] for k in T.CLAVES_RASTER}
for nm in ('img3_pixel_soldado_logo.jpg','img1_pixel_vaquera.jpg'):
    x=seer.see(np.asarray(Image.open(F+nm).convert('RGB')))
    img,m,inf=T.pintar_en_estilo_de(x,y,ym)
    base,bm,_=T.pintar_en_estilo_de(x,np.asarray(Image.fromarray(np.zeros((8,8,3),np.uint8))),np.ones((8,8),bool)) if False else (None,None,None)
    import kernel_ai.style.vestir as V
    L=D._layer(x); pal=np.array([[int(h[i:i+2],16) for i in (1,3,5)] for h in x.palette],np.uint8); r=np.zeros(L.idx.shape+(3,),np.uint8); r[L.idx>=0]=pal[L.idx[L.idx>=0]]; up=np.kron(r,np.ones((8,8,1),np.uint8)); mm=np.kron(L.idx>=0,np.ones((8,8),bool))
    dX=desc(up,mm); dN=desc(img,m)
    print(nm,'X→Y',round(D.distancia(dX,dYr,list(T.CLAVES_RASTER)),3),'nuevo→Y',round(D.distancia(dN,dYr,list(T.CLAVES_RASTER)),3))
    Image.fromarray(img).save('/tmp/claude-0/s/554836258231/scratchpad/sw2_'+nm[:4]+'.png')
