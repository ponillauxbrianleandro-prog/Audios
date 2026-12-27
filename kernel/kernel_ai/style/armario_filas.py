"""Armario por FILAS (Resultado 2, pixel art): otro personaje —equipo y ropa distintos— sobre el MISMO cuerpo, con cada prenda calculada desde las filas del cuerpo destino.

Diferencia con `vestir.py` (el armario de la vaquera, con coordenadas escritas a mano en su retícula): acá no hay ni una coordenada absoluta. `cuerpo_filas.medir` da los hitos (coronilla, mentón, hombro, cintura,
entrepierna, rodilla, tobillo, suelo) y los extremos de cada parte por fila; cada prenda es una función de eso (fracciones del alto de la cabeza, del tronco, de las piernas). Se pinta con las
mismas herramientas y las REGLAS DE ESTILO MEDIDAS de A (largo de rampa, salto de luz, desvío de tono, contorno de 1 celda, manchas de tela), por eso el estilo es el de A y el personaje es otro.

El cuerpo (las partes de A) no se mueve ni una celda: las prendas se pintan sobre él conservando la etiqueta anatómica de cada celda (así las proporciones se miden igual), y lo único que sobresale
del cuerpo (ala del sombrero, vuelo del abrigo, puños de las botas) lleva la etiqueta de la parte más cercana; la mochila con su manta va aparte (no cuenta como cuerpo, como en el medidor de A).
Lo que A traía puesto (casco, careta, fusil) se SACA y lo que tapaba se infiere (cara, manos): queda registrado como «inferido» en el informe. Función pura del MODELO de A: no abre ninguna imagen."""
from __future__ import annotations

import copy

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import seer
from . import descriptores as D
from . import vestir as V
from .cuerpo_filas import Cuerpo, medir

NOMBRES_NUEVOS = ("casco", "cuello_tela", "mochila")           # etiquetas que el medidor de proporciones sabe contar como cabeza / cabeza / equipo saliente

EXPLORADOR = {                                                  # colores base de un explorador: familias de color que A (negros, marrones grisáceos, amarillo, rojo y azul vivo) NO usa
    "sombrero": "#b9a77b", "cinta": "#5a2f35", "piel": "#c98f66", "panuelo": "#8a3f48", "abrigo": "#5d6a45", "solapa": "#3f4a2f", "camisa": "#d9cfb0",
    "cinturon": "#4a2c30", "hebilla": "#b56f3a", "pantalon": "#46566a", "bota": "#4a2c30", "puno": "#6b3f35", "guante": "#6b3f35", "funda": "#3a2226",
    "metal": "#3c4047", "madera": "#6b3f35", "laton": "#b56f3a", "mochila": "#7a7d55", "manta": "#3f7f78", "cuerda": "#d9cfb0", "ojos": "#1b1612", "pelo": "#4a2c30",
}


def _rangos(shape, d: dict) -> np.ndarray:
    m = np.zeros(shape, bool)
    for y, tr in d.items():
        if 0 <= y < shape[0]:
            for xa, xb in (tr if isinstance(tr, list) else [tr]):
                xa, xb = max(0, int(xa)), min(shape[1] - 1, int(xb))
                if xb >= xa:
                    m[y, xa:xb + 1] = True
    return m


def _elipse(shape, cy, cx, ry, rx):
    yy, xx = np.mgrid[0:shape[0], 0:shape[1]]
    return ((yy - cy) / max(ry, 1e-6)) ** 2 + ((xx - cx) / max(rx, 1e-6)) ** 2 <= 1.0


def _contorno_de(idx, parts_visible_borde):
    ids, cn = np.unique(idx[parts_visible_borde], return_counts=True)
    return int(ids[np.argmax(cn)])


def _brazo_delantero(c: Cuerpo):
    """('arm_l','hand_l') o ('arm_r','hand_r'): el que llega más lejos del eje hacia donde mira el personaje."""
    def alcance(nombres):
        xs = np.nonzero(c.parte(*nombres).any(0))[0]
        if not len(xs):
            return -1
        return (c.eje - xs.min()) if c.mira < 0 else (xs.max() - c.eje)
    return (("arm_l", "hand_l"), ("arm_r", "hand_r")) if alcance(("arm_l", "hand_l")) >= alcance(("arm_r", "hand_r")) else (("arm_r", "hand_r"), ("arm_l", "hand_l"))


def _geometria(c: Cuerpo, shape) -> dict:
    """Todas las máscaras de las prendas, calculadas desde las filas del cuerpo. Se asume que el personaje mira a la izquierda (si no, `vestir_filas` espeja antes y después)."""
    h = c.hitos
    Hh, Ww = shape
    cab = c.filas_de("head")
    hc = cab[1] - cab[0] + 1                                         # alto de la cabeza (filas)
    hw = c.ancho_max("head")                                         # ancho máximo de la cabeza
    g = {}
    # ── sombrero de ala ancha: copa troncocónica (más angosta arriba), cinta, ala de 2 filas con caída en las puntas
    ala_y = c.y0 + int(round(0.45 * hc))
    e_ala = c.ext(ala_y, "head") or (c.eje - hw / 2, c.eje + hw / 2)
    cx = (e_ala[0] + e_ala[1]) / 2.0
    ins = max(1, int(round(0.12 * hw)))
    base_w = (e_ala[1] - e_ala[0] + 1) - 2 * ins
    top_w = max(5, int(round(0.62 * base_w)))
    n_copa = ala_y - c.y0
    copa = {}
    for i, y in enumerate(range(c.y0, ala_y)):
        t = i / max(1, n_copa - 1)
        w = int(round(top_w + t * (base_w - top_w)))
        xa = int(round(cx - (w - 1) / 2.0))
        copa[y] = (xa, xa + w - 1)
    media = int(round(0.62 * hw))
    xa_ala, xb_ala = max(c.x0, int(round(cx - media))), min(c.x1, int(round(cx + media)))
    grosor = max(2, int(round(0.11 * hc)))
    ala = {ala_y + i: (xa_ala + (1 if i == 0 else 0), xb_ala - (1 if i == 0 else 0)) for i in range(grosor)}
    p_caida = max(2, int(round(0.13 * hw)))
    caida = {ala_y + grosor: [(xa_ala, xa_ala + p_caida - 1), (xb_ala - p_caida + 1, xb_ala)]}
    g["copa"], g["ala"], g["caida"] = _rangos(shape, copa), _rangos(shape, ala), _rangos(shape, caida)
    g["cinta"] = _rangos(shape, {y: copa[y] for y in list(copa)[-max(2, n_copa // 4):]})
    g["ala_y"], g["grosor"] = ala_y, grosor
    # ── cara bajo el ala: piel, ojos de 2×2 y pañuelo en la parte baja
    ojos_h = max(1, int(round(0.11 * hc)))
    ojos_y = ala_y + grosor + 1
    pan_y = ojos_y + ojos_h + 1
    g["ojos_y"], g["ojos_h"], g["pan_y"] = ojos_y, ojos_h, pan_y
    cabeza = c.parte("head")
    Y = np.arange(Hh)[:, None]
    X = np.arange(Ww)[None, :]
    e_o = c.ext(ojos_y, "head") or e_ala
    cara_c = (e_o[0] + e_o[1]) / 2.0 - 0.15 * hw                      # la cara de tres cuartos mira a la izquierda: sus rasgos van hacia ese lado
    x_pelo = int(round(cara_c + 0.30 * hw))                           # de ahí hacia atrás se ve el pelo (con una oreja), no la cara
    g["cara"] = cabeza & (Y >= ala_y + grosor) & (Y < pan_y) & (X < x_pelo)
    g["pelo"] = cabeza & (Y >= ala_y + grosor) & (Y < pan_y) & (X >= x_pelo)
    g["oreja"] = _rangos(shape, {y: (x_pelo, x_pelo + 1) for y in range(ojos_y, ojos_y + max(2, ojos_h))}) & g["pelo"]
    g["panuelo"] = cabeza & (Y >= pan_y)
    sep = max(2, int(round(0.14 * hw)))
    ex = [int(round(cara_c - sep / 2.0 - 1)), int(round(cara_c + sep / 2.0 + 0.5))]
    g["ojos"] = _rangos(shape, {y: [(x, x + 1) for x in ex] for y in range(ojos_y, ojos_y + ojos_h)})
    g["brillo_ojos"] = _rangos(shape, {ojos_y: [(x, x) for x in ex]})
    # ── abrigo largo: tronco + brazos + faldón que llega a ~45 % del muslo; solapa y camisa en el frente
    delantero, trasero = _brazo_delantero(c)
    torso = c.parte("torso")
    x_t0 = int(np.nonzero(torso.any(0))[0].min())
    zona_arma = c.parte(*delantero) & (X < x_t0 + 2) & (Y > h["hombro"] + 1)
    g["zona_arma"] = zona_arma
    sup = (torso | c.parte(*trasero[:1]) | (c.parte(delantero[0]) & ~zona_arma)) & (Y >= h["hombro"] - 1) & (Y <= h["entrepierna"] - 1)
    ent, falda_y = h["entrepierna"], h["entrepierna"] + int(round(0.45 * (h["tobillo"] - h["entrepierna"])))
    falda = {}
    for y in range(ent, falda_y + 1):
        e = c.ext(y, "leg_l", "leg_r", "torso")
        if e is None:
            continue
        fl = (y - ent) // max(3, (falda_y - ent) // 3 + 1)
        falda[y] = (max(c.x0, e[0] - 1 - fl), min(c.x1, e[1] + 1 + fl))
    g["falda"] = _rangos(shape, falda)
    g["falda_y"] = falda_y
    g["manga_atras"] = c.parte(trasero[0]) & (Y >= h["hombro"] - 1)
    g["manga_frente"] = c.parte(delantero[0]) & ~zona_arma & (Y >= h["hombro"] - 1)
    g["tronco"] = torso & (Y >= h["hombro"] - 1)
    g["faldon"] = g["falda"] & ~g["tronco"] & ~g["manga_atras"] & ~g["manga_frente"]
    g["abrigo"] = g["tronco"] | g["manga_atras"] | g["manga_frente"] | g["falda"]
    # camisa (tira en el frente del abrigo) y solapa (borde del abrigo del lado del frente)
    fr = {}
    for y in range(h["hombro"] + 1, h["cintura"]):
        e = c.ext(y, "torso")
        if e is None:
            continue
        w = e[1] - e[0] + 1
        xa = e[0] + int(round(0.22 * w))
        fr[y] = (xa, xa + max(1, int(round(0.18 * w))))
    g["camisa"] = _rangos(shape, fr) & g["abrigo"]
    g["solapa"] = _rangos(shape, {y: (b[0] - max(1, int(round(0.20 * (b[1] - b[0] + 1)))), b[0] - 1) for y, b in fr.items()}) & g["abrigo"]
    # cuello alzado del abrigo (dos aletas a los lados del cuello)
    # cinturón: dos filas en la cintura sobre el abrigo; hebilla de 2×2 al frente
    g["cinturon"] = _rangos(shape, {y: (c.x0, c.x1) for y in (h["cintura"], h["cintura"] + 1)}) & g["abrigo"] & torso
    e_c = c.ext(h["cintura"], "torso") or (int(c.eje) - 3, int(c.eje) + 3)
    hx = e_c[0] + int(round(0.22 * (e_c[1] - e_c[0] + 1)))
    g["hebilla"] = _rangos(shape, {h["cintura"]: (hx, hx + 1), h["cintura"] + 1: (hx, hx + 1)}) & g["cinturon"]
    # bandolera: diagonal del hombro de atrás a la cadera del frente (2 celdas de ancho)
    e_h = c.ext(h["hombro"] + 1, "torso") or (int(c.eje) - 4, int(c.eje) + 4)
    e_k = c.ext(h["cintura"] - 1, "torso") or e_h
    p0 = (e_h[1] - 2, h["hombro"] + 1)
    p1 = (e_k[0] + 1, h["cintura"] - 1)
    ban = np.zeros(shape, bool)
    n = int(max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))) + 1
    for t in np.linspace(0.0, 1.0, n * 2):
        x, y = int(round(p0[0] + (p1[0] - p0[0]) * t)), int(round(p0[1] + (p1[1] - p0[1]) * t))
        ban[y, x] = True
        if x + 1 < Ww:
            ban[y, x + 1] = True
    g["bandolera"] = ban & g["abrigo"]
    g["balas"] = np.zeros(shape, bool)
    ys_b, xs_b = np.nonzero(g["bandolera"])
    for k, (y, x) in enumerate(sorted(zip(ys_b, xs_b))):
        if k % 5 == 2:
            g["balas"][y, x] = True
    # ── piernas: pantalón; botas altas desde ~55 % entre rodilla y tobillo, con puño que sobresale 1 celda
    bota_y = h["rodilla"] + int(round(0.55 * (h["tobillo"] - h["rodilla"])))
    piernas, pies = c.parte("leg_l", "leg_r"), c.parte("foot_l", "foot_r")
    g["pantalon"] = piernas & (Y < bota_y)
    pun = {}
    for y in (bota_y, bota_y + 1):
        for lado in ("leg_l", "leg_r"):
            e = c.ext(y, lado)
            if e:
                pun.setdefault(y, []).append((e[0] - 1 if lado == "leg_l" else e[0], e[1] + 1 if lado == "leg_r" else e[1]))
    g["puno_extra"] = _rangos(shape, pun) & ~c.mask
    g["botas"] = (piernas & (Y >= bota_y)) | pies | g["puno_extra"]
    g["puno"] = _rangos(shape, {y: (c.x0, c.x1) for y in (bota_y, bota_y + 1)}) & g["botas"]
    g["bota_y"] = bota_y
    # ── mano de atrás: guante sobre la culata de la pistola, y la funda debajo (la mano descansa sobre el arma enfundada)
    mano = (c.parte(trasero[1]) | c.parte(trasero[0])) & (Y >= h["entrepierna"])           # la mano de atrás y el brazo que cuelga junto a ella
    if mano.any():
        ys_m = np.nonzero(mano.any(1))[0]
        y_a, y_b = int(ys_m.min()), int(ys_m.max())
        n_m = y_b - y_a + 1
        g["guante"] = mano & (Y <= y_a + int(round(0.40 * n_m)))
        g["culata"] = mano & (Y > y_a + int(round(0.40 * n_m))) & (Y <= y_a + int(round(0.58 * n_m)))
        g["funda"] = mano & (Y > y_a + int(round(0.58 * n_m)))
    else:
        g["guante"] = g["culata"] = g["funda"] = np.zeros(shape, bool)
    # ── arma delantera: carabina de palanca con la MISMA extensión que el arma de A (mismo borde extremo)
    if zona_arma.sum() >= 12:
        ys_z, xs_z = np.nonzero(zona_arma)
        wx0 = int(xs_z.min())
        punta = zona_arma & (X <= wx0 + 2)
        yc = int(np.median(np.nonzero(punta)[0]))
        g["arma_x0"], g["arma_yc"] = wx0, yc
        L = lambda dx: wx0 + dx                                                       # noqa: E731
        g["cañon"] = _rangos(shape, {yc: (L(0), L(9)), yc - 1: (L(1), L(1))})
        g["tubo"] = _rangos(shape, {yc + 1: (L(3), L(9))})
        g["guardamano"] = _rangos(shape, {yc: (L(10), L(13)), yc + 1: (L(10), L(13)), yc - 1: (L(10), L(13))})
        g["recamara"] = _rangos(shape, {yc - 1: (L(14), L(17)), yc: (L(14), L(17)), yc + 1: (L(14), L(17)), yc + 2: (L(14), L(17))})
        g["martillo"] = _rangos(shape, {yc - 2: (L(17), L(17))})
        g["palanca"] = _rangos(shape, {yc + 3: (L(14), L(16)), yc + 4: (L(14), L(14))})
        g["culata_arma"] = _rangos(shape, {yc - 1: (L(18), L(24)), yc: (L(18), L(25)), yc + 1: (L(18), L(25)), yc + 2: (L(19), L(24)), yc + 3: (L(20), L(23))})
        g["mano_arma"] = _rangos(shape, {yc + 2: (L(10), L(13)), yc + 3: (L(10), L(13))})
        g["arma"] = g["cañon"] | g["tubo"] | g["guardamano"] | g["recamara"] | g["martillo"] | g["palanca"] | g["culata_arma"] | g["mano_arma"]
    else:
        g["arma"] = np.zeros(shape, bool)
    # ── mochila con manta enrollada (equipo saliente: no cuenta como cuerpo)
    top = h["hombro"] + 2
    bot = h["entrepierna"] + 1
    xa_m = c.x1 - 3
    anch = max(6, int(round(0.30 * c.ancho)))
    lim = shape[1] - 3                                                                  # la mochila entera, con su contorno y una columna libre, adentro de la grilla (no se corta en el borde)
    anch = max(4, min(anch, lim - xa_m - 3))
    rect = np.zeros(shape, bool)
    rect[top:bot + 1, xa_m:xa_m + anch + 3] = True
    esq = _elipse(shape, (top + bot) / 2.0, xa_m + (anch + 3) / 2.0 - 0.5, (bot - top) / 2.0 + 1.5, (anch + 3) / 2.0 + 0.8)
    g["mochila"] = rect & esq
    rr = max(3.0, 0.14 * c.ancho)
    g["manta"] = _elipse(shape, top - 1, xa_m + (anch + 3) / 2.0, rr * 0.85, rr)
    rx_c = max(1.5, 0.05 * c.alto)
    g["cantimplora"] = _elipse(shape, bot - 1, min(xa_m + anch + 3.5, lim - rx_c + 0.4), max(2.0, 0.07 * c.alto), rx_c)
    return g


def _tono(hex_: str) -> float:
    rgb = np.array([[int(hex_[i:i + 2], 16) for i in (1, 3, 5)]], np.float32) / 255.0
    _, a_, b_ = (V.color.rgb_to_oklab(rgb)[0] * 100.0).tolist()
    return float(np.degrees(np.arctan2(b_, a_)))


def _desvio_hacia_amarillo(hex_: str, dH: float) -> float:
    """`V.rampa` desvía el tono `dH` grados por escalón hacia ángulos MENORES al subir la luz. Esa regla de A (luces cálidas, sombras frías) es cierta para verdes y azules; para marrones, piel y naranjas
    (tono < 100°) «hacia el amarillo» es hacia ángulos MAYORES, y desviarlos hacia el rojo da luces rosadas. Se conserva la regla (luces hacia el amarillo, sombras hacia el azul) y se corrige el sentido."""
    delta = ((100.0 - _tono(hex_) + 180.0) % 360.0) - 180.0
    return -dH if delta > 0 else dH


def _ajustar_a_estilo(P, idx, S, desc_a: dict, *, f_contraste: float = 1.3, f_croma: float = 1.5, f_colores: float = 1.5) -> dict:
    """Pone la paleta del personaje nuevo en la escala de A, con lo que `descriptores.pixel` MIDIÓ de A: contraste (luz alta − luz baja), croma medio y cantidad de colores (A pinta con 16, no con 60).
    Es la parte de «estilo» que no es del personaje: la clave de luz y la saturación del dibujo. Las luces se comprimen hacia las sombras (el contorno oscuro no se mueve) y el croma se escala parejo;
    después se unen los colores más parecidos hasta `f_colores × colores de A`. -> informe con antes/después."""
    lab = D._hex_lab(P.pal)
    Lall = lab[idx[S], 0]
    p5, p95 = np.percentile(Lall, 5), np.percentile(Lall, 95)
    antes = {"contraste": float(p95 - p5), "croma": float(np.hypot(lab[idx[S], 1], lab[idx[S], 2]).mean()), "colores": int(len(np.unique(idx[S])))}
    objetivo_c = desc_a["contraste"] * f_contraste
    if antes["contraste"] > objetivo_c:
        k = objetivo_c / antes["contraste"]
        lab[:, 0] = np.where(lab[:, 0] > p5, p5 + (lab[:, 0] - p5) * k, lab[:, 0])
    objetivo_k = max(desc_a["croma"] * f_croma, 2.5)
    if antes["croma"] > objetivo_k:
        s = objetivo_k / antes["croma"]
        lab[:, 1:] *= s
    P.pal = V._to_hex(lab.astype(np.float32))
    n_obj = int(round(desc_a["colores"] * f_colores))
    V.unir_colores(idx, S, P.pal, n_obj)
    used = np.unique(idx[idx >= 0])                                                              # paleta compacta: solo lo usado
    remap = np.full(len(P.pal), -1, np.int16)
    remap[used] = np.arange(len(used), dtype=np.int16)
    idx[idx >= 0] = remap[idx[idx >= 0]]
    P.pal = [P.pal[int(u)] for u in used]
    lab2 = D._hex_lab(P.pal)
    L2 = lab2[idx[S], 0]
    despues = {"contraste": float(np.percentile(L2, 95) - np.percentile(L2, 5)), "croma": float(np.hypot(lab2[idx[S], 1], lab2[idx[S], 2]).mean()), "colores": int(len(P.pal))}
    return {"antes": antes, "despues": despues, "objetivos": {"contraste": objetivo_c, "croma": objetivo_k, "colores": n_obj}}


def _separar_de_a(P, idx, S, pal_a_lab: np.ndarray, conservar, de_min: float = 3.2) -> int:
    """Salvaguarda de novedad: ningún color del personaje nuevo (salvo el contorno, que A define y se conserva a propósito) queda a menos de `de_min` de un color de A. Si alguno quedó cerca se lo corre
    lo mínimo en luz/croma/tono hasta separarlo; es un ajuste de 1–3 unidades de Oklab (no cambia qué material es). -> cantidad de colores corridos."""
    lab = D._hex_lab(P.pal)
    corridos = 0
    conservar = {int(conservar)} if np.isscalar(conservar) else {int(c) for c in conservar}          # un color (el contorno) o varios (un contorno de dos anillos)
    for u in np.unique(idx[S]):
        if int(u) in conservar:
            continue
        if np.linalg.norm(pal_a_lab - lab[u], axis=1).min() >= de_min:
            continue
        L0, a0, b0 = lab[u]
        C0, h0 = float(np.hypot(a0, b0)), float(np.arctan2(b0, a0))
        mejor = None
        for dl, dc, dh in sorted(((dl, dc, dh) for dl in (-5, -3, 0, 3, 5) for dc in (0, 2, 4) for dh in (-35, -20, 0, 20, 35)), key=lambda t: abs(t[0]) / 5 + t[1] / 4 + abs(t[2]) / 35):
            cand = np.array([L0 + dl, (C0 + dc) * np.cos(h0 + np.radians(dh)), (C0 + dc) * np.sin(h0 + np.radians(dh))])
            if np.linalg.norm(pal_a_lab - cand, axis=1).min() >= de_min:
                mejor = cand
                break
        if mejor is not None:
            lab[u] = mejor
            corridos += 1
    P.pal = V._to_hex(lab.astype(np.float32))
    return corridos


def _toca(m_sobre: np.ndarray, m_bajo: np.ndarray) -> np.ndarray:
    return ndi.binary_dilation(m_sobre, structure=ndi.generate_binary_structure(2, 1)) & m_bajo & ~m_sobre


def vestir_filas(a, *, atuendo: dict | None = None, semilla: int = 7) -> tuple:
    """-> (Seen del personaje nuevo, informe). `a`: lo que vio `seer` de la imagen de A. No la abre ni la modifica: usa solo su modelo (retícula + partes + paleta)."""
    at = dict(EXPLORADOR if atuendo is None else atuendo)
    d = V.seen_a_dict(a)
    idx0 = np.array(d["idx"], np.int16)
    parts0 = np.array(d["parts"], np.int8)
    names0 = list(d["part_names"])
    espejado = False
    c = medir(idx0 >= 0, parts0, names0)
    if c.mira > 0:                                                    # el armario está pensado para quien mira a la izquierda: se espeja el modelo y al final se vuelve
        idx0, parts0, espejado = idx0[:, ::-1].copy(), parts0[:, ::-1].copy(), True
        c = medir(idx0 >= 0, parts0, names0)
    H, W = idx0.shape
    shape = (H, W)
    g = _geometria(c, shape)
    M0 = idx0 >= 0
    R = V.reglas(a)
    n, dL, dH = R["rampa"], R["salto_de_luz"], R["desvio_de_tono"]
    n_p = min(n, 5)
    P = V._Pal(a)
    pal_ids = {}

    def rampa(k, nn=None, mult=1.3):
        if (k, nn, mult) not in pal_ids:
            pal_ids[(k, nn, mult)] = P.ramp_ids(at[k], nn or n_p, dL * mult, _desvio_hacia_amarillo(at[k], dH))
        return pal_ids[(k, nn, mult)]

    Y = np.arange(H)[:, None]
    X = np.arange(W)[None, :]
    cero = np.zeros((H, W), bool)
    # ── 1. SILUETA NUEVA (el cuerpo de A queda; se saca el casco y la careta de arriba y el fusil, y se agregan ala, vuelo, puños y mochila)
    cabeza = c.parte("head")
    sobre_cara = cabeza & (Y < g["ala_y"] + g["grosor"])
    hat = g["copa"] | g["ala"] | g["caida"]
    S = M0.copy()
    S[sobre_cara] = False
    S[g["zona_arma"]] = False
    S |= hat | g["falda"] | g["puno_extra"] | g["arma"]
    pack = (g["mochila"] | g["manta"] | g["cantimplora"]) & ~S
    S |= pack
    lbl, nl = ndi.label(S, structure=np.ones((3, 3), bool))          # lo que quedó suelto (sin tocar el cuerpo) se descarta: una sola pieza
    if nl > 1:
        S &= (lbl == np.argmax(np.bincount(lbl[lbl > 0])))
    # ── 2. ETIQUETAS: las celdas que quedan del cuerpo conservan la suya; lo nuevo toma la de la parte más cercana (o una propia)
    names = names0 + [nm for nm in NOMBRES_NUEVOS if nm not in names0]
    pid = {nm: i for i, nm in enumerate(names)}
    parts = np.full((H, W), -1, np.int8)
    parts[M0 & S] = parts0[M0 & S]

    def mas_cercana(objetivo, fuentes):
        if not fuentes.any() or not objetivo.any():
            return
        _, (iy, ix) = ndi.distance_transform_edt(~fuentes, return_indices=True)
        parts[objetivo] = parts0[iy[objetivo], ix[objetivo]]

    parts[hat & S] = pid["casco"]
    parts[g["panuelo"] & S] = pid["cuello_tela"]
    parts[pack] = pid["mochila"]
    mas_cercana((g["falda"] | g["puno_extra"]) & S & (parts < 0), c.parte("leg_l", "leg_r") & S)          # el vuelo del abrigo y los puños son «pierna» para el medidor
    arma_s = g["arma"] & S
    if arma_s.any():
        (brazo_n, mano_n), _ = _brazo_delantero(c)
        tip = arma_s & (X <= g["arma_x0"] + 5)
        parts[arma_s & (parts < 0)] = names0.index(brazo_n)
        parts[tip & (parts < 0)] = names0.index(mano_n)
    mas_cercana(S & (parts < 0), S & (parts >= 0) & ~pack)
    # ── 3. PINTURA por capas (de atrás hacia adelante): cada celda de la silueta la pinta UNA prenda; el volumen de cada pieza se calcula sobre lo que se ve de ella
    quien = np.full((H, W), -1, np.int16)
    capas, por_nombre = [], {}

    def capa(nombre, mask, ramp_k, forma="domo", tela=False, nn=None):
        k = len(capas)
        capas.append({"nombre": nombre, "mask": mask & S, "ramp": ramp_k, "forma": forma, "tela": tela, "nn": nn})
        por_nombre[nombre] = capas[-1]
        quien[mask & S] = k

    capa("mochila", g["mochila"] & pack, "mochila", "domo", True)
    capa("manta", g["manta"] & pack, "manta", "domo")
    capa("cantimplora", g["cantimplora"] & pack, "metal", "domo")
    capa("pelo", g["pelo"], "pelo", "domo")
    capa("cara", g["cara"], "piel", "plano")
    capa("pantalon", g["pantalon"], "pantalon", "cilindro", True)
    capa("botas", g["botas"], "bota", "domo", True)
    capa("puno_de_bota", g["puno"] & g["botas"], "puno", "plano")
    capa("faldon", g["faldon"], "abrigo", "plano", True)
    capa("tronco", g["tronco"], "abrigo", "domo", True)
    capa("manga_de_atras", g["manga_atras"], "abrigo", "domo", True)
    capa("manga_del_frente", g["manga_frente"], "abrigo", "domo", True)
    capa("solapa", g["solapa"], "solapa", "plano")
    capa("camisa", g["camisa"], "camisa", "plano")
    capa("cinturon", g["cinturon"], "cinturon", "plano")
    capa("hebilla", g["hebilla"], "hebilla", "domo", nn=3)
    capa("bandolera", g["bandolera"], "cinturon", "plano")
    capa("guante", g["guante"], "guante", "domo")
    capa("culata_de_pistola", g["culata"], "madera", "cilindro")
    capa("funda", g["funda"], "funda", "domo")
    capa("panuelo", g["panuelo"], "panuelo", "domo", True)
    capa("copa", g["copa"], "sombrero", "domo", True)
    capa("cinta_de_sombrero", g["cinta"] & g["copa"], "cinta", "plano")
    capa("ala", g["ala"] | g["caida"], "sombrero", "plano")
    for nm, key, ramp_k, forma in (("cañon", "cañon", "metal", "cilindro"), ("tubo", "tubo", "metal", "cilindro"), ("guardamano", "guardamano", "madera", "cilindro"), ("recamara", "recamara", "laton", "plano"),
                                   ("culata", "culata_arma", "madera", "cilindro"), ("mano_del_arma", "mano_arma", "guante", "domo")):
        capa(nm, g.get(key, cero), ramp_k, forma)
    capa("martillo_y_palanca", g.get("martillo", cero) | g.get("palanca", cero), "metal", "plano")
    idx = np.full((H, W), -1, np.int16)
    rng = np.random.default_rng(semilla)
    for k, cp in enumerate(capas):
        cp["visible"] = (quien == k) & S
        if cp["visible"].any():
            V.pintar_pieza(idx, cp["visible"], rampa(cp["ramp"], cp["nn"]), forma=cp["forma"])
    sin_pintar = S & (idx < 0)
    idx[sin_pintar] = rampa("abrigo")[1]
    vis = lambda nm: por_nombre[nm]["visible"] if nm in por_nombre else cero          # noqa: E731
    # textura de tela (manchas de ~1–2 celdas, como A) en las piezas de tela
    for cp in capas:
        if cp["tela"] and cp["visible"].any():
            V.textura_de_tela(idx, cp["visible"], rampa(cp["ramp"], cp["nn"]), rng, tam=1.3, umbral=0.5)
    # ── 4. DETALLE (líneas de 1 celda y puntos): rasgos, separación entre piezas, costuras, botones, balas, manta
    idx[g["ojos"] & S] = rampa("ojos", 3)[0]
    idx[g["brillo_ojos"] & S] = rampa("camisa", 3)[-1]
    idx[g["oreja"] & S] = rampa("piel", 3)[1]
    for y, x in zip(*np.nonzero(g["balas"] & S)):
        idx[y, x] = rampa("laton", 3)[-1]
    ys_c, xs_c = np.nonzero(g["camisa"] & S)
    for y in sorted(set(ys_c.tolist()))[1::3]:                                                       # botones de la camisa: 1 celda cada 3 filas
        idx[y, int(np.median(xs_c[ys_c == y]))] = rampa("camisa", 3)[0]
    sombra = np.zeros((H, W), bool)
    sombra[g["ala_y"] + g["grosor"], :] = True
    idx[sombra & vis("cara")] = rampa("piel", 3)[0]                                                  # sombra del ala sobre la frente
    idx[sombra & vis("pelo")] = rampa("pelo", 3)[0]
    # separación de piezas: la pieza de abajo se oscurece en el borde que toca a la de arriba (como el contorno oscuro que A dibuja entre sus partes)
    for sobre, bajo in (("manga_de_atras", "tronco"), ("manga_de_atras", "faldon"), ("manga_del_frente", "tronco"), ("panuelo", "tronco"), ("ala", "cara"), ("ala", "pelo"), ("faldon", "pantalon"),
                        ("botas", "pantalon"), ("tronco", "faldon"), ("cinta_de_sombrero", "copa"), ("guante", "manga_de_atras"), ("funda", "faldon")):
        if sobre in por_nombre and bajo in por_nombre:
            linea_ = _toca(vis(sobre), vis(bajo))
            idx[linea_] = rampa(por_nombre[bajo]["ramp"], por_nombre[bajo]["nn"])[0]
    # ala: cara superior clara, cara inferior en sombra, caída oscura
    ala_v, rs = vis("ala"), rampa("sombrero")
    idx[ala_v & (Y == g["ala_y"])] = rs[-1]
    idx[ala_v & (Y > g["ala_y"])] = rs[0] if g["grosor"] > 1 else rs[1]
    # faldón: abertura trasera y dos pliegues (líneas verticales cortadas), dobladillo oscuro
    fa = vis("faldon") | (vis("tronco") & g["falda"])
    oscuro_f = rampa("abrigo")[0]
    ent, fy = c.hitos["entrepierna"], g["falda_y"]
    for dx, corte in ((1, 99), (-6, 3), (6, 3)):
        xx = int(round(c.eje)) + dx
        for y in range(ent + 1, fy):
            if corte == 99 or (y - ent) % corte != 0:
                if 0 <= xx < W and fa[y, xx]:
                    idx[y, xx] = oscuro_f
    idx[vis("faldon") & (Y == fy)] = oscuro_f
    # manta enrollada: rayas a lo largo y dos correas
    mnt = vis("manta")
    if mnt.any():
        ys_m, xs_m = np.nonzero(mnt)
        cy_m = (ys_m.min() + ys_m.max()) / 2.0
        idx[mnt & (np.abs(Y - cy_m) < 0.6)] = rampa("cuerda", 3)[1]
        for fx in (0.28, 0.72):
            xx = int(round(xs_m.min() + fx * (xs_m.max() - xs_m.min())))
            idx[mnt & (X == xx)] = rampa("cinturon", 3)[0]
    # ── 5. CONTORNO: anillo de 1 celda en el borde de TODA la silueta nueva, con el color de borde de A (regla de estilo de A)
    borde_a = M0 & ~ndi.binary_erosion(M0)
    ids_b, cn_b = np.unique(idx0[borde_a], return_counts=True)
    contorno = P.id(list(a.palette)[int(ids_b[np.argmax(cn_b)])])
    borde = S & ~ndi.binary_erosion(S, structure=ndi.generate_binary_structure(2, 1), border_value=0)
    idx[borde] = contorno
    for cp in capas:                                                                                # chispas de luz de 1 celda en el borde que mira a la luz, en las piezas grandes (A también las pone)
        m = cp["visible"] & (idx >= 0) & ~borde
        if m.sum() < 30:
            continue
        edge = m & ~ndi.binary_erosion(m)
        _d, nx, ny = V._normal(m)
        cand = np.argwhere(edge & ((nx * V.LUZ[0] + ny * V.LUZ[1]) > 0.5))
        if len(cand):
            for y, x in cand[rng.choice(len(cand), size=min(len(cand), max(1, len(cand) // 12)), replace=False)]:
                idx[y, x] = rampa(cp["ramp"], cp["nn"])[-1]
    # brillos de 1 celda (A tiene ~0,5 % de celdas mucho más claras que todas sus vecinas): uno en el borde que mira a la luz de cada pieza con material que brilla o con volumen grande
    brillo = rampa("camisa", 3)[-1]
    for nm in ("copa", "ala", "recamara", "hebilla", "cañon", "botas", "tronco", "panuelo", "manta", "mochila", "faldon", "cara", "guardamano"):
        if nm not in por_nombre:
            continue
        m = por_nombre[nm]["visible"] & ~borde & ~ndi.binary_dilation(borde)
        if m.sum() < 3:
            continue
        ys_, xs_ = np.nonzero(m)
        k_ = int(np.argmax(-(xs_ * V.LUZ[0] + ys_ * V.LUZ[1])))                     # la celda interior más cercana a la luz (arriba a la izquierda)
        idx[ys_[k_], xs_[k_]] = brillo
    # ── 6. el oscuro casi neutro (contorno, metal, suelas) recibe el mismo matiz oliva que usa `vestir` (regla de material, igual para todo el personaje)
    usados = np.unique(idx[idx >= 0])
    lab_p = seer.to_lab100(np.array([[int(h_[i:i + 2], 16) for i in (1, 3, 5)] for h_ in P.pal], np.uint8).reshape(-1, 1, 3))[:, 0, :]
    mapa = {}
    for u in usados:
        Lu, au, bu = lab_p[u]
        if Lu < 46.0 and np.hypot(au, bu) < 4.0:
            mapa[int(u)] = P.id(V._to_hex(np.array([[Lu, au - 1.6, bu + 3.4]], np.float32))[0])
    for u, v in mapa.items():
        idx[idx == u] = v
    idx[~S] = -1
    parts[~S] = -1
    ajuste = _ajustar_a_estilo(P, idx, S, R["descriptores"])
    pal_a_lab = D._hex_lab(list(a.palette))[np.unique(idx0[idx0 >= 0])]
    ajuste["colores_separados_de_A"] = _separar_de_a(P, idx, S, pal_a_lab, conservar=int(np.argmin(np.linalg.norm(D._hex_lab(P.pal) - D._hex_lab([list(a.palette)[int(ids_b[np.argmax(cn_b)])]])[0], axis=1))))
    prendas = {cp["nombre"]: cp["visible"].copy() for cp in capas if cp["visible"].any()}
    if espejado:
        idx, parts, S, M0 = idx[:, ::-1].copy(), parts[:, ::-1].copy(), S[:, ::-1].copy(), M0[:, ::-1].copy()
        prendas = {k: v[:, ::-1].copy() for k, v in prendas.items()}
        sin_pintar = sin_pintar[:, ::-1]
    dn = dict(d, idx=idx.tolist(), parts=parts.astype(int).tolist(), palette=list(P.pal), part_names=names, size=list(a.size))
    nuevo = V.seen_de_dict(dn)
    nuevo.notes = list(getattr(a, "notes", [])) + ["Resultado 2 (armario por filas): otro personaje sobre el cuerpo de A; prendas calculadas desde las filas del cuerpo y pintadas con las reglas de estilo medidas de A"]
    info = {"hitos": c.hitos, "eje": c.eje, "mira": c.mira, "espejado": espejado, "reglas": {k: R[k] for k in ("rampa", "salto_de_luz", "desvio_de_tono", "contorno_luz", "croma")},
            "prendas": {k: int(v.sum()) for k, v in prendas.items()}, "celdas_antes": int(M0.sum()), "celdas_despues": int(S.sum()), "celdas_sin_prenda": int(sin_pintar.sum()),
            "celdas_quitadas": int((M0 & ~S).sum()), "celdas_agregadas": int((S & ~M0).sum()),
            "ajuste_de_estilo": ajuste, "inferido": {"cara_bajo_el_casco_y_la_careta": int(g["cara"].sum() + g["pelo"].sum() + g["panuelo"].sum()), "mano_y_antebrazo_bajo_el_fusil": int(g["mano_arma"].sum() if "mano_arma" in g else 0)},
            "mascaras_de_prendas": prendas}
    return nuevo, info


# ------------------------------------------------------------------------------------------------------------------ para el 3D por capas (solid/capas.py)
GRUPOS_3D = {"sombrero": ("copa", "cinta_de_sombrero", "ala"), "abrigo": ("tronco", "manga_de_atras", "manga_del_frente", "faldon", "solapa", "camisa", "cinturon", "hebilla", "bandolera"),
             "pantalon": ("pantalon",), "botas": ("botas", "puno_de_bota"), "guantes": ("guante",),
             "fusil": ("cañon", "tubo", "guardamano", "recamara", "culata", "mano_del_arma", "martillo_y_palanca"), "bolsillo": ("funda", "culata_de_pistola")}


def para_3d(a, b, info: dict) -> tuple:
    """(Seen, prendas) para `solid.capas.construir(seen, prendas=prendas)`: CUERPO → ROPA con las prendas que pintó el armario.
    * El CUERPO es el de A: solo las celdas que ya eran de A conservan su etiqueta de cuerpo (cabeza, torso, brazos, piernas); lo que el armario agregó (ala, vuelo del abrigo, puños, carabina, mochila) no es cuerpo.
    * Cada PRENDA conserva su propia silueta (máscaras del armario agrupadas: sombrero, abrigo, pantalón, botas, guantes, fusil, bolsillo) y se superpone al cuerpo, que queda entero adentro. El pañuelo y la mochila
      ya son etiquetas de prenda.
    No cambia `b`: devuelve una copia."""
    import copy
    b3 = copy.deepcopy(b)
    ma = D._layer(a).idx >= 0
    mb = D._layer(b3).idx >= 0
    names = list(b3.part_names)
    parts = np.asarray(b3.parts).copy()
    parts[(parts == names.index("casco")) & ma] = names.index("head")                      # el sombrero cubre la cabeza de A: abajo está su cabeza
    prenda_por_etiqueta = [names.index(n) for n in ("casco", "cuello_tela", "mochila") if n in names]
    parts[(mb & ~ma) & ~np.isin(parts, prenda_por_etiqueta)] = -1                           # lo agregado no es cuerpo
    parts[(parts == names.index("casco"))] = -1                                             # (el ala que sobresale de la silueta de A)
    b3.parts = parts.astype(np.int8)
    masks = info["mascaras_de_prendas"]
    prendas = {}
    for prenda, nombres in GRUPOS_3D.items():
        m = np.zeros(mb.shape, bool)
        for nm in nombres:
            if nm in masks:
                m |= masks[nm]
        if m.any():
            prendas[prenda] = m & mb
    return b3, prendas
