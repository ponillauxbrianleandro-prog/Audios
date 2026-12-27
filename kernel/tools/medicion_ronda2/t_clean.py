import sys
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
u8=np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg').convert('RGB'))
bg=seer.background_mask(u8); fg=~bg
cells=u8
pal,q=seer.quantize(u8[fg],k_min=6,k_max=64,de_mean=1.6,de_p98=5.0)
idx=np.where(fg,seer.nearest_idx(u8,pal),-1).astype(np.int16)
lab=seer.to_lab100(u8)
def score(ix,name):
    img=np.where(ix[...,None]>=0,pal[np.maximum(ix,0)],u8)
    de=np.linalg.norm(seer.to_lab100(img)-lab,axis=2)[fg]
    print(name,'dE<3 %.3f dE<5 %.3f mean %.2f'%((de<3).mean(),(de<5).mean(),de.mean()))
score(idx,'sin limpiar')
for passes in (1,2):
    c,n=seer.clean_index(idx,pal,fg,passes=passes)
    print('passes',passes,'changed',n,'cells',int(fg.sum()),'diffcells',int((c!=idx)[fg].sum()))
    score(c,'limpio')
