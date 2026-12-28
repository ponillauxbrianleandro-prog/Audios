import json
from PIL import Image, ImageDraw
S='/tmp/claude-0/s/481512945320/scratchpad'
h=json.load(open(S+'/entreno4/curva.json'))['historia']
W,H=900,420; im=Image.new('RGB',(W,H),'white'); d=ImageDraw.Draw(im)
xs=[r[1] for r in h]; ys=[r[2] for r in h]; x1=max(xs); lo,hi=min(ys)-0.5,max(ys)+0.5
X=lambda x:60+(W-80)*x/x1; Y=lambda y:20+(H-70)*(hi-y)/(hi-lo)
for k in range(5):
    y=lo+(hi-lo)*k/4; d.line([(60,Y(y)),(W-20,Y(y))],fill=(220,220,220)); d.text((8,Y(y)-6),f'{y:.1f}',fill='black')
for k in range(5):
    x=x1*k/4; d.text((X(x)-10,H-42),f'{int(x)}',fill='black')
d.line([(X(r[1]),Y(r[2])) for r in h],fill=(30,90,200),width=2)
prev=None
for r in h:
    if r[3]!=prev: d.line([(X(r[1]),20),(X(r[1]),H-50)],fill=(200,120,0)); d.text((X(r[1])+3,22+14*(len(str(prev))%3)),r[3],fill=(160,90,0)); prev=r[3]
d.text((60,H-22),'consultas a la referencia (ronda 3) · eje vertical: error del jurado (menos es mejor)',fill='black')
im.save('/home/user/Audios/demo/escena/curva.png')
