import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import vestir, descriptores as D, proporciones as P
u8=np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg').convert('RGB'))
a=seer.see(u8)
b,info=vestir.vestir(a)
img=vestir.render(b); a_img=vestir.render(a)
k=4
big=lambda x: np.kron(x,np.ones((k,k,1),np.uint8))
Image.fromarray(np.concatenate([big(a_img[10:215]),big(img[10:215])],1)).save('/tmp/claude-0/s/554836258231/scratchpad/dress.png')
print(info['piezas'],info['celdas_antes'],info['celdas_despues'])
ma,pa,na=vestir.cuerpo_para_proporciones(a); mb,pb,nb=vestir.cuerpo_para_proporciones(b)
va=P.vector(ma,pa,na); vb=P.vector(mb,pb,nb); print({k:round(v,3) for k,v in va.items()},{k:round(v,3) for k,v in vb.items()},P.diferencia(va,vb))
da,db=D.pixel(a),D.pixel(b); print({k:round(v,2) for k,v in db.items()}); print('dist',D.distancia(da,db))
ca=a.char_mask if False else None
sol=seer.see(np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img3_pixel_soldado_logo.jpg').convert('RGB')))
print(json.dumps(vestir.novedad(b,[a,sol]),indent=0,default=float)[:900])
print('control neg', {k:v for k,v in vestir.novedad(vestir.solo_recoloreado(a),[a,sol]).items() if k.startswith('ok')})
print(vestir.proporciones(a,b)['maxima'])
rt=vestir.seen_de_dict(vestir.seen_a_dict(a)); b2,_=vestir.vestir(rt); print('roundtrip',vestir.firma(b)==vestir.firma(b2))
Lb=D._layer(b); ub,cb=np.unique(Lb.idx[Lb.idx>=0],return_counts=True)
labb=vestir._lab_pal(b.palette)
La=D._layer(a); ua=np.unique(La.idx[La.idx>=0]); laba=vestir._lab_pal(a.palette)[ua]
tot=cb.sum()
for i,c in sorted(zip(ub,cb),key=lambda t:-t[1])[:14]:
    d=np.linalg.norm(laba-labb[i],axis=1).min(); print(b.palette[i],'L=%.0f'%labb[i,0],'%.1f%%'%(100*c/tot),'dA=%.1f'%d)
