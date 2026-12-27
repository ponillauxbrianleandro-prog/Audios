import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer, train, build, paint
from kernel_ai.style import descriptores as D, transferir as T, proporciones as P
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
def load(n):
    u8=np.asarray(Image.open(R+n).convert('RGB')); s=seer.see(u8); m,h,s2=train.fit(u8,s); return u8,s2,m
uA,A,mA=load('img1_pixel_vaquera.jpg'); uB,B,mB=load('img3_pixel_soldado_logo.jpg')
dA=D.pixel(A,len(mA['strokes'])); dB=D.pixel(B,len(mB['strokes']))
print('A',{k:round(v,2) for k,v in dA.items()}); print('B',{k:round(v,2) for k,v in dB.items()})
print('d(A,B)',D.distancia(dA,dB,D.PIXEL_KEYS))
for nm,(X,Y,dX,dY) in {'A->B':(A,B,dA,dB),'B->A':(B,A,dB,dA)}.items():
    X2,info=T.restilar(X,Y); m2=build.build(X2); d2=D.pixel(X2,len(m2['strokes']))
    print(nm,info,'d(X2,Y)=%.3f d(X,Y)=%.3f d(X2,X)=%.3f'%(D.distancia(d2,dY,D.PIXEL_KEYS),D.distancia(dX,dY,D.PIXEL_KEYS),D.distancia(d2,dX,D.PIXEL_KEYS)))
    LX=D._layer(X); pv=P.vector(LX.idx>=0,X.parts,X.part_names); LX2=D._layer(X2); pv2=P.vector(LX2.idx>=0,X2.parts,X2.part_names)
    print('  prop',{k:round(v,3) for k,v in pv.items()},'dif',P.diferencia(pv,pv2))
    img=paint.repaint(m2); Image.fromarray(img).save('/tmp/claude-0/s/554836258231/scratchpad/style_%s.png'%nm.replace('>','')) 
