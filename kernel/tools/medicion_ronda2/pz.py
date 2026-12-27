import sys,json
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import pose, paint
m=json.load(open('/home/user/Audios/demo/replica/img1_vaquera.replica.json'))
base=paint.repaint(m)
rig=pose.auto_rig(m); print({k:(v['parent'],v['pivot']) for k,v in rig.items()})
z=pose.posar(m,{}); print('cero igual', np.array_equal(paint.repaint(z),base))
# sin silueta
ns=dict(m); ns['strokes']=[s for s in m['strokes'] if s['st']!='silueta' or s['l']!='personaje']
print('sin silueta igual', np.array_equal(paint.repaint(ns),base))
p=pose.posar(m,{'arm_l':24,'hand_l':10,'leg_r':-8,'foot_r':8,'head':-6})
im=paint.repaint(p)
k=3
Image.fromarray(np.concatenate([np.kron(base[10:215],np.ones((k,k,1),np.uint8)),np.kron(im[10:215],np.ones((k,k,1),np.uint8))],1)).save('/tmp/claude-0/s/554836258231/scratchpad/pose1.png')
print(pose.medir_pose(m,p,base,im))
l=pose.a_local(m); d=pose.de_local(l)
print('local ida/vuelta', [s.get('r') for s in d['strokes']]==[s.get('r') for s in m['strokes']])
