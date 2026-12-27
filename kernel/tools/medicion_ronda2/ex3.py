import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character import mesh3d
from kernel_ai.character.solid import capas
from kernel_ai.style import descriptores as D
a=seer.see(np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg').convert('RGB')))
m,ex=capas.construir(a); L=D._layer(a); ref=L.idx>=0
T=capas.matrices(m,capas.pose_relativa(m,{}),ex)
r,al=mesh3d.render(m,T,size=(ref.shape[1],ref.shape[0]),offset=(0,0),yaw=0.0,mode='3d2d',supersample=2)
g=al>.5
print(a.part_names, [ (n,int(((a.parts==i)&ref).sum())) for i,n in enumerate(a.part_names)])
print('faltan',(ref&~g).sum(),'extra',(g&~ref).sum())
out=np.zeros(ref.shape+(3,),np.uint8); out[ref&g]=(0,150,0); out[ref&~g]=(255,0,0); out[g&~ref]=(0,0,255)
Image.fromarray(np.kron(out,np.ones((3,3,1),np.uint8))).save('/tmp/claude-0/s/554836258231/scratchpad/dif_orig.png')
R,t=T['head']; print(np.round(R,3).tolist(), np.round(t,2).tolist())
for p in m.parts:
    if p.name=='head': print(p.verts[:,0].min(),p.verts[:,0].max(),p.verts[:,1].min(), p.verts.shape)
ys,xs=np.nonzero((a.parts==0)&ref); print(xs.min(),xs.max(),ys.min(),ys.max())
