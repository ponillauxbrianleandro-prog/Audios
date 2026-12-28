import sys, json, time
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.pro3d import realista as R
S='/tmp/claude-0/s/481512945320/scratchpad'
esc=json.load(open('/home/user/Audios/kernel/kernel_ai/pro3d/escenas/bano_realista.json'))
esc['muestras']=int(sys.argv[2]); 
t=time.time()
datos,s,aj=R.preparar(esc)
out=R.renderizar(datos,s,f'{S}/refs/{sys.argv[1]}.png')
ref=Image.open('tests/fixtures/refs_usuario/img2_realista_revolver.jpg').convert('RGB')
img=Image.open(out).convert('RGB').resize(ref.size)
W,H=ref.size; c=Image.new('RGB',(W*2+8,H),(255,255,255)); c.paste(ref,(0,0)); c.paste(img,(W+8,0)); c.save(f'{S}/refs/{sys.argv[1]}_cmp.png')
print(round(time.time()-t,1),'s', aj['rms_px'])
