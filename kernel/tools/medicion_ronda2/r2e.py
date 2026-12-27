import sys,numpy as np
sys.path.insert(0,'/tmp/claude-0/s/554836258231/scratchpad'); sys.path.insert(0,'/home/user/Audios/kernel')
from r2m import *
a=load('img1_pixel_vaquera.jpg'); b,_=V.vestir(a)
La,Lb=D._layer(a).idx,D._layer(b).idx; la=D._hex_lab(a.palette); n=list(a.part_names)
for y in range(44,58):
    print(y,''.join(('#' if Lb[y,x]>=0 else '.') for x in range(16,40)), ' ', ''.join(('#' if La[y,x]>=0 else '.') for x in range(16,40)))
print([ (x,y,a.palette[La[y,x]],n[a.parts[y,x]]) for y in range(46,52) for x in range(17,24) if Lb[y,x]>=0][:12])
lab=D._hex_lab(b.palette); L=D._layer(b)
g=(L.idx>=0)&(np.hypot(lab[np.maximum(L.idx,0),1],lab[np.maximum(L.idx,0),2])<2.0)&(b.parts==b.part_names.index('head'))&(np.arange(L.idx.shape[0])[:,None]<=58)
ys,xs=np.nonzero(g); print(list(zip(xs,ys))[:20], len(xs))
print([(int(x),int(y),b.palette[Lb[y,x]],round(float(lab[Lb[y,x],0]))) for x,y in zip(xs,ys)][:8])
print([(int(x),int(y),a.palette[La[y,x]]) for x,y in zip(xs,ys)][:8])
