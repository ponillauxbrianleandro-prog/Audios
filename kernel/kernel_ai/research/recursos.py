"""Recursos libres (CC0) de Poly Haven para el mundo del juego: texturas de suelo, cielos y modelos de plantas y rocas.

Se bajan solo cuando hacen falta, quedan en `~/.kernel/recursos/` con un manifiesto (dirección, licencia, huella SHA-256) y sirven para todos los juegos.
Sin red no se inventa nada: se informa qué falta y el juego usa lo propio."""
from __future__ import annotations

import hashlib
from pathlib import Path

from ..core import jsonio, paths
from .http import FetchError, Polite

API = "https://api.polyhaven.com/files/"
LICENCIA = "CC0 1.0 (Poly Haven, https://polyhaven.com/license)"
MAX_ARCHIVO = 48 * 1024 * 1024

# papel en el mundo -> recurso de Poly Haven
CIELOS = {"dia": "kloofendal_48d_partly_cloudy_puresky", "tarde": "qwantani_late_afternoon_puresky", "nublado": "kloofendal_overcast_puresky"}
SUELOS = {"pasto": "leafy_grass", "bosque": "forest_ground_04", "arena": "coast_sand_rocks_02", "roca": "gray_rocks"}
MODELOS = {"pino": "fir_sapling", "roca": "boulder_01", "piedras": "rock_moss_set_01", "helecho": "fern_02",
           "mata": "shrub_02", "flor": "flower_ursinia", "diente": "dandelion_01", "pasto": "grass_medium_02", "tocon": "tree_stump_01"}
HOSTS = ("api.polyhaven.com", "dl.polyhaven.org")


def carpeta() -> Path:
    d = paths.home() / "recursos"
    d.mkdir(parents=True, exist_ok=True)
    return d


def manifiesto() -> dict:
    p = carpeta() / "manifiesto.json"
    return jsonio.read_json(p) if p.is_file() else {}


def _anotar(clave: str, datos: dict) -> None:
    m = manifiesto()
    m[clave] = datos
    jsonio.write_json(carpeta() / "manifiesto.json", m)


def _cliente() -> Polite:
    return Polite(min_delay=0.4, timeout=120.0, max_bytes=MAX_ARCHIVO)


def _bajar(cli: Polite, url: str, destino: Path) -> None:
    if destino.is_file():
        return
    if not url.startswith("https://dl.polyhaven.org/"):
        raise FetchError("untrusted", f"dirección fuera de Poly Haven: {url}")
    r = cli.get(url)
    destino.parent.mkdir(parents=True, exist_ok=True)
    tmp = destino.with_name(destino.name + ".parte")
    tmp.write_bytes(r.body)
    tmp.replace(destino)
    _anotar(destino.relative_to(carpeta()).as_posix(), {"url": url, "licencia": LICENCIA, "sha256": hashlib.sha256(r.body).hexdigest(), "bytes": len(r.body)})


def _seguro(base: Path, relativo: str) -> Path:
    p = (base / relativo).resolve()
    if base.resolve() not in p.parents:
        raise FetchError("untrusted", f"ruta rara en el recurso: {relativo}")
    return p


def modelo(papel: str, *, cli: Polite | None = None) -> Path:
    """El glTF (1k) del modelo de ese papel, con sus texturas y la máscara de hojas si la tiene. -> ruta del .gltf"""
    nombre = MODELOS[papel]
    base = carpeta() / "modelos" / nombre
    listo = base / "listo.json"
    if listo.is_file():
        return base / jsonio.read_json(listo)["gltf"]
    cli = cli or _cliente()
    d = cli.get(API + nombre).json()
    g = d["gltf"]["1k"]["gltf"]
    principal = base / Path(g["url"]).name
    _bajar(cli, g["url"], principal)
    for rel, v in g.get("include", {}).items():
        _bajar(cli, v["url"], _seguro(base, rel))
    for mapa, v in d.items():                                        # las hojas traen su recorte aparte
        if mapa.lower().endswith("alpha") and "1k" in v:
            fmt = v["1k"].get("png") or v["1k"].get("jpg")
            _bajar(cli, fmt["url"], base / "textures" / f"{mapa}.{fmt['url'].rsplit('.', 1)[-1]}")
    jsonio.write_json(listo, {"gltf": principal.name})
    return principal


def suelo(papel: str, *, cli: Polite | None = None) -> dict:
    """{"color", "normal", "rugosidad"} -> rutas jpg (1k)."""
    nombre = SUELOS[papel]
    base = carpeta() / "suelos" / nombre
    out = {k: base / f"{k}.jpg" for k in ("color", "normal", "rugosidad")}
    if all(p.is_file() for p in out.values()):
        return out
    cli = cli or _cliente()
    d = cli.get(API + nombre).json()
    for k, mapa in (("color", "Diffuse"), ("normal", "nor_gl"), ("rugosidad", "Rough")):
        _bajar(cli, d[mapa]["1k"]["jpg"]["url"], out[k])
    return out


def cielo(papel: str, *, cli: Polite | None = None) -> Path:
    nombre = CIELOS[papel]
    destino = carpeta() / "cielos" / f"{nombre}.hdr"
    if destino.is_file():
        return destino
    cli = cli or _cliente()
    d = cli.get(API + nombre).json()
    _bajar(cli, d["hdri"]["2k"]["hdr"]["url"], destino)
    return destino


def mundo(cielo_papel: str = "dia", *, progress=None) -> dict:
    """Todo lo que pide un mundo. -> {"modelos": {...}, "suelos": {...}, "cielo": ruta | None, "faltan": {nombre: motivo}}"""
    P = progress or (lambda *_: None)
    cli = _cliente()
    out = {"modelos": {}, "suelos": {}, "cielo": None, "faltan": {}}
    pedidos = [("modelos", k, lambda k=k: modelo(k, cli=cli)) for k in MODELOS] + [("suelos", k, lambda k=k: suelo(k, cli=cli)) for k in SUELOS]
    pedidos.append(("cielo", cielo_papel, lambda: cielo(cielo_papel, cli=cli)))
    for i, (clase, k, traer) in enumerate(pedidos):
        P(i / len(pedidos), f"Recursos libres: {k}…")
        try:
            r = traer()
        except (FetchError, KeyError, ValueError, OSError) as e:
            out["faltan"][f"{clase}/{k}"] = str(e)
            continue
        if clase == "cielo":
            out["cielo"] = r
        else:
            out[clase][k] = r
    return out
