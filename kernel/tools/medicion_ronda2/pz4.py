import sys
sys.path.insert(0,'/home/user/Audios/kernel')
from kernel_ai.character.replica import extras
from collections import Counter
m=extras._cargar('/home/user/Audios/demo/replica/img2_realista.replica.json.gz')
print(Counter((s['t'],s['st'],s['l']) for s in m['strokes']))
print([s for s in m['strokes'] if s['t']=='brush'][:2]); print([s for s in m['strokes'] if s['t']=='poly'])
print(m['palette'][:3], m['layers'], [ (p['name'],len(p.get('region',[]))) for p in m['parts']])
