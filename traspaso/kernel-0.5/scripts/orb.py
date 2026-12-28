import sys, json
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.pro3d import realista as R
S='/tmp/claude-0/s/481512945320/scratchpad'
esc=json.load(open('tests/fixtures/refs_usuario/img2_realista.escena.json'))
esc['muestras']=20
d,s,aj=R.preparar(esc)
ims=[]
for g in (0,50,-60,120):
    s['orbita_grados']=g
    o=R.renderizar(d,s,f'{S}/refs/orb.png')
    ims.append(Image.open(o).convert('RGB').copy())
W,H=ims[0].size
c=Image.new('RGB',(W*2,H*2))
for i,im in enumerate(ims): c.paste(im,((i%2)*W,(i//2)*H))
c.save(f'{S}/refs/{sys.argv[1]}.png')
