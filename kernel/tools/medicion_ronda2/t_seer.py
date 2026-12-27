import sys,time
S='/tmp/claude-0/s/554836258231/scratchpad'
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
R='/home/user/Audios/kernel/tests/fixtures/refs_usuario/'
for n in ('img1_pixel_vaquera.jpg','img3_pixel_soldado_logo.jpg'):
    u8=np.asarray(Image.open(R+n).convert('RGB'))
    t=time.time(); s=seer.see(u8); 
    print(n, 'secs %.1f'%(time.time()-t), 'bbox',s.char_bbox,'grid',s.grid['personaje'],'pal',len(s.palette),[ (l.name,l.idx.shape,l.cell) for l in s.layers])
    print('  cleaning',s.cleaning,'parts',s.part_names[:3], None if s.parts is None else np.unique(s.parts), s.notes)
    m=(s.char_mask*255).astype(np.uint8)
    Image.fromarray(m).save('/tmp/claude-0/s/554836258231/scratchpad/seer_'+n[:4]+'_mask.png')
    import numpy as np
    uim=np.zeros(s.char_mask.shape,np.uint8)
    for L in s.layers:
        if L.name=='interfaz': uim=((L.idx>=0)*255).astype(np.uint8)
    Image.fromarray(np.concatenate([u8,np.stack([m]*3,-1),np.stack([uim]*3,-1)],1)).save('%s/seer_%s_split.png'%(S,n[:4]))
