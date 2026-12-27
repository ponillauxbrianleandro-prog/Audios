import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D, vestir as V
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
def load(f): return seer.see(np.asarray(Image.open(R+f).convert('RGB')))
def salto(seen, m):
    L=D._layer(seen); lab=D._hex_lab(seen.palette); idx=L.idx; l=np.where(idx>=0, lab[np.maximum(idx,0),0], np.nan)
    out=[]
    for dy,dx in ((0,1),(1,0)):
        a=l[:idx.shape[0]-dy,:idx.shape[1]-dx]; b=l[dy:,dx:]; ma=m[:idx.shape[0]-dy,:idx.shape[1]-dx]&m[dy:,dx:]
        d=np.abs(a-b)[ma]; out+=list(d[~np.isnan(d)])
    return float(np.mean(out)) if out else 0.0
def regiones(a):
    n=list(a.part_names); P=a.parts; return {k:(P==n.index(k))&(D._layer(a).idx>=0) for k in ('head','torso','arm_l','leg_l','leg_r')}
if __name__=='__main__':
    a=load('img1_pixel_vaquera.jpg'); b,_=V.vestir(a)
    ra=regiones(a); rb=regiones(b)
    for k in ra: print(k, round(salto(a,ra[k]),2), round(salto(b,rb[k]),2))
    print('colores', len(np.unique(D._layer(a).idx[D._layer(a).idx>=0])), len(np.unique(D._layer(b).idx[D._layer(b).idx>=0])))
    n0=len(a.part_names); keep=b.parts<n0
    print('solo cuerpo de A (sin piezas):')
    for k in ra: print(k, round(salto(a,ra[k]&keep),2), round(salto(b,rb[k]&keep),2))
