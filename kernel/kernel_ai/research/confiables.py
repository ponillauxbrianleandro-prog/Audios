"""Las páginas en las que Kernel confía. Lo que no está acá no se abre: se rechaza ANTES de pedir nada (ni robots.txt ni DNS).

Cada sitio dice cómo se usa:
  · «api»    → Kernel puede consultarlo solo (su operador documenta el acceso programático o publica páginas de documentación);
  · «visor»  → redes y galerías de video o arte: sus condiciones no permiten rastrearlas, así que Kernel no les hace pedidos propios; se miran en el visor, con la persona.
La persona puede sumar sitios (`agregar`). La comparación es por dominio EXACTO o subdominio; un nombre parecido («yutube.com», «youtube.com.algo.net», letras de otro
alfabeto) no entra, y se avisa a quién parece imitar."""
from __future__ import annotations

import ipaddress
import urllib.parse
from pathlib import Path

from ..core import jsonio
from ..core.errors import UserError

ARCHIVO = "sitios_confiables.json"

SITIOS = {
    # dominio: (modo, categoría, qué es)
    "docs.godotengine.org": ("api", "documentación", "Documentación oficial de Godot"),
    "godotengine.org": ("api", "documentación", "Godot: sitio oficial y biblioteca de assets"),
    "docs.blender.org": ("api", "documentación", "Documentación oficial de Blender"),
    "blender.org": ("api", "documentación", "Blender: sitio oficial y estudio"),
    "developer.mozilla.org": ("api", "documentación", "MDN"),
    "learnopengl.com": ("api", "técnica", "Gráficos en tiempo real"),
    "thebookofshaders.com": ("api", "técnica", "Shaders"),
    "api.github.com": ("api", "código", "API oficial de GitHub"),
    "github.com": ("api", "código", "Repositorios de GitHub"),
    "raw.githubusercontent.com": ("api", "código", "Archivos de repositorios de GitHub"),
    "api.polyhaven.com": ("api", "materiales", "Poly Haven (CC0)"),
    "cdn.polyhaven.com": ("api", "materiales", "Poly Haven (CC0): imágenes"),
    "polyhaven.com": ("api", "materiales", "Poly Haven (CC0)"),
    "ambientcg.com": ("api", "materiales", "ambientCG (materiales CC0)"),
    "acg-media.struffelproductions.com": ("api", "materiales", "ambientCG: imágenes"),
    "opengameart.org": ("api", "recursos de juego", "Arte de juegos con licencia abierta"),
    "kenney.nl": ("api", "recursos de juego", "Kenney (CC0)"),
    "collectionapi.metmuseum.org": ("api", "museo", "Metropolitan Museum: API"),
    "images.metmuseum.org": ("api", "museo", "Metropolitan Museum: imágenes"),
    "metmuseum.org": ("api", "museo", "Metropolitan Museum"),
    "openaccess-api.clevelandart.org": ("api", "museo", "Cleveland Museum of Art: API"),
    "openaccess-cdn.clevelandart.org": ("api", "museo", "Cleveland Museum of Art: imágenes"),
    "clevelandart.org": ("api", "museo", "Cleveland Museum of Art"),
    "api.artic.edu": ("api", "museo", "Art Institute of Chicago: API"),
    "artic.edu": ("api", "museo", "Art Institute of Chicago"),
    "api.openverse.org": ("api", "imágenes abiertas", "Openverse"),
    "openverse.org": ("api", "imágenes abiertas", "Openverse"),
    "staticflickr.com": ("api", "imágenes abiertas", "Imágenes abiertas alojadas en Flickr"),
    "flickr.com": ("api", "imágenes abiertas", "Flickr"),
    "wikimedia.org": ("api", "enciclopedia", "Wikimedia y Commons"),
    "wikipedia.org": ("api", "enciclopedia", "Wikipedia"),
    "apis.roblox.com": ("api", "juegos", "Roblox: API pública"),
    "games.roblox.com": ("api", "juegos", "Roblox: API pública"),
    "thumbnails.roblox.com": ("api", "juegos", "Roblox: miniaturas"),
    "youtube.com": ("visor", "video", "YouTube"),
    "youtu.be": ("visor", "video", "YouTube (enlaces cortos)"),
    "vimeo.com": ("visor", "video", "Vimeo"),
    "tiktok.com": ("visor", "video", "TikTok"),
    "instagram.com": ("visor", "video", "Instagram"),
    "pinterest.com": ("visor", "referencias", "Pinterest"),
    "artstation.com": ("visor", "referencias", "ArtStation"),
    "behance.net": ("visor", "referencias", "Behance"),
    "sketchfab.com": ("visor", "referencias", "Sketchfab"),
    "gdcvault.com": ("visor", "video", "GDC Vault: charlas de desarrollo"),
    "80.lv": ("visor", "técnica", "80 Level: técnicas de arte de juegos"),
}


def _propios(home) -> dict:
    if not home:
        return {}
    try:
        d = jsonio.read_json(Path(home) / ARCHIVO)
        return d if isinstance(d, dict) else {}
    except Exception:                                   # noqa: BLE001 — sin archivo o roto: no hay sitios propios
        return {}


def sitios(home=None) -> dict:
    out = dict(SITIOS)
    for d, modo in _propios(home).items():
        out.setdefault(d, (modo if modo in ("api", "visor") else "visor", "agregado por vos", d))
    return out


def _distancia(a: str, b: str) -> int:
    prev = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        act = [i]
        for j, y in enumerate(b, 1):
            act.append(min(prev[j] + 1, act[-1] + 1, prev[j - 1] + (x != y)))
        prev = act
    return prev[-1]


def _imita(host: str, conocidos) -> str | None:
    partes = host.split(".")
    base = ".".join(partes[-2:])
    for d in conocidos:
        marca = d.split(".")[-2]
        if len(marca) < 5:
            continue
        if d in host or marca in partes[:-2] or _distancia(base, ".".join(d.split(".")[-2:])) in (1, 2):
            return d
    return None


def revisar(url: str, home=None) -> dict:
    """-> {"ok", "motivo", "sitio", "modo"}. No toca la red."""
    no = lambda motivo: {"ok": False, "motivo": motivo, "sitio": None, "modo": None}          # noqa: E731
    try:
        p = urllib.parse.urlsplit((url or "").strip())
        host, puerto = (p.hostname or "").rstrip("."), p.port
    except ValueError:
        return no("no es una dirección válida")
    if p.scheme != "https":
        return no("solo se abren direcciones https")
    if p.username or p.password or "\\" in url:
        return no("la dirección trae usuario o caracteres que sirven para disfrazar el destino")
    if puerto not in (None, 443):
        return no("puerto que no es el de https")
    if not host or not host.isascii() or any(x.startswith("xn--") for x in host.split(".")):
        return no("el nombre del sitio usa letras de otro alfabeto (se usa para imitar otras páginas)")
    try:
        ipaddress.ip_address(host)
        return no("una dirección numérica no es un sitio conocido")
    except ValueError:
        pass
    todos = sitios(home)
    partes = host.split(".")
    for i in range(len(partes) - 1):                     # del nombre más específico al dominio
        d = ".".join(partes[i:])
        if d in todos:
            modo, categoria, que = todos[d]
            return {"ok": True, "motivo": que, "sitio": d, "modo": modo, "categoria": categoria}
    imitado = _imita(host, todos)
    return no(f"{host} no está en la lista de sitios seguros" + (f" y parece imitar a {imitado}" if imitado else ""))


def exigir(url: str, home=None, *, automatico: bool = True) -> dict:
    r = revisar(url, home)
    if not r["ok"]:
        raise UserError(f"No se abre: {r['motivo']}.")
    if automatico and r["modo"] != "api":
        raise UserError(f"{r['sitio']} no permite consultas automáticas: se mira en el visor.")
    return r


def agregar(home, direccion: str, modo: str = "visor") -> str:
    """Suma un sitio elegido por la persona. -> el dominio guardado."""
    host = (urllib.parse.urlsplit(direccion if "://" in direccion else "https://" + direccion).hostname or "").lower().removeprefix("www.")
    if "." not in host or not host.isascii() or any(x.startswith("xn--") for x in host.split(".")):
        raise UserError("Ese no parece un nombre de sitio válido.")
    d = _propios(home)
    d[host] = modo if modo in ("api", "visor") else "visor"
    jsonio.write_json(Path(home) / ARCHIVO, d)
    return host
