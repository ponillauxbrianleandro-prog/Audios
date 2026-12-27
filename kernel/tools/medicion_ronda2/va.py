import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
s=seer.see(np.asarray(Image.open(F+'img1_pixel_vaquera.jpg').convert('RGB')))
L=D._layer(s); lab=D._hex_lab(s.palette)
sym=dict(zip(s.part_names,'hTaAbBlLfFxy'))
ys,xs=np.nonzero(L.idx>=0); x0,x1=xs.min(),xs.max()
print(s.part_names,L.idx.shape,x0,x1)
for y in list(range(ys.min(),ys.min()+50,2))+list(range(108,130,2))+list(range(184,ys.max()+1,2)):
    print('%3d'%y,''.join((sym[s.part_names[s.parts[y,x]]] if s.parts[y,x]>=0 else '#') if L.idx[y,x]>=0 else '.' for x in range(x0,x1+1,2)))
