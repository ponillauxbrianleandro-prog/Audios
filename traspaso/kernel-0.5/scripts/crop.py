import sys
from PIL import Image
d='/tmp/claude-0/s/481512945320/scratchpad/refs/'
a=Image.open(d+'img2_realista_revolver.jpg').convert('RGB').crop((340,0,540,200)).resize((600,600),Image.LANCZOS)
b=Image.open(d+sys.argv[1]+'.png').convert('RGB').crop((340,0,540,200)).resize((600,600),Image.LANCZOS)
c=Image.new('RGB',(1208,600),'white');c.paste(a,(0,0));c.paste(b,(608,0));c.save(d+sys.argv[1]+'_cara.png')
