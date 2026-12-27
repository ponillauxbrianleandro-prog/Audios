import sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer
from kernel_ai.style import resultado2 as R, vestir as V
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
s=seer.see(np.asarray(Image.open(F+'img3_pixel_soldado_logo.jpg').convert('RGB')))
n,info=R.vestir_otro_cuerpo(s,en_su_lugar=True); print({k:v for k,v in info.items() if k!='anclas'})
a,b=V.render(s),V.render(n)
Image.fromarray(np.kron(np.concatenate([a,b],1),np.ones((8,8,1),np.uint8))).save('/tmp/claude-0/s/554836258231/scratchpad/so2.png')
p=V.proporciones(s,n); print(p['ok'],{k:round(float(v),3) for k,v in p['diferencia_relativa'].items()})
nv=V.novedad(n,[s]); print(nv['ok'],nv['iou_con_cada_original'],nv.get('paleta'))
