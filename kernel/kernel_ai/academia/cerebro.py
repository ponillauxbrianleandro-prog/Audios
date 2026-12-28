"""El cerebro: reglas y estadísticas de estilo aprendidas al terminar cada imagen. No es una red generativa ni guarda imágenes: guarda patrones
(contornos, de qué lado van las sombras y con qué ancho, cómo cambia un color en sombra, qué partes suelen aparecer y dónde), con su origen y confianza.

El alumno aplica primero lo que ya aprendió: por eso con el cerebro entrenado anota menos y mira menos en una imagen nueva del mismo estilo."""
from __future__ import annotations

import time
from pathlib import Path

from ..core import paths
from ..core.jsonio import read_json, write_json

VERSION = 1


class Cerebro:
    def __init__(self, ruta=None):
        self.ruta = Path(ruta) if ruta else paths.sub("cerebro") / "cerebro.json"
        d = read_json(self.ruta) if self.ruta.exists() else None
        if d and d.get("version") != VERSION:
            d = None
        self.d = d or {"version": VERSION, "imagenes": [], "contorno": {}, "sombra": {}, "rampas": {"sombra": [], "luz": []}, "partes": {},
                       "historial": [], "casos": []}

    # ----------------------------------------------------------------------------------------------- consultar
    def conocimientos(self) -> int:
        return len(self.d["contorno"]) + len(self.d["sombra"]) + len(self.d["partes"])

    def hipotesis_contorno(self) -> list:
        """Modos de contorno vistos, del más frecuente al menos ("silueta", "partes")."""
        return [m for m, _ in sorted(self.d["contorno"].items(), key=lambda kv: -kv[1]["veces"])]

    def hipotesis_sombra(self) -> list:
        """(tipo, lx, ly, ancho) vistos, del más frecuente al menos."""
        out = []
        for k, _ in sorted(self.d["sombra"].items(), key=lambda kv: -kv[1]["veces"]):
            tipo, lx, ly, n = k.split(",")
            out.append((tipo, int(lx), int(ly), int(n)))
        return out

    def rampa(self, tipo: str) -> list | None:
        """Cambio medio (ΔL, Δa, Δb en OKLab) entre un color y su sombra o su luz."""
        r = self.d["rampas"].get(tipo) or []
        if not r:
            return None
        n = len(r)
        return [sum(v[i] for v in r) / n for i in range(3)]

    def parte(self, nombre: str) -> dict | None:
        return self.d["partes"].get(nombre)

    def proporciones_para(self, cabeza: float) -> dict | None:
        """Largo de piernas y de torso aprendidos de personajes enteros con una cabeza parecida (el mismo estilo de proporciones)."""
        v = [p for p in self.d.get("proporciones", []) if abs(p["cabeza"] - cabeza) < 0.15]
        if not v:
            return None
        return {k: float(sorted(p.get(k, 1.0) for p in v)[len(v) // 2]) for k in ("piernas", "torso")}

    def aprender_proporciones(self, firma: str, cabeza: float, piernas: float, torso: float = 1.0) -> bool:
        lista = self.d.setdefault("proporciones", [])
        if any(p.get("firma") == firma for p in lista):
            return False
        lista.append({"firma": firma, "cabeza": round(float(cabeza), 3), "piernas": round(float(piernas), 3), "torso": round(float(torso), 3),
                      "fecha": time.strftime("%Y-%m-%d")})
        del lista[:-300]
        self.guardar()
        return True

    # ----------------------------------------------------------------------------------------------- aprender
    def aprender(self, firma: str, hallazgos: dict) -> list:
        """Incorpora lo descubierto en UNA imagen terminada (repetir la misma no suma dos veces). -> frases de lo aprendido."""
        if firma in self.d["imagenes"]:
            return []
        self.d["imagenes"].append(firma)
        nuevo = []
        hoy = time.strftime("%Y-%m-%d")
        for modo, cuota in hallazgos.get("contorno", {}).items():
            e = self.d["contorno"].setdefault(modo, {"veces": 0, "desde": hoy, "cuota": 0.0})
            if e["veces"] == 0:
                nuevo.append(f"contorno de 1 px alrededor de {'la figura' if modo == 'silueta' else 'cada parte'}")
            e["veces"] += 1
            e["cuota"] = round((e["cuota"] * (e["veces"] - 1) + cuota) / e["veces"], 3)
        for tipo, lx, ly, n in hallazgos.get("sombra", []):
            k = f"{tipo},{lx},{ly},{n}"
            e = self.d["sombra"].setdefault(k, {"veces": 0, "desde": hoy})
            if e["veces"] == 0:
                lado = {(1, 1): "abajo a la derecha", (-1, 1): "abajo a la izquierda", (0, 1): "abajo", (1, 0): "a la derecha", (-1, 0): "a la izquierda",
                        (1, -1): "arriba a la derecha", (-1, -1): "arriba a la izquierda", (0, -1): "arriba"}
                nuevo.append(f"{'sombra' if tipo == 'sombra' else 'luz'} de {n} px con la luz desde {lado.get((lx, ly), '?')}")
            e["veces"] += 1
        for tipo in ("sombra", "luz"):
            vals = hallazgos.get("rampas", {}).get(tipo, [])
            if vals:
                if not self.d["rampas"][tipo]:
                    nuevo.append(f"cómo cambia un color en {tipo}")
                self.d["rampas"][tipo] = (self.d["rampas"][tipo] + [list(map(float, v)) for v in vals])[-500:]
        for nombre, info in hallazgos.get("partes", {}).items():
            e = self.d["partes"].setdefault(nombre, {"veces": 0, "desde": hoy, "rel": []})
            if e["veces"] == 0:
                nuevo.append(f"parte nueva: {info.get('es', nombre)}")
            e["veces"] += 1
            e["rel"] = (e["rel"] + [info.get("rel")])[-50:] if info.get("rel") else e["rel"]
            e["es"] = info.get("es", nombre)
        self.d["historial"] = (self.d["historial"] + [{"fecha": hoy, "imagen": firma[:16], "aprendido": nuevo}])[-200:]
        self.guardar()
        return nuevo

    def recordar_caso(self, firma: str, cuaderno: str, dibujo: str) -> None:
        """Un caso terminado: dónde está su cuaderno y la huella del dibujo, para repasarlo."""
        self.d["casos"] = ([c for c in self.d["casos"] if c["firma"] != firma] + [{"firma": firma, "cuaderno": cuaderno, "dibujo": dibujo}])[-200:]
        self.guardar()

    def repaso(self, cuantos: int = 3) -> list:
        """Vuelve a dibujar casos viejos desde su cuaderno (sin referencia) y comprueba que salgan iguales."""
        from .cuaderno import Cuaderno
        from .lienzo import firma
        out = []
        casos = self.d["casos"]
        if not casos:
            return out
        inicio = int(time.time()) % len(casos)
        for c in (casos[inicio:] + casos[:inicio])[:cuantos]:
            p = Path(c["cuaderno"])
            if not p.exists():
                out.append({"firma": c["firma"][:16], "estado": "falta el cuaderno"})
                continue
            img = Cuaderno.de_dict(read_json(p)).dibujar()
            out.append({"firma": c["firma"][:16], "estado": "igual" if firma(img) == c["dibujo"] else "distinto"})
        return out

    def guardar(self) -> None:
        self.ruta.parent.mkdir(parents=True, exist_ok=True)
        write_json(self.ruta, self.d)

    def resumen(self) -> dict:
        return {"imagenes": len(self.d["imagenes"]), "contorno": self.d["contorno"], "sombra": self.d["sombra"],
                "rampas": {k: len(v) for k, v in self.d["rampas"].items()}, "partes": {k: v["veces"] for k, v in self.d["partes"].items()}}
