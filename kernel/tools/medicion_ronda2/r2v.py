import sys,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/554836258231/scratchpad'); sys.path.insert(0,'/home/user/Audios/kernel')
from r2m import *
from PIL import Image
a=load('img1_pixel_vaquera.jpg'); b,_=V.vestir(a)
ia,ib=V.render(a),V.render(b)
s=load('img3_pixel_soldado_logo.jpg'); 
im=np.concatenate([ia[10:200],ib[10:200]],1)
Image.fromarray(np.kron(im,np.ones((4,4,1),np.uint8))).save('/tmp/claude-0/s/554836258231/scratchpad/r2v.png')
