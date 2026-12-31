"""La prueba de cada mecánica en Godot real: su tramo se pasa con ella y no se pasa sin ella."""
from __future__ import annotations

import json
import re
from pathlib import Path

from ..game import godot
from ..game import godot_project as GP
from ..game.spec import GameSpec
from .componer import escribir, nivel
from .recetas import EFECTOS
from .tramos import MECANICAS


def proyecto_de_prueba(carpeta, ids=None, *, seed: int = 7, quick: bool = True, art_from=None) -> Path:
    ids = list(ids or [m for m in MECANICAS if m not in EFECTOS])          # las que se aprenden se ensayan en recetas.aprender
    niveles = [nivel(seed, i, [m], nombre=m, prueba=m) for i, m in enumerate(ids)]
    escribir(GameSpec(name="Prueba de mecánicas", platform="godot-pc", seed=seed), niveles, carpeta, quick=quick, art_from=art_from)
    return Path(carpeta)


def probar(carpeta, *, timeout: int = 900) -> dict:
    exe = godot.find()
    if not exe:
        return {"probado": False, "motivo": "no hay Godot 4 (KERNEL_GODOT)"}
    pd, env = Path(carpeta), GP._engine_env()
    imp = GP._run([exe, "--headless", "--path", str(pd), "--import"], pd, 600, env)
    errores = [l for l in (imp["out"] + imp["err"]).splitlines() if "SCRIPT ERROR" in l or "Parse Error" in l]
    r = GP._run([exe, "--headless", "--fixed-fps", "60", "--path", str(pd), "--", "--mechtest"], pd, timeout, env)
    m = re.search(r"KGAME_MECH (\{.*\})", r["out"])
    rep = json.loads(m.group(1)) if m else {"ok": False, "mechanics": {}}
    errores += [l for l in (r["out"] + r["err"]).splitlines() if "SCRIPT ERROR" in l]
    return {"probado": True, "ok": bool(rep["ok"]) and not errores, "mecanicas": rep["mechanics"], "ensayos": rep.get("ensayos", []), "errores": errores[:12], "cola": "" if m else (r["out"] + r["err"])[-1500:]}
