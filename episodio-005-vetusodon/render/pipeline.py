#!/usr/bin/env python3
"""Compositor v5: un fotograma final (1920×1080, uint8) de cualquier plano de `planos.json`.

  from pipeline import Pipeline
  P = Pipeline()
  img = P.final(i, t)              # i = índice del plano en planos.json, t = segundos desde el inicio del plano → uint8 (1080, 1920, 3)

Cada plano se dibuja a 1280×720 con su motor (paisaje multiplano · libreta/infografía · intro · gag sobre paisaje · hotel), pasa por el
color script de la escena (`color_script.py`: dominante · hojas/luz · amarillo, sin gris/blanco/negro), se escala a 1080p y recibe la identidad
de canal: transición de papel rasgado en colores del libro (o pasar de página en cambio de capítulo) al entrar en una escena y globos/datos/citas
de científicos. SIN marco de diario ni pestaña de capítulo (el marco queda solo en las animaciones de la mascota: gag y cameos).
"""
import json
import os
import sys
from pathlib import Path

import cv2
import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import color_script as CS  # noqa: E402  (3 roles de color por escena; reemplaza el tritono de gradiente.py)
import identidad  # noqa: E402
import tiempos_v4 as TV  # noqa: E402

FPS = 24
W0, H0 = 1280, 720
OW, OH = 1920, 1080
TR_DUR = 0.50                      # transición de entrada de escena (coincide con LEAD_ESC de la línea de tiempo)
FUERZA_LIB = 0.86                  # el cuaderno/infografía también usa los 3 roles (menos fuerza: conserva algo de la tinta)
NORM_LIB = (0.26, 0.93)               # L OKLab: tinta oscura → papel claro (fijo: las láminas se dibujan con el tiempo)
CAPITULOS = {"04": (1, "Lo que quedó en el cajón"), "08": (2, "Quién era Vetusodon"), "11": (3, "Un día en el Karoo"),
             "17": (4, "Lo que dicen los huesos"), "25": (5, "Los vecinos del valle"), "28": (6, "El peor día de la historia"),
             "33": (7, "Lo que nos dejó")}
GLOBO_DUR = 5.4
NORM_JSON = AQUI / "norm_planos_v2.json"      # caché propia del color script v2


def _suave(u):
    u = float(np.clip(u, 0, 1))
    return u * u * (3 - 2 * u)


def _rampa_marco(t, dur, fade=0.45):
    """0→1 al empezar la animación de la mascota y 1→0 al terminar (el marco no existe fuera de ellas)."""
    return _suave(t / fade) * _suave((dur - t) / fade)


class Pipeline:
    def __init__(self, W=W0, H=H0):
        self.W, self.H = W, H
        self.planos = json.loads((AQUI / "planos.json").read_text())
        self.escenas = {e["esc"]: e for e in TV.cargar()}
        self.orden = list(self.escenas)
        self._shot = {}
        self._norm = json.loads(NORM_JSON.read_text()) if NORM_JSON.exists() else {}
        self._cam = {}
        self._mods = {}
        for i, p in enumerate(self.planos):
            p["_i"] = i

    # ------------------------------------------------------------------ módulos opcionales (se agregan al ir terminándolos)
    def _mod(self, nombre):
        if nombre not in self._mods:
            try:
                self._mods[nombre] = __import__(nombre)
            except ImportError:
                self._mods[nombre] = None
        return self._mods[nombre]

    # ------------------------------------------------------------------ base por modo (sin gradiente)
    def _motor(self):
        if not getattr(self, "_motor_ok", False):
            import world
            import engine
            cv2.setNumThreads(1)
            world.load()
            engine.setup()
            self._motor_ok = True

    def _paisaje(self, pl, t):
        self._motor()
        import escenario
        k = (pl["esc"], pl["k"])
        if k not in self._shot:
            if len(self._shot) > 2:
                self._shot.clear()
            self._shot[k] = escenario.construir(pl)
        sh = self._shot[k]
        if os.environ.get("CRIATURA3D"):                                  # animales 3D (sprites de Cycles): se piden por (plano, cuadro)
            import criatura_3d_cache as K3
            K3.activar()
            K3.contexto(pl["_i"], K3.cuadro_de(pl, min(t, pl["dur"])))
        return escenario.fotograma(sh, min(t, pl["dur"]), self.W, self.H)

    def _libreta(self, pl, t):
        import laminas
        esc = self.escenas[pl["esc"]]
        L = laminas.lamina(esc)
        if L is None:
            return self._paisaje(pl, t)
        k = (pl["esc"], pl["k"])
        if k not in self._cam:
            if len(self._cam) > 8:
                self._cam.clear()
            self._cam[k] = L.camara(pl["t_rel"], pl["t_rel"] + pl["dur"])
        c0, c1 = self._cam[k]
        u = _suave(t / max(pl["dur"], 1e-3))
        cam = {q: c0[q] * (1 - u) + c1[q] * u for q in ("cx", "cy", "z", "rot")}
        return L.frame(pl["t_rel"] + min(t, pl["dur"]), cam, self.W, self.H)

    def _crudo(self, pl, t):
        modo = pl["modo"]
        if modo in ("libreta", "info"):
            return self._libreta(pl, t)
        if modo == "intro" and self._mod("intro"):
            return self._mod("intro").frame(pl, t, self.W, self.H, self)
        if modo == "hotel" and self._mod("hotel"):
            return self._mod("hotel").frame(pl, t, self.W, self.H, self)
        return self._paisaje(pl, t)                                    # paisaje, gag (el gag se superpone luego) y respaldo

    # ------------------------------------------------------------------ gradiente con normalización fija por plano
    def _norma(self, i):
        pl = self.planos[i]
        if pl["modo"] in ("libreta", "info"):
            return NORM_LIB
        k = f"{pl['esc']}_{pl['k']}"
        if k not in self._norm:
            n = CS.norma(self._crudo(pl, 0.0))
            self._norm[k] = list(n)
            try:
                NORM_JSON.write_text(json.dumps(self._norm))
            except OSError:
                pass
        return tuple(self._norm[k])

    def base(self, i, t):
        pl = self.planos[i]
        img = self._crudo(pl, t)
        fz = FUERZA_LIB if pl["modo"] in ("libreta", "info") else CS.FUERZA
        pal, luz = pl["paleta"], pl["luz"]
        if pl["esc"] == "03" and self._mod("intro") and pl["t_rel"] + t >= self._mod("intro").T_COLOR:   # corte seco de los colores del libro al valle
            pal, luz = "verde", "mañana"
        if pl["modo"] == "hotel":                                                   # el cierre vuelve a los colores del libro
            pal, luz = "libro", "dorada"
        return CS.grade(img, pal, luz, pl["clima"], t=pl["t0"] + t, fuerza=fz, norm=self._norma(i))

    # ------------------------------------------------------------------ cuadro final
    def _grande(self, img):
        return cv2.resize(img, (OW, OH), interpolation=cv2.INTER_CUBIC)

    def _previo(self, i):
        """Índice del plano anterior si `i` abre una escena (para la transición), si no None."""
        if i == 0:
            return None
        if self.planos[i - 1]["esc"] != self.planos[i]["esc"]:
            return i - 1
        return None

    def final(self, i, t):
        pl = self.planos[i]
        img = self._grande(self.base(i, t))
        # transición de entrada de escena
        j = self._previo(i)
        t_esc = pl["t_rel"] + t
        if j is not None and t_esc < TR_DUR:
            a = self._grande(self.base(j, self.planos[j]["dur"]))
            p = t_esc / TR_DUR
            if pl["esc"] in CAPITULOS:
                img = identidad.pasar_pagina(a, img, p)
            else:
                img = identidad.papel_rasgado(a, img, p, seed=int(pl["esc"][:2]) * 3 + 1, vertical=(int(pl["esc"][:2]) % 2 == 1))
        # superposiciones de contenido
        img = self._superponer(i, t, img)
        return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)

    # ------------------------------------------------------------------ gag / globos
    def _superponer(self, i, t, img):
        pl = self.planos[i]
        esc = self.escenas[pl["esc"]]
        t_esc = pl["t_rel"] + t
        marco = 0.0                                                     # el marco de diario solo acompaña a las animaciones de la mascota
        if pl["modo"] == "gag" and self._mod("gag_v5"):
            ga = self._mod("gag_v5")
            tg = t_esc - ga.T_INICIO_ESC(esc)
            img = ga.superponer(img, tg, self)
            marco = max(marco, _rampa_marco(tg, ga.DUR))
        if pl["modo"] == "intro" and self._mod("intro"):
            img = self._mod("intro").superponer(img, pl, t_esc, self)
        cam = self._mod("cameos")
        if cam:
            c, tc = cam.buscar(pl["esc"], t_esc)
            if c is not None:
                img = cam.superponer(img, c, tc)
                marco = max(marco, _rampa_marco(tc, c["dur"]))
        ov = self._mod("overlays")
        if ov and esc["globos"]:
            n = len(esc["globos"])
            for q, g in enumerate(esc["globos"]):
                t0 = esc["dur"] * (0.30 + 0.30 * q / max(n, 1)) if esc["esc"] not in ("34a",) else esc["lineas"][4]["t"] + 5.0
                if t0 <= t_esc <= t0 + GLOBO_DUR:
                    img = ov.globo(img, g, t_esc - t0, GLOBO_DUR)
        if marco > 0.002:
            img = identidad.marco_diario(img, t=pl["t0"] + t, fuerza=marco)
        return img


if __name__ == "__main__":
    import time
    P = Pipeline()
    ids = [int(a) for a in sys.argv[1:]] or [0]
    for i in ids:
        t0 = time.time()
        im = P.final(i, 0.5)
        print(i, P.planos[i]["esc"], P.planos[i]["modo"], im.shape, "%.1fs" % (time.time() - t0))
