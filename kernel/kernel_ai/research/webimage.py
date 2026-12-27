"""Traer UNA imagen desde un enlace que una persona pegó o arrastró desde su navegador, para usarla como referencia.

Diferencias con `http.py` (que habla con APIs fijas de museos y respeta robots.txt): acá el enlace lo eligió una persona y se hace UN pedido por imagen, como
haría el navegador; por eso no se consulta robots.txt (es una convención para rastreadores). Todo lo demás se mantiene igual de estricto, y las pruebas lo verifican:
  · solo http y https, sin `usuario:clave@` en la dirección; `file:`, `ftp:`, `javascript:` y compañía se rechazan (los `data:` los resuelve la interfaz, sin red);
  · NUNCA hosts internos: localhost, redes privadas, link-local (169.254.x.x, donde viven los metadatos de la nube), CGNAT, multicast… Se mira la dirección escrita
    Y a lo que resuelve el nombre, en el pedido inicial y en CADA redirección (un sitio público no puede mandarte a 192.168.0.1). Límite conocido: la dirección
    no se «clava» al conectar, así que un servidor DNS malicioso que cambie de respuesta entre la revisión y la conexión no queda cubierto (KNOWN_ISSUES.md);
  · el tope de bytes se aplica MIENTRAS se baja (no después), con tope de redirecciones y un tiempo total máximo (un servidor que gotea datos no retiene el hilo);
  · sin cookies ni credenciales; User-Agent genérico de Kernel (nunca datos de la persona);
  · si el enlace es una PÁGINA (text/html) se busca su imagen principal declarada (og:image / twitter:image) y se pide con las mismas reglas (una sola vez);
  · lo bajado solo se interpreta como imagen en memoria (vision/imageio.py: tope de píxeles; nada se ejecuta ni se guarda hasta ser una imagen válida).
`allow_private=True` existe SOLO para probar contra un servidor local; ni la API ni la línea de comandos ni MCP lo exponen."""
from __future__ import annotations

import http.client
import ipaddress
import re
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from html import unescape
from pathlib import PurePosixPath

from .http import UA

MAX_URL = 2048
MAX_REDIRECTS = 5
MAX_HTML = 1024 * 1024
TIMEOUT = 20.0                 # por operación de red
DEADLINE = 60.0                # en total por imagen


class LinkError(Exception):
    """kind: url | scheme | internal_host | forbidden | not_found | rate_limited | http | too_large | not_image | no_image_in_page | redirects | network | timeout.
    El mensaje está en español y dice qué hacer."""

    def __init__(self, kind: str, message: str, status: int | None = None):
        super().__init__(message)
        self.kind, self.status = kind, status


@dataclass
class Fetched:
    data: bytes
    url: str                   # de dónde salió la imagen (después de redirecciones)
    page_url: str              # si la persona dio una página: esa página (si dio la imagen: vacío)
    content_type: str
    filename: str
    title: str = ""            # título de la página, si la hubo
    via: str = "direct"        # direct | page


# ---------------------------------------------------------------------------------------------- direcciones
def _ip_interna(ip) -> bool:
    mapped = getattr(ip, "ipv4_mapped", None)
    if mapped is not None:
        ip = mapped
    return (not ip.is_global) or ip.is_multicast


_PARTE_IPV4 = re.compile(r"0[xX][0-9a-fA-F]*|[0-9]+")


def ipv4_de_inet_aton(h: str):
    """Las formas de IPv4 que aceptan `inet_aton` y los navegadores: `127.1`, `2130706433`, `0x7f000001`, `0177.0.0.1`. Se interpretan ACÁ porque el resolutor de Linux las
    entiende y el de Windows no (ahí `getaddrinfo("127.1")` falla y el filtro dejaba pasar esa dirección). Devuelve la IPv4Address o None si no es una dirección numérica."""
    partes = h.split(".")
    if not 1 <= len(partes) <= 4 or not all(_PARTE_IPV4.fullmatch(p) for p in partes):
        return None
    nums = []
    for p in partes:
        try:
            nums.append(int(p, 16) if p[:2] in ("0x", "0X") else int(p, 8) if len(p) > 1 and p[0] == "0" else int(p, 10))
        except ValueError:                       # «0x» sin dígitos, «08» (no es octal)…
            return None
    *cabeza, ultima = nums
    if any(n > 255 for n in cabeza) or ultima >= 256 ** (5 - len(nums)):
        return None
    valor = ultima
    for i, n in enumerate(cabeza):
        valor |= n << (8 * (3 - i))
    return ipaddress.IPv4Address(valor)


def host_interno(host: str) -> bool:
    """True si el host es (o resuelve a) una dirección que no es de internet pública. Si el nombre no se puede resolver acá, devuelve False: lo dirá el pedido."""
    h = (host or "").strip("[]").lower().rstrip(".")
    if not h or h == "localhost" or h.endswith((".local", ".internal", ".localhost", ".localdomain", ".lan", ".home.arpa", ".intranet", ".corp")):
        return True
    try:
        return _ip_interna(ipaddress.ip_address(h.split("%")[0]))
    except ValueError:
        pass
    legacy = ipv4_de_inet_aton(h)
    if legacy is not None and _ip_interna(legacy):
        return True
    try:
        infos = socket.getaddrinfo(h, None)
    except (OSError, UnicodeError):
        return False
    for _fam, _t, _p, _c, sa in infos:
        try:
            if _ip_interna(ipaddress.ip_address(str(sa[0]).split("%")[0])):
                return True
        except ValueError:
            continue
    return False


def normalizar(raw: str) -> str:
    """Valida y deja la dirección lista para pedirse: http/https, host, sin credenciales, caracteres no ASCII codificados, sin fragmento."""
    url = (raw or "").strip()
    if not url:
        raise LinkError("url", "Pegá la dirección (el enlace) de una imagen.")
    if len(url) > MAX_URL:
        raise LinkError("url", f"El enlace es demasiado largo (más de {MAX_URL} caracteres).")
    if re.search(r"[\x00-\x20\x7f]", url):
        raise LinkError("url", "El enlace tiene espacios o caracteres de control: copialo de nuevo.")
    try:
        p = urllib.parse.urlsplit(url)
        _ = p.port                                              # valida el puerto
    except ValueError:
        raise LinkError("url", "Ese enlace no es una dirección web válida.") from None
    if p.scheme.lower() not in ("http", "https"):
        raise LinkError("scheme", f"Solo se aceptan enlaces http o https (llegó «{p.scheme or 'sin esquema'}»).")
    if not p.hostname:
        raise LinkError("url", "Ese enlace no tiene sitio web (host).")
    if p.username is not None or p.password is not None:
        raise LinkError("url", "El enlace no puede llevar usuario ni clave.")
    try:
        host = p.hostname.encode("idna").decode("ascii")
    except UnicodeError:
        raise LinkError("url", "El nombre del sitio del enlace no es válido.") from None
    netloc = f"[{host}]" if ":" in host else host
    if p.port:
        netloc += f":{p.port}"
    quote = lambda s: urllib.parse.quote(s, safe="/%:@!$&'()*+,;=~-._?")
    return urllib.parse.urlunsplit((p.scheme.lower(), netloc, quote(p.path) or "/", quote(p.query), ""))


# ---------------------------------------------------------------------------------------------- red
class _Redirecciones(urllib.request.HTTPRedirectHandler):
    """Cada redirección se revisa como un pedido nuevo: mismo esquema, mismo filtro de hosts internos, mismo tope."""
    max_redirections = MAX_REDIRECTS
    max_repeats = MAX_REDIRECTS

    def __init__(self, revisar):
        self._revisar = revisar

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        self._revisar(normalizar(urllib.parse.urljoin(req.full_url, newurl)))
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _por_estado(status: int, host: str) -> LinkError:
    if status in (401, 403):
        return LinkError("forbidden", f"{host} no deja bajar esa imagen desde acá (HTTP {status}). Guardala desde el navegador y soltala en Kernel.", status)
    if status in (404, 410):
        return LinkError("not_found", f"No encontré esa imagen en {host} (HTTP {status}): revisá el enlace.", status)
    if status in (429, 503):
        return LinkError("rate_limited", f"{host} está limitando los pedidos (HTTP {status}). Probá de nuevo en unos minutos; no se reintenta solo.", status)
    return LinkError("http", f"{host} contestó HTTP {status}.", status)


def _leer(resp, limite: int, deadline: float, que: str) -> bytes:
    declarado = resp.headers.get("Content-Length")
    if declarado and declarado.isdigit() and int(declarado) > limite:
        raise LinkError("too_large", f"{que} pesa más de {limite // (1024 * 1024)} MB (límite configurable en Ajustes).")
    partes, n = [], 0
    leer = getattr(resp, "read1", resp.read)         # read1 devuelve apenas llega algo: con read(n) un servidor que gotea datos retendría el hilo hasta juntar los n bytes
    while True:
        if time.monotonic() > deadline:
            raise LinkError("timeout", f"{que} tardó demasiado en bajar; se canceló.")
        trozo = leer(min(65536, limite + 1 - n))
        if not trozo:
            return b"".join(partes)
        partes.append(trozo)
        n += len(trozo)
        if n > limite:
            raise LinkError("too_large", f"{que} pesa más de {limite // (1024 * 1024)} MB (límite configurable en Ajustes).")


def _pedir(url: str, opener, accept: str, limite: int, deadline: float, que: str):
    """-> (bytes, tipo de contenido, dirección final). Levanta LinkError."""
    host = urllib.parse.urlsplit(url).hostname or url
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept, "Accept-Language": "es,en;q=0.7"}, method="GET")
    try:
        with opener.open(req, timeout=min(TIMEOUT, max(1.0, deadline - time.monotonic()))) as resp:
            data = _leer(resp, limite, deadline, que)
            tipo = resp.headers.get_content_type() if resp.headers.get("Content-Type") else ""       # sin cabecera, get_content_type() inventa «text/plain»
            return data, tipo, resp.geturl()
    except LinkError:
        raise
    except urllib.error.HTTPError as e:
        if "redirect" in str(e.reason).lower() or e.code in (301, 302, 303, 307, 308):
            raise LinkError("redirects", f"{host} redirige demasiadas veces o a un destino no permitido.", e.code) from None
        raise _por_estado(e.code, host) from None
    except (TimeoutError, socket.timeout):
        raise LinkError("timeout", f"{host} no contestó a tiempo.") from None
    except (urllib.error.URLError, OSError, http.client.HTTPException, ValueError) as e:
        causa = getattr(e, "reason", e)
        raise LinkError("network", f"No pude conectarme con {host} ({type(causa).__name__}). ¿Hay internet? ¿Está bien escrito el enlace?") from None


# ---------------------------------------------------------------------------------------------- páginas con imagen principal
_META = re.compile(r"<meta\b[^>]*>", re.I)
_LINK = re.compile(r"<link\b[^>]*>", re.I)
_ATTR = re.compile(r"""([a-zA-Z_:][-a-zA-Z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'>]+))""")
_TITLE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)
_PRIORIDAD = {"og:image:secure_url": 0, "og:image:url": 1, "og:image": 1, "twitter:image": 2, "twitter:image:src": 2}


def imagen_de_pagina(html: str, base: str) -> tuple[str | None, str]:
    """-> (dirección de la imagen principal que declara la página, título). Solo mira etiquetas <meta>/<link> y <title>: no ejecuta nada."""
    candidatas = []
    titulo_og = ""
    for tag in _META.findall(html):
        a = {k.lower(): unescape(x or y or z) for k, x, y, z in _ATTR.findall(tag)}
        clave = (a.get("property") or a.get("name") or "").lower()
        contenido = (a.get("content") or "").strip()
        if clave in _PRIORIDAD and contenido:
            candidatas.append((_PRIORIDAD[clave], len(candidatas), contenido))
        elif clave == "og:title" and contenido:
            titulo_og = contenido
    for tag in _LINK.findall(html):
        a = {k.lower(): unescape(x or y or z) for k, x, y, z in _ATTR.findall(tag)}
        if (a.get("rel") or "").lower() == "image_src" and a.get("href"):
            candidatas.append((3, len(candidatas), a["href"].strip()))
    m = _TITLE.search(html)
    titulo = " ".join((titulo_og or (unescape(m.group(1)) if m else "")).split())[:120]
    for _prio, _i, valor in sorted(candidatas):
        if valor.startswith("data:"):
            continue
        return urllib.parse.urljoin(base, valor), titulo
    return None, titulo


def _nombre_de(url: str) -> str:
    nombre = urllib.parse.unquote(PurePosixPath(urllib.parse.urlsplit(url).path).name)
    nombre = re.sub(r"[^\w.\- ()]+", "_", nombre, flags=re.U).strip("._ ")[:100]
    return nombre or "imagen-web"


# ---------------------------------------------------------------------------------------------- API
def fetch_image(raw_url: str, *, max_bytes: int = 25 * 1024 * 1024, allow_private: bool = False, opener=None, deadline_s: float = DEADLINE) -> Fetched:
    """Baja la imagen de `raw_url` (o la imagen principal de esa página). Levanta LinkError con un mensaje que dice qué hacer."""
    t_fin = time.monotonic() + deadline_s
    url = normalizar(raw_url)

    def revisar(u: str) -> str:
        p = urllib.parse.urlsplit(u)
        if not allow_private and host_interno(p.hostname or ""):
            raise LinkError("internal_host", f"Ese enlace apunta a un equipo de tu red o de tu propia máquina ({p.hostname}). Por seguridad Kernel no baja nada de ahí: "
                                             "guardá la imagen y soltala en Kernel.")
        return u

    revisar(url)
    op = opener or urllib.request.build_opener(_Redirecciones(revisar))         # sin cookies ni proxies propios: usa los del entorno
    data, ctype, final = _pedir(url, op, "image/*,text/html;q=0.8,*/*;q=0.5", max_bytes, t_fin, "La imagen")
    page_url, titulo, via = "", "", "direct"
    if ctype in ("text/html", "application/xhtml+xml"):
        imagen, titulo = imagen_de_pagina(data[:MAX_HTML].decode("utf-8", "replace"), final)
        if not imagen:
            raise LinkError("no_image_in_page", "Ese enlace es una página web y no declara una imagen principal. Abrí la imagen sola y copiá su dirección "
                                                "(clic derecho → «Copiar dirección de la imagen»), o guardala y soltala en Kernel.")
        imagen = normalizar(imagen)
        revisar(imagen)
        page_url, via = final, "page"
        data, ctype, final = _pedir(imagen, op, "image/*,*/*;q=0.5", max_bytes, t_fin, "La imagen de la página")
        if ctype in ("text/html", "application/xhtml+xml"):
            raise LinkError("not_image", "La imagen que declara esa página no es una imagen.")
    if ctype == "image/svg+xml" or data[:512].lstrip().lower().startswith((b"<svg", b"<?xml")):
        raise LinkError("not_image", "Ese enlace es un dibujo vectorial (SVG). Kernel trabaja con imágenes de píxeles: abrilo en el navegador y guardalo como PNG o JPG.")
    if ctype and not ctype.startswith("image/") and ctype not in ("application/octet-stream", "binary/octet-stream", "application/x-unknown"):
        raise LinkError("not_image", f"Ese enlace no es una imagen (es {ctype}).")
    if not data:
        raise LinkError("not_image", "El enlace no devolvió nada.")
    return Fetched(data=data, url=final, page_url=page_url, content_type=ctype, filename=_nombre_de(final), title=titulo, via=via)
