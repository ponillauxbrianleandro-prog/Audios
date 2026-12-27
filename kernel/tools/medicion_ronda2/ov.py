import sys,numpy as np
from PIL import Image
from scipy import ndimage as ndi
u8=np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg').convert('RGB'))
def ov(mask,name,x0,y0,x1,y1,k=5):
    c=np.kron(u8[y0:y1,x0:x1],np.ones((k,k,1),np.uint8))
    m=np.kron(mask[y0:y1,x0:x1],np.ones((k,k),bool))
    e=m&~ndi.binary_erosion(m,border_value=1)
    c[e]=(255,0,255)
    Image.fromarray(c).save('/tmp/claude-0/s/554836258231/scratchpad/o_%s.png'%name)
if __name__=='__main__':
    m=np.load(sys.argv[1]); a=sys.argv; ov(m,a[2],*map(int,a[3:7]))
