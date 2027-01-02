"""Correr una comprobación «aparte»: en otro proceso de Python o, donde no se puede, en este proceso con un gancho de auditoría propio del hilo.

Los sellos «repetido sin la imagen» (`character/replica/verify.py`, `style/vestir.py`, `style/resultado2_filas.py`) lanzan un intérprete aparte (`sys.executable -I -c …`). Eso NO existe en:
  · Android (Chaquopy): `sys.executable` es la ruta de `/proc/<pid>/exe`, o sea `app_process64`, que no es Python (se desensambló `initialize_sys` del APK) y no hay otro Python que lanzar;
  · el ejecutable armado con PyInstaller (`sys.frozen`): `sys.executable` es la propia aplicación, que interpretaría `-I -c …` como argumentos suyos.
Ahí el sello corre EN ESTE PROCESO y lo dice (`modo`): es una garantía más débil que un proceso aparte (no aísla la memoria), así que se compensa con lo que sí se puede exigir: la revisión del árbol de sintaxis,
una pasada de calentamiento, la imagen presente / borrada / basura, la misma firma las tres veces y un gancho de auditoría que anota cada archivo que ESTE hilo abre (y cualquier hilo que abra la copia de la imagen).
Solo NumPy/SciPy/Pillow, como la app de Android."""
from __future__ import annotations

import contextlib
import os
import shutil
import sys
import threading
import types
from pathlib import Path

IMG = (".jpg", ".jpeg", ".png", ".bmp", ".gif", ".webp", ".tif", ".tiff")
MODO_APARTE = "proceso aparte"
MODO_EN_PROCESO = "en este proceso (acá no se puede lanzar otro Python)"


def hay_python_aparte() -> bool:
    """¿Se puede lanzar otro intérprete de Python como proceso? No si:
      · `KERNEL_SELLO_EN_PROCESO=1` lo niega a propósito (las pruebas y el que quiera ver en su máquina el modo de Android);
      · es Android (`sys.getandroidapilevel` existe en el Python de Chaquopy; ahí `sys.executable` es `app_process64`);
      · es un ejecutable congelado (`sys.frozen`): `sys.executable` es la propia aplicación y `-I -c …` le llega como argumentos suyos (su lanzador contesta «argument orden: invalid choice»);
      · `sys.executable` no es un archivo ejecutable, o su nombre no es el de un Python (python*, pypy*): `app_process64`, el programa que incrusta a Python, etc. Un nombre raro cae del lado seguro: corre acá, con la garantía más débil que el informe dice."""
    if os.environ.get("KERNEL_SELLO_EN_PROCESO") == "1" or hasattr(sys, "getandroidapilevel") or getattr(sys, "frozen", False):
        return False
    exe = sys.executable
    if not exe or not os.path.isfile(exe) or not os.access(exe, os.X_OK):
        return False
    return os.path.basename(exe).lower().startswith(("python", "pypy"))


def modo() -> str:
    return MODO_APARTE if hay_python_aparte() else MODO_EN_PROCESO


# ------------------------------------------------------------------------------------------------------------------ el gancho de auditoría (se arma una sola vez en el proceso; anota solo lo pedido)
_lock = threading.Lock()
_armado = False
_por_hilo: dict = {}          # id de hilo -> lista donde se anotan las aperturas de ESE hilo
_vigiladas: dict = {}         # ruta real -> lista donde se anota cualquier apertura de ese archivo, lo abra el hilo que lo abra


def _gancho(evento, args):
    if evento != "open" or not args or not (_por_hilo or _vigiladas):
        return
    ruta = args[0]
    if not isinstance(ruta, (str, bytes, os.PathLike)):          # un descriptor (int): no es una ruta
        return
    try:
        ruta = os.fsdecode(ruta)
    except Exception:
        return
    lista = _por_hilo.get(threading.get_ident())
    if lista is not None:
        lista.append(ruta)
    if _vigiladas:
        try:
            real = os.path.realpath(ruta)
        except Exception:
            return
        otra = _vigiladas.get(real)
        if otra is not None and otra is not lista:
            otra.append(ruta)


@contextlib.contextmanager
def auditar_aperturas(vigiladas=()):
    """Anota (en la lista que devuelve) cada archivo que abre ESTE hilo mientras dura el bloque, y cualquier apertura de las rutas `vigiladas` hecha por cualquier hilo (la copia de la imagen: un vestidor que
    lanzara un hilo para leerla también se vería). Los otros hilos del servidor, que abren sus propios archivos, no ensucian la lista."""
    global _armado
    with _lock:
        if not _armado:
            sys.addaudithook(_gancho)
            _armado = True
    lista: list = []
    ident = threading.get_ident()
    previa = _por_hilo.get(ident)
    claves = [os.path.realpath(str(v)) for v in vigiladas]
    _por_hilo[ident] = lista
    for k in claves:
        _vigiladas[k] = lista
    try:
        yield lista
    finally:
        for k in claves:
            _vigiladas.pop(k, None)
        if previa is None:
            _por_hilo.pop(ident, None)
        else:
            _por_hilo[ident] = previa


def es_de_imagen(ruta: str) -> bool:
    """Lo que cuenta como «abrió la imagen»: un archivo de imagen o la copia de referencia (`ref…`)."""
    return ruta.lower().endswith(IMG) or "ref" in os.path.basename(ruta).lower()


def repetir_sin_la_imagen(ref_path, trabajo, correr) -> tuple:
    """Corre `correr()` (devuelve la firma como texto) tres veces EN ESTE PROCESO —con la copia de la imagen presente, borrada y llena de basura—, después de una pasada de calentamiento sin gancho (los imports
    perezosos y las cachés quedan hechos antes de armarlo). -> ({presente|borrada|basura: firma o «error: …»}, [archivos de imagen que se abrieron])."""
    ref_path, trabajo = Path(ref_path), Path(trabajo)
    trabajo.mkdir(parents=True, exist_ok=True)
    copia = trabajo / ("ref_" + ref_path.name)
    res, abiertos = {}, []
    try:
        try:
            correr()
        except Exception:
            pass                                                              # si falla de verdad, las tres corridas de abajo lo dirán
        for modo_ in ("presente", "borrada", "basura"):
            if modo_ == "borrada":
                copia.unlink(missing_ok=True)
            elif modo_ == "basura":
                copia.write_bytes(b"\x00garbage" * 64)
            else:
                shutil.copyfile(ref_path, copia)                                  # sin los permisos: en Windows una copia de solo lectura no se puede borrar
            with auditar_aperturas(vigiladas=[copia]) as ab:
                try:
                    res[modo_] = correr()
                except Exception as e:                                         # noqa: BLE001
                    res[modo_] = "error: " + repr(e)[-300:]
            abiertos += [p for p in ab if es_de_imagen(p)]
    finally:
        copia.unlink(missing_ok=True)
    return res, abiertos


def espacio_con_fuente_extra(modulo, fuente_extra: str | None) -> dict:
    """Espacio de nombres de `modulo` (un módulo ya importado) con `fuente_extra` agregada a su código: es lo que hacen los CONTROLES NEGATIVOS de los sellos (un vestidor tramposo) sin tocar el módulo vivo.
    Sin `fuente_extra`, el propio espacio del módulo. El módulo de copia se registra en `sys.modules` mientras se ejecuta (los `dataclass` y los importes relativos lo buscan ahí) y se saca al terminar."""
    if not fuente_extra:
        return vars(modulo)
    fuente = Path(modulo.__file__).read_text(encoding="utf-8") + "\n" + fuente_extra
    nombre = modulo.__name__ + "_con_extra"
    copia = types.ModuleType(nombre)
    copia.__file__, copia.__package__ = modulo.__file__, modulo.__package__
    sys.modules[nombre] = copia
    try:
        exec(compile(fuente, modulo.__file__, "exec"), copia.__dict__)       # noqa: S102 (el código es el del propio módulo más lo que pide la prueba)
    finally:
        sys.modules.pop(nombre, None)
    return copia.__dict__
