import sys, time, numpy as np, cv2, json, os
sys.path.insert(0,'/home/user/Audios')
src=open('/home/user/Audios/cache/niko/final.py').read()
pre=src.split("t=time.time()\nSh=build_head")[0]          # imports, camera, Field setup
exec(pre)
from engine.compare import StageLedger, side_by_side, overlay
ref=np.load('/home/user/Audios/refs/niko/mask.npy')
led_path='cache/niko/ledger.json'
if os.path.exists(led_path): os.remove(led_path)
led=StageLedger(led_path,ref,restyle=True)
clay=Palette()
for i in range(15): clay.add(name=f"c{i}",base=(0.62,0.6,0.58),spec=0.05,spec_pow=12,micro=0.0)
Lc=Lighting(key_dir=(-0.6,-0.45,0.65))
WHITELIST1=("cranium","occiput","midface","lowerface","neck","chest","belly","shoulder","upperarm","forearm","trapjacket")
def render_clay(F):
    r=shade(F,clay,Lc); img=tonemap_painterly(r["rgb"],F.mask,exposure=1.3,painterly=0.6)
    a=F.mask[...,None].astype(np.float32); return (img*a+0.86*(1-a)).astype(np.float32)
def build(accept):
    F=Field(H,W,cam); F.accept=accept
    Sh=build_head(F,HeadParams(eye_size=1.18,expression=dict(brow_down=0.5,mouth_corner=0.3,squint=0.2)),pose=(0.10,0.10,-0.05),origin=(-1.4,0,0)); BD.build_body(F); return F
sheet=[];labels=[]
F1=build(lambda s: s.mode=="add" and s.name.startswith(WHITELIST1)); im=render_clay(F1)
r=led.record("S1-block-in",F1.mask,im,"big masses only: skull, jaw, neck, chest, belly, shoulders, arms"); print(r["metrics"]["iou"],r["ok"],r["issues"]); sheet.append(im); labels.append("S1 block-in "+str(r["metrics"]["iou"]))
F2=build(lambda s: s.mode=="add"); im=render_clay(F2)
r=led.record("S2-construction",F2.mask,im,"all additive volumes: face masses, collar, cuffs, hands, fingers"); print(r["metrics"]["iou"],r["ok"],r["issues"]); sheet.append(im); labels.append("S2 construct "+str(r["metrics"]["iou"]))
F3=build(None); im=render_clay(F3)
r=led.record("S3-anatomy",F3.mask,im,"+ relief: brow, cheeks, nose, lips, folds, creases, carves"); print(r["metrics"]["iou"],r["ok"],r["issues"]); sheet.append(im); labels.append("S3 anatomy "+str(r["metrics"]["iou"]))
final=cv2.cvtColor(cv2.imread('cache/niko/final_smooth.png'),cv2.COLOR_BGR2RGB)/255.0
fm=np.load('cache/niko/final_mask.npy')
r=led.record("S4-surface",fm,final,"+ hair, brows, stubble strands, skin/leather/wool materials"); print(r["metrics"]["iou"],r["ok"],r["issues"]); sheet.append(final); labels.append("S4-S5 surface+light "+str(r["metrics"]["iou"]))
poly=cv2.cvtColor(cv2.imread('cache/niko/final_poly.png'),cv2.COLOR_BGR2RGB)/255.0
r=led.record("S6-polish",fm,poly,"polygonal (GTA IV) facet variant"); print(r["metrics"]["iou"],r["ok"],r["issues"]); sheet.append(poly); labels.append("S6 poly variant")
refimg=cv2.cvtColor(cv2.imread('refs/niko/niko_full.jpg'),cv2.COLOR_BGR2RGB)[33:562,488:876]/255.0
side_by_side([refimg]+sheet,["reference (study only)"]+labels,'cache/niko/sheet_stages.png',h=520)
overlay(fm,ref,'cache/niko/overlay_final.png')
