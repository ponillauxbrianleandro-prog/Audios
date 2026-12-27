import sys
S='/tmp/claude-0/s/554836258231/scratchpad'
sys.path.insert(0,'/home/user/Audios/kernel')
import numpy as np
from PIL import Image
from scipy import ndimage as ndi
from kernel_ai.character.replica import seer
u8=np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img1_pixel_vaquera.jpg').convert('RGB'))
sm=ndi.gaussian_filter(seer.to_lab100(u8),sigma=(0.7,0.7,0))
gx=np.zeros(sm.shape[:2]);gy=np.zeros(sm.shape[:2])
gx[:,:-1]=np.linalg.norm(np.diff(sm,axis=1),axis=2); gx[:,1:]=np.maximum(gx[:,1:],gx[:,:-1])
gy[:-1,:]=np.linalg.norm(np.diff(sm,axis=0),axis=2); gy[1:,:]=np.maximum(gy[1:,:],gy[:-1,:])
smooth=np.maximum(gx,gy)<seer.DE_STEP
lab,n=ndi.label(smooth); border=np.unique(np.concatenate([lab[0],lab[-1],lab[:,0],lab[:,-1]])); border=border[border>0]
bg0=np.isin(lab,border)
final=seer.background_mask(u8)
def v(m): return np.stack([(m*255).astype(np.uint8)]*3,-1)
Image.fromarray(np.concatenate([u8,v(smooth),v(bg0),v(final)],1)).resize((109*4*3,283*3),Image.NEAREST).save(S+'/bg_stages.png')
print('smooth frac',smooth.mean(),'bg0',bg0.mean(),'final',final.mean())
