"""El diccionario en uso: la base de fábrica (solo lectura) más lo que Kernel fue aprendiendo en KERNEL_HOME.

Capas, de la que manda a la que menos: corrección de la persona → aprendida para este proyecto → aprendida general → base de fábrica (con sus regionalismos).
Si la base no está (no se descargó al armar el programa), se informa en `estado()` y nada se rompe: simplemente no se sabe."""
from __future__ import annotations

import os
import re
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path

from ..core import paths
from . import clases as C

BASE = Path(__file__).resolve().parents[1] / "data" / "lengua.sqlite"
# clases que un juego puede dibujar o usar: ante varias acepciones de una palabra («hacha»: vela, herramienta, arma) pesan más
_DE_JUEGO = ("ropa", "calzado", "accesorio", "arma", "herramienta", "aparato", "recipiente", "mueble", "vehiculo", "edificio", "animal", "planta", "comida")

_PROPIO = """
CREATE TABLE IF NOT EXISTS aprendida(lang TEXT, clave TEXT, palabra TEXT, pos TEXT, glosa TEXT, clase TEXT, origen TEXT, fuente TEXT,
  confianza REAL, proyecto TEXT NOT NULL DEFAULT '', fecha REAL, PRIMARY KEY(lang, clave, origen, proyecto, glosa));
"""


@dataclass
class Acepcion:
    palabra: str
    lang: str
    pos: str
    glosa: str
    clase: str = ""
    region: str = ""
    trad: str = ""
    fuente: str = ""
    origen: str = "base"               # base | aprendida | correccion
    confianza: float = 0.9
    orden: int = 1

    def to_dict(self) -> dict:
        return dict(self.__dict__)


def ruta_base() -> Path:
    return Path(os.environ.get("KERNEL_LENGUA") or BASE)


class Diccionario:
    def __init__(self, base: Path | None = None, home: Path | None = None):
        self.base = Path(base) if base else ruta_base()
        self.propio = (Path(home) if home else paths.home()) / "lengua.sqlite"
        self._local = threading.local()

    # ---------------------------------------------------------------- conexiones (una por hilo)
    def _base(self):
        c = getattr(self._local, "base", None)
        if c is None and self.base.is_file():
            c = self._local.base = sqlite3.connect(f"file:{self.base.as_posix()}?mode=ro", uri=True, check_same_thread=False)
        return c

    def _propio(self):
        c = getattr(self._local, "propio", None)
        if c is None:
            self.propio.parent.mkdir(parents=True, exist_ok=True)
            c = self._local.propio = sqlite3.connect(self.propio, timeout=10, check_same_thread=False)
            c.executescript(_PROPIO)
        return c

    def estado(self) -> dict:
        b = self._base()
        meta = dict(b.execute("SELECT k, v FROM meta")) if b else {}
        aprendidas = self._propio().execute("SELECT COUNT(DISTINCT lang || clave) FROM aprendida").fetchone()[0]
        return {"base": bool(b), "palabras_es": int(meta.get("n_es", 0)), "palabras_en": int(meta.get("n_en", 0)), "formas": int(meta.get("n_formas", 0)),
                "aprendidas": aprendidas, "licencias": meta.get("licencias", "")}

    # ---------------------------------------------------------------- consulta
    def lemas(self, palabra: str, lang: str) -> list[str]:
        """Las formas base posibles de una palabra escrita en plural o conjugada."""
        b, k = self._base(), C.clave(palabra)
        out = [r[0] for r in b.execute("SELECT lema FROM forma WHERE lang=? AND clave=? LIMIT 12", (lang, k))] if b else []
        finales = (("ces", "z"), ("es", ""), ("s", "")) if lang == "es" else (("ies", "y"), ("es", ""), ("s", ""))
        out += [k[: -len(f)] + r for f, r in finales if k.endswith(f) and len(k) - len(f) > 2]
        return list(dict.fromkeys(out))

    def _directas(self, palabra: str, lang: str, proyecto: str) -> list[Acepcion]:
        k = C.clave(palabra)
        out = [Acepcion(p, lang, pos, g, cl, "", "", f, o, conf) for p, pos, g, cl, o, f, conf in self._propio().execute(
            "SELECT palabra, pos, glosa, clase, origen, fuente, confianza FROM aprendida WHERE lang=? AND clave=? AND proyecto IN ('', ?) "
            "ORDER BY origen='correccion' DESC, proyecto DESC, confianza DESC, fecha DESC", (lang, k, proyecto))]
        b = self._base()
        if b:
            filas = b.execute("SELECT palabra, pos, glosa, clase, region, trad, fuente, acep FROM entrada WHERE lang=? AND clave=? ORDER BY acep", (lang, k)).fetchall()
            exactas = [f for f in filas if f[0].lower() == palabra.lower()]        # «él» no es «el»: si está escrita tal cual, esa manda
            out += [Acepcion(p, lang, pos, g, cl, reg, tr, fu, "base", 0.9, n) for p, pos, g, cl, reg, tr, fu, n in (exactas or filas)]
        return out

    def buscar(self, palabra: str, lang: str | None = None, proyecto: str = "") -> list[Acepcion]:
        """Todas las acepciones conocidas. Con `lang=None` prueba español y después inglés."""
        palabra = (palabra or "").strip()
        if not palabra:
            return []
        for idioma in ([lang] if lang else ["es", "en"]):
            out = self._directas(palabra, idioma, proyecto)
            for lema in self.lemas(palabra, idioma):
                if C.clave(lema) != C.clave(palabra):
                    out += self._directas(lema, idioma, proyecto)
            if out:
                return out
        return []

    def existe(self, palabra: str, proyecto: str = "") -> bool:
        k = C.clave(palabra)
        b = self._base()
        if b and b.execute("SELECT 1 FROM forma WHERE clave=? AND lang IN ('es','en') LIMIT 1", (k,)).fetchone():
            return True
        return bool(self.buscar(palabra, proyecto=proyecto))

    def elegir(self, palabra: str, contexto: str = "", lang: str | None = None, proyecto: str = "") -> Acepcion | None:
        """La acepción que mejor encaja en lo que la persona está pidiendo. Las correcciones y lo aprendido mandan sobre la base."""
        todas = self.buscar(palabra, lang, proyecto)
        if not todas:
            return None
        ctx = {w for w in re.findall(r"[^\W\d_]{4,}", C.clave(contexto)) if w != C.clave(palabra)}

        def nota(a: Acepcion) -> float:
            n = {"correccion": 1000.0, "aprendida": 100.0}.get(a.origen, 0.0)
            n += 2.0 * len(ctx & set(re.findall(r"[^\W\d_]{4,}", C.clave(a.glosa))))
            if a.clase in _DE_JUEGO:
                n += 3.0
            if a.pos == "noun":
                n += 2.0
            return n - 0.3 * a.orden

        return max(todas, key=nota)

    # ---------------------------------------------------------------- aprender
    def guardar(self, palabra: str, lang: str, glosa: str, *, pos: str = "noun", clase: str = "", fuente: str = "", confianza: float = 0.6,
                proyecto: str = "", origen: str = "aprendida") -> None:
        if clase and clase not in C.CLASES:
            raise ValueError(f"clase desconocida: {clase}")
        if not palabra.strip() or not glosa.strip():
            raise ValueError("para aprender una palabra hacen falta la palabra y qué significa")
        con = self._propio()
        con.execute("INSERT OR REPLACE INTO aprendida VALUES(?,?,?,?,?,?,?,?,?,?,?)",
                    (lang, C.clave(palabra), palabra.strip(), pos, glosa.strip()[:600], clase, origen, fuente, float(confianza), proyecto, time.time()))
        con.commit()

    def corregir(self, palabra: str, lang: str, glosa: str, clase: str = "", proyecto: str = "") -> None:
        """Lo que dice la persona sobre una palabra pisa a cualquier fuente."""
        self.guardar(palabra, lang, glosa, clase=clase, fuente="la persona", confianza=1.0, proyecto=proyecto, origen="correccion")

    def olvidar(self, palabra: str, lang: str) -> int:
        con = self._propio()
        n = con.execute("DELETE FROM aprendida WHERE lang=? AND clave=?", (lang, C.clave(palabra))).rowcount
        con.commit()
        return n
