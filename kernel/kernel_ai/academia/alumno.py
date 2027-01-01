"""El alumno: en cada nivel arranca con el lienzo en blanco y solo tiene su cuaderno, el cerebro y las miradas que el nivel le permite."""
from __future__ import annotations

import time

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import vector
from ..vision.imageio import area_resize
from . import diagnostico, juez, lienzo, mejora, observar, pintura, pixel
from .niveles import mosaico

MEMORIA_POR_VENTANA = 120.0             # capacidad declarada del alumno: hasta tantos vértices anotados en una ventana los recuerda sin mirar


class Alumno:
    def __init__(self, cerebro=None, *, ojos: bool = True, pasadas: tuple | None = None):
        self.cerebro = cerebro
        self.pasadas = tuple(pasadas) if pasadas else mejora.PASADAS       # las afina la mejora continua; se leen antes del examen
        self.ojos = ojos
        self.dudas: list = []           # cajas donde alguna vez se equivocó: las mira primero

    # ----------------------------------------------------------------------------------------------- rendir un nivel
    def rendir(self, cfg: dict, visor, cu) -> tuple:
        """-> (dibujo, lo que hizo)."""
        n = cfg["n"]
        info: dict = {}
        if cfg["completa"]:
            ref = visor.ver_todo()
            if not cu.notas:
                info = self.aprender_de_cero(cu, ref, n)
            else:
                info = {"corregidos": self.corregir(cu, ref, nivel=n)}
            info["mirada_completa"] = True
        elif cfg.get("vistazo"):
            info = self._vistazo(visor.vistazo(), cu)
        elif cfg.get("posiciones"):
            info = self._posiciones(visor.posiciones(), cu)
        elif cfg.get("ventana_px", [0, 0])[0]:
            info = self._mirar_zonas(n, cfg, visor, cu)
        return cu.dibujar(), info

    def aprender_de_cero(self, cu, ref: np.ndarray, nivel: int = 1) -> dict:
        conocidas = [n for n in (self.cerebro.d["partes"] if self.cerebro else {}) if n != "forma"]
        t0 = time.time()
        obs = observar.observar(ref, modo=cu.modo, ojos=self.ojos, conocidas=conocidas or None)
        t1 = time.time()
        if cu.modo == "pixel":
            info = pixel.anotar_dibujo(cu, ref, obs, self.cerebro, nivel=nivel)
        else:
            info = pintura.anotar_pintura(cu, ref, obs, self.cerebro, nivel=nivel)
        info.update({"segundos_mirando": round(t1 - t0, 2), "segundos_anotando": round(time.time() - t1, 2), "partes_buscadas": obs.get("buscadas", 0)})
        return info

    def corregir(self, cu, ref: np.ndarray, *, nivel: int, mascara: np.ndarray | None = None) -> int:
        """Compara con lo que ve y anota las correcciones. -> cuánto corrigió (píxeles o pinceladas)."""
        if cu.modo == "pixel":
            return pixel.arreglar(cu, ref, nivel=nivel, mascara=mascara)
        banco = pixel.Banco(cu)
        total = 0
        for paso, (radio, largo) in enumerate(self.pasadas):
            total += pintura.pinceladas(banco, ref, radio, 4.0, nivel=nivel, paso=50 + paso, mascara=mascara, largo=largo)
        pintura.afinar(banco, ref, nivel=nivel, mascara=mascara)
        return total

    # ----------------------------------------------------------------------------------------------- miradas
    def _complejidad(self, cu) -> np.ndarray:
        """Cuánto hay que recordar en cada lugar: los vértices de las formas y detalles anotados ahí (una regla no agrega nada: es una sola cosa),
        las pinceladas finas y los lugares donde ya se equivocó."""
        w, h = cu.size
        mapa = np.zeros((h, w), np.float32)
        for nota in cu.notas:
            op = nota["op"]
            anillos = None
            if op[0] == "forma" and nota["etapa"] != "silueta":
                anillos = op[2]
            elif op[0] == "detalle":
                anillos = op[1]
            elif op[0] == "trazo" and op[7] <= 18:
                x, y = min(w - 1, max(0, op[3] // 4)), min(h - 1, max(0, op[4] // 4))
                mapa[y, x] += 0.05
            if anillos:
                pts = np.array([p for r in anillos for p in r], np.int64)
                np.add.at(mapa, (np.clip(pts[:, 1], 0, h - 1), np.clip(pts[:, 0], 0, w - 1)), 1.0)
        for x0, y0, x1, y1 in self.dudas:
            mapa[y0:y1, x0:x1] += 200.0 / max(1, (x1 - x0) * (y1 - y0))        # donde se equivocó, vuelve a mirar
        return mapa

    def _mirar_zonas(self, n: int, cfg: dict, visor, cu) -> dict:
        w, h = cu.size
        canvas = cu.dibujar()
        comp = self._complejidad(cu)
        ventanas = mosaico(n, w, h)
        ventanas.sort(key=lambda c: -float(comp[c[1]:c[3], c[0]:c[2]].sum()))
        tope = cfg["miradas"] if cfg["miradas"] is not None else len(ventanas)
        miradas = seguidas = corregidos = dudosas = 0
        dudosas = sum(1 for c in ventanas if comp[c[1]:c[3], c[0]:c[2]].sum() > MEMORIA_POR_VENTANA)
        for x0, y0, x1, y1 in ventanas:
            duda = float(comp[y0:y1, x0:x1].sum())
            if miradas >= tope or (duda <= MEMORIA_POR_VENTANA and miradas > 0 and seguidas >= 1):
                break                                    # lo que queda lo tiene claro
            v = visor.mirar([x0, y0, x1, y1])
            miradas += 1
            mio = canvas[y0:y1, x0:x1]
            if cu.modo == "pixel":
                bien = bool((mio == v).all())
            else:
                bien = float(juez.de2000(juez.lab(v), juez.lab(mio)).mean()) <= pintura.META_PROPIA["de_region"]
            if bien:
                seguidas += 1
                continue
            seguidas = 0
            self.dudas.append([x0, y0, x1, y1])
            parcial = canvas.copy()
            parcial[y0:y1, x0:x1] = v
            m = np.zeros((h, w), bool)
            m[y0:y1, x0:x1] = True
            corregidos += self.corregir(cu, parcial, nivel=n, mascara=m)
            canvas = cu.dibujar()
        return {"miradas": miradas, "zonas_dudosas": int(dudosas), "zonas": len(ventanas), "corregidos": int(corregidos)}

    def _vistazo(self, chico: np.ndarray, cu) -> dict:
        mio = np.rint(area_resize(cu.dibujar(), (chico.shape[1], chico.shape[0]))).astype(np.uint8)
        dif = np.abs(mio.astype(np.int16) - chico.astype(np.int16)).max(-1)
        mal = dif > 24
        w, h = cu.size
        fx, fy = w / chico.shape[1], h / chico.shape[0]
        for x0, y0, x1, y1 in diagnostico.cajas_de(mal, junta=0):
            self.dudas.append([int(x0 * fx), int(y0 * fy), min(w, int(np.ceil(x1 * fx))), min(h, int(np.ceil(y1 * fy)))])
        return {"zonas_dudosas": int(mal.sum())}

    def _posiciones(self, pos: dict, cu) -> dict:
        cambiadas = {}
        for n, p in pos.items():
            mia = cu.anclas.get(n)
            if mia is None or np.hypot(mia[0] - p[0], mia[1] - p[1]) > 3:
                cambiadas[n] = p
        cu.anclas.update(cambiadas)
        return {"posiciones": len(pos), "ajustadas": sorted(cambiadas)}

    # ----------------------------------------------------------------------------------------------- reconocer errores
    def reconocer(self, ref: np.ndarray, dibujo: np.ndarray, modo: str) -> list:
        mal = diagnostico.error_mask(ref, dibujo, modo)
        cajas = diagnostico.cajas_de(mal)
        self.dudas += cajas[:200]
        return cajas

    # ----------------------------------------------------------------------------------------------- reflexionar (lo que va al cerebro)
    def reflexionar(self, cu) -> dict:
        """Mira SU cuaderno terminado y busca patrones: contorno, de qué lado van las sombras y luces, cómo cambian los colores, qué partes hay."""
        img, partes = lienzo.pintar_con_partes(cu.size, cu.paleta, cu.instrucciones())
        out: dict = {"contorno": {}, "sombra": [], "rampas": {"sombra": [], "luz": []}, "partes": {}}
        figura = partes >= 0
        if not figura.any():
            return out
        ys, xs = np.nonzero(figura)
        fx0, fy0, fw, fh = xs.min(), ys.min(), max(1, xs.max() + 1 - xs.min()), max(1, ys.max() + 1 - ys.min())
        k = observar._claves(img)
        if cu.modo == "pixel":
            b = pixel.bordes(figura)
            _, cuota = pixel._dominante(k, b)
            if cuota >= 0.6:
                out["contorno"]["silueta"] = round(float(cuota), 3)
            interior = pixel.bordes(figura, partes) & ~b
            if interior.sum() > 20:
                _, cuota = pixel._dominante(k, interior)
                if cuota >= 0.6:
                    out["contorno"]["partes"] = round(float(cuota), 3)
        from ..vision.color import rgb_to_oklab
        lab = rgb_to_oklab(img.astype(np.float32) / 255.0)
        for pid, parte in enumerate(cu.partes):
            pm = partes == pid
            if pm.sum() < 40:
                continue
            py, px = np.nonzero(pm)
            out["partes"][parte["nombre"].rstrip(" 0123456789")] = {"es": parte.get("es"), "rel": [round(float((px.min() - fx0) / fw), 4), round(float((py.min() - fy0) / fh), 4),
                                                                              round(float((px.max() + 1 - fx0) / fw), 4), round(float((py.max() + 1 - fy0) / fh), 4)]}
            if cu.modo != "pixel":
                continue
            base, _ = pixel._dominante(k, pm)
            base_lab = lab[pm & (k == base)].mean(0)
            cols, cnt = np.unique(k[pm], return_counts=True)
            for c, m_c in zip(cols, cnt):
                if c == base or m_c < 8:
                    continue
                region = pm & (k == c)
                delta = lab[region].mean(0) - base_lab
                tipo = "sombra" if delta[0] < 0 else "brillo"
                out["rampas"]["sombra" if tipo == "sombra" else "luz"].append([round(float(v), 4) for v in delta])
                signo = 1 if tipo == "sombra" else -1
                mejor = None
                for lx in (-1, 0, 1):
                    for ly in (-1, 0, 1):
                        if not (lx or ly):
                            continue
                        for n in (1, 2, 3, 4):
                            banda = pm & ~lienzo._desplazar(pm, signo * lx * n, signo * ly * n)
                            inter = int((banda & region).sum())
                            if not inter:
                                continue
                            prec, cub = inter / max(1, int(banda.sum())), inter / int(m_c)
                            puntaje = inter - int((banda & ~region).sum())
                            if prec >= 0.55 and cub >= 0.35 and (mejor is None or puntaje > mejor[0]):
                                mejor = (puntaje, (tipo, lx, ly, n))
                if mejor:
                    out["sombra"].append(mejor[1])
        return out
