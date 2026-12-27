import sys,time,json
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character import atelier, mannequin as M
from kernel_ai.character.replica import seer
from kernel_ai.style import proporciones as P
card=M.normalize({"name":"Mercenario","top":{"kind":"vest","color":"#5a6a4a"},"bottom":{"kind":"cargo","color":"#3a3f33"},"feet":{"kind":"boots_tall"},"hat":{"kind":"helmet","color":"#4a5238"},
  "gear":[{"kind":"rifle","slot":"hand_r"},{"kind":"backpack","slot":"back"}],"hands":{"kind":"gloves"},"hair":{"style":"short"}})
t=time.time()
L=atelier.Look("pixel",100,(0.43,0.42,0.5),"normal")
pose=M.poses.pose("idle",0.0,card)
L.fit_camera(card,[pose],0.0)
L.make_ramps(card,0.0)
fr=L.frame(card,pose,0.0)
print('t',time.time()-t,L.H,L.W,fr['rgb'].shape)
im=(np.clip(fr['rgb'],0,1)*255).astype(np.uint8)
Image.fromarray(im).resize((im.shape[1]*4,im.shape[0]*4),Image.NEAREST).save('/tmp/claude-0/s/554836258231/scratchpad/new1.png')
s=seer.see(im); print(s.grid['personaje'], s.char_bbox, s.part_names)
