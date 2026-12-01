#!/usr/bin/env python3
"""blender/catalog3d.py -- genera MUNDO_CATALOGO.md y world_catalog.json (v2, mundo 3D) a partir de world_catalog_3d.json + código."""
import sys, os, json
HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, HERE)
from assets.character import CHAR_PARAMS
from blender import make_film as mf
from blender.city import SHOPS, PALS, CAR_SPECS, KINDS
from anim import controller as ctl
W = json.load(open(os.path.join(HERE, 'world_catalog_3d.json')))
cat = dict(version='2.0', engine='bpy 5.3 Cycles CPU + compositor pictórico',
           coords='+X marcha, +Y tiendas, +Z arriba; metros', hero_params=CHAR_PARAMS,
           hero_timeline=[dict(t0=a, t1=b, kind=k, **p) for a, b, k, p in ctl.SEG], hero_y=mf.HERO_Y,
           shops=SHOPS, palettes=PALS, cars_specs=CAR_SPECS,
           traffic=[dict(kind=c['kind'], y=c['y'], x0=c['x0'], face=c['face'], honk=c['honk']) for c in mf.CARS],
           npcs=[dict(x0=n['x0'], y=n['y'], v=n['v'], params=n['params']) for n in mf.NPCS], world=W)
json.dump(cat, open(os.path.join(HERE, 'world_catalog.json'), 'w'), indent=1, default=str, ensure_ascii=False)
md = ['# MUNDO_CATALOGO v2 — Liberty Quay 3D (Blender)', '',
      'Autogenerado por `python blender/catalog3d.py` tras un render. Todo es **código determinista** (seeds fijas); nada se pierde entre chats.',
      'Ejes: +X marcha · +Y tiendas · +Z arriba (metros). Calle: acera tiendas y∈[-1.2,4] · calzada y∈[-10.8,-1.2] · fachadas opuestas y=-14.', '',
      '## Cómo reconstruir', '', '```python', 'from blender.make_film import Film', 'f = Film((960,540), spp=14)   # construye ciudad + héroe + NPC + autos + FX', 'f.render(3.0, "/tmp/frames", 90)', '```', '',
      '## Héroe (blender/hero.py)', '', 'Esqueleto FK (assets/character.py::Rig) → grafos Skin+Subsurf (chaqueta, jeans) + cabeza esculpida por código + jopo degradé + lentes + cadena + botas.', '',
      '```json', json.dumps(CHAR_PARAMS, indent=1), '```', '', '### Guion (10 s)', '', '| t0 | t1 | acción | datos |', '|---|---|---|---|']
for a, b, k, p in ctl.SEG: md.append(f'| {a} | {b} | {k} | {p} |')
md += ['', '## Tiendas (blender/city.py::SHOPS)', '', '| tipo | nombre | neón | toldo |', '|---|---|---|---|']
for k, v in SHOPS.items(): md.append(f"| {k} | {v['name']} | {v['neon']} | {v['aw']} |")
md += ['', '## Edificios izquierda (fachadas con tienda)', '', '| x0 | ancho | alto | paleta | tienda | seed |', '|---|---|---|---|---|---|']
for b in W['buildings_left'][:60]: md.append(f"| {b['x0']:.1f} | {b['w']} | {b['h']} | {b['pal']} | {b['kind']} | {b['seed']} |")
md += ['', f"Edificios opuestos: {len(W['buildings_right'])} · farolas: {len(W['lamps'])} · árboles: {len(W['trees'])}", '', '## Vehículos', '']
for k, v in CAR_SPECS.items(): md.append(f'- **{k}**: {v}')
md += ['', '### Tráfico', ''] + [f"- {c['kind']} y={c['y']} x0={c['x0']} cara={c['face']} bocina={c['honk']}" for c in mf.CARS]
md += ['', '## Peatones', ''] + [f"- x0={n['x0']} y={n['y']} v={n['v']} jacket={n['params']['jacket']}" for n in mf.NPCS]
md += ['', '## Props / FX', '', 'farolas de globo con luz puntual, árboles (troncos + racimos de hojas), hidrantes, cestos desbordados, buzón, bolardos, semáforo, polvo (70 motas), papeles al viento (14), skyline de 90 torres con ventanas encendidas, puente elevado.', '',
       '## Miniaturas', '', '![still](out/v2_tests/still_a.png)', '']
open(os.path.join(HERE, 'MUNDO_CATALOGO.md'), 'w').write('\n'.join(md) + '\n')
print('catalog v2 OK')
