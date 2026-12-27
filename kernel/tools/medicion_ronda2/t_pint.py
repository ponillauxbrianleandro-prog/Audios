import sys,json,time
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import silueta, pintado, paint, model as M
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver'
u8=np.asarray(Image.open(R+'.jpg').convert('RGB')); sk=json.load(open(R+'.boceto.json'))
mask,_=silueta.refine(u8,sk)
t=time.time()
def pr(m): print('%-28s n=%6d +%6d  pers ssim %.3f dE %.2f tex %.2f | esc ssim %.3f dE %.2f | %.0fs'%(m['pasada'],m['pinceladas'],m['nuevas'],m['personaje']['ssim'],m['personaje']['de_mean'],m['personaje']['textura'],m['escenario']['ssim'],m['escenario']['de_mean'],time.time()-t),flush=True)
model,h=pintado.fit(u8,mask,regions=sk['regiones'],progress=pr)
json.dump(model,open('/tmp/claude-0/s/554836258231/scratchpad/pint_model.json','w'))
img=paint.repaint(model); Image.fromarray(img).save('/tmp/claude-0/s/554836258231/scratchpad/pint.png')
print(h[-1]['regiones'], pintado.goals_met(h[-1]))
