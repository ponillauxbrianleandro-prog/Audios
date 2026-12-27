"""Perfiles separados y con versiones: ESTILO, PERSONAJE, PRENDA (ropa y equipo) y ESCENARIO. Se aprenden por separado y se combinan.

Cada dato dice de dónde salió: «observado» (se ve en una referencia), «aprendido» (entrenado contra una referencia) o «inferido» (no se ve: lo completó Kernel).
Una versión guardada no se pisa nunca; guardar de nuevo crea la siguiente. Las imágenes de la web no son material de entrenamiento salvo que la persona lo diga."""
from __future__ import annotations

import copy
import hashlib
import re
import time
from pathlib import Path

from . import jsonio
from .errors import UserError

FORMATO, VERSION_FORMATO = "kernel-perfil", 1
EVIDENCIAS = ("observado", "aprendido", "inferido")
ORIGENES = ("usuario", "propia", "web")

_PIEL = ("piel", "labio", "ceja", "rubor", "esclera", "iris", "pestana", "pelo", "pelo_luz", "pelo_sombra")
_ROPA = ("vestido", "costura", "cuello", "oro", "piedra", "acero", "acero_oscuro", "cacha")
_LUGAR = ("pared", "junta", "azulejo", "moldura", "marco", "espejo", "loza", "canilla")

# qué admite cada tipo (un atributo fuera de su tipo es una mezcla de estilo/personaje/escenario: se rechaza)
ATRIBUTOS = {
    "estilo": {"luz", "grado", "paleta", "pincelada", "contorno"},
    "personaje": {"rasgos", "linea_del_pelo", "volumen_pelo", "raya_x", "peinado", "proporciones"} | {f"material.{k}" for k in _PIEL},
    "prenda": {"falda", "costuras", "prendedor", "revolver", "linterna", "piezas"} | {f"material.{k}" for k in _ROPA},
    "escenario": {"pared_z", "azulejos", "espejo", "lavabo", "grieta", "pintura_pared"} | {f"material.{k}" for k in _LUGAR},
}
TIPOS = tuple(ATRIBUTOS)
# lo que es de la TOMA (cámara, pose, gesto): no pertenece a ningún perfil
TOMA = {"size", "camara", "giro_inicial_rad", "pose_inicial", "puntos", "manos_juntas", "expresion", "mirada", "muestras", "escala", "orbita_grados", "nota", "imagen", "guardar_glb", "guardar_blend", "sin_render", "densidad_pelo", "puntos_cara", "pelo_obs"}


def huella(ruta) -> str:
    return hashlib.sha256(Path(ruta).read_bytes()).hexdigest()


def referencia(ruta, *, origen: str = "usuario", licencia: str = "propia", entrenable: bool | None = None) -> dict:
    return {"sha256": huella(ruta), "nombre": Path(ruta).name, "origen": origen, "licencia": licencia, "entrenable": origen != "web" if entrenable is None else bool(entrenable)}


def validar(p: dict) -> dict:
    def mal(msg):
        raise UserError(f"Perfil inválido: {msg}")

    if not isinstance(p, dict) or p.get("schema") != FORMATO:
        mal("no es un perfil de Kernel")
    if p.get("schema_version") != VERSION_FORMATO:
        mal(f"formato {p.get('schema_version')!r}: este Kernel entiende el {VERSION_FORMATO}")
    tipo = p.get("tipo")
    if tipo not in ATRIBUTOS:
        mal(f"tipo desconocido {tipo!r}")
    if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", str(p.get("id", ""))):
        mal("identificador no admitido")
    refs = p.get("referencias")
    if not isinstance(refs, list):
        mal("faltan las referencias (puede ser una lista vacía)")
    huellas = set()
    for r in refs:
        if r.get("origen") not in ORIGENES or not re.fullmatch(r"[0-9a-f]{64}", str(r.get("sha256", ""))) or not r.get("licencia"):
            mal("referencia sin origen, huella o licencia")
        huellas.add(r["sha256"])
    for k, a in (p.get("atributos") or {}).items():
        if k not in ATRIBUTOS[tipo]:
            mal(f"«{k}» no es de un perfil de {tipo}")
        if not isinstance(a, dict) or "valor" not in a or a.get("evidencia") not in EVIDENCIAS:
            mal(f"«{k}» necesita valor y evidencia {EVIDENCIAS}")
        if a["evidencia"] != "inferido" and a.get("fuente") not in huellas:
            mal(f"«{k}» dice «{a['evidencia']}» pero no apunta a ninguna de sus referencias")
    return p


def nuevo(tipo: str, pid: str, nombre: str, referencias: list | None = None, atributos: dict | None = None) -> dict:
    return validar({"schema": FORMATO, "schema_version": VERSION_FORMATO, "tipo": tipo, "id": pid, "nombre": nombre, "referencias": referencias or [], "atributos": atributos or {}})


def _carpeta(home: Path, tipo: str, pid: str) -> Path:
    if tipo not in ATRIBUTOS or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", pid):
        raise UserError("Perfil inexistente.")
    return Path(home) / "profiles" / tipo / pid


def versiones(home, tipo: str, pid: str) -> list[int]:
    return sorted(int(f.stem[1:]) for f in _carpeta(home, tipo, pid).glob("v*.json") if f.stem[1:].isdigit())


def guardar(home, perfil: dict) -> dict:
    p = validar(copy.deepcopy(perfil))
    d = _carpeta(home, p["tipo"], p["id"])
    d.mkdir(parents=True, exist_ok=True)
    p["version"] = (versiones(home, p["tipo"], p["id"]) or [0])[-1] + 1
    p["guardado"] = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    jsonio.write_json(d / f"v{p['version']}.json", p)
    return p


def leer(home, tipo: str, pid: str, version: int | None = None) -> dict:
    vs = versiones(home, tipo, pid)
    if not vs or (version is not None and version not in vs):
        raise UserError("Perfil inexistente.")
    return validar(jsonio.read_json(_carpeta(home, tipo, pid) / f"v{version or vs[-1]}.json"))


def listar(home) -> list[dict]:
    out = []
    for tipo in TIPOS:
        for d in sorted((Path(home) / "profiles" / tipo).glob("*")):
            vs = versiones(home, tipo, d.name) if d.is_dir() else []
            if vs:
                p = leer(home, tipo, d.name)
                out.append({"tipo": tipo, "id": d.name, "nombre": p["nombre"], "version": vs[-1], "versiones": len(vs), "atributos": len(p["atributos"])})
    return out


# ------------------------------------------------------------------ escena 3D <-> perfiles
def _claves(escena: dict):
    for k, v in escena.items():
        if k == "material_observado":              # ancla del entrenador (se deriva de «material»): no pasa a ningún perfil
            continue
        if k == "material":
            for m, color in v.items():
                yield f"material.{m}", color
        else:
            yield k, v


def separar(escena: dict, pid: str, nombre: str, referencias: list, *, aprendido: tuple = ("luz", "grado")) -> dict:
    """Escena entrenada -> {tipo: perfil, «toma»: dict}. Falla si hay un dato que no sabe dónde poner (nada se pierde en silencio)."""
    fuente = referencias[0]["sha256"] if referencias else None
    atributos = {t: {} for t in TIPOS}
    toma = {}
    for k, v in _claves(escena):
        if k in TOMA:
            toma[k] = copy.deepcopy(v)
            continue
        tipo = next((t for t in TIPOS if k in ATRIBUTOS[t]), None)
        if tipo is None:
            raise UserError(f"No sé a qué perfil pertenece «{k}».")
        ev = "inferido" if fuente is None else ("aprendido" if k in aprendido else "observado")
        atributos[tipo][k] = {"valor": copy.deepcopy(v), "evidencia": ev, **({"fuente": fuente} if fuente and ev != "inferido" else {})}
    out = {t: nuevo(t, pid, nombre, referencias, atributos[t]) for t in TIPOS}
    out["toma"] = toma
    return out


def componer(toma: dict, *perfiles: dict) -> dict:
    """Toma + un perfil de cada tipo que haga falta -> escena. Cada perfil solo puede aportar lo de su tipo."""
    escena = copy.deepcopy(toma)
    vistos = set()
    for p in perfiles:
        validar(p)
        if p["tipo"] in vistos:
            raise UserError(f"Hay dos perfiles de {p['tipo']}.")
        vistos.add(p["tipo"])
        for k, a in p["atributos"].items():
            if k.startswith("material."):
                escena.setdefault("material", {})[k.split(".", 1)[1]] = copy.deepcopy(a["valor"])
            else:
                escena[k] = copy.deepcopy(a["valor"])
    return escena
