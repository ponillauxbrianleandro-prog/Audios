import sys,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/554836258231/scratchpad'); sys.path.insert(0,'/home/user/Audios/kernel')
from r2m import *
a=load('img1_pixel_vaquera.jpg'); b,info=V.vestir(a)
La,Lb=D._layer(a).idx,D._layer(b).idx
box=(slice(50,64),slice(32,56))
la=D._hex_lab(a.palette); lb=D._hex_lab(b.palette)
from collections import Counter
c=Counter()
for y in range(50,64):
    for x in range(32,56):
        if La[y,x]>=0 and Lb[y,x]>=0: c[(int(La[y,x]),int(Lb[y,x]))]+=1
for (ia,ib),n in c.most_common(14): print(a.palette[ia],np.round(la[ia],0),'->',b.palette[ib],np.round(lb[ib],0),n)
print(info['reglas']['salto_de_luz'],info['reglas']['desvio_de_tono'])
