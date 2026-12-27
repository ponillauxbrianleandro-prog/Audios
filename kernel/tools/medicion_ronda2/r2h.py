import sys,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/554836258231/scratchpad'); sys.path.insert(0,'/home/user/Audios/kernel')
from r2m import *
from PIL import Image
a=load('img1_pixel_vaquera.jpg'); b,_=V.vestir(a)
ib=V.render(b)[15:100,10:110]
Image.fromarray(np.kron(ib,np.ones((8,8,1),np.uint8))).save('/tmp/claude-0/s/554836258231/scratchpad/r2h.png')
ia=V.render(a)[15:100,10:110]
Image.fromarray(np.kron(ia,np.ones((8,8,1),np.uint8))).save('/tmp/claude-0/s/554836258231/scratchpad/r2a.png')
