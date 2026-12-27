import sys,time,json
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer, build, model, paint
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
for n in ('img1_pixel_vaquera.jpg','img3_pixel_soldado_logo.jpg'):
    u8=np.asarray(Image.open(R+n).convert('RGB'))
    s=seer.see(u8); t=time.time(); m=build.build(s)
    v=model.validate(m); print(n,'build %.1fs'%(time.time()-t),v['ok'],v['problems'],v['stats'])
    lay=paint.paint_layers(m)
    ok=all(np.array_equal(lay[L.name],L.idx) for L in s.layers); print('  exact cells',ok)
    from collections import Counter
    print('  by stage',Counter(x['st'] for x in m['strokes']), 'one-cell',Counter((x['l']) for x in m['strokes'] if x['a']<=1))
    from kernel_ai.character.replica import train
    model_,h,s2=train.fit(u8,s)
    for r in h: print('  ',{k:v for k,v in r.items() if k!='problems'}, 'ok' if not r['problems'] else '')
