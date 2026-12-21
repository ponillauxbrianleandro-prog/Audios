"""Cliente HTTP «cortés» para investigar en línea SIN descargar a disco: todo se lee en memoria.

Reglas que cumple (y que las pruebas verifican):
  · solo https; no sigue a hosts internos (localhost, IP privadas, *.local) → un servidor local no sirve de puente hacia la red del usuario;
  · identifica a Kernel con un User-Agent genérico (nunca datos del usuario) y no envía cookies ni credenciales;
  · respeta robots.txt (si no se puede leer por un 403/5xx se asume «no permitido»; un 404 significa «sin restricciones»);
  · una pausa mínima entre pedidos al mismo host y un tope de bytes por respuesta;
  · ante 429 o 403 NO reintenta: informa el motivo y quien llama decide (no se «machaca» al servidor).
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

UA = "KernelResearch/0.1 (offline art-style analysis tool)"
MAX_BYTES = 24 * 1024 * 1024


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


def _urllib_transport(url, headers, timeout, max_bytes):
    req = urllib.request.Request(url, headers=headers, method="GET")
    opener = urllib.request.build_opener()                      # toma el proxy y el certificado del entorno (HTTPS_PROXY, SSL_CERT_FILE)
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

    def __post_init__(self):
        self.transport = self.transport or _urllib_transport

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
        if self.respect_robots and not self._allowed(url):
            raise FetchError("robots", f"robots.txt de {p.netloc} no permite este pedido (o no pudo leerse)")
        self._pace(p.netloc.lower())
        t0 = self.now()
        limit = min(max_bytes or self.max_bytes, self.max_bytes)
        st, hd, body, trunc = self.transport(url, {"User-Agent": self.ua, "Accept": ", ".join(accept) if accept else "*/*", **(headers or {})}, self.timeout, limit)
        self.log.append((url, st))
        if st == 429 or st == 503:
            ra = hd.get("retry-after")
            raise FetchError("rate_limited", f"{p.netloc} limita los pedidos (HTTP {st}); no se reintenta", st, float(ra) if ra and ra.replace(".", "", 1).isdigit() else None)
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
