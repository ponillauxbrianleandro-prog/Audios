import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas
from kernel_ai.style import vestir
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
def medir(nm):
    a=seer.see(np.asarray(Image.open(F+nm).convert('RGB')))
    b,_=vestir.vestir(a) if 'vaquera' in nm else (a,None)
    m,ex=capas.construir(a if 'vaquera' not in nm else b)
    out={}
    for p in m.parts:
        if p.name not in ex['huesos']: continue
        v=p.verts; 
        ys=np.round(v[:,1]).astype(int)
        r=[]
        for y in np.unique(ys):
            s=ys==y
            w=np.ptp(v[s,0]); z=np.ptp(v[s,2])
            if w>=3: r.append(z/w)
        out[p.name]=(round(float(np.median(r)),2) if r else None, len(r))
    return out
for nm in ('img1_pixel_vaquera.jpg','img2_realista_revolver.jpg'):
    print(nm,medir(nm))
a=seer.see(np.asarray(Image.open(F+'img1_pixel_vaquera.jpg').convert('RGB'))); b,_=vestir.vestir(a); m,ex=capas.construir(b)
p=[q for q in m.parts if q.name=='head'][0]; v=p.verts
print(v.shape, v.min(0).round(1), v.max(0).round(1), p.tris_front.shape, p.tris_back.shape, ex['torso_depth'])
