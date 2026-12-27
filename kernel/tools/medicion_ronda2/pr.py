import sys,json,gzip,time
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import pose, paint, model as M
m=M.expand(json.load(gzip.open('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')))
t=time.time(); base=paint.repaint(m); print('repaint s',round(time.time()-t,1))
print([ (p['name'] if isinstance(p,dict) else p) for p in m['parts']])
rig=pose.auto_rig(m); print({k:(v['parent'],v['pivot']) for k,v in rig.items()})
z=pose.posar(m,{}); print('cero igual', np.array_equal(paint.repaint(z),base)); 
p=pose.posar(m,{'manga_derecha':-12,'cara':5,'pelo_y_orejas':0})
t=time.time(); im=paint.repaint(p); print('pose s',round(time.time()-t,1))
Image.fromarray(np.concatenate([base,im],1)).save('/tmp/claude-0/s/554836258231/scratchpad/pose_real.png')
print({k:v for k,v in pose.medir_pose(m,p,base,im).items() if k!='largos'})
