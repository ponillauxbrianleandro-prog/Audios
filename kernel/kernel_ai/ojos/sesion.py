"""Sesiones de onnxruntime (una por archivo, cacheadas) y utilidades comunes de los ojos."""
from __future__ import annotations

import os
import threading

import numpy as np

from ..core.errors import UserError
from . import catalogo

_cache: dict = {}
_lock = threading.Lock()


def hilos() -> int:
    try:
        n = int(os.environ.get("KERNEL_OJOS_HILOS", "0"))
    except ValueError:
        n = 0
    return n or max(1, (os.cpu_count() or 2))


def onnxruntime():
    try:
        import onnxruntime as ort
        return ort
    except ImportError as e:
        raise UserError("este equipo no tiene onnxruntime: los ojos grandes no funcionan acá (usá la visión clásica)") from e


def sesion(herramienta: str, archivo: str | None = None):
    """La sesión del modelo, verificando antes que esté y que su huella sea la del catálogo."""
    ruta = catalogo.ruta(herramienta, archivo)
    clave = str(ruta)
    with _lock:
        if clave in _cache:
            return _cache[clave]
    if not ruta.is_file():
        raise UserError(f"falta el modelo de «{herramienta}»: bajalo con `kernel ojos descargar {herramienta}`")
    estado = catalogo.verificar(herramienta)
    malos = {k: v for k, v in estado.items() if v != "ok"}
    if malos:
        raise UserError(f"el modelo de «{herramienta}» no pasa la verificación ({malos}): volvé a bajarlo")
    ort = onnxruntime()
    so = ort.SessionOptions()
    so.intra_op_num_threads = hilos()
    so.log_severity_level = 3
    so.enable_cpu_mem_arena = False                    # sin esto cada modelo retiene su pico de memoria
    s = ort.InferenceSession(clave, so, providers=["CPUExecutionProvider"])
    with _lock:
        _cache[clave] = s
    return s


def disponible(herramienta: str) -> bool:
    try:
        onnxruntime()
    except UserError:
        return False
    return catalogo.presente(herramienta)


def liberar(herramienta: str | None = None) -> None:
    """Descarga de la memoria los modelos (todos, o los de una herramienta)."""
    with _lock:
        if herramienta is None:
            _cache.clear()
        else:
            raiz = str(catalogo.ruta(herramienta, None).parent)
            for k in [k for k in _cache if os.path.dirname(k) == raiz]:
                _cache.pop(k)
    import gc
    gc.collect()


def soltar_si_pesa(herramienta: str) -> None:
    """Los modelos grandes (o cualquiera, si queda poca memoria) se descargan apenas se usan."""
    libre = memoria_libre_mb()
    if catalogo.CATALOGO.get(herramienta, {}).get("ram_mb", 0) > 3000 or (libre is not None and libre < 6000):
        liberar(herramienta)


def memoria_libre_mb() -> int | None:
    """Memoria disponible ahora (None si no se puede saber en este sistema)."""
    try:
        with open("/proc/meminfo", encoding="ascii") as f:
            for linea in f:
                if linea.startswith("MemAvailable:"):
                    return int(linea.split()[1]) // 1024
    except OSError:
        pass
    try:
        if os.name == "nt":
            import ctypes

            class M(ctypes.Structure):
                _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong), ("ullTotalPhys", ctypes.c_ulonglong), ("ullAvailPhys", ctypes.c_ulonglong),
                            ("ullTotalPageFile", ctypes.c_ulonglong), ("ullAvailPageFile", ctypes.c_ulonglong), ("ullTotalVirtual", ctypes.c_ulonglong),
                            ("ullAvailVirtual", ctypes.c_ulonglong), ("ullAvailExtendedVirtual", ctypes.c_ulonglong)]
            m = M()
            m.dwLength = ctypes.sizeof(M)
            ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
            return int(m.ullAvailPhys // (1024 * 1024))
        return int(os.sysconf("SC_PHYS_PAGES") * os.sysconf("SC_PAGE_SIZE") // (1024 * 1024) * 0.6)       # aproximado: 60 % del total
    except (OSError, ValueError, AttributeError):
        return None


def entra_en_memoria(herramienta: str) -> bool:
    """¿Hay memoria para correr este modelo sin que el sistema mate el proceso? `KERNEL_OJOS_PESADOS=1` lo fuerza."""
    if os.environ.get("KERNEL_OJOS_PESADOS") == "1":
        return True
    pide = catalogo.CATALOGO.get(herramienta, {}).get("ram_mb", 0)
    libre = memoria_libre_mb()
    return libre is None or libre >= pide + 1500


IMAGENET_MEDIA = np.array([0.485, 0.456, 0.406], np.float32)
IMAGENET_DESVIO = np.array([0.229, 0.224, 0.225], np.float32)


def u8(rgb) -> np.ndarray:
    a = np.asarray(rgb)
    if a.dtype == np.uint8:
        return a
    return (np.clip(a.astype(np.float32), 0, 1) * 255.0 + 0.5).astype(np.uint8)


def redimensionar(img: np.ndarray, w: int, h: int, suave: bool = True) -> np.ndarray:
    import cv2
    if img.shape[1] == w and img.shape[0] == h:
        return img
    interp = cv2.INTER_LINEAR if (w >= img.shape[1] or suave is False) else cv2.INTER_AREA
    return cv2.resize(img, (int(w), int(h)), interpolation=interp)


def agrandar_para_ver(rgb_u8: np.ndarray, lado_min: int = 768) -> tuple[np.ndarray, float]:
    """El pixel art chico se agranda (vecino más próximo) antes de mirarlo con redes entrenadas en imágenes grandes."""
    import cv2
    h, w = rgb_u8.shape[:2]
    lado = max(h, w)
    if lado >= lado_min:
        return rgb_u8, 1.0
    k = int(np.ceil(lado_min / lado))
    return cv2.resize(rgb_u8, (w * k, h * k), interpolation=cv2.INTER_NEAREST), float(k)
