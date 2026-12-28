import json,sys,numpy as np
sys.path.insert(0,'/home/user/Audios/kernel')
from PIL import Image
from kernel_ai.character.replica import paint, model as M
for n,f in (("img1_vaquera","img1_pixel_vaquera.jpg"),("img3_soldado","img3_pixel_soldado_logo.jpg")):
    ref=np.asarray(Image.open('tests/fixtures/refs_usuario/'+f).convert('RGB'))
    m=json.load(open(f'../demo/replica/{n}.replica.json'))
    img=paint.repaint(m)
    d=(img.astype(int)-ref.astype(int))
    dif=(np.abs(d).max(2)>0)
    cols=len(np.unique(ref.reshape(-1,3),axis=0))
    print(n,ref.shape,img.shape,"pix_distintos=%.1f%%"%(100*dif.mean()),"max_canal",np.abs(d).max(),"colores_en_JPEG",cols,"trazos",len(m['strokes']),"json_B",len(json.dumps(m,separators=(',',':'))),"rgb_B",ref.size)
