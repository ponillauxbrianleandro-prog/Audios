import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.character import mesh3d
from kernel_ai.style import vestir
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
a=seer.see(np.asarray(Image.open(F+'img1_pixel_vaquera.jpg').convert('RGB'))); b,_=vestir.vestir(a)
H,W=a.layers[0].idx.shape if False else (283,109)
T=None; tiles=[]
for pf in ('inflado','antropometrico'):
    m,ex=capas.construir(b,perfil=pf); T0=capas.matrices(m,{},ex)
    for yaw in (0,45,90):
        r,al=mesh3d.render(m,T0,size=(220,300),offset=(0,0),yaw=yaw,mode="3d2d",supersample=2,zoom=1.0)
        bg=np.full(r.shape,0.2,np.float32); im=r*al[...,None]+bg*(1-al[...,None]); tiles.append((im*255).astype(np.uint8))
Image.fromarray(np.vstack([np.hstack(tiles[:3]),np.hstack(tiles[3:])])).save('/tmp/claude-0/s/554836258231/scratchpad/an3.png')
