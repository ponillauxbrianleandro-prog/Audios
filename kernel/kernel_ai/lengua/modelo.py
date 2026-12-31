"""El cerebro de lenguaje local de Kernel: un modelo de texto de pesos abiertos, en esta máquina, con llama.cpp.

Se usa para PARTIR un pedido en ideas y ponerles área. No redacta requisitos: solo puede CITAR fragmentos del pedido, y el programa comprueba cada cita (la que
no está en el texto se descarta) y agrega lo que haya quedado sin cubrir. Así no puede inventar ni perder nada. Sin modelo o sin binario, el mismo resultado
lo dan reglas simples y se dice que fue por reglas. No genera imágenes."""
from __future__ import annotations

import atexit
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import threading
import time
import urllib.request
from pathlib import Path

from ..core import paths
from .clases import clave

AREAS = ("juego", "personaje", "entorno", "objeto", "mecanica", "interfaz", "audio", "estilo", "plataforma")

# Pesos (Apache-2.0, repositorio oficial de Qwen) y motor (llama.cpp, MIT; lo compila el CI desde el commit fijado). Licencias por separado.
MODELO = {
    "nombre": "Qwen3-4B (Q4_K_M)", "archivo": "Qwen3-4B-Q4_K_M.gguf", "bytes": 2497280256,
    "sha256": "7485fe6f11af29433bc51cab58009521f205840f5b4ae3a32fa7f92e8534fdf5",
    "url": "https://huggingface.co/Qwen/Qwen3-4B-GGUF/resolve/bc640142c66e1fdd12af0bd68f40445458f3869b/Qwen3-4B-Q4_K_M.gguf",
    "licencia_pesos": "Apache-2.0", "licencia_motor": "MIT", "motor_commit": "43f93ee8f1614e5d9b8af3ffa3be8af5c21d8100",
}

_SISTEMA = ("Partís el pedido de una persona en ideas sueltas y ponés cada una en su área. «cita» es un fragmento COPIADO LETRA POR LETRA del pedido, con una "
            "sola idea. Cubrí todo el pedido, en orden.\nÁreas: juego (género, cámara, de qué trata), personaje (quién es, su ropa, cómo es), entorno "
            "(lugares, clima, hora), objeto (cosas del mundo), mecanica (lo que se puede hacer y las reglas), interfaz (menús, pantallas), audio (música, "
            "sonidos), estilo (cómo se ve, referencias de imagen), plataforma.")
_EJEMPLO = "Un juego de carreras con un pingüino de gorro verde en la nieve. Que pueda derrapar, y con rock de fondo. Para PC."
_RESPUESTA = {"ideas": [{"cita": c, "area": a} for c, a in (("Un juego de carreras", "juego"), ("un pingüino de gorro verde", "personaje"), ("en la nieve", "entorno"),
                                                            ("Que pueda derrapar", "mecanica"), ("con rock de fondo", "audio"), ("Para PC", "plataforma"))]}
_ESQUEMA = {"type": "object", "required": ["ideas"], "properties": {"ideas": {"type": "array", "maxItems": 60, "items": {
    "type": "object", "required": ["cita", "area"], "properties": {"cita": {"type": "string", "maxLength": 400}, "area": {"enum": list(AREAS)}}}}}}

_PALABRAS_AREA = {
    "plataforma": "android ios pc windows linux mac web steam roblox celular telefono consola switch",
    "audio": "musica sonido sonidos audio voz voces cancion melodia music sound",
    "interfaz": "menu pantalla boton botones hud interfaz inventario mapa ui screen",
    "estilo": "estilo imagen referencia colores paleta pintado pixel realista anime dibujo textura style",
    "mecanica": "pueda poder puede saltar correr trepar disparar atacar guardar juntar nivel niveles jefe enemigos vidas puntos regla jump run climb save",
    "entorno": "bosque ciudad estacion cueva castillo desierto playa nieve lluvia noche dia amanecer atardecer mundo escenario forest city night rain",
    "personaje": "protagonista personaje chica chico hombre mujer heroe heroina animal campera pelo ojos ropa character hero",
    "juego": "juego game aventura plataformas carreras puzzle estrategia rpg supervivencia",
}
_AREA_DE = {w: a for a, ws in _PALABRAS_AREA.items() for w in ws.split()}
_RELLENO = frozenset("y e o u ni que pero tambien ademas and or but also".split())
TROZO = 1500                             # caracteres por tanda: entra de sobra en el contexto y los pedidos largos avanzan por partes


def carpeta() -> Path:
    return Path(os.environ.get("KERNEL_MODELOS") or (paths.home() / "modelos"))


def ruta_modelo() -> Path:
    return carpeta() / MODELO["archivo"]


def binario() -> Path | None:
    """`llama-server`: KERNEL_LLAMA, el que viene con el programa, el de la carpeta de modelos o el del sistema."""
    nombre = "llama-server.exe" if os.name == "nt" else "llama-server"
    for c in (os.environ.get("KERNEL_LLAMA"), Path(__file__).resolve().parents[1] / "bin" / nombre, carpeta() / nombre):
        if c and Path(c).is_file():
            return Path(c)
    p = shutil.which(nombre)
    return Path(p) if p else None


def estado() -> dict:
    m = ruta_modelo()
    presente = m.is_file() and m.stat().st_size == MODELO["bytes"]
    b = binario()
    return {"modelo": MODELO["nombre"], "modelo_presente": presente, "motor": str(b or ""), "listo": presente and b is not None, "bytes": MODELO["bytes"],
            "licencia_pesos": MODELO["licencia_pesos"], "licencia_motor": MODELO["licencia_motor"], "carpeta": str(carpeta())}


def descargar(aviso=None) -> Path:
    from ..ojos.catalogo import _bajar, _sha

    m = ruta_modelo()
    if not (m.is_file() and m.stat().st_size == MODELO["bytes"] and _sha(m) == MODELO["sha256"]):
        _bajar(MODELO["url"], m, MODELO["sha256"], MODELO["bytes"], aviso=aviso)
    return m


class Servidor:
    """`llama-server` escuchando solo en 127.0.0.1, con una clave al azar para que ningún otro programa lo use."""

    def __init__(self, motor: Path, modelo: Path, espera: float = 180.0):
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.puerto = s.getsockname()[1]
        self.clave = secrets.token_hex(16)
        self.proc = subprocess.Popen([str(motor), "-m", str(modelo), "--host", "127.0.0.1", "--port", str(self.puerto), "-c", "4096", "-np", "1",
                                      "-t", str(max(1, (os.cpu_count() or 2))), "--jinja"],
                                     env={**os.environ, "LLAMA_API_KEY": self.clave}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        atexit.register(self.cerrar)
        fin = time.monotonic() + espera
        while True:
            if self.proc.poll() is not None:
                raise OSError(f"el modelo local no arrancó (código {self.proc.returncode}); puede faltar memoria")
            try:
                urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f"http://127.0.0.1:{self.puerto}/health", timeout=5).read()
                return
            except OSError:
                if time.monotonic() > fin:
                    self.cerrar()
                    raise OSError("el modelo local tardó demasiado en arrancar") from None
                time.sleep(0.5)

    def pedir(self, mensajes: list, esquema: dict, espera: float = 900.0) -> str:
        cuerpo = {"messages": mensajes, "temperature": 0, "max_tokens": 1800, "chat_template_kwargs": {"enable_thinking": False},
                  "response_format": {"type": "json_schema", "json_schema": {"name": "r", "schema": esquema}}}
        req = urllib.request.Request(f"http://127.0.0.1:{self.puerto}/v1/chat/completions", json.dumps(cuerpo).encode(),
                                     {"Content-Type": "application/json", "Authorization": f"Bearer {self.clave}"})
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req, timeout=espera) as r:       # nunca por un proxy: es esta máquina
            return json.load(r)["choices"][0]["message"]["content"]

    def cerrar(self) -> None:
        if self.proc.poll() is None:
            self.proc.terminate()
            try:
                self.proc.wait(10)
            except subprocess.TimeoutExpired:
                self.proc.kill()


_servidor: Servidor | None = None
_candado = threading.Lock()


def servidor() -> Servidor | None:
    """El servidor en marcha, o None si falta el modelo o el motor."""
    global _servidor
    with _candado:
        if _servidor is not None and _servidor.proc.poll() is None:
            return _servidor
        e = estado()
        if not e["listo"]:
            return None
        _servidor = Servidor(binario(), ruta_modelo())
        return _servidor


def _trozos(texto: str):
    """(inicio, fragmento) de a lo sumo TROZO caracteres, cortando en fines de oración."""
    ini = 0
    while ini < len(texto):
        fin = min(len(texto), ini + TROZO)
        if fin < len(texto):
            corte = max(texto.rfind(s, ini, fin) for s in (". ", "\n", "? ", "! "))
            fin = corte + 1 if corte > ini else fin
        yield ini, texto[ini:fin]
        ini = fin


def _area_por_reglas(fragmento: str) -> str:
    votos: dict = {}
    for w in re.findall(r"[^\W\d_]+", clave(fragmento)):
        a = _AREA_DE.get(w) or _AREA_DE.get(w.rstrip("s"))
        if a:
            votos[a] = votos.get(a, 0) + 1
    return max(votos, key=lambda a: (votos[a], -list(_PALABRAS_AREA).index(a))) if votos else "juego"


def _sin_cubrir(texto: str, tramos: list):
    """Los pedazos del pedido que ninguna cita cubre y que dicen algo."""
    pos = 0
    for a, b in sorted(tramos) + [(len(texto), len(texto))]:
        if a > pos:
            for m in re.finditer(r"[^.;:!?\n,]+", texto[pos:a]):
                if any(clave(w) not in _RELLENO for w in re.findall(r"[^\W_]+", m.group())):
                    crudo = m.group()
                    ini = pos + m.start() + len(crudo) - len(crudo.lstrip())
                    yield ini, ini + len(crudo.strip())
        pos = max(pos, b)


def partir(pedido: str, pedir=None) -> dict:
    """-> {ideas: [{cita, area, por, inicio}], via: modelo|reglas, descartadas: [citas inventadas], aviso}. `pedir(mensajes, esquema) -> str` es inyectable."""
    texto = (pedido or "").strip()
    ideas, tramos, descartadas, aviso = [], [], [], ""
    if texto and pedir is None:
        try:
            s = servidor()
            pedir = s.pedir if s else None
        except OSError as e:
            aviso = str(e)
    via = "modelo" if pedir else "reglas"
    if pedir:
        for base, trozo in _trozos(texto):
            mensajes = [{"role": "system", "content": _SISTEMA}, {"role": "user", "content": _EJEMPLO},
                        {"role": "assistant", "content": json.dumps(_RESPUESTA, ensure_ascii=False)}, {"role": "user", "content": trozo}]
            try:
                respuesta = json.loads(pedir(mensajes, _ESQUEMA))["ideas"]
                if not isinstance(respuesta, list):
                    raise ValueError("«ideas» no es una lista")
            except (OSError, ValueError, KeyError, TypeError) as e:          # lo que no cubra el modelo lo cubren las reglas, abajo
                aviso = f"el modelo local no respondió bien: {type(e).__name__}"
                continue
            for x in respuesta:
                cita = str((x or {}).get("cita", "") if isinstance(x, dict) else "").strip(" .,;")
                if not cita:
                    continue
                patron = r"\s+".join(map(re.escape, cita.split()))
                libre = next((m for m in re.finditer(patron, trozo, re.I) if not any(a < base + m.end() and base + m.start() < b for a, b in tramos)), None)
                if libre is None:
                    if not re.search(patron, trozo, re.I):
                        descartadas.append(cita)
                    continue
                a, b = base + libre.start(), base + libre.end()
                area = x.get("area") if x.get("area") in AREAS else _area_por_reglas(cita)
                tramos.append((a, b))
                ideas.append({"cita": texto[a:b], "area": area, "por": "modelo", "inicio": a})
    for a, b in list(_sin_cubrir(texto, tramos)):
        ideas.append({"cita": texto[a:b], "area": _area_por_reglas(texto[a:b]), "por": "reglas", "inicio": a})
    ideas.sort(key=lambda i: i["inicio"])
    return {"ideas": ideas, "via": via, "descartadas": descartadas, "aviso": aviso}
