import sys,json,math
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import pose, paint
D='/home/user/Audios/demo/replica/'
def sheet(name, m, frames, crop, k=3):
    base=paint.repaint(m); ims=[base]
    for ang in frames: ims.append(paint.repaint(pose.posar(m,ang)))
    y0,y1,x0,x1=crop
    row=[np.kron(i[y0:y1,x0:x1],np.ones((k,k,1),np.uint8)) for i in ims]
    Image.fromarray(np.concatenate(row,1)).save(D+'poses/%s_poses.png'%name)
v=json.load(open(D+'img1_vaquera.replica.json'))
fr=[{'arm_l':a,'hand_l':a/2,'leg_r':-a/3,'foot_r':a/3,'leg_l':a/3,'foot_l':-a/3,'head':-a/5} for a in (12,24,36,-12)]
sheet('vaquera',v,fr,(10,215,0,109))
s=json.load(open(D+'img3_soldado.replica.json'))
print({k:(r['parent']) for k,r in pose.auto_rig(s).items()}, s['size'])
open('/tmp/claude-0/s/554836258231/scratchpad/s_size.txt','w').write(str(s['size']))
sheet('soldado',s,[{'arm_l':a,'arm_r':-a,'leg_l':-a/2,'leg_r':a/2,'head':a/6} for a in (10,20,-14)],(0,469,0,293),k=1)
import numpy as np
im=Image.open(D+'poses/vaquera_poses.png')
