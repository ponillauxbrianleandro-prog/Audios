import sys,numpy as np,time,json,gzip
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import seer,pintado,paint
from kernel_ai.style import transferir as T, descriptores as D
F='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
y=np.asarray(Image.open(F+'img2_realista_revolver.jpg').convert('RGB')); ym=seer.see(y).char_mask
x=seer.see(np.asarray(Image.open(F+'img3_pixel_soldado_logo.jpg').convert('RGB')))
img,m,_=T.pintar_en_estilo_de(x,y,ym)
ys,xs=np.nonzero(m); y0,y1,x0,x1=max(0,ys.min()-16),ys.max()+16,max(0,xs.min()-16),xs.max()+16
ref=img[y0:y1,x0:x1].copy(); mk=m[y0:y1,x0:x1]
bg=np.array([40,48,42],np.uint8); ref[~mk]=bg
Image.fromarray(ref).save('/tmp/claude-0/s/554836258231/scratchpad/fit_ref.png')
t=time.time()
def prog(mm): print(mm.get('pasada'),mm.get('pinceladas'),round(time.time()-t),flush=True)
model,hist=pintado.fit(ref,mk,progress=prog)
rep=paint.repaint(model); Image.fromarray(rep).save('/tmp/claude-0/s/554836258231/scratchpad/fit_rep.png')
np.save('/tmp/claude-0/s/554836258231/scratchpad/fit_mask.npy',mk)
json.dump({'n':len(model['strokes']),'t':time.time()-t},open('/tmp/claude-0/s/554836258231/scratchpad/fit_done.json','w'))
print('DONE',len(model['strokes']),round(time.time()-t),flush=True)
