import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
s=seer.see(np.asarray(Image.open(F+'img3_pixel_soldado_logo.jpg').convert('RGB')))
L=D._layer(s); print(s.part_names, L.idx.shape)
ch='.hHTaAbBlLfF'
sym={n:c for n,c in zip(s.part_names,'hTaAbBlLfFxyzw')}
for y in range(L.idx.shape[0]):
    print(''.join(sym.get(s.part_names[s.parts[y,x]],'?') if L.idx[y,x]>=0 and s.parts[y,x]>=0 else ('#' if L.idx[y,x]>=0 else '.') for x in range(L.idx.shape[1])))
print(sym)
