import sys
from PIL import Image
S='/tmp/claude-0/s/481512945320/scratchpad/refs'
a=Image.open(f'{S}/{sys.argv[1]}_cmp.png'); w=(a.width-8)//2
c=Image.new('RGB',(1400,700))
for k,x in enumerate((0,w+8)):
    c.paste(a.crop((x+330,0,x+510,180)).resize((700,700),Image.LANCZOS),(k*700,0))
c.save(S+'/cara.png')
