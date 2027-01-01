"""Cliente HTTP «cortés» para investigar en línea SIN descargar a disco: todo se lee en memoria.

Reglas que cumple (y que las pruebas verifican):
  · solo https; no sigue a hosts internos (localhost, IP privadas, *.local) → un servidor local no sirve de puente hacia la red del usuario;
  · identifica a Kernel con un User-Agent genérico (nunca datos del usuario) y no envía cookies ni credenciales;
  · respeta robots.txt (si no se puede leer por un 403/5xx se asume «no permitido»; un 404 significa «sin restricciones»);
  · una pausa mínima entre pedidos al mismo host y un tope de bytes por respuesta;
  · ante 429/503 que pide una espera CORTA (Retry-After de hasta 5 s) espera lo que pide y reintenta UNA sola vez; si vuelve a negarse, o pide más espera, o no dice cuánto,
    o es un 403, NO reintenta: informa el motivo y quien llama decide (no se «machaca» al servidor).
El transporte es inyectable para probar sin red."""
from __future__ import annotations

import ipaddress
import socket
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
from dataclasses import dataclass, field

from . import confiables

UA = "KernelResearch/0.3 (art-reference research tool; low rate; no personal data)"
MAX_BYTES = 24 * 1024 * 1024
RETRY_MAX_WAIT = 5.0        # s: la espera más larga que se acepta para un único reintento cortés tras un 429/503

# APIs que su operador DOCUMENTA para uso programático (con reglas de uso: identificarse con un User-Agent descriptivo, pedidos en serie y con pausa). El robots.txt de esos
# hosts está escrito para rastreadores de páginas web y desaconseja `/w/` completo, lo que dejaría afuera hasta a los clientes oficiales de la propia API.
# Se usan SOLO cuando una persona pide una búsqueda, con la identificación honesta de Kernel (nada de disfraces) y la misma pausa entre pedidos.
# Nada fuera de esta lista salta robots.txt: las páginas web, los hosts de imágenes y cualquier API que prohíba su endpoint (Openverse: `Disallow: /v1/images/`) siguen sujetos a él.
DOCUMENTED_APIS = {"commons.wikimedia.org": ("/w/api.php",),
                   "api.github.com": ("/search/repositories",), "api.polyhaven.com": ("/assets", "/files/"), "dl.polyhaven.org": ("/file/",),   # las descargas que esa API entrega
                   "ambientcg.com": ("/api/v2/full_json",),
                   # la misma API de MediaWiki, para buscar qué significa una palabra que el diccionario no trae (`lengua/aprender.py`)
                   **{f"{i}.{p}.org": ("/w/api.php",) for i in ("es", "en") for p in ("wiktionary", "wikipedia")}}


def retry_after_seconds(headers: dict) -> float | None:
    """Segundos de la cabecera Retry-After si vienen como número (no se interpretan fechas); None si falta o no se entiende."""
    ra = (headers.get("retry-after") or "").strip()
    try:
        v = float(ra)
    except ValueError:
        return None
    return v if 0 <= v < 1e6 else None


class FetchError(Exception):
    """kind: scheme | internal_host | robots | rate_limited | forbidden | not_found | http | too_large | content_type | network"""

    def __init__(self, kind: str, message: str, status: int | None = None, retry_after: float | None = None):
        super().__init__(f"{kind}: {message}")
        self.kind, self.status, self.retry_after = kind, status, retry_after


@dataclass
class Response:
    url: str
    status: int
    headers: dict
    body: bytes
    truncated: bool = False
    seconds: float = 0.0

    @property
    def content_type(self) -> str:
        return (self.headers.get("content-type") or "").split(";")[0].strip().lower()

    def json(self):
        import json
        return json.loads(self.body.decode("utf-8", "replace"))

    def text(self) -> str:
        return self.body.decode("utf-8", "replace")


def _urllib_transport(url, headers, timeout, max_bytes, opener=None):
    req = urllib.request.Request(url, headers=headers, method="GET")
    opener = opener or urllib.request.build_opener()            # toma el proxy y el certificado del entorno (HTTPS_PROXY, SSL_CERT_FILE)
    try:
        with opener.open(req, timeout=timeout) as r:
            body = r.read(max_bytes + 1)
            return r.status, {k.lower(): v for k, v in r.headers.items()}, body[:max_bytes], len(body) > max_bytes
    except urllib.error.HTTPError as e:
        try:
            body = e.read(4096)
        except Exception:
            body = b""
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, body, False
    except (urllib.error.URLError, TimeoutError, OSError) as e:
        raise FetchError("network", f"{type(e).__name__}: {getattr(e, 'reason', e)}") from None


def _transporte_confiable(home):
    """Como el transporte normal, pero una redirección a un sitio fuera de la lista se corta antes de seguirla."""
    class Vigila(urllib.request.HTTPRedirectHandler):
        def redirect_request(self, req, fp, code, msg, headers, newurl):
            r = confiables.revisar(newurl, home)
            if not r["ok"]:
                raise FetchError("untrusted", f"redirige afuera de la lista: {r['motivo']}")
            return super().redirect_request(req, fp, code, msg, headers, newurl)

    def transporte(url, headers, timeout, max_bytes):
        return _urllib_transport(url, headers, timeout, max_bytes, urllib.request.build_opener(Vigila()))
    return transporte


def is_internal_host(host: str, resolve: bool = False) -> bool:
    h = (host or "").strip("[]").lower()
    if not h or h in ("localhost", "localhost.localdomain") or h.endswith((".local", ".internal", ".localhost", ".lan", ".home.arpa")):
        return True
    try:
        ip = ipaddress.ip_address(h)
        return bool(ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_reserved or ip.is_unspecified)
    except ValueError:
        pass
    if resolve:
        try:
            for fam, _, _, _, sa in socket.getaddrinfo(h, None):
                ip = ipaddress.ip_address(sa[0])
                if ip.is_private or ip.is_loopback or ip.is_link_local or ip.is_reserved:
                    return True
        except OSError:
            return False
    return False


@dataclass
class Polite:
    min_delay: float = 1.0
    timeout: float = 25.0
    max_bytes: int = MAX_BYTES
    respect_robots: bool = True
    ua: str = UA
    transport: object = None
    sleep: object = time.sleep
    now: object = time.monotonic
    _last: dict = field(default_factory=dict)
    _robots: dict = field(default_factory=dict)
    log: list = field(default_factory=list)                    # (url, estado) de cada pedido: trazabilidad de qué se consultó
    solo_confiables: bool = False                              # solo los sitios de `confiables` marcados «api»
    home: object = None                                        # carpeta de datos, para los sitios que sumó la persona

    def __post_init__(self):
        self.transport = self.transport or (_transporte_confiable(self.home) if self.solo_confiables else _urllib_transport)

    # ------------------------------------------------------------------ robots.txt
    def _pace(self, host):
        t = self._last.get(host)
        if t is not None:
            wait = self.min_delay - (self.now() - t)
            if wait > 0:
                self.sleep(wait)
        self._last[host] = self.now()

    def _allowed(self, url) -> bool:
        p = urllib.parse.urlsplit(url)
        host = p.netloc.lower()
        if host not in self._robots:
            rp = urllib.robotparser.RobotFileParser()
            verdict = None                                      # None = sin restricciones
            try:
                self._pace(host)
                st, hd, body, _ = self.transport(f"https://{host}/robots.txt", {"User-Agent": self.ua, "Accept": "text/plain"}, self.timeout, 512 * 1024)
                self.log.append((f"https://{host}/robots.txt", st))
                if st == 200:
                    rp.parse(body.decode("utf-8", "replace").splitlines())
                    verdict = rp
                elif st in (404, 410, 401):
                    verdict = None
                else:
                    verdict = False                             # 403 (desafío anti-bots), 429, 5xx: no se puede leer → no se asume permiso
            except FetchError:
                verdict = False
            self._robots[host] = verdict
        v = self._robots[host]
        if v is None:
            return True
        if v is False:
            return False
        return v.can_fetch(self.ua, url)

    # ------------------------------------------------------------------ pedido
    def get(self, url: str, *, accept: tuple = (), max_bytes: int | None = None, headers: dict | None = None) -> Response:
        p = urllib.parse.urlsplit(url)
        if p.scheme != "https":
            raise FetchError("scheme", f"solo https (se pidió {p.scheme or 'sin esquema'})")
        host = (p.hostname or "")
        if is_internal_host(host, resolve=False):
            raise FetchError("internal_host", f"{host} es un host interno")
        if self.solo_confiables:                                # antes de robots.txt o DNS: a un sitio desconocido no se le pide nada
            r = confiables.revisar(url, self.home)
            if not r["ok"] or r["modo"] != "api":
                raise FetchError("untrusted", r["motivo"] if not r["ok"] else f"{r['sitio']} solo se mira en el visor")
        documented = any(p.path == path or (path.endswith("/") and p.path.startswith(path)) for path in DOCUMENTED_APIS.get((p.hostname or "").lower(), ()))
        if self.respect_robots and not documented and not self._allowed(url):
            raise FetchError("robots", f"robots.txt de {p.netloc} no permite este pedido (o no pudo leerse)")
        t0 = self.now()
        limit = min(max_bytes or self.max_bytes, self.max_bytes)
        retried = False
        while True:
            self._pace(p.netloc.lower())
            st, hd, body, trunc = self.transport(url, {"User-Agent": self.ua, "Accept": ", ".join(accept) if accept else "*/*", **(headers or {})}, self.timeout, limit)
            self.log.append((url, st))
            wait = retry_after_seconds(hd) if st in (429, 503) else None
            if wait is not None and wait <= RETRY_MAX_WAIT and not retried:
                retried = True                                  # una única vez, y solo si el servidor mismo dice que alcanza con una espera corta
                self.sleep(wait)
                continue
            break
        if st == 429 or st == 503:
            raise FetchError("rate_limited", f"{p.netloc} limita los pedidos (HTTP {st}); " + ("se esperó lo que pidió y se reintentó una vez, sin éxito" if retried else "no se reintenta"),
                             st, retry_after_seconds(hd))
        if st in (401, 403):
            raise FetchError("forbidden", f"{p.netloc} rechazó el pedido (HTTP {st}); no se reintenta", st)
        if st == 404 or st == 410:
            raise FetchError("not_found", url, st)
        if st >= 400 or st < 200:
            raise FetchError("http", f"HTTP {st}", st)
        if trunc:
            raise FetchError("too_large", f"la respuesta supera {limit} bytes", st)
        r = Response(url, st, hd, body, trunc, self.now() - t0)
        if accept and not any(r.content_type.startswith(a.rstrip("*")) for a in accept):
            raise FetchError("content_type", f"se esperaba {accept} y llegó {r.content_type or 'sin tipo'}", st)
        return r
