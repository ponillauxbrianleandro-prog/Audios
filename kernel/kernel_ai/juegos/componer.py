"""Arma un juego de plataformas con mecánicas: parte del proyecto de Godot de siempre (menú, guardado, táctil, sonido, arte pintado) y le pone los niveles con tramos."""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from ..game import art as A
from ..game import godot_project as GP
from ..game import levels as L
from ..game.spec import GameSpec
from . import arte, faro, recetas
from .tramos import MECANICAS, T, Tramos

AQUI = Path(__file__).resolve().parent / "godot"
BASE_SPEC = dict(tiles=400, max_gap=2.6, rounds=1, walkers=0, flyers=0, spikes=0, chains=0, tint="meadow", step=1.0)
TINTES = ("meadow", "caves", "peaks", "isles")


def nivel(seed: int, index: int, segmentos: list[str], *, nombre: str, prueba: str = "", activas: list[str] | None = None, valores: dict | None = None) -> dict:
    """Un nivel con estos segmentos en orden (ids de mecánica, o walker, flyer, gap, spikes, chain)."""
    b = Tramos(seed, index, {**BASE_SPEC, "tint": TINTES[index % 4]})
    r = b.r
    for e in recetas.EFECTOS:
        if e in segmentos:
            v = (valores or {}).get(e) or (recetas.sabida(e) or {}).get("valor")
            if v is None:
                raise recetas.NoAprendida(f"«{MECANICAS[e][0]}» todavía no está aprendida")
            b.valores[e] = v
    b.flat(7)
    largo = 0.0
    for kind in segmentos:
        if kind in MECANICAS:
            getattr(b, kind)()
        elif kind == "gap":
            b.flat(3)
            b.gap(float(r.uniform(1.6, 2.4)))
        elif kind == "walker":
            b.walker(int(r.integers(8, 11)))
        elif kind == "flyer":
            b.flyer(int(r.integers(9, 12)))
        elif kind == "spikes":
            b.spikes_on(int(r.integers(1, 3)))
        elif kind == "chain":
            b.flat(3)
            b.chain(2, 2.4)
        else:
            raise ValueError(f"segmento desconocido: {kind!r}")
        if b.x - largo > 24 * T:
            b.flat(4)
            b.checkpoints.append({"x": round(b.x - 2.5 * T, 1), "y": b.y})
            largo = b.x
    b.flat(6)
    goal = {"x": round(b.x - 3 * T, 1), "y": b.y}
    b.flat(3, motes=False)
    b.decorate()
    ground = []
    for q in sorted(b.runs, key=lambda q: q["x0"]):
        bottom = max(L.BOTTOM, q["y"] + 3 * T)
        ground.append({"x": round(q["x0"], 1), "y": round(q["y"], 1), "w": round(q["x1"] - q["x0"], 1), "h": round(bottom - q["y"], 1)})
    width = b.runs[-1]["x1"]
    agua = [m for m in b.mech if m["type"] == "nadar"]
    for a in agua:                                          # el fondo del lago: sin la mecánica se cae hasta acá y cuenta como caída
        a["h"] = round(b.ymax + L.KILL_BELOW + T - a["y"], 1)
    activas = activas if activas is not None else [s for s in segmentos if s in MECANICAS]
    mech = b.mech + [{"type": a} for a in activas if a in ("doble_salto", "impulso", "planear") and not any(m["type"] == a for m in b.mech)]
    lvl = {"index": index + 1, "seed": seed, "name": nombre, "tint": TINTES[index % 4], "width": round(width, 1), "height": float(L.BOTTOM),
           "spawn": [round(b.runs[0]["x0"] + 2 * T, 1), b.runs[0]["y"]], "kill_y": round(b.ymax + L.KILL_BELOW, 1), "ground": ground, "platforms": b.platforms,
           "spikes": b.spikes, "motes": [m for m in b.motes if m[0] < width], "gems": b.gems, "hearts": b.hearts, "enemies": b.enemies, "checkpoints": b.checkpoints,
           "goal": goal, "decor": b.decor, "marks": sorted(b.marks, key=lambda m: m["x"]), "solids": b.solids, "mech": mech, "prueba": prueba,
           "time_limit": int(round((width / L.PHYS["run_speed"]) * 2.0 + 30))}
    lvl["stats"] = {"motes": len(lvl["motes"]), "gems": len(lvl["gems"]), "hearts": len(lvl["hearts"]), "walkers": sum(e["kind"] == "walker" for e in b.enemies),
                    "flyers": sum(e["kind"] == "flyer" for e in b.enemies), "spikes": len(b.spikes), "platforms": len(b.platforms), "checkpoints": len(b.checkpoints), "tiles": int(width // T)}
    return lvl


def escribir(spec: GameSpec, niveles: list[dict], out_dir, *, cap=None, quick: bool = False, progress=None, art_from=None, mundo: str = "") -> dict:
    """Escribe el proyecto de Godot completo con estos niveles. `mundo`: id de un mundo original (arte, paleta y música propios) o "" (arte general)."""
    out = Path(out_dir)
    cap = cap or (faro.capsula() if mundo == faro.ID else A.default_capsule(spec.palette_entries() or None, name=spec.style_name or "Kernel"))
    rep = GP.export_project(spec, cap, out, quick=quick, progress=progress, art_from=art_from)
    for f in (out / "data").glob("level_*.json"):
        f.unlink()
    for i, lv in enumerate(niveles, 1):
        GP._write_json(out / "data" / f"level_{i}.json", lv)
    cfg = json.loads((out / "data" / "game.json").read_text(encoding="utf-8"))
    usadas = sorted({m["type"] for lv in niveles for m in lv["mech"]})
    cfg.update(levels=len(niveles), zones=[lv["name"] for lv in niveles], mechanics=usadas, actions=[MECANICAS[m][3] for m in usadas if MECANICAS[m][3]])
    GP._write_json(out / "data" / "game.json", cfg, indent=1)
    GP._write_json(out / "tests" / "golden.json", GP._golden(niveles))
    (out / "scripts" / "mech").mkdir(exist_ok=True)
    for gd in AQUI.glob("*.gd"):
        shutil.copyfile(gd, out / "scripts" / "mech" / gd.name)
    if mundo == faro.ID:
        faro.vestir(out, seed=spec.seed, quick=quick)
    arte.pintar(cap, out, seed=spec.seed, quick=quick, pincel=faro.pintar if mundo == faro.ID else None)
    (out / "DESIGN.md").write_text("\n".join([f"# {spec.name}", "", "## Mecánicas", *[f"- {MECANICAS[m][0]}" for m in usadas], "", "## Niveles",
                                              *[f"{i}. {lv['name']} — {', '.join(sorted({m['type'] for m in lv['mech']})) or 'sin mecánicas nuevas'}" for i, lv in enumerate(niveles, 1)], ""]),
                                   encoding="utf-8")
    return {**rep, "levels": len(niveles), "mechanics": usadas}
