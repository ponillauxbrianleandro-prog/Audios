import sys,numpy as np
from PIL import Image, ImageDraw
u8=np.asarray(Image.open('/home/user/Audios/kernel/tests/fixtures/refs_usuario/img2_realista_revolver.jpg').convert('RGB'))
def grid(name,x0,y0,x1,y1,k=5,step=10,poly=None):
    c=Image.fromarray(u8[y0:y1,x0:x1]).resize(((x1-x0)*k,(y1-y0)*k),Image.LANCZOS).convert('RGB')
    d=ImageDraw.Draw(c)
    for x in range((x0//step+1)*step,x1,step):
        d.line([( (x-x0)*k,0),((x-x0)*k,c.height)],fill=(255,255,0) if x%50==0 else (90,90,0),width=1)
        if x%20==0: d.text(((x-x0)*k+2,2),str(x),fill=(255,255,255))
    for y in range((y0//step+1)*step,y1,step):
        d.line([(0,(y-y0)*k),(c.width,(y-y0)*k)],fill=(255,255,0) if y%50==0 else (90,90,0),width=1)
        if y%20==0: d.text((2,(y-y0)*k+2),str(y),fill=(255,255,255))
    if poly:
        for P in poly:
            d.line([((x-x0)*k,(y-y0)*k) for x,y in P+[P[0]]],fill=(255,0,255),width=1)
    c.save('/tmp/claude-0/s/554836258231/scratchpad/g_%s.png'%name)
if __name__=='__main__':
    a=sys.argv; grid(a[1],*map(int,a[2:6]),k=int(a[6]) if len(a)>6 else 5,step=5)
