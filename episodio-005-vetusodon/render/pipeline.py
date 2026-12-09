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
TINTA_TARJ = 0.65                  # refuerzo de la tinta en las tarjetas (0 = sin refuerzo): el texto chico de una tarjeta de 46 % del ancho quedaba a 2,5–4 : 1


def reforzar_tinta(g, k=TINTA_TARJ):
    """Oscurece los trazos de una tarjeta ya etalonada respecto del papel LOCAL (mediana 31×31 a media resolución), sin tocar el papel ni los rellenos claros:
    el etalonaje v3 levanta las sombras (nada de negro puro) y el texto chico de una tarjeta quedaba flojo."""
    if k <= 0:
        return g
    Y = 0.2126 * g[..., 0] + 0.7152 * g[..., 1] + 0.0722 * g[..., 2]
    h, w = Y.shape
    pq = cv2.resize(np.clip(Y * 255, 0, 255).astype(np.uint8), (max(8, w // 2), max(8, h // 2)), interpolation=cv2.INTER_AREA)
    bg = cv2.resize(cv2.medianBlur(pq, 31), (w, h), interpolation=cv2.INTER_LINEAR).astype(np.float32) / 255.0
    tinta = np.clip((1.0 - Y / np.maximum(bg, 1e-3) - 0.12) / 0.40, 0.0, 1.0)
    return (g * (1.0 - k * tinta[..., None])).astype(np.float32)
CAPITULOS = {"04": (1, "Lo que quedó en el cajón"), "08": (2, "Quién era Vetusodon"), "11": (3, "Un día en el Karoo"),
             "17": (4, "Lo que dicen los huesos"), "25": (5, "Los vecinos del valle"), "28": (6, "El peor día de la historia"),
             "33": (7, "Lo que nos dejó")}
GLOBO_DUR = 5.4
NORM_JSON = AQUI / "norm_planos_v3.json"      # caché propia del color script (motor v3: otra escena por plano → otra normalización)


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

    def _nuevo(self):
        """Motor v3 (pintura por código): escena 3D con cámara real, flora/fauna/pelo proyectados por cuadro (render/pintura/)."""
        if getattr(self, "_nv", None) is None:
            from pintura.escena import Escena
            from pintura import tomas_nuevas as TN
            cv2.setNumThreads(1)
            self._TN = TN
            self._E3 = Escena(self.W, self.H)
            self._asign = TN.planificar(self.planos)           # determinista: todos los procesos asignan lo mismo a cada plano
            self._meta = {}
            self._nv = True

    def _paisaje(self, pl, t):
        self._nuevo()
        k = (pl["esc"], pl["k"])
        if k not in self._shot:
            if len(self._shot) > 2:
                self._shot.clear()
            self._shot[k], self._meta[k] = self._TN.construir(pl, self._asign[pl["_i"]], self.W, self.H)
        return self._E3.cuadro(self._shot[k], min(t, pl["dur"]))

    def meta(self, pl):
        """Metadatos del plano del motor v3 (tipo de cámara, lugar, eventos de sonido del animal) para el foley."""
        self._nuevo()
        k = (pl["esc"], pl["k"])
        if k not in self._shot:
            self._paisaje(pl, 0.0)
        return self._meta.get(k)

    def _intro(self, pl, t):
        import intro_libro as IL
        if getattr(self, "_plan_intro", None) is None:
            e = self.escenas[pl["esc"]]
            self._plan_intro = IL.plan(e["lineas"], e["dur"])
        return IL.frame(pl["t_rel"] + t, self._plan_intro, OW, OH)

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
        if esc.get("globos"):
            self._nuevo()                                           # (antes de importar `overlays`: añade biblioteca/ al sys.path y esconde el paquete `pintura`)
        if self._lado_globo(pl) is not None:
            # con el globo de un científico a la vista (abajo, junto a su busto) el dibujo se corre hacia arriba y la cámara se aleja un poco: el globo ocupa el tercio
            # inferior y antes tapaba rótulos y partes del dibujo (esc 34a, 21…)
            import hoja
            cam["z"] = max(1.0, cam["z"] * 0.88)
            cam["cy"] = cam["cy"] + 0.13 * hoja.PH / cam["z"]
        return L.frame(pl["t_rel"] + min(t, pl["dur"]), cam, self.W, self.H)

    def _crudo(self, pl, t):
        modo = pl["modo"]
        if modo in ("libreta", "info"):
            return self._libreta(pl, t)
        if modo == "intro":
            return self._intro(pl, t)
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
            # la exposición se fija por plano, pero mirando varios instantes: en una grúa o un travelling el primer cuadro no ve el agua clara, el cielo o el claro
            # que aparecen después, y esos brillos se quemaban hasta el crema. Lo claro se toma del más claro de los instantes; lo oscuro, del promedio.
            tipo = ""
            if pl["modo"] == "paisaje":                          # (el hotel/gag no usan el tipo de plano; así un proceso que empieza por un hotel no falla)
                self._nuevo()
                tipo = self._asign.get(i, {}).get("tipo", "")
            fr = (0.0, 0.5, 0.97) if (pl["modo"] == "paisaje" and tipo in ("grua", "travelling", "picado", "contrapicado", "gran_angular")) else (0.0,)
            ns = [CS.norma(self._crudo(pl, pl["dur"] * f)) for f in fr]
            n = (float(np.mean([a[0] for a in ns])), float(np.max([a[1] for a in ns])))
            self._norm[k] = list(n)
            try:
                NORM_JSON.write_text(json.dumps(self._norm))
            except OSError:
                pass
        return tuple(self._norm[k])

    def base(self, i, t):
        pl = self.planos[i]
        img = self._crudo(pl, t)
        if pl["modo"] == "intro":                                                   # la intro ya está dibujada en los colores del libro (burdeos · oro-oliva · crema)
            return img
        fz = FUERZA_LIB if pl["modo"] in ("libreta", "info") else CS.FUERZA
        pal, luz = pl["paleta"], pl["luz"]
        if pl["modo"] == "hotel":                                                   # el cierre vuelve a los colores del libro (método v2: la paleta manda, 0,90)
            pal, luz = "libro", "dorada"
            fz = 0.90
        return CS.grade(img, pal, luz, pl["clima"], t=pl["t0"] + t, fuerza=fz, norm=self._norma(i))

    # ------------------------------------------------------------------ cuadro final
    def _grande(self, img):
        if img.shape[0] == OH and img.shape[1] == OW:
            return img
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
        self._nuevo()            # siempre antes de importar `overlays` (añade biblioteca/ a sys.path y esconde el paquete `pintura`): un proceso que empezaba por un plano de infografía fallaba al pasar a un paisaje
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

    # ------------------------------------------------------------------ tarjeta flotante (libreta/infografía sobre el paisaje vivo)
    def _pagina_completa(self, pl, t):
        """Vista de la página para la TARJETA: encuadra TODO lo que ya está escrito al final del plano (la cámara de la libreta a pantalla completa sigue solo lo que se
        escribe y dejaba rótulos cortados contra el borde de la tarjeta)."""
        import laminas
        import hoja
        L = laminas.lamina(self.escenas[pl["esc"]])
        t_fin = pl["t_rel"] + pl["dur"]
        act = [it for it in L.items if it["t0"] <= t_fin + 0.05]
        cx, cy, z = hoja.PW / 2, hoja.PH / 2, 1.0
        if act:
            bb = np.array([it["_bb"] for it in act], np.float64)
            x0, y0, x1, y1 = bb[:, 0].min(), bb[:, 1].min(), bb[:, 2].max(), bb[:, 3].max()
            w, h = (x1 - x0) * 1.06 + 30, (y1 - y0) * 1.06 + 30
            z = float(np.clip(min(hoja.PW / max(w, 1), hoja.PH / max(h, 1)), 1.0, 2.6))
            cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        return L.frame(pl["t_rel"] + min(t, pl["dur"]), dict(cx=cx, cy=cy, z=z, rot=0.0), self.W, self.H)

    def _lado_globo(self, pl):
        """Lado ("izq"/"der") del busto de un globo de científico que se ve durante este plano, o None."""
        esc = self.escenas[pl["esc"]]
        ov = self._mod("overlays")
        if not ov or not esc.get("globos"):
            return None
        n = len(esc["globos"])
        for q, g in enumerate(esc["globos"]):
            t0 = esc["dur"] * (0.30 + 0.30 * q / max(n, 1)) if esc["esc"] not in ("34a",) else esc["lineas"][4]["t"] + 5.0
            if t0 <= pl["t_rel"] + pl["dur"] and pl["t_rel"] <= t0 + GLOBO_DUR:
                base = g["quien"].split()[0] if g["tipo"] != "CITA" else "Abdala"
                return ov.LADO.get(base, "der")
        return None

    def _lugar_tarjeta(self, pl, w, h, marg, lado0):
        """(lado, fy, escala) de la tarjeta para TODO el plano. La cámara de los planos de paisaje SIGUE al animal (queda siempre en el centro del cuadro), así que no se
        puede evitar eligiendo un lado: se mide la CAJA del animal (toda la espina proyectada + grosor del cuerpo) en 9 instantes del plano y se prueba, de la tarjeta
        grande a la chica (100, 90, 80 %), pegada arriba o abajo y a cada lado, cuál no la tapa (solape ≤ 4 % de la caja en el peor instante). Si ninguna lo logra
        se queda la de menor solape medio al 80 %. La tarjeta chica sigue siendo legible; la grande tapando al animal, no. El solape medio queda en
        `self._card_choque[(esc, k)]` (0–1) para verificar_escenas.py."""
        c = getattr(self, "_card_lugar", None)
        if c is None:
            c = self._card_lugar = {}
            self._card_choque = {}
        k = (pl["esc"], pl["k"])
        if k in c:
            return c[k]
        res = (lado0, 0.31, 1.0)
        m = self._meta.get(k)
        if m is not None and k in self._shot:
            try:
                P = np.asarray(m["animal"].d["espina"]["C"], np.float64)
                cajas = []
                for f in np.linspace(0.0, 1.0, 9):
                    cam = self._shot[k]["cam"](float(f) * pl["dur"], self.W, self.H)
                    xa, ya, za = cam.project(P)
                    xa, ya = np.asarray(xa, np.float64) / self.W, np.asarray(ya, np.float64) / self.H
                    ok = np.isfinite(xa) & np.isfinite(ya)
                    if ok.sum() >= 3:
                        bx = (max(float(xa[ok].min()) - 0.04, 0.0), max(float(ya[ok].min()) - 0.08, 0.0), min(float(xa[ok].max()) + 0.04, 1.0), min(float(ya[ok].max()) + 0.08, 1.0))
                        if bx[2] > bx[0] and bx[3] > bx[1]:
                            cajas.append(bx)
                if cajas:
                    mx = float(np.mean([(b[0] + b[2]) / 2 for b in cajas]))

                    def solape(b, r):
                        ix = max(0.0, min(b[2], r[2]) - max(b[0], r[0]))
                        iy = max(0.0, min(b[3], r[3]) - max(b[1], r[1]))
                        return ix * iy / ((b[2] - b[0]) * (b[3] - b[1]))
                    mv = 0.052                                                     # margen vertical de la tarjeta (≥ 4,5 %, más el vaivén de ±8 px)
                    elegido = None
                    for esc_t in (1.0, 0.9, 0.8):
                        wn, hn = esc_t * w / OW, esc_t * h / OH
                        cands = []
                        for lad in ((1, -1) if mx < 0.5 else (-1, 1)):             # a igualdad gana el lado opuesto al animal y la posición de arriba
                            x0, x1 = ((1 - marg / OW - wn, 1 - marg / OW) if lad > 0 else (marg / OW, marg / OW + wn))
                            for fyc in (mv + hn / 2, 1 - mv - hn / 2):
                                r = (x0, fyc - hn / 2, x1, fyc + hn / 2)
                                sol = [solape(b, r) for b in cajas]
                                cands.append((max(sol), float(np.mean(sol)), lad, fyc))
                        mejor = min(cands, key=lambda q: (round(q[0], 3), q[1]))
                        elegido = (mejor, esc_t)
                        if mejor[0] <= 0.04:
                            break
                    (pk, med, lad, fyc), esc_t = elegido
                    res = (lad, fyc, esc_t)
                    self._card_choque[k] = med
            except Exception:                      # noqa: BLE001  (sin animal en cuadro: queda el lado alternado)
                pass
        c[k] = res
        return res

    def _tarjeta(self, img, pl, t):
        """El contenido de la libreta/infografía de la escena va en una tarjeta de papel que entra deslizándose sobre el paisaje (ya no ocupa toda la pantalla)."""
        import laminas
        esc = self.escenas[pl["esc"]]
        if laminas.lamina(esc) is None:
            return img
        t_esc = pl["t_rel"] + t
        raw = self._pagina_completa(pl, t)
        b = 12
        marg = 80                                                        # ≥ 4 % del ancho (antes 54 px = 2,8 %)
        cw0 = int(OW * 0.46)
        ch0 = int(cw0 * raw.shape[0] / raw.shape[1])
        lado, fy, esc_t = self._lugar_tarjeta(pl, cw0 + 2 * b, ch0 + 2 * b, marg, (1 if int(pl["esc"][:2]) % 2 == 0 else -1))
        cw = int(cw0 * esc_t)
        ch = int(ch0 * esc_t)
        raw = cv2.resize(raw, (cw, ch), interpolation=cv2.INTER_AREA)        # se reduce ANTES de etalonar: la tarjeta ocupa el 40 % del ancho (6 veces menos píxeles)
        g = CS.grade(raw, pl["paleta"], pl["luz"], pl["clima"], t=pl["t0"] + t, fuerza=FUERZA_LIB, norm=NORM_LIB)
        g = reforzar_tinta(g)
        crema = np.array([0.95, 0.89, 0.72], np.float32)
        card = np.empty((ch + 2 * b, cw + 2 * b, 3), np.float32)
        card[:] = crema
        card[b:b + ch, b:b + cw] = g
        mask = np.zeros(card.shape[:2], np.float32)
        cv2.rectangle(mask, (14, 14), (card.shape[1] - 15, card.shape[0] - 15), 1.0, -1)
        for (x, y) in ((14, 14), (card.shape[1] - 15, 14), (14, card.shape[0] - 15), (card.shape[1] - 15, card.shape[0] - 15)):
            cv2.circle(mask, (x, y), 14, 1.0, -1)
        mask = cv2.GaussianBlur(mask, (0, 0), 1.2)
        # la tarjeta nunca tapa al animal, y NO salta de un lado a otro dentro de un plano: el lado y la altura se deciden UNA vez por plano, mirando dónde
        # estará el animal durante todo el plano y eligiendo la esquina donde menos veces le queda encima (antes se recalculaba en cada cuadro y la tarjeta
        # brincaba cada vez que el animal cruzaba la mitad de la pantalla).
        h, w = card.shape[:2]
        gl = self._lado_globo(pl)
        if gl is not None:                                               # con un globo de científico a la vista, la tarjeta va al lado opuesto del busto y arriba (no se tapan)
            lado, fy = (1 if gl == "izq" else -1), min(fy, 0.31)
        u = _suave((t_esc - 0.25) / 0.40) * _suave((esc["dur"] - t_esc) / 0.30)
        cx = (OW - w / 2 - marg) if lado > 0 else (w / 2 + marg)
        cx += lado * (1 - u) * (w + 2 * marg)
        cy = OH * fy + 8 * np.sin(t_esc * 0.9)
        if h < OH - 2 * 0.045 * OH:
            cy = float(np.clip(cy, h / 2 + 0.045 * OH, OH - h / 2 - 0.045 * OH))      # margen vertical ≥ 4,5 % del alto
        ang = (-1.6 if lado > 0 else 1.6) * (0.4 + 0.6 * u)
        M = cv2.getRotationMatrix2D((w / 2, h / 2), ang, 1.0)
        M[0, 2] += cx - w / 2
        M[1, 2] += cy - h / 2
        # solo se calcula el rectángulo que ocupa la tarjeta (+ su sombra): el resto del cuadro queda intacto
        mg = 70
        x0, x1 = int(max(0, cx - w / 2 - mg)), int(min(OW, cx + w / 2 + mg))
        y0, y1 = int(max(0, cy - h / 2 - mg)), int(min(OH, cy + h / 2 + mg))
        if x1 <= x0 or y1 <= y0:
            return img
        M[0, 2] -= x0
        M[1, 2] -= y0
        card_w = cv2.warpAffine(card, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderValue=(0, 0, 0))
        m_w = cv2.warpAffine(mask, M, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR)
        sh = cv2.GaussianBlur(np.roll(np.roll(m_w, 14, 0), 10, 1), (0, 0), 14)
        out = img.copy()
        roi = out[y0:y1, x0:x1]
        roi = roi * (1 - 0.50 * sh[..., None])
        out[y0:y1, x0:x1] = roi * (1 - m_w[..., None]) + card_w * m_w[..., None]
        self._ultima_tarjeta = dict(cx=float(cx), cy=float(cy), w=int(w), h=int(h), b=int(b), marg=int(marg), u=float(u), escala=float(esc_t),
                                    choque=float(getattr(self, "_card_choque", {}).get((pl["esc"], pl["k"]), 0.0)))      # para verificar_escenas.py
        return out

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
        if pl.get("tarjeta") and pl["modo"] == "paisaje":
            img = self._tarjeta(img, pl, t)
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
