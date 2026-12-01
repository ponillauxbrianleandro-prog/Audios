#!/usr/bin/env python3
"""catalog.py -- Recorre el REGISTRY + datos del mundo y genera world_catalog.json y MUNDO_CATALOGO.md
(+ miniaturas en out/catalog/). Ejecutar tras cambiar assets o el LAYOUT."""
import sys, os, json, inspect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from PIL import Image
from engine.core import *
import assets.character, assets.buildings, assets.shops, assets.props, assets.vehicles, assets.fx
from world import street
from anim import controller as ctl
from assets import buildings, shops, props, vehicles, fx

HERE = os.path.dirname(os.path.abspath(__file__))
CAT = os.path.join(HERE, "out", "catalog")
os.makedirs(CAT, exist_ok=True)

def thumb(name, w, h, fn, bg=(0.6, 0.72, 0.74)):
    s, c = new_surface(w, h, scale=1.0)
    c.clear(skia.Color4f(*bg, 1))
    fn(c)
    Image.fromarray(surf_to_np(s)).save(os.path.join(CAT, name + ".png"))
    return f"out/catalog/{name}.png"

def items():
    L = []
    def add(name, kind, doc, params, fn, w=400, h=420):
        L.append(dict(name=name, kind=kind, doc=doc, params=params, preview=thumb(name, w, h, fn)))
    add("hero_nico", "personaje", "Héroe: bomber robusta, franela, jeans, botas, cadena, lentes, jopo teñido (rig 2.5D 3D→2D).",
        assets.character.CHAR_PARAMS, lambda c: assets.character.draw_character(c, 200, 380, dict(yaw=0, phase=0.7, amp=1, lean=5), rig=_rig()))
    for k in vehicles.KINDS:
        col_ = dict(taxi="#f2c21a", sedan="#8aa4b8", suv="#3a4250", van="#d8d0c0")[k]
        add(f"car_{k}", "vehículo", f"{k}: ruedas giratorias, faros, luces de freno, bocina visual.",
            dict(kind=k, color=col_, scale=0.9), lambda c, k=k, col_=col_: vehicles.car(c, 220, 330, k, col_, 0.8, 1, 0.3, True, 0.6), 460, 400)
    for k in shops.SHOPS:
        add(f"shop_{k}", "tienda", f"Planta baja '{shops.SHOPS[k]['name']}' con productos, toldo y neón.", shops.SHOPS[k],
            lambda c, k=k: (c.scale(0.6, 0.6), shops.shopfront(c, 0, 320, 700, k, 3)), 440, 340)
    for pal in buildings.PALETTES:
        add(f"building_{pal}", "edificio", f"Fachada de {pal} con ventanas, cornisa, escalera de incendio.", buildings.PALETTES[pal],
            lambda c, pal=pal: (c.scale(0.4, 0.4), buildings.brick_building(c, 20, 1000, 700, 960, pal, 7, roof_tank=True)), 300, 420)
    add("tower_far", "skyline", "Rascacielos de fondo con ventanas encendidas y coronas.", dict(lit=0.35),
        lambda c: buildings.tower(c, 60, 400, 180, 340, 3, crown="spire"), 300, 420)
    add("tree_plane", "naturaleza", "Plátano urbano con follaje que se mece (viento simplex).", dict(h=760, season="green"),
        lambda c: (c.scale(0.5, 0.5), props.tree(c, 280, 800, 760, 0.0, 3)), 560, 420)
    add("lamp_post", "mobiliario", "Farola de globo estilo GTA IV con halo y cono de luz.", dict(h=560),
        lambda c: props.lamp_post(c, 120, 400, 380, True, 0.0, 0.8), 300, 420, )
    add("hydrant_trash_mail", "mobiliario", "Hidrante, cesto desbordado, buzón.", {},
        lambda c: (props.hydrant(c, 70, 300, 1.4), props.trash_can(c, 190, 300, 1.4, 3), props.mailbox(c, 310, 300, 1.4)), 420, 340)
    add("fx_litter_pigeon", "fx", "Basura al viento (papel, bolsa, vaso, hojas) y palomas.", {},
        lambda c: (fx.Litter(12, 3, (50, 350)).draw(c, 1.0), fx.pigeon(c, 150, 200, 0.3, 1), fx.pigeon_fly(c, 250, 120, 0.2)), 420, 260)
    return L

def _rig():
    r = assets.character.Rig(); r.k = 0.9 * r.p["height"] / 420.0; return r

def main():
    cat = dict(version="1.0", resolution=[DW, DH],
               world=dict(width=street.WORLD_W, base_y=street.BASE_Y, perspective_k=street.PERSP_K, horizon_y=street.HORIZON_Y,
                          layout=street.LAYOUT, lamps=street.LAMPS, trees=street.TREES, hydrants=street.HYDRANTS,
                          trash=street.TRASH, mailbox=street.MAILBOX, newsboxes=street.NEWS, bollards=street.BOLLARDS, bench=street.BENCH),
               hero_params=assets.character.CHAR_PARAMS,
               hero_timeline=[dict(t0=a, t1=b, kind=k, **{kk: vv for kk, vv in p.items()}) for a, b, k, p in ctl.SEG],
               npcs=[dict(x0=n["x0"], v=n["v"], y=n["y"], scale=n["scale"], params=n["params"]) for n in ctl.NPCS],
               cars=[dict(kind=c["kind"], color=c["color"], lane=c["lane"], x0=c["x0"], scale=c["scale"], honk=c["honk"], face=c["face"]) for c in ctl.CARS],
               shops={k: v for k, v in shops.SHOPS.items()},
               registry=[dict(name=v["name"], kind=v["kind"], tags=v["tags"], module=v["module"], params=v["params"]) for v in REGISTRY.values()],
               items=items())
    json.dump(cat, open(os.path.join(HERE, "world_catalog.json"), "w"), indent=1, ensure_ascii=False, default=str)
    md = ["# MUNDO_CATALOGO — Liberty Quay (GTA-IV 2.5D por código)", "",
          "Catálogo autogenerado por `python catalog.py`. Todo asset es **código paramétrico** en `assets/`; nada se pierde entre chats.",
          "Para regenerar un asset: importa su módulo y llama a su función con los `params` listados (ver «Cómo usar»).", "",
          "## Cómo usar en un chat nuevo", "",
          "```python", "from world.scene import Scene, render_frame", "sc = Scene()                 # construye el mundo (≈2 s)",
          "frame = render_frame(sc, t=3.2)   # numpy RGB listo (post incluido)", "```", "",
          "Assets sueltos: `assets.character.draw_character(cv, x, y_suelo, pose, params)`, `assets.vehicles.car(...)`, "
          "`assets.shops.shopfront(...)`, `assets.buildings.brick_building(...)`, `assets.props.tree/lamp_post/...`.", "",
          "## Mundo (datos)", "", f"- Ancho del mundo: {street.WORLD_W}px · línea de suelo y={street.BASE_Y} · perspectiva k={street.PERSP_K} · horizonte y={street.HORIZON_Y}",
          "", "| Edificio | x | ancho | alto | paleta | tienda | seed |", "|---|---|---|---|---|---|---|"]
    for L in street.LAYOUT:
        md.append(f"| {L['shop']} | {L['x']} | {L['w']} | {L['h']} | {L['pal']} | {shops.SHOPS[L['shop']]['name']} | {L['seed']} |")
    md += ["", f"Farolas x={street.LAMPS} · árboles={street.TREES} · hidrantes={street.HYDRANTS}", "", "## Assets", ""]
    for it in cat["items"]:
        md += [f"### {it['name']}  _( {it['kind']} )_", "", it["doc"], "", f"![{it['name']}]({it['preview']})", "",
               "Parámetros:", "```json", json.dumps(it["params"], ensure_ascii=False, indent=1, default=str), "```", ""]
    md += ["## Guion de animación (hero_timeline)", "", "| t0 | t1 | acción | datos |", "|---|---|---|---|"]
    for a, b, k, p in ctl.SEG:
        md.append(f"| {a} | {b} | {k} | {p} |")
    md += ["", "## Peatones y tráfico", ""]
    for n in ctl.NPCS:
        md.append(f"- Peatón x0={n['x0']} v={n['v']} escala={n['scale']} jacket={n['params']['jacket']}")
    for c in ctl.CARS:
        md.append(f"- Auto {c['kind']} {c['color']} carril={c['lane']} x0={c['x0']} bocina={c['honk']}")
    open(os.path.join(HERE, "MUNDO_CATALOGO.md"), "w").write("\n".join(md) + "\n")
    print("catalog OK:", len(cat["items"]), "items")

if __name__ == "__main__":
    main()
