import sys, time, numpy as np, cv2
sys.path.insert(0,'/home/user/Audios')
from engine.forms.sculpt import Field, Camera
from engine.forms.human import *
from engine.forms import body as BD
from engine.forms import hair as HR
from engine import strands as ST
from engine.materials import *
W,H=860,1000
SC=float(sys.argv[1]) if len(sys.argv)>1 else 12.5
cam=Camera(yaw=-0.12,pitch=0.03,scale=SC,cx=W*0.5,cy=H*0.18)
F=Field(H,W,cam)
t=time.time()
Sh=build_head(F,HeadParams(eye_size=1.18,expression=dict(brow_down=0.5,mouth_corner=0.3,squint=0.2)),pose=(0.10,0.10,-0.05))
Sb=BD.build_body(F)
print("build",round(time.time()-t,2))
pal=Palette()
pal.add(name="skin",base=(0.78,0.55,0.42),spec=0.18,spec_pow=18,sss=0.8,sss_color=(0.95,0.3,0.18),micro=0.05,micro_scale=1.0,vary=0.5,vary_color=(0.85,0.45,0.36))
pal.add(name="eye",base=(0.9,0.88,0.85),spec=0.9,spec_pow=120)
pal.add(name="iris",base=(0.3,0.28,0.2),spec=0.9,spec_pow=120)
pal.add(name="lips",base=(0.62,0.40,0.36),spec=0.12,spec_pow=30,sss=0.8)
pal.add(name="hair",base=(0.12,0.06,0.04),spec=0.1,spec_pow=20)
pal.add(name="teeth",base=(0.9,0.87,0.8),spec=0.3,spec_pow=40)
pal.add(name="stubble",base=(0.55,0.40,0.34),spec=0.1,spec_pow=18,sss=0.5,micro=0.05,micro_scale=1.0)
pal.add(name="leather",base=(0.36,0.20,0.105),spec=0.30,spec_pow=20,micro=0.035,micro_scale=2.5,vary=0.6,vary_color=(0.18,0.09,0.05),sheen=0.15)
pal.add(name="collar",base=(0.66,0.48,0.16),spec=0.05,spec_pow=10,micro=0.12,micro_scale=1.0,sheen=0.5,vary=0.4,vary_color=(0.5,0.35,0.1))
pal.add(name="turtle",base=(0.34,0.07,0.07),spec=0.04,spec_pow=8,micro=0.1,micro_scale=0.8,sheen=0.3)
pal.add(name="hoodie",base=(0.46,0.5,0.4),spec=0.04,spec_pow=8,micro=0.08,micro_scale=1.0,sheen=0.25)
pal.add(name="glove",base=(0.08,0.12,0.20),spec=0.3,spec_pow=18,micro=0.08,micro_scale=1.0)
pal.add(name="cuff",base=(0.20,0.10,0.07),spec=0.1,spec_pow=10,micro=0.15,micro_scale=0.8)
pal.add(name="zip",base=(0.7,0.7,0.65),spec=0.8,spec_pow=60)
pal.add(name="skinhand",base=(0.74,0.52,0.40),spec=0.15,spec_pow=18,sss=0.8,sss_color=(0.95,0.3,0.18),micro=0.05)
# neck covered by the turtleneck below the jaw
for n in ("neck","adams_apple","scmR","scmL","trapeziusR","trapeziusL","clavicleR","clavicleL"):
    st=Sh[n]; F.mat[(F.sid==st.sid)]=BD.TURTLE
L=Lighting(key_dir=(-0.6,-0.45,0.65),fill_color=(0.10,0.14,0.22),sky=(0.12,0.13,0.18),ao_strength=0.9)
O=HR.object_coords(F)
BD.paint_hoodie(F,O,Sb)
t=time.time(); hair=HR.head_hair(F,O); brows=HR.eyebrows(F,O); stub=HR.stubble(F,O); print("strands gen",round(time.time()-t,2))
t=time.time(); r=shade(F,pal,L); print("shade",round(time.time()-t,2))
t=time.time()
kw=dict(key_dir=L.key_dir,key_color=L.key_color,ambient=L.sky,shadow=r["shadow"],ao=r["ao"])
bufs=None
for s_ in (stub,hair,brows): bufs=ST.render(s_,F,buffers=bufs,**kw)
print("strands render",round(time.time()-t,2))
rgb=ST.composite(r["rgb"],bufs[0],bufs[1]); mask=np.maximum(F.mask.astype(np.float32),bufs[1])
img=tonemap_painterly(rgb,mask,exposure=1.35)
a=mask[...,None]; out=(img*a+np.array([0.85,0.85,0.85])*(1-a))
cv2.imwrite('cache/niko/body_test.png',cv2.cvtColor((out*255).astype(np.uint8),cv2.COLOR_RGB2BGR))
np.save('cache/niko/body_mask.npy',mask>0.5)
