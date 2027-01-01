"""El visor: el ÚNICO que tiene la referencia. El alumno le pide miradas (cada nivel tiene su presupuesto y queda registrada cada una). El juez vive de este lado.

`VisorProceso` lo corre en otro proceso de Python: la referencia ni siquiera está en la memoria del alumno. Donde no se puede lanzar otro Python (Android,
ejecutable) se usa `Visor` en el mismo proceso y el sello lo dice."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import numpy as np

from ..core.errors import UserError
from . import juez, niveles

LADO_VISTAZO = 48
DE_ERROR = 5.0                                  # en pintado, un píxel con ΔE2000 mayor cuenta como error a reconocer


def error_mask(ref: np.ndarray, dibujo: np.ndarray, modo: str) -> np.ndarray:
    if modo == "pixel":
        return ~(ref == dibujo).all(-1)
    from scipy import ndimage as ndi
    de = juez.de2000(juez.lab(ref), juez.lab(dibujo))
    return ndi.uniform_filter(de, 3) > DE_ERROR


class Visor:
    def __init__(self, limpio: np.ndarray, *, crudo: np.ndarray | None = None, modo: str | None = None, ojos: bool = True):
        self._ref = np.ascontiguousarray(limpio[..., :3], np.uint8)
        self._crudo = crudo
        self.h, self.w = self._ref.shape[:2]
        self.modo = modo or juez.modo_de(self._ref)
        self.ojos = ojos
        self.nivel = 0
        self.usadas = 0
        self.registro: list = []
        self._veredicto: dict | None = None
        self._cache: dict = {}

    def info(self) -> dict:
        return {"size": [self.w, self.h], "modo": self.modo}

    def empezar(self, n: int) -> dict:
        self.nivel, self.usadas, self._veredicto = int(n), 0, None
        self.registro.append({"nivel": int(n), "miradas": []})
        d = dict(niveles.nivel(n))
        d["ventana_px"] = list(niveles.ventana_px(n, self.w, self.h))
        d["ventana"] = list(d["ventana"])
        return d

    def _anotar(self, tipo, caja=None):
        self.registro[-1]["miradas"].append({"tipo": tipo, "caja": caja})

    def ver_todo(self) -> np.ndarray:
        if not niveles.nivel(self.nivel)["completa"]:
            raise UserError(f"en el nivel {self.nivel} la referencia no se puede ver entera")
        self._anotar("completa", [0, 0, self.w, self.h])
        return self._ref.copy()

    def mirar(self, caja) -> np.ndarray:
        cfg = niveles.nivel(self.nivel)
        vw, vh = niveles.ventana_px(self.nivel, self.w, self.h)
        if not vw:
            raise UserError(f"en el nivel {self.nivel} no hay miradas")
        x0, y0, x1, y1 = (int(v) for v in caja)
        x0, y0, x1, y1 = max(0, x0), max(0, y0), min(self.w, x1), min(self.h, y1)
        if x1 <= x0 or y1 <= y0:
            raise UserError("la mirada cae fuera de la imagen")
        if not cfg["completa"] and (x1 - x0 > vw or y1 - y0 > vh):
            raise UserError(f"en el nivel {self.nivel} cada mirada es de a lo sumo {vw}×{vh}")
        if cfg["miradas"] is not None and self.usadas >= cfg["miradas"]:
            raise UserError(f"se terminaron las {cfg['miradas']} miradas del nivel {self.nivel}")
        self.usadas += 1
        self._anotar("ventana", [x0, y0, x1, y1])
        return self._ref[y0:y1, x0:x1].copy()

    def vistazo(self) -> np.ndarray:
        cfg = niveles.nivel(self.nivel)
        if not cfg.get("vistazo"):
            raise UserError(f"en el nivel {self.nivel} no hay vistazo")
        if self.usadas >= 1:
            raise UserError("el vistazo es uno solo")
        self.usadas += 1
        self._anotar("vistazo", None)
        from ..vision.imageio import area_resize
        f = LADO_VISTAZO / max(self.w, self.h)
        return np.rint(area_resize(self._ref, (max(1, int(round(self.w * f))), max(1, int(round(self.h * f)))))).astype(np.uint8)

    def posiciones(self) -> dict:
        if not niveles.nivel(self.nivel).get("posiciones"):
            raise UserError(f"en el nivel {self.nivel} no se dan posiciones")
        self._anotar("posiciones", None)
        return self._calcular_posiciones()

    def _calcular_posiciones(self) -> dict:
        if "posiciones" in self._cache:
            return self._cache["posiciones"]
        out: dict = {}
        if self.ojos:
            from ..ojos import sesion
            if sesion.disponible("pose"):
                from ..ojos import pose
                grande, k = sesion.agrandar_para_ver(self._ref, 768)          # los mismos ojos que usa el alumno para mirar
                r = pose.puntos(grande)
                for n, v in pose.como_dict(r, 0.3).items():
                    if not n.startswith(("mano", "cara_")):
                        out[n] = [round(float(v[0]) / k, 1), round(float(v[1]) / k, 1)]
                sesion.liberar("pose")
                if "ojo_i" in out and "ojo_d" in out:
                    a, b = np.array(out["ojo_i"]), np.array(out["ojo_d"])
                    d = float(np.linalg.norm(a - b))
                    out["frente"] = [round(float((a[0] + b[0]) / 2), 1), round(float((a[1] + b[1]) / 2 - 0.9 * d), 1)]
        self._cache["posiciones"] = out
        return out

    def juzgar(self, dibujo: np.ndarray) -> dict:
        d = np.asarray(dibujo, np.uint8)
        clave = d.tobytes()
        if self._cache.get("juzgado") != clave:
            self._cache["juzgado"], self._cache["veredicto"] = clave, juez.juzgar(self._ref, d, self.modo, archivo=self._crudo, ojos=self.ojos)
        self._veredicto = json.loads(json.dumps(self._cache["veredicto"]))
        self._dibujo = d.copy()
        return self._veredicto

    def revelar(self) -> np.ndarray:
        """Solo después de entregar y no pasar: para reconocer los errores."""
        if self._veredicto is None:
            raise UserError("primero hay que entregar")
        if self._veredicto["verde"]:
            raise UserError("si pasó no hace falta mirar")
        self._anotar("revelacion", None)
        return self._ref.copy()

    def faltan(self, cajas: list) -> int:
        """Cuántos píxeles equivocados quedan sin señalar. No dice cuáles son."""
        if self._veredicto is None:
            raise UserError("primero hay que entregar")
        mal = error_mask(self._ref, self._dibujo, self.modo)
        for x0, y0, x1, y1 in cajas:
            mal[max(0, int(y0)):max(0, int(y1)), max(0, int(x0)):max(0, int(x1))] = False
        return int(mal.sum())

    def bitacora(self) -> list:
        return self.registro

    def cerrar(self) -> None:
        pass


# ------------------------------------------------------------------------------------------------------------------ proceso aparte
def _enviar(f, obj: dict, arrays=()):
    meta = [{"shape": list(a.shape), "dtype": str(a.dtype)} for a in arrays]
    f.write((json.dumps({**obj, "arrays": meta}) + "\n").encode("utf-8"))
    for a in arrays:
        f.write(np.ascontiguousarray(a).tobytes())
    f.flush()


def _recibir(f):
    linea = f.readline()
    if not linea:
        raise EOFError
    obj = json.loads(linea.decode("utf-8"))
    arrays = []
    for m in obj.pop("arrays", []):
        n = int(np.prod(m["shape"])) * np.dtype(m["dtype"]).itemsize
        buf = b""
        while len(buf) < n:
            trozo = f.read(n - len(buf))
            if not trozo:
                raise EOFError
            buf += trozo
        arrays.append(np.frombuffer(buf, m["dtype"]).reshape(m["shape"]))
    return obj, arrays


METODOS = ("info", "empezar", "ver_todo", "mirar", "vistazo", "posiciones", "juzgar", "revelar", "faltan", "bitacora")


def servir(ruta_ref: str, limpiar: bool, ojos: bool) -> None:
    """Bucle del proceso del visor: abre la referencia y contesta pedidos por la entrada estándar."""
    entrada, salida = sys.stdin.buffer, sys.stdout.buffer
    sys.stdout = sys.stderr                                        # nada de prints sueltos en el canal
    try:
        v = abrir_local(ruta_ref, limpiar=limpiar, ojos=ojos)
        _enviar(salida, {"ok": True})
    except Exception as e:  # noqa: BLE001
        _enviar(salida, {"ok": False, "error": str(e)})
        return
    while True:
        try:
            pedido, arrays = _recibir(entrada)
        except EOFError:
            return
        m = pedido.get("m")
        if m == "salir":
            return
        try:
            if m not in METODOS:
                raise UserError("pedido desconocido")
            args = list(pedido.get("a", [])) + list(arrays)
            r = getattr(v, m)(*args)
            if isinstance(r, np.ndarray):
                _enviar(salida, {"ok": True, "tipo": "array"}, [r])
            else:
                _enviar(salida, {"ok": True, "tipo": "json", "r": r})
        except Exception as e:  # noqa: BLE001
            _enviar(salida, {"ok": False, "error": str(e), "usuario": isinstance(e, UserError)})


def abrir_local(ruta_ref, *, limpiar: bool = True, ojos: bool = True) -> Visor:
    from ..vision.imageio import load_rgb
    rgb, _ = load_rgb(Path(ruta_ref))
    crudo = (np.clip(rgb * 255.0 + 0.5, 0, 255)).astype(np.uint8)
    limpio = juez.limpiar_arte(crudo)[0] if limpiar else crudo
    return Visor(limpio, crudo=crudo, ojos=ojos)


class VisorProceso:
    """El mismo visor, del otro lado de un tubo."""

    def __init__(self, ruta_ref, *, limpiar: bool = True, ojos: bool = True):
        raiz = str(Path(__file__).resolve().parents[2])
        codigo = ("import sys; sys.path.insert(0, sys.argv[1]); from kernel_ai.academia import visor; "
                  "visor.servir(sys.argv[2], sys.argv[3] == '1', sys.argv[4] == '1')")
        self._p = subprocess.Popen([sys.executable, "-c", codigo, raiz, str(Path(ruta_ref).resolve()), "1" if limpiar else "0", "1" if ojos else "0"],
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=dict(os.environ))
        r, _ = _recibir(self._p.stdout)
        if not r.get("ok"):
            self.cerrar()
            raise UserError(f"el visor no pudo abrir la referencia: {r.get('error')}")

    def _pedir(self, m, *a, arrays=()):
        _enviar(self._p.stdin, {"m": m, "a": list(a)}, arrays)
        r, arr = _recibir(self._p.stdout)
        if not r.get("ok"):
            raise UserError(r.get("error", "error del visor"))
        return arr[0].copy() if r.get("tipo") == "array" else r.get("r")

    def info(self):
        return self._pedir("info")

    def empezar(self, n):
        return self._pedir("empezar", int(n))

    def ver_todo(self):
        return self._pedir("ver_todo")

    def mirar(self, caja):
        return self._pedir("mirar", [int(v) for v in caja])

    def vistazo(self):
        return self._pedir("vistazo")

    def posiciones(self):
        return self._pedir("posiciones")

    def juzgar(self, dibujo):
        return self._pedir("juzgar", arrays=[np.asarray(dibujo, np.uint8)])

    def revelar(self):
        return self._pedir("revelar")

    def faltan(self, cajas):
        return self._pedir("faltan", [[int(v) for v in c] for c in cajas])

    def bitacora(self):
        return self._pedir("bitacora")

    def cerrar(self):
        if self._p.poll() is None:
            try:
                _enviar(self._p.stdin, {"m": "salir"})
                self._p.wait(timeout=20)
            except Exception:  # noqa: BLE001
                self._p.kill()                    # es el proceso que esta clase lanzó


def abrir(ruta_ref, *, limpiar: bool = True, ojos: bool = True, aparte: bool | None = None):
    from ..aislado import hay_python_aparte
    aparte = hay_python_aparte() if aparte is None else aparte
    return VisorProceso(ruta_ref, limpiar=limpiar, ojos=ojos) if aparte else abrir_local(ruta_ref, limpiar=limpiar, ojos=ojos)
