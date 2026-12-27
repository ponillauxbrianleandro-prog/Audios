import sys,time
S='/tmp/claude-0/s/554836258231/scratchpad'
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer, paint
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
n='img1_pixel_vaquera.jpg'
u8=np.asarray(Image.open(R+n).convert('RGB'))
s=seer.see(u8)
pal=np.array([[int(h[i:i+2],16) for i in (1,3,5)] for h in s.palette],np.uint8)
L=s.layers[1]
rgb=np.where(L.idx[...,None]>=0,pal[np.maximum(L.idx,0)],0).astype(np.uint8)
sc=s.layers[0]; scen=pal[sc.idx]
img=scen.copy(); m=L.idx>=0; img[m]=rgb[m]
lab_a=seer.to_lab100(img); lab_b=seer.to_lab100(u8)
de=np.linalg.norm(lab_a-lab_b,axis=2)
print('vs crudo: dE<3 %.3f dE<5 %.3f mean %.2f'%((de<3).mean(),(de<5).mean(),de.mean()))
Image.fromarray(np.concatenate([u8,img,np.stack([np.clip(de*12,0,255).astype(np.uint8)]*3,-1),np.stack([(s.char_mask*255).astype(np.uint8)]*3,-1)],1)).resize((109*4*2,283*2),Image.NEAREST).save(S+'/seer_vaq.png')
