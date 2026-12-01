# MUNDO_CATALOGO — Liberty Quay (GTA-IV 2.5D por código)

Catálogo autogenerado por `python catalog.py`. Todo asset es **código paramétrico** en `assets/`; nada se pierde entre chats.
Para regenerar un asset: importa su módulo y llama a su función con los `params` listados (ver «Cómo usar»).

## Cómo usar en un chat nuevo

```python
from world.scene import Scene, render_frame
sc = Scene()                 # construye el mundo (≈2 s)
frame = render_frame(sc, t=3.2)   # numpy RGB listo (post incluido)
```

Assets sueltos: `assets.character.draw_character(cv, x, y_suelo, pose, params)`, `assets.vehicles.car(...)`, `assets.shops.shopfront(...)`, `assets.buildings.brick_building(...)`, `assets.props.tree/lamp_post/...`.

## Mundo (datos)

- Ancho del mundo: 4300px · línea de suelo y=742 · perspectiva k=0.2 · horizonte y=400

| Edificio | x | ancho | alto | paleta | tienda | seed |
|---|---|---|---|---|---|---|
| deli | 0 | 560 | 760 | red_brick | 24H DELI & GROCERY | 11 |
| sneakers | 800 | 660 | 840 | brownstone | KICKS & CO. | 12 |
| electronics | 1500 | 700 | 720 | yellow_brick | LIBERTY ELECTRONICS | 13 |
| boutique | 2520 | 620 | 880 | teal_brick | URBAN THREADS | 14 |
| pawn | 3180 | 660 | 700 | mustard | GOLD & PAWN | 15 |
| barber | 3960 | 420 | 800 | grey_stone | BROKER BARBERS | 16 |

Farolas x=[420, 1500, 2640, 3700] · árboles=[(300, 8), (2060, 9), (2480, 10), (3420, 11)] · hidrantes=[660, 2200, 3560]

## Assets

### hero_nico  _( personaje )_

Héroe: bomber robusta, franela, jeans, botas, cadena, lentes, jopo teñido (rig 2.5D 3D→2D).

![hero_nico](out/catalog/hero_nico.png)

Parámetros:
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

### car_sedan  _( vehículo )_

sedan: ruedas giratorias, faros, luces de freno, bocina visual.

![car_sedan](out/catalog/car_sedan.png)

Parámetros:
```json
{
 "kind": "sedan",
 "color": "#8aa4b8",
 "scale": 0.9
}
```

### car_taxi  _( vehículo )_

taxi: ruedas giratorias, faros, luces de freno, bocina visual.

![car_taxi](out/catalog/car_taxi.png)

Parámetros:
```json
{
 "kind": "taxi",
 "color": "#f2c21a",
 "scale": 0.9
}
```

### car_suv  _( vehículo )_

suv: ruedas giratorias, faros, luces de freno, bocina visual.

![car_suv](out/catalog/car_suv.png)

Parámetros:
```json
{
 "kind": "suv",
 "color": "#3a4250",
 "scale": 0.9
}
```

### car_van  _( vehículo )_

van: ruedas giratorias, faros, luces de freno, bocina visual.

![car_van](out/catalog/car_van.png)

Parámetros:
```json
{
 "kind": "van",
 "color": "#d8d0c0",
 "scale": 0.9
}
```

### shop_sneakers  _( tienda )_

Planta baja 'KICKS & CO.' con productos, toldo y neón.

![shop_sneakers](out/catalog/shop_sneakers.png)

Parámetros:
```json
{
 "name": "KICKS & CO.",
 "neon": "#ff3d8b",
 "awning": [
  "#d4402e",
  "#f2e6c8"
 ],
 "wall": "#2a2236"
}
```

### shop_electronics  _( tienda )_

Planta baja 'LIBERTY ELECTRONICS' con productos, toldo y neón.

![shop_electronics](out/catalog/shop_electronics.png)

Parámetros:
```json
{
 "name": "LIBERTY ELECTRONICS",
 "neon": "#2ee6d6",
 "awning": [
  "#1f5fae",
  "#e8eef2"
 ],
 "wall": "#1d2a38"
}
```

### shop_boutique  _( tienda )_

Planta baja 'URBAN THREADS' con productos, toldo y neón.

![shop_boutique](out/catalog/shop_boutique.png)

Parámetros:
```json
{
 "name": "URBAN THREADS",
 "neon": "#ffd23d",
 "awning": [
  "#1a1a22",
  "#c9a74a"
 ],
 "wall": "#2e2024"
}
```

### shop_deli  _( tienda )_

Planta baja '24H DELI & GROCERY' con productos, toldo y neón.

![shop_deli](out/catalog/shop_deli.png)

Parámetros:
```json
{
 "name": "24H DELI & GROCERY",
 "neon": "#ff9a2e",
 "awning": [
  "#2f8a4a",
  "#f2e6c8"
 ],
 "wall": "#2a2a1e"
}
```

### shop_pawn  _( tienda )_

Planta baja 'GOLD & PAWN' con productos, toldo y neón.

![shop_pawn](out/catalog/shop_pawn.png)

Parámetros:
```json
{
 "name": "GOLD & PAWN",
 "neon": "#ffd23d",
 "awning": [
  "#8a2a2a",
  "#e8d9a8"
 ],
 "wall": "#2a1e1a"
}
```

### shop_barber  _( tienda )_

Planta baja 'BROKER BARBERS' con productos, toldo y neón.

![shop_barber](out/catalog/shop_barber.png)

Parámetros:
```json
{
 "name": "BROKER BARBERS",
 "neon": "#4aa8ff",
 "awning": [
  "#b8283a",
  "#f0f0f0"
 ],
 "wall": "#1e2430"
}
```

### building_brownstone  _( edificio )_

Fachada de brownstone con ventanas, cornisa, escalera de incendio.

![building_brownstone](out/catalog/building_brownstone.png)

Parámetros:
```json
{
 "base": "#8a5a48",
 "trim": "#c9b49a",
 "dark": "#4a2e2a"
}
```

### building_red_brick  _( edificio )_

Fachada de red_brick con ventanas, cornisa, escalera de incendio.

![building_red_brick](out/catalog/building_red_brick.png)

Parámetros:
```json
{
 "base": "#9a4a3a",
 "trim": "#d6c7a8",
 "dark": "#4d2420"
}
```

### building_yellow_brick  _( edificio )_

Fachada de yellow_brick con ventanas, cornisa, escalera de incendio.

![building_yellow_brick](out/catalog/building_yellow_brick.png)

Parámetros:
```json
{
 "base": "#b99a58",
 "trim": "#e6d9b0",
 "dark": "#5a4524"
}
```

### building_grey_stone  _( edificio )_

Fachada de grey_stone con ventanas, cornisa, escalera de incendio.

![building_grey_stone](out/catalog/building_grey_stone.png)

Parámetros:
```json
{
 "base": "#7f868c",
 "trim": "#cfd3d2",
 "dark": "#383f48"
}
```

### building_teal_brick  _( edificio )_

Fachada de teal_brick con ventanas, cornisa, escalera de incendio.

![building_teal_brick](out/catalog/building_teal_brick.png)

Parámetros:
```json
{
 "base": "#4f7d80",
 "trim": "#c8d3c4",
 "dark": "#223f45"
}
```

### building_concrete  _( edificio )_

Fachada de concrete con ventanas, cornisa, escalera de incendio.

![building_concrete](out/catalog/building_concrete.png)

Parámetros:
```json
{
 "base": "#8f8c86",
 "trim": "#cfc9bd",
 "dark": "#43403d"
}
```

### building_mustard  _( edificio )_

Fachada de mustard con ventanas, cornisa, escalera de incendio.

![building_mustard](out/catalog/building_mustard.png)

Parámetros:
```json
{
 "base": "#b8883a",
 "trim": "#e8dcb4",
 "dark": "#59401a"
}
```

### tower_far  _( skyline )_

Rascacielos de fondo con ventanas encendidas y coronas.

![tower_far](out/catalog/tower_far.png)

Parámetros:
```json
{
 "lit": 0.35
}
```

### tree_plane  _( naturaleza )_

Plátano urbano con follaje que se mece (viento simplex).

![tree_plane](out/catalog/tree_plane.png)

Parámetros:
```json
{
 "h": 760,
 "season": "green"
}
```

### lamp_post  _( mobiliario )_

Farola de globo estilo GTA IV con halo y cono de luz.

![lamp_post](out/catalog/lamp_post.png)

Parámetros:
```json
{
 "h": 560
}
```

### hydrant_trash_mail  _( mobiliario )_

Hidrante, cesto desbordado, buzón.

![hydrant_trash_mail](out/catalog/hydrant_trash_mail.png)

Parámetros:
```json
{}
```

### fx_litter_pigeon  _( fx )_

Basura al viento (papel, bolsa, vaso, hojas) y palomas.

![fx_litter_pigeon](out/catalog/fx_litter_pigeon.png)

Parámetros:
```json
{}
```

## Guion de animación (hero_timeline)

| t0 | t1 | acción | datos |
|---|---|---|---|
| 0.0 | 2.0 | walk | {'x1': 1010.0} |
| 2.0 | 2.5 | turn | {'to': 76.0, 'frm': 0.0} |
| 2.5 | 4.1 | look | {'face': 76.0, 'who': 0} |
| 4.1 | 4.6 | turn | {'to': 0.0, 'frm': 76.0} |
| 4.6 | 7.6 | walk | {'x1': 1745.0} |
| 7.6 | 8.1 | turn | {'to': 76.0, 'frm': 0.0} |
| 8.1 | 9.2 | look | {'face': 76.0, 'who': 1} |
| 9.2 | 9.7 | turn | {'to': 0.0, 'frm': 76.0} |
| 9.7 | 10.1 | walk | {'x1': 1860.0} |

## Peatones y tráfico

- Peatón x0=2100.0 v=-52.0 escala=0.6 jacket=#2a6f86
- Peatón x0=1250.0 v=40.0 escala=0.58 jacket=#a83a4a
- Peatón x0=2950.0 v=-44.0 escala=0.6 jacket=#d8a82a
- Peatón x0=1650.0 v=28.0 escala=0.56 jacket=#5a7a4a
- Auto taxi #f2c21a carril=near x0=1500.0 bocina=[(5.35, 5.85), (6.15, 6.45)]
- Auto suv #3a4250 carril=far x0=2400.0 bocina=[]
- Auto sedan #8aa4b8 carril=near x0=380.0 bocina=[]
- Auto van #d8d0c0 carril=far x0=700.0 bocina=[(3.0, 3.35)]
- Auto taxi #f2c21a carril=near x0=3100.0 bocina=[(7.9, 8.4)]
