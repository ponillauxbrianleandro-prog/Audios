"""El entrenamiento por divisiones.

«personaje»: aprende a crear el personaje con todo lo que lleva (rasgos y prendas por separado).
«estilo»: los cinco pasos, viendo cada vez menos la referencia; si falla vuelve al paso donde nació el error. Con el paso a ciegas aprobado entrega
tres resultados: la reconstrucción, el mismo personaje en poses muy distintas con otra luz y una animación corta.

Todo lo hecho queda en la memoria técnica, que se puede consultar."""
from __future__ import annotations

import time
from pathlib import Path

from ..core import paths
from ..core.errors import UserError
from ..core.jsonio import read_json, write_json
from . import escalera, niveles

DIVISIONES = {"personaje": "Aprender a hacer el personaje, con todo lo que lleva", "estilo": "Aprender el estilo completo, en cinco pasos"}
POSES_DISTINTAS = (("brazos_arriba", "atardecer"), ("corriendo", "noche"), ("agachado", "contraluz"))
MOVIMIENTOS = ("saludar", "caminar")


# ------------------------------------------------------------------------------------------------ memoria técnica
def _ruta_memoria() -> Path:
    return paths.sub("cerebro") / "memoria_tecnica.json"


def memoria() -> list:
    p = _ruta_memoria()
    return read_json(p) if p.is_file() else []


def recordar(entrada: dict) -> None:
    m = [x for x in memoria() if not (x.get("corrida") == entrada.get("corrida") and x.get("division") == entrada.get("division"))]
    write_json(_ruta_memoria(), (m + [entrada])[-500:])


def buscar(texto: str = "") -> list:
    """Entradas cuya ficha menciona todas las palabras pedidas (vacío = todas, las más nuevas primero)."""
    import json
    palabras = [p for p in texto.lower().split() if p]
    return [x for x in reversed(memoria()) if all(p in json.dumps(x, ensure_ascii=False).lower() for p in palabras)]


def _ficha_tecnica(carpeta: Path, estado: dict) -> dict:
    """Qué se hizo, error por error: lo que permite repetirlo y explicarlo."""
    pasos = [{"vuelta": h["vuelta"], "paso": h.get("nombre"), "nivel": h["nivel"], "parecido_pct": h.get("parecido_pct"), "verde": h.get("verde"),
              "miradas": h.get("miradas"), "error": h.get("errores"), "segundos": h.get("segundos")} for h in estado.get("historia", [])]
    ficha = {"pasos": pasos, "cuaderno": estado.get("cuaderno"), "aprendido": estado.get("aprendido"), "etapas": estado.get("etapas")}
    cu = carpeta / "entrega" / "cuaderno.json"
    if cu.is_file():
        d = read_json(cu)
        ficha["paleta"] = d.get("paleta", [])[:40]
        ficha["partes"] = [p.get("es") or p.get("nombre") for p in d.get("partes", [])]
        ficha["luz"] = d.get("luz")
        ficha["reglas"] = d.get("reglas", [])[:60]
        ficha["instrucciones"] = len(d.get("notas", []))
    return ficha


# ------------------------------------------------------------------------------------------------ resultados
def _modelar(carpeta: Path, avisar) -> None:
    from ..pro3d import blender
    from .tresde import modelar
    if not (carpeta / "3d" / "escena" / "escena.json").exists():
        avisar("armando el volumen del personaje para poder posarlo")
        modelar.modelar(carpeta, variantes=("3d2d", "3d") if blender.find() else ("3d2d",), aviso=avisar)


def _otras_poses(carpeta: Path, poses, avisar) -> dict:
    from . import prueba2
    out = []
    for pose, luz in poses:
        avisar(f"resultado 2: {pose} con luz de {luz}")
        try:
            r = prueba2.prueba2(carpeta, pose=pose, luz=luz, dimensiones=("3d2d", "3d"), aviso=avisar)
        except (UserError, ValueError, OSError) as e:
            out.append({"pose": pose, "luz": luz, "ok": False, "falta": str(e)})
            continue
        out.append({"pose": pose, "luz": luz, "ok": r["ok"], "puertas": r["puertas"],
                    "imagenes": {k: Path(v).relative_to(carpeta).as_posix() for k, v in r["imagenes"].items() if isinstance(v, str)}})
    return {"ok": bool(out) and all(x["ok"] for x in out), "poses": out}


def _animacion(carpeta: Path, segundos: float, movimientos, avisar) -> dict:
    from . import prueba3
    avisar("resultado 3: animación corta")
    try:
        r = prueba3.prueba3(carpeta, variantes=("3d2d",), movimientos=movimientos, segundos=segundos, aviso=avisar)
    except (UserError, ValueError, OSError) as e:
        return {"ok": False, "falta": str(e)}
    clips = (r.get("animacion") or {}).get("clips") or {}
    return {"ok": bool(r["ok"]), "clips": {k: {"ok": v.get("ok"), "omitido": v.get("omitido")} for k, v in clips.items()}}


# ------------------------------------------------------------------------------------------------ entrenar
def entrenar(referencia, division: str = "estilo", *, carpeta=None, texto: str = "", idioma: str = "es", buscar_red: bool = True, ojos: bool = True,
             poses=POSES_DISTINTAS, movimientos=MOVIMIENTOS, segundos: float = 2.0, aviso=None, cerebro=None) -> dict:
    if division not in DIVISIONES:
        raise UserError(f"división desconocida: {division}. Hay: {', '.join(DIVISIONES)}")
    avisar = aviso or (lambda *_: None)
    t0 = time.time()
    e = escalera.Escalera(referencia, carpeta=carpeta, texto=texto, idioma=idioma, buscar=buscar_red, ojos=ojos, aviso=avisar, cerebro=cerebro,
                          pasos=niveles.PASOS_CINCO)
    estado = e.correr()
    run = e.carpeta
    out = {"division": division, "corrida": run.name, "estado": estado["estado"], "nivel": estado["nivel"], "motivo": estado.get("motivo"),
           "pasos": list(niveles.PASOS_CINCO), "nombres_de_pasos": list(niveles.NOMBRE_PASO), "resultados": {}}
    ultimo = next((h for h in reversed(estado.get("historia", []))), {})
    out["parecido_pct"] = ultimo.get("parecido_pct")
    ficha = _ficha_tecnica(run, estado)
    if estado["estado"] == "aprobado":
        out["resultados"]["1_reconstruccion"] = {"ok": True, "imagen": estado.get("entrega"), "parecido_pct": out["parecido_pct"]}
        try:
            _modelar(run, avisar)
        except (UserError, ValueError, OSError) as x:
            out["resultados"]["2_poses_y_luz"] = {"ok": False, "falta": f"no pude armar el volumen: {x}"}
        else:
            if division == "personaje":
                from . import hoja
                try:
                    h = hoja.hoja(run)
                    ficha["personaje"] = {"proporciones": h["proporciones"], "piezas": [{"es": p["es"], "clase": p["clase"], "color": p["color"]} for p in h["piezas"]]}
                    out["resultados"]["hoja"] = {"ok": True, "imagen": "hoja/hoja.png", "piezas": len(h["piezas"])}
                except (UserError, ValueError, OSError) as x:
                    out["resultados"]["hoja"] = {"ok": False, "falta": str(x)}
            out["resultados"]["2_poses_y_luz"] = _otras_poses(run, poses, avisar)
        # la animación (lo caro) solo cuando los dos primeros resultados pasaron
        if out["resultados"]["2_poses_y_luz"]["ok"]:
            out["resultados"]["3_animacion"] = _animacion(run, segundos, movimientos, avisar)
        else:
            out["resultados"]["3_animacion"] = {"ok": False, "falta": "no se hace hasta que las poses con otra luz pasen"}
    out["segundos"] = round(time.time() - t0, 1)
    write_json(run / "division.json", out)
    recordar({"cuando": time.strftime("%Y-%m-%d %H:%M"), "corrida": run.name, "division": division, "estado": estado["estado"], "texto": texto[:500],
              "parecido_pct": out["parecido_pct"], "resultados": out["resultados"], "ficha": ficha})
    return out


__all__ = ["DIVISIONES", "POSES_DISTINTAS", "buscar", "entrenar", "memoria", "recordar"]
