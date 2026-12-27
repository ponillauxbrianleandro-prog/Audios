import sys
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from kernel_ai.character.replica import seer
S='/tmp/claude-0/s/554836258231/scratchpad'
u8=np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img3_pixel_soldado_logo.jpg').convert('RGB'))
bg=seer.background_mask(u8); fg=~bg
cell,(ox,oy)=6,(4,1)
lab=seer.to_lab100(u8)
H,W=fg.shape
gx0,gy0=-1,-1
gw=-(-(W-ox)//cell)-gx0; gh=-(-(H-oy)//cell)-gy0
P=np.zeros((gh,gw)); Pc=np.zeros((gh,gw)); F=np.zeros((gh,gw))
for j in range(gh):
    for i in range(gw):
        ya,yb=max(0,oy+(gy0+j)*cell),min(H,oy+(gy0+j+1)*cell); xa,xb=max(0,ox+(gx0+i)*cell),min(W,ox+(gx0+i+1)*cell)
        F[j,i]=fg[ya:yb,xa:xb].mean()
        blk=lab[ya:yb,xa:xb].reshape(-1,3); med=np.median(blk,0)
        P[j,i]=(np.linalg.norm(blk-med,axis=1)<5).mean()
        c=lab[ya+1:yb-1,xa+1:xb-1].reshape(-1,3) if yb-ya>3 and xb-xa>3 else blk
        Pc[j,i]=(np.linalg.norm(c-np.median(c,0),axis=1)<5).mean()
def up(m): return np.repeat(np.repeat((np.clip(m,0,1)*255).astype(np.uint8),6,0),6,1)
rows=[np.stack([up(F)]*3,-1),np.stack([up(P)]*3,-1),np.stack([up(Pc)]*3,-1)]
Image.fromarray(np.concatenate(rows,1)).save(S+'/purity.png')
