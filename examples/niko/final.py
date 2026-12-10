import sys, time, numpy as np, cv2, json
sys.path.insert(0,'/home/user/Audios')
exec(open('/home/user/Audios/cache/niko/body_test.py').read().split("W,H=860,1000")[0])
from engine import facets as FC
from engine.compare import silhouette_metrics, flatness
W,H=1180,1536
SC=19.6
cam=Camera(yaw=-0.12,pitch=0.03,scale=SC,cx=W*0.5,cy=H*0.18)
F=Field(H,W,cam)
t=time.time()
Sh=build_head(F,HeadParams(eye_size=1.18,expression=dict(brow_down=0.5,mouth_corner=0.3,squint=0.2)),pose=(0.10,0.10,-0.05),origin=(-1.4,0,0))
Sb=BD.build_body(F)
print("build",round(time.time()-t,2))
src=open('/home/user/Audios/cache/niko/body_test.py').read()
pal_src=src[src.index("pal=Palette()"):src.index("# neck covered")]
exec(pal_src)
for n in ("neck","adams_apple","scmR","scmL","trapeziusR","trapeziusL","clavicleR","clavicleL"):
    st=Sh[n]; F.mat[(F.sid==st.sid)]=BD.TURTLE
L=Lighting(key_dir=(-0.6,-0.45,0.65),fill_color=(0.10,0.14,0.22),sky=(0.12,0.13,0.18),ao_strength=0.9)
O=HR.object_coords(F); BD.paint_hoodie(F,O,Sb)
t=time.time(); hair=HR.head_hair(F,O,n=70000); brows=HR.eyebrows(F,O,n=2600); stub=HR.stubble(F,O,n=80000); print("strands gen",round(time.time()-t,2))
t=time.time(); r=shade(F,pal,L); print("shade",round(time.time()-t,2))
kw=dict(key_dir=L.key_dir,key_color=L.key_color,ambient=L.sky,shadow=r["shadow"],ao=r["ao"])
bufs=None
for s_ in (stub,hair,brows): bufs=ST.render(s_,F,buffers=bufs,**kw)
rgb=ST.composite(r["rgb"],bufs[0],bufs[1]); mask=np.maximum(F.mask.astype(np.float32),bufs[1])
img=tonemap_painterly(rgb,mask,exposure=1.35)
bg=np.array([0.86,0.86,0.86])
a=mask[...,None]; out=(img*a+bg*(1-a))
cv2.imwrite('cache/niko/final_smooth.png',cv2.cvtColor((out*255).astype(np.uint8),cv2.COLOR_RGB2BGR))
np.save('cache/niko/final_mask.npy',mask>0.5)
fac,nt=FC.facetize(out.astype(np.float32),mask,r["N"],n_target=12000,min_dist=7,relight=0.5,seams=0.25)
cv2.imwrite('cache/niko/final_poly.png',cv2.cvtColor((np.clip(fac,0,1)*255).astype(np.uint8),cv2.COLOR_RGB2BGR))
print("triangles",nt)
ref=np.load('/home/user/Audios/refs/niko/mask.npy')
print({k:round(float(v),3) for k,v in silhouette_metrics(mask>0.5,ref).items() if not isinstance(v,(list,dict))})
print(flatness(out.astype(np.float32),mask>0.5,F))
