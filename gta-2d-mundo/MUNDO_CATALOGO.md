# MUNDO_CATALOGO v2 — Liberty Quay 3D (Blender)

Autogenerado por `python blender/catalog3d.py` tras un render. Todo es **código determinista** (seeds fijas); nada se pierde entre chats.
Ejes: +X marcha · +Y tiendas · +Z arriba (metros). Calle: acera tiendas y∈[-1.2,4] · calzada y∈[-10.8,-1.2] · fachadas opuestas y=-14.

## Cómo reconstruir

```python
from blender.make_film import Film
f = Film((960,540), spp=14)   # construye ciudad + héroe + NPC + autos + FX
f.render(3.0, "/tmp/frames", 90)
```

## Héroe (blender/hero.py)

Esqueleto FK (assets/character.py::Rig) → grafos Skin+Subsurf (chaqueta, jeans) + cabeza esculpida por código + jopo degradé + lentes + cadena + botas.

```json
{
 "height": 420,
 "skin": "#d9a37a",
 "jacket": "#8c7a2c",
 "jacket_lining": "#d9622b",
 "jacket_rib": "#4a4632",
 "jacket_stripe": "#efe6c8",
 "shirt": "#b83a35",
 "shirt2": "#20475a",
 "jeans": "#2b4777",
 "jeans_wear": "#5f86b8",
 "boots": "#b06a30",
 "boot_sole": "#e8dcc0",
 "hair_root": "#e8c36a",
 "hair_tip": "#ff3d8b",
 "hair_side": "#2b2320",
 "chain": "#f2c94c",
 "glasses_frame": "#14121a",
 "lens_a": "#2a6f86",
 "lens_b": "#0b1e2c",
 "quiff": 1.35,
 "glasses": true,
 "chain_on": true,
 "hair_style": "pompadour",
 "pitch": 11.0
}
```

### Guion (10 s)

| t0 | t1 | acción | datos |
|---|---|---|---|
| 0.0 | 2.0 | walk | {'x1': 1010.0} |
| 2.0 | 2.5 | turn | {'to': 76.0, 'frm': 0.0} |
| 2.5 | 4.1 | look | {'face': 76.0, 'who': 0} |
| 4.1 | 4.6 | turn | {'to': 0.0, 'frm': 76.0} |
| 4.6 | 7.6 | walk | {'x1': 1940.0} |
| 7.6 | 8.1 | turn | {'to': 76.0, 'frm': 0.0} |
| 8.1 | 9.2 | look | {'face': 76.0, 'who': 1} |
| 9.2 | 9.7 | turn | {'to': 0.0, 'frm': 76.0} |
| 9.7 | 10.1 | walk | {'x1': 2030.0} |

## Tiendas (blender/city.py::SHOPS)

| tipo | nombre | neón | toldo |
|---|---|---|---|
| deli | 24H DELI & GROCERY | #ff9a2e | ('#3a6a46', '#d8d0b8') |
| sneakers | KICKS & CO. | #ff3d8b | ('#a8402e', '#d8d0b8') |
| electronics | LIBERTY ELECTRONICS | #2ee6d6 | ('#2c4f7e', '#d8dde0') |
| boutique | URBAN THREADS | #ffd23d | ('#1a1a22', '#c9a74a') |
| pawn | GOLD & PAWN | #ffd23d | ('#6e2a2a', '#d8cba0') |
| barber | BROKER BARBERS | #4aa8ff | ('#8e2a38', '#dcdcdc') |

## Edificios izquierda (fachadas con tienda)

| x0 | ancho | alto | paleta | tienda | seed |
|---|---|---|---|---|---|
| 0.0 | 4.0 | 22 | red | sneakers | 100 |
| 4.0 | 4.0 | 26 | teal | electronics | 101 |
| 8.0 | 4.0 | 16 | cream | boutique | 102 |
| 12.0 | 4.0 | 22 | yellow | barber | 103 |
| 16.0 | 4.6 | 16 | mustard | deli | 104 |
| 20.6 | 6.0 | 16 | brown | sneakers | 105 |
| 26.6 | 6.0 | 16 | grey | electronics | 106 |
| 32.6 | 4.0 | 19 | red | boutique | 107 |
| 36.6 | 4.0 | 30 | teal | pawn | 108 |
| 40.6 | 4.0 | 19 | cream | barber | 109 |
| 44.6 | 4.6 | 22 | yellow | deli | 110 |
| 49.2 | 4.0 | 30 | mustard | sneakers | 111 |
| 53.2 | 4.6 | 16 | brown | electronics | 112 |
| 57.8 | 4.6 | 22 | grey | boutique | 113 |
| 62.4 | 4.0 | 30 | red | pawn | 114 |
| 66.4 | 4.6 | 26 | teal | barber | 115 |
| 71.0 | 6.0 | 22 | cream | deli | 116 |
| 77.0 | 6.0 | 22 | yellow | sneakers | 117 |
| 83.0 | 4.6 | 19 | mustard | electronics | 118 |
| 87.6 | 5.2 | 30 | brown | boutique | 119 |
| 92.8 | 5.2 | 26 | grey | pawn | 120 |
| 98.0 | 4.0 | 16 | red | barber | 121 |
| 102.0 | 4.6 | 22 | teal | deli | 122 |
| 106.6 | 6.0 | 26 | cream | sneakers | 123 |
| 112.6 | 4.0 | 30 | yellow | electronics | 124 |
| 116.6 | 5.2 | 22 | mustard | boutique | 125 |
| 121.8 | 6.0 | 30 | brown | pawn | 126 |
| 127.8 | 4.0 | 16 | grey | barber | 127 |
| 131.8 | 6.0 | 16 | red | deli | 128 |
| 137.8 | 5.2 | 30 | teal | sneakers | 129 |
| 143.0 | 6.0 | 22 | cream | electronics | 130 |
| 149.0 | 5.2 | 16 | yellow | boutique | 131 |
| -4.6 | 4.6 | 16 | yellow | deli | 300 |
| -9.8 | 5.2 | 16 | red | pawn | 301 |
| -14.4 | 4.6 | 16 | mustard | barber | 302 |
| -18.4 | 4.0 | 20 | teal | deli | 303 |
| -22.4 | 4.0 | 24 | brown | sneakers | 304 |
| -26.4 | 4.0 | 20 | cream | electronics | 305 |
| -31.0 | 4.6 | 20 | grey | boutique | 306 |

Edificios opuestos: 21 · farolas: 24 · árboles: 8

## Vehículos

- **taxi**: {'L': 4.7, 'W': 1.85, 'H': 1.45, 'color': '#f2c21a', 'cab': (0.1, 0.55)}
- **sedan**: {'L': 4.6, 'W': 1.8, 'H': 1.42, 'color': '#7a94a8', 'cab': (0.1, 0.55)}
- **suv**: {'L': 4.9, 'W': 2.0, 'H': 1.8, 'color': '#2a2f38', 'cab': (0.0, 0.75)}
- **van**: {'L': 5.4, 'W': 2.0, 'H': 2.2, 'color': '#d8d0c0', 'cab': (0.25, 0.4)}

### Tráfico

- taxi y=-3.0 x0=15.0 cara=1 bocina=[(5.35, 5.85), (6.15, 6.45)]
- suv y=-8.3 x0=48.0 cara=-1 bocina=[]
- van y=-3.1 x0=28.0 cara=1 bocina=[(3.0, 3.35)]
- sedan y=-8.4 x0=30.0 cara=-1 bocina=[]
- taxi y=-3.2 x0=-6.0 cara=1 bocina=[(7.9, 8.4)]

## Peatones

- x0=9.5 y=3.0 v=-0.5 jacket=#2a6f86
- x0=-6.0 y=3.3 v=0.55 jacket=#a83a4a
- x0=15.0 y=3.4 v=-0.45 jacket=#d8a82a
- x0=3.0 y=-0.4 v=0.6 jacket=#5a7a4a

## Props / FX

farolas de globo con luz puntual, árboles (troncos + racimos de hojas), hidrantes, cestos desbordados, buzón, bolardos, semáforo, polvo (70 motas), papeles al viento (14), skyline de 90 torres con ventanas encendidas, puente elevado.

## Miniaturas

![still](out/v2_tests/still_a.png)

