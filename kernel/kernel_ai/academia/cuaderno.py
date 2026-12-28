"""El cuaderno del alumno: lo ÚNICO (junto con el cerebro) que pasa de un nivel a otro. Son datos de dibujo: paleta, partes, posiciones, reglas e instrucciones.
No entra ningún bitmap: las instrucciones se validan con las reglas del lienzo y se mide cuánto se explica de a píxel suelto (copiar de a un punto es calcar)."""
from __future__ import annotations

import json

import numpy as np

from ..core.errors import UserError
from ..character.replica import paint, vector
from . import lienzo

VERSION = 1
ETAPAS = ("fondo", "silueta", "partes", "sombras", "contorno", "trazos", "detalle")
NOMBRE_ETAPA = {"fondo": "Fondo", "silueta": "Silueta (boceto)", "partes": "Partes (colores planos)", "sombras": "Sombras y luces",
                "contorno": "Contorno", "trazos": "Pinceladas", "detalle": "Detalles"}
MAX_PUNTUAL_PIXEL = 0.08            # a lo sumo el 8 % de la imagen se puede anotar con manchas de 1–2 píxeles


class Cuaderno:
    def __init__(self, size, modo: str = "pixel"):
        self.size = [int(size[0]), int(size[1])]
        self.modo = modo
        self.paleta: list = []
        self.partes: list = []                  # [{"nombre", "es", "caja", "z"}]
        self.anclas: dict = {}
        self.luz: dict = {}
        self.reglas: list = []                  # reglas de estilo que se aplicaron o descubrieron
        self.notas: list = []                   # {"op", "etapa", "z", "nivel", "parte"}
        self._indice: dict = {}

    # ----------------------------------------------------------------------------------------------- paleta y notas
    def color(self, rgb) -> int:
        k = tuple(int(v) for v in rgb)
        if k not in self._indice:
            self._indice[k] = len(self.paleta)
            self.paleta.append(list(k))
        return self._indice[k]

    def parte(self, nombre: str, es: str | None = None, caja=None, z: int = 0) -> int:
        for i, p in enumerate(self.partes):
            if p["nombre"] == nombre:
                return i
        self.partes.append({"nombre": nombre, "es": es or nombre, "caja": [int(v) for v in caja] if caja else None, "z": int(z)})
        return len(self.partes) - 1

    def anotar(self, etapa: str, op: list, *, z: int = 0, nivel: int = 1, parte: int = -1) -> dict:
        if etapa not in ETAPAS:
            raise UserError(f"etapa desconocida: {etapa}")
        n = {"op": op, "etapa": etapa, "z": int(z), "nivel": int(nivel), "parte": int(parte)}
        self.notas.append(n)
        return n

    def quitar(self, nota: dict) -> None:
        self.notas.remove(nota)

    def ordenadas(self, hasta: str | None = None) -> list:
        idx = {e: i for i, e in enumerate(ETAPAS)}
        lim = idx[hasta] if hasta else len(ETAPAS)
        sel = [(idx[n["etapa"]], n["z"], i, n) for i, n in enumerate(self.notas) if idx[n["etapa"]] <= lim]
        return [n for *_, n in sorted(sel, key=lambda t: t[:3])]

    def instrucciones(self, hasta: str | None = None) -> list:
        return [n["op"] for n in self.ordenadas(hasta)]

    # ----------------------------------------------------------------------------------------------- dibujar
    def lienzo_nuevo(self) -> lienzo.Lienzo:
        return lienzo.Lienzo(self.size, self.paleta or [[0, 0, 0]])

    def dibujar(self, hasta: str | None = None) -> np.ndarray:
        lz = lienzo.Lienzo(self.size, self.paleta or [[0, 0, 0]])
        for op in self.instrucciones(hasta):
            lz.aplicar(op)
        return lz.imagen()

    def etapas_usadas(self) -> list:
        return [e for e in ETAPAS if any(n["etapa"] == e for n in self.notas)]

    # ----------------------------------------------------------------------------------------------- controles
    def puntual(self) -> float:
        """Fracción de la imagen anotada con manchas de 1 o 2 píxeles (o pinceladas de un punto: finas y de 1 px o menos)."""
        w, h = self.size
        chicos = 0
        for n in self.notas:
            op = n["op"]
            if op[0] == "trazo":
                if op[7] <= 15 and paint.stroke_length(op[1:7]) <= 1.0:
                    chicos += 1
                continue
            if op[0] in ("detalle", "forma"):
                anillos = op[1] if op[0] == "detalle" else op[2]
                for r in anillos:
                    area = abs(vector._area2(r)) / 2.0
                    if area <= 2:
                        chicos += area
        return float(chicos) / float(max(1, w * h))

    def validar(self) -> dict:
        problemas = []
        try:
            lienzo.validar(self.size, self.paleta or [[0, 0, 0]], [n["op"] for n in self.notas])
        except UserError as e:
            problemas.append(str(e))
        p = self.puntual()
        if p > MAX_PUNTUAL_PIXEL:
            problemas.append(f"el {p:.0%} de la imagen está anotado de a un punto: eso es calcar, no dibujar")
        return {"ok": not problemas, "problemas": problemas, "puntual": round(p, 4)}

    # ----------------------------------------------------------------------------------------------- guardar
    def a_dict(self) -> dict:
        """Las pinceladas van como filas de números (son miles); lo demás tal cual. El orden de las notas se conserva."""
        notas, filas = [], []
        for n in self.notas:
            if n["op"][0] == "trazo" and n["etapa"] == "trazos":
                filas.append([len(notas) + len(filas), n["z"], n["nivel"], *n["op"][1:]])
            else:
                notas.append(n)
        return {"version": VERSION, "size": self.size, "modo": self.modo, "paleta": self.paleta, "partes": self.partes, "anclas": self.anclas,
                "luz": self.luz, "reglas": self.reglas, "notas": notas, "pinceladas": filas}

    @classmethod
    def de_dict(cls, d: dict) -> "Cuaderno":
        if d.get("version") != VERSION:
            raise UserError("versión de cuaderno desconocida")
        c = cls(d["size"], d.get("modo", "pixel"))
        c.paleta = [list(map(int, x)) for x in d.get("paleta", [])]
        c._indice = {tuple(x): i for i, x in enumerate(c.paleta)}
        c.partes, c.anclas, c.luz, c.reglas = d.get("partes", []), d.get("anclas", {}), d.get("luz", {}), d.get("reglas", [])
        notas = list(d.get("notas", []))
        for f in sorted(d.get("pinceladas", []), key=lambda f: f[0]):
            notas.insert(f[0], {"op": ["trazo", *f[3:]], "etapa": "trazos", "z": f[1], "nivel": f[2], "parte": -1})
        c.notas = notas
        return c

    def texto(self) -> str:
        return json.dumps(self.a_dict(), ensure_ascii=False, separators=(",", ":"), sort_keys=True)

    def tamano(self) -> dict:
        por_op: dict = {}
        for n in self.notas:
            por_op[n["op"][0]] = por_op.get(n["op"][0], 0) + 1
        return {"instrucciones": len(self.notas), "bytes": len(self.texto().encode("utf-8")), "por_tipo": por_op, "colores": len(self.paleta)}
