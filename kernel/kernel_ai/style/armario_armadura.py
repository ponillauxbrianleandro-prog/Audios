"""Armario de ARMADURA: el Resultado 2 de la vaquera (otro personaje, otro equipo, otra ropa, el MISMO cuerpo en celdas).

La vaquera de la imagen 1 es un dibujo de 283×109 celdas con una pose muy particular: el brazo derecho levantado hasta el ala del sombrero (el puño queda al lado de la cabeza), el izquierdo
colgando con el revólver y la cara casi tapada por el pelo y el sombrero. Esta receta la reemplaza por una **caballera**: yelmo con penacho y cofia de malla, gola, hombreras, peto con cresta, cinturón,
tabardo carmesí, grebas, una capa azul a la espalda, un estandarte en la mano levantada y una espada en la otra. El cuerpo —cada celda del tronco, los brazos y las piernas— queda donde estaba; lo que cambia
es lo que lo cubre y lo que sobresale (capa, asta con estandarte y espada, que se etiquetan `mochila` y `fusil` y el medidor de proporciones no cuenta como cuerpo).

**Cómo se arma sin ver la imagen** (misma regla que `armario_filas`: solo el MODELO de A —retícula + partes + paleta—):
  1. `anclas(a)` MIDE en el modelo lo que la receta necesita: la coronilla y el eje (de `cuerpo_filas`), el puño levantado y la mano de abajo (cajas de `hand_*`), y la cara (el bloque de celdas de color piel
     más cercano al eje; el color de piel sale de la mano desnuda y del antebrazo, no de una lista). Con eso calcula UNA traslación y comprueba que el cuerpo sea del tamaño y la pose para los que se dibujó;
     si no, **dice cuál ancla no coincide y por cuánto** (`NoSeVeste`) en vez de vestir mal. La receta se dibujó sobre el cuerpo de la vaquera: a otro (el soldado, un cuerpo espejado, otra escala) no le calza,
     y para ellos está el armario por filas (`armario_filas`).
  2. Cada pieza se calcula sobre el cuerpo: las que cubren una parte (peto, mangas, muslos, grebas, sabatones) son las celdas de esa parte entre dos hitos; las que sobresalen (yelmo, hombreras, capa, asta,
     espada) son formas que se apoyan en las anclas. Se pintan con `vestir.pintar_pieza` y las reglas de estilo MEDIDAS de A (largo de rampa, salto de luz, desvío de tono, contorno en dos anillos con los
     colores de borde de A); después `armario_filas._ajustar_a_estilo` pone contraste, croma y cantidad de colores al nivel de A y `_separar_de_a` aleja de A todo color que no sea contorno.
  3. Las etiquetas del cuerpo no se tocan (la cabeza que queda bajo el yelmo pasa a `casco` / `cuello_tela`, que el medidor cuenta como cabeza), así que las proporciones en celdas dan 0 de diferencia."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from . import armario_filas as AF
from . import descriptores as D
from . import vestir as V
from .cuerpo_filas import medir

NOMBRES_NUEVOS = ("casco", "cuello_tela", "mochila", "fusil")
EJE_PETO = 55                                  # columna de la cresta del peto (en el cuadro de diseño)

# El cuerpo de A sobre el que se dibujó esta receta (todas las coordenadas de abajo están en ese cuadro). Lo que mide `anclas` se compara con esto.
DISENO = {"alto": 190, "ancho": 106, "corona": 20, "eje": 56.0, "puno": (84.0, 43.0), "mano_baja": (5.5, 146.0), "cara": (52.6, 58.2)}
TOLERANCIA_CELDAS = 3.0                        # cuánto puede estar corrida una ancla (una vez trasladado el cuerpo) para que la receta le calce

PALETAS = {                                    # colores BASE de cada pieza (la rampa de cada una sale de las reglas de estilo medidas de A)
    "acero_y_carmesi": {"acero": "#8a9cb2", "acero2": "#5d6d86", "oscuro": "#3c485e", "bota": "#2a3447", "malla": "#4a566c", "tabardo": "#9c2a3c", "capa": "#27386a", "oro": "#d9ad45", "cuero": "#2a2030",
                        "piel": "#c98f62", "hoja": "#d6e0ec", "asta": "#7a5a44", "pluma": "#b8334a"},
    "acero_y_azul": {"acero": "#8a9cb2", "acero2": "#5d6d86", "oscuro": "#3c485e", "bota": "#2a3447", "malla": "#4a566c", "tabardo": "#3a52a0", "capa": "#232f5e", "oro": "#c8d0dc", "cuero": "#232838",
                     "piel": "#c98f62", "hoja": "#dfe8f2", "asta": "#6a7388", "pluma": "#e4ecf6"},
    "bronce_y_granate": {"acero": "#a39c94", "acero2": "#6f6962", "oscuro": "#43403c", "bota": "#322f2b", "malla": "#57524c", "tabardo": "#9c2a3c", "capa": "#5a1c2a", "oro": "#c9964a", "cuero": "#2a2220",
                         "piel": "#c98f62", "hoja": "#e2dcd2", "asta": "#7a5a44", "pluma": "#b8334a"},
}
PALETA_POR_DEFECTO = "acero_y_carmesi"
F_CROMA, F_COLORES = 1.0, 1.2                  # tope de croma (× el de A) y de cantidad de colores (× los de A) del ajuste de estilo


class NoSeVeste(ValueError):
    """La receta de la armadura no calza con este cuerpo (el mensaje dice qué ancla y por cuánto)."""


# ------------------------------------------------------------------------------------------------------------------ anclas (se miden en el MODELO de A)
def _modelo(a) -> tuple:
    d = V.seen_a_dict(a)
    return d, np.array(d["idx"], np.int16), np.array(d["parts"], np.int8), list(d["part_names"])


def _piel(c, idx0, paleta) -> np.ndarray:
    """Ids de la paleta que son piel: el matiz medio de los colores cromáticos de la mano levantada y del antebrazo (que son piel desnuda), ±15° de matiz."""
    lab = D._hex_lab(paleta)
    croma = np.hypot(lab[:, 1], lab[:, 2])
    matiz = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360
    base = idx0[c.parte("hand_l", "hand_r", "arm_l", "arm_r") & (idx0 >= 0)]
    ids = [int(i) for i in np.unique(base) if croma[i] >= 5.0 and 40 <= matiz[i] <= 100]
    if not ids:
        raise NoSeVeste("no se encontró piel desnuda (manos o antebrazo con color de piel) para medir el color de la cara")
    w = np.array([(base == i).sum() for i in ids], float)
    ang = np.radians([matiz[i] for i in ids])
    medio = np.degrees(np.arctan2((np.sin(ang) * w).sum(), (np.cos(ang) * w).sum())) % 360
    dh = np.abs((matiz - medio + 180) % 360 - 180)
    return np.nonzero((dh <= 15) & (croma >= 4.0) & (lab[:, 0] >= 40))[0]


def anclas(a) -> dict:
    """Lo que la receta mide del modelo de A: caja y hitos del cuerpo, puño levantado, mano de abajo y cara. Levanta `NoSeVeste` si falta algo o no coincide con el cuerpo de diseño."""
    d, idx0, parts0, names0 = _modelo(a)
    M0 = idx0 >= 0
    c = medir(M0, parts0, names0)
    falta = [n for n in ("head", "torso", "arm_l", "arm_r", "hand_l", "hand_r", "leg_l", "leg_r", "foot_l", "foot_r") if n not in names0 or not c.parte(n).any()]
    if falta:
        raise NoSeVeste("al personaje le faltan partes del cuerpo: " + ", ".join(falta))
    if c.mira > 0:
        raise NoSeVeste("el personaje mira a la derecha: la armadura se dibujó para uno que mira a la izquierda (se probaría espejando el modelo, y no está probado)")
    for k, v in (("alto", c.alto), ("ancho", c.ancho)):
        if abs(v - DISENO[k]) > TOLERANCIA_CELDAS:
            raise NoSeVeste(f"el cuerpo mide {v} de {k} en celdas y la armadura se dibujó para {DISENO[k]} (±{TOLERANCIA_CELDAS:g}): no es del mismo tamaño")
    cajas = {}
    for n in ("hand_l", "hand_r"):
        ys, xs = np.nonzero(c.parte(n))
        cajas[n] = {"x": (int(xs.min()), int(xs.max())), "y": (int(ys.min()), int(ys.max())), "centro": ((xs.min() + xs.max()) / 2.0, (ys.min() + ys.max()) / 2.0)}
    alta, baja = sorted(("hand_l", "hand_r"), key=lambda n: cajas[n]["centro"][1])
    if cajas[alta]["centro"][1] > c.hitos["hombro"]:
        raise NoSeVeste("ninguna mano está levantada por encima de los hombros (la armadura lleva el estandarte en el puño levantado)")
    if cajas[alta]["centro"][0] < c.eje:
        raise NoSeVeste("la mano levantada está del lado izquierdo y la armadura se dibujó con el puño levantado a la derecha")
    skin = _piel(c, idx0, d["palette"])
    piel = np.isin(idx0, skin) & c.parte("head")
    lbl, n = ndi.label(ndi.binary_opening(piel, structure=ndi.generate_binary_structure(2, 1)), structure=np.ones((3, 3), bool))
    cara = None
    for k in range(1, n + 1):
        ys, xs = np.nonzero(lbl == k)
        if len(xs) >= 60 and (cara is None or abs(xs.mean() - c.eje) < abs(cara["centro"][0] - c.eje)):
            cara = {"centro": (float(xs.mean()), float(ys.mean())), "celdas": int(len(xs))}
    if cara is None:
        raise NoSeVeste("no se encontró un bloque de celdas de color piel en la cabeza (la cara que queda bajo el yelmo)")
    dy, dx = int(c.y0 - DISENO["corona"]), int(round(c.eje - DISENO["eje"]))
    medidas = {"puno": cajas[alta]["centro"], "mano_baja": cajas[baja]["centro"], "cara": cara["centro"]}
    desvios = {}
    for k, (xm, ym) in medidas.items():
        xd, yd = DISENO[k]
        desvios[k] = (round(xm - dx - xd, 2), round(ym - dy - yd, 2))
        if max(abs(desvios[k][0]), abs(desvios[k][1])) > TOLERANCIA_CELDAS:
            raise NoSeVeste(f"el ancla «{k}» está en {tuple(round(v, 1) for v in (xm - dx, ym - dy))} (ya trasladado el cuerpo) y la armadura la espera en {xd, yd} (±{TOLERANCIA_CELDAS:g}): es otra pose")
    return {"traslacion": {"dy": dy, "dx": dx}, "hitos": c.hitos, "eje": c.eje, "alto": c.alto, "ancho": c.ancho, "mano_alta": alta, "mano_baja": baja, "medidas": medidas, "desvios_respecto_del_diseno": desvios,
            "cara_celdas": cara["celdas"], "ids_de_piel": [int(i) for i in skin]}


def _trasladar(arr: np.ndarray, dy: int, dx: int, vacio) -> np.ndarray:
    """Devuelve `out` con out[y, x] = arr[y + dy, x + dx] (lo que cae fuera se pierde; las celdas nuevas valen `vacio`)."""
    H, W = arr.shape[:2]
    out = np.full_like(arr, vacio)
    ys, ye = max(0, -dy), min(H, H - dy)
    xs, xe = max(0, -dx), min(W, W - dx)
    if ys < ye and xs < xe:
        out[ys:ye, xs:xe] = arr[ys + dy:ye + dy, xs + dx:xe + dx]
    return out


# ------------------------------------------------------------------------------------------------------------------ geometría (en el cuadro de diseño)
def _poly(shape, pts):
    return V._mask(shape, polys=[pts])


def _cap(shape, x0, y0, x1, y1, r):
    return V._mask(shape, capsules=[(x0, y0, x1, y1, r)])


def _el(shape, cx, cy, rx, ry):
    return V._mask(shape, ellipses=[(cx, cy, rx, ry)])


def _geometria(idx0, parts0, names0) -> tuple:
    H, W = idx0.shape
    shape = (H, W)
    M0 = idx0 >= 0
    Y, X = np.mgrid[0:H, 0:W]

    def pn(*ns):
        return np.isin(parts0, [names0.index(n) for n in ns if n in names0]) & M0

    head0, torso0, arml0, armr0 = pn("head"), pn("torso"), pn("arm_l"), pn("arm_r")
    handl0, handr0 = pn("hand_l"), pn("hand_r")
    legl0, legr0, footl0, footr0 = pn("leg_l"), pn("leg_r"), pn("foot_l"), pn("foot_r")
    g = {}
    # ---- cabeza: cara (la piel se repinta, no se copia), domo del yelmo con su banda, penacho, barra nasal, cofia de malla y gola
    g["cara"] = _poly(shape, [(41, 51), (64, 51), (65.5, 57), (63, 64), (58, 68), (47, 68), (42, 64), (40, 57)])
    g["domo"] = _el(shape, 51, 41, 19.5, 19.5) & (Y <= 50)
    g["banda"] = _el(shape, 51, 41, 19.5, 19.5) & (Y >= 47) & (Y <= 50)
    g["pluma"] = _poly(shape, [(46, 30), (48, 24), (53, 20), (61, 20), (68, 22), (73, 27), (76, 33), (76, 40), (73, 37), (70, 33), (65, 30), (60, 29), (55, 31), (51, 34)])
    g["nasal"] = _poly(shape, [(50, 51), (53, 51), (53, 61), (51.5, 63), (50, 61)])
    g["cofia"] = _el(shape, 52, 62, 21, 18.5) & (Y >= 47) & (Y <= 79) & ~g["cara"] & ~g["domo"]
    g["gola"] = _poly(shape, [(40, 78), (46, 76), (60, 76), (68, 79), (70, 85), (62, 88), (46, 88), (39, 85)]) & (M0 | (Y <= 79))
    # ---- hombros y tronco
    g["hombrera_l"] = _el(shape, 37, 79, 10.5, 8.5)
    g["hombrera_r"] = _el(shape, 65, 83, 9, 8)
    g["peto"] = torso0 & (Y >= 80) & (Y <= 116)
    g["cinturon"] = (torso0 | legl0 | legr0 | arml0) & (Y >= 113) & (Y <= 118) & (X >= 33) & (X <= 76)
    g["hebilla"] = _poly(shape, [(50, 112), (58, 112), (58, 119), (50, 119)])
    g["tabardo"] = _poly(shape, [(33, 118), (76, 118), (79, 133), (80, 149), (26, 149), (27, 133)])
    # ---- brazo de abajo (con la espada)
    g["manga_l"] = arml0 & (Y <= 103) & (Y >= 70)
    g["codal_l"] = _el(shape, 23.5, 106, 6, 5.5) & arml0
    g["antebrazo_l"] = arml0 & (Y > 103)
    g["guante_l"] = handl0
    # ---- brazo levantado (con el estandarte)
    brazo_alto = M0 & (X >= 58) & (Y >= 36) & (Y <= 83) & ~torso0
    g["puno"] = M0 & (Y <= 49) & (X >= 77) & (Y >= 36)
    g["antebrazo_r"] = M0 & (X >= 79) & (Y >= 50) & (Y <= 66)
    g["codal_r"] = _el(shape, 84.5, 73, 7.5, 6.5) & M0
    g["manga_r"] = brazo_alto & (Y >= 69) & (X < 79) & ~g["codal_r"]
    # ---- piernas
    g["cuisse_l"] = legl0 & (Y >= 119) & (Y <= 150)
    g["cuisse_r"] = legr0 & (Y >= 119) & (Y <= 150)
    g["rodillera_l"] = (_el(shape, 37, 157, 9.5, 5.5) | (Y >= 151) & (Y <= 161)) & legl0          # la rodillera cubre toda la franja de la rodilla (entre el muslo y la greba), no solo su óvalo
    g["rodillera_r"] = (_el(shape, 69, 158, 9.5, 5.5) | (Y >= 151) & (Y <= 161)) & legr0
    g["greba_l"] = legl0 & (Y >= 162) & (Y <= 189)
    g["greba_r"] = legr0 & (Y >= 162) & (Y <= 189)
    g["sabaton_l"] = (legl0 | footl0) & (Y >= 190) & (Y <= 203)        # desde el tobillo (el modelo etiqueta «pierna» hasta la suela): el pie con su bota
    g["sabaton_r"] = (legr0 | footr0) & (Y >= 190) & (Y <= 203)
    g["sombra"] = M0 & (Y >= 204)                                        # las filas de abajo son la sombra en el piso: no es del personaje, sus celdas quedan con los colores de A
    # ---- equipo que sobresale (no cuenta como cuerpo): capa, asta con estandarte, espada
    g["capa"] = _poly(shape, [(66, 84), (80, 86), (90, 96), (97, 110), (101, 126), (103, 142), (100, 156), (94, 150), (90, 160), (85, 152), (80, 158), (77, 150), (74, 130), (70, 118), (62, 112), (62, 98)])
    g["asta"] = _cap(shape, 84, 9, 84, 56, 1.2)                 # 3 celdas de ancho: contorno, madera, contorno
    g["punta"] = _poly(shape, [(84, 0), (87.5, 4), (87.5, 8), (84, 11), (80.5, 8), (80.5, 4)])
    g["estandarte"] = _poly(shape, [(86, 12), (106, 14), (100, 21), (106, 28), (86, 30)])
    g["pomo"] = _el(shape, 5.5, 131, 3, 3)
    g["guarda"] = _poly(shape, [(0, 143), (12, 143), (12, 146), (0, 146)])
    g["hoja"] = _poly(shape, [(3, 147), (9, 147), (9, 192), (6, 201), (3, 192)])
    ctx = {"M0": M0, "head0": head0, "armr0": armr0, "Y": Y, "X": X, "shape": shape}
    return g, ctx


def _componer(idx0, parts0, names0, a, col: dict, semilla: int) -> tuple:
    """Todo el vestido en el cuadro de diseño. -> (idx, S, P, capas por nombre, ajuste, reglas)."""
    g, ctx = _geometria(idx0, parts0, names0)
    M0, Y, X, shape = ctx["M0"], ctx["Y"], ctx["X"], ctx["shape"]
    R = V.reglas(a)
    n, dL, dH = R["rampa"], R["salto_de_luz"], R["desvio_de_tono"]
    n_p = min(n, 5)
    P = V._Pal(a)
    cache = {}

    def rampa(k, nn=None, mult=1.3):
        if (k, nn, mult) not in cache:
            cache[(k, nn, mult)] = P.ramp_ids(col[k], nn or n_p, dL * mult, AF._desvio_hacia_amarillo(col[k], dH))
        return cache[(k, nn, mult)]

    cero = np.zeros(shape, bool)
    # ── silueta: A sin la cabeza de vaquera (sombrero y pelo) pero con el brazo levantado, más lo nuevo
    arm_keep = ndi.binary_dilation(g["puno"] | g["antebrazo_r"] | g["codal_r"], iterations=2) & M0
    quitar = ctx["head0"] & ~arm_keep & ~g["manga_r"]
    quitar |= ctx["armr0"] & (Y < 70)                      # el mechón de pelo del costado de la cara que el modelo etiquetó como brazo
    base = M0 & ~quitar
    nuevo = (g["domo"] | g["pluma"] | g["cara"] | g["cofia"] | g["gola"] | g["hombrera_l"] | g["hombrera_r"] | g["tabardo"] | g["capa"] | g["asta"] | g["punta"] | g["estandarte"]
             | g["pomo"] | g["guarda"] | g["hoja"] | g["nasal"])
    S = base | nuevo
    y_h = 85                                               # la fila donde el medidor de proporciones mide el ancho de hombros: lo nuevo no puede ensanchar esa fila
    xs_a = np.nonzero(M0[y_h])[0]
    fuera = np.zeros(shape, bool)
    fuera[y_h] = (X[y_h] < xs_a.min()) | (X[y_h] > xs_a.max())
    S &= ~fuera
    lbl, nl = ndi.label(S, structure=np.ones((3, 3), bool))
    if nl > 1:
        S &= (lbl == np.argmax(np.bincount(lbl[lbl > 0])))
    huecos = ndi.binary_fill_holes(S) & ~S                 # los agujeros chicos del interior (restos de la ventana entre brazo y cabeza) se rellenan
    hl, nh = ndi.label(huecos, structure=ndi.generate_binary_structure(2, 1))
    for k_ in range(1, nh + 1):
        if (hl == k_).sum() <= 60:
            S |= (hl == k_)
    # ── capas de atrás hacia adelante: cada celda de la silueta la pinta UNA prenda
    quien = np.full(shape, -1, np.int16)
    capas = []

    def capa(nombre, mask, ramp_k, forma="domo", tela=False, nn=None):
        capas.append({"nombre": nombre, "mask": mask & S, "ramp": ramp_k, "forma": forma, "tela": tela, "nn": nn})
        quien[mask & S] = len(capas) - 1

    eje = EJE_PETO
    capa("capa", g["capa"], "capa", "cilindro", True)
    capa("asta", g["asta"], "asta", "cilindro")
    capa("estandarte", g["estandarte"], "tabardo", "plano", True)
    capa("punta", g["punta"], "hoja", "plano")
    capa("hoja", g["hoja"], "hoja", "cilindro")
    capa("cofia", g["cofia"], "malla", "plano")
    capa("greba_l", g["greba_l"], "acero2", "cilindro")
    capa("greba_r", g["greba_r"], "acero2", "cilindro")
    capa("sabaton_l", g["sabaton_l"], "bota", "cilindro")
    capa("sabaton_r", g["sabaton_r"], "bota", "cilindro")
    capa("cuisse_l", g["cuisse_l"], "acero2", "cilindro")
    capa("cuisse_r", g["cuisse_r"], "acero2", "cilindro")
    capa("tabardo", g["tabardo"], "tabardo", "plano", True)
    capa("rodillera_l", g["rodillera_l"], "acero2", "domo")
    capa("rodillera_r", g["rodillera_r"], "acero2", "domo")
    capa("peto_i", g["peto"] & (X < eje), "acero", "domo")
    capa("peto_d", g["peto"] & (X >= eje), "acero", "domo")
    capa("cinturon", g["cinturon"], "cuero", "plano")
    capa("hebilla", g["hebilla"], "oro", "domo", nn=3)
    capa("gola", g["gola"], "acero", "domo")
    capa("manga_l", g["manga_l"], "malla", "cilindro")
    capa("antebrazo_l", g["antebrazo_l"], "acero2", "cilindro")
    capa("codal_l", g["codal_l"], "acero", "domo")
    capa("guante_l", g["guante_l"], "acero2", "domo")
    capa("manga_r", g["manga_r"], "malla", "cilindro")
    capa("antebrazo_r", g["antebrazo_r"], "acero2", "cilindro")
    capa("codal_r", g["codal_r"], "acero", "domo")
    capa("puno", g["puno"], "acero2", "domo")
    capa("guarda", g["guarda"], "oro", "plano")
    capa("pomo", g["pomo"], "oro", "domo")
    capa("cara", g["cara"], "piel", "domo")
    capa("nasal", g["nasal"], "acero", "plano")
    capa("domo", g["domo"], "acero", "domo")
    capa("banda", g["banda"], "oscuro", "plano")
    capa("pluma", g["pluma"], "pluma", "plano")
    capa("hombrera_l", g["hombrera_l"], "acero", "domo")
    capa("hombrera_r", g["hombrera_r"], "acero", "domo")
    idx = np.full(shape, -1, np.int16)
    rng = np.random.default_rng(semilla)
    por = {}
    for k, cp in enumerate(capas):
        cp["visible"] = (quien == k) & S
        por[cp["nombre"]] = cp
        if cp["visible"].any():
            V.pintar_pieza(idx, cp["visible"], rampa(cp["ramp"], cp["nn"]), forma=cp["forma"])
    sin = S & (idx < 0)                                    # celdas de la silueta que ninguna prenda cubre (p. ej. el hueco entre las piernas bajo el tabardo): toman el color de la celda pintada MÁS CERCANA DE LA SILUETA
    if sin.any():
        _, (iy_, ix_) = ndi.distance_transform_edt(~(S & (idx >= 0)), return_indices=True)
        idx[sin] = idx[iy_[sin], ix_[sin]]

    def vis(nm):
        return por[nm]["visible"] if nm in por else cero

    def dentro(*ns):
        return np.logical_or.reduce([vis(n_) for n_ in ns])

    def osc(k):
        return rampa(k)[0]

    def luz(k):
        return rampa(k)[-1]

    # ── detalle: telas, malla, cara, cresta y remaches del yelmo, hebras de la pluma, láminas, pliegues, estandarte
    for nm in ("capa", "tabardo", "estandarte"):
        V.textura_de_tela(idx, vis(nm), rampa(por[nm]["ramp"]), rng, tam=1.2, umbral=0.85)
    cof = vis("cofia")                                     # cofia de malla: damero de 1 celda
    rr = rampa("malla")
    idx[cof & (((X + Y) % 2) == 0)] = rr[min(len(rr) - 1, 3)]
    idx[cof & (((X + Y) % 2) == 1)] = rr[2]
    cv = vis("cara")                                       # cara: sombra bajo la banda, nariz y boca (el dibujo de A no tiene ojos: esta cara tampoco)
    rp = rampa("piel")
    idx[cv & (Y == 51)] = rp[0]
    idx[cv & (Y == 52) & (X % 2 == 0)] = rp[1]
    for (yy, xx) in ((57, 54), (58, 54), (59, 54)):
        if cv[yy, xx]:
            idx[yy, xx] = rp[1]
    for xx in range(49, 55):
        if cv[64, xx]:
            idx[64, xx] = rp[0]
    V.linea(idx, [(51, 24), (51, 46)], luz("acero"), dentro=vis("domo"))
    for x_ in (38, 44, 58, 64):
        if vis("banda")[48, x_]:
            idx[48, x_] = luz("oro")
    for pts in ([(54, 22), (62, 24), (70, 28), (74, 34)], [(52, 26), (60, 28), (66, 32), (72, 37)], [(50, 29), (57, 31), (63, 35)]):
        V.linea(idx, pts, osc("pluma"), dentro=vis("pluma"))
    V.linea(idx, [(eje, 82), (eje, 112)], osc("acero"), dentro=dentro("peto_i", "peto_d"))
    V.linea(idx, [(eje - 1, 83), (eje - 1, 110)], luz("acero"), dentro=vis("peto_i"))
    for yy in (106, 110):
        V.linea(idx, [(30, yy), (80, yy)], osc("acero"), dentro=dentro("peto_i", "peto_d"))
    for xx in (40, 47, 63, 70):
        V.linea(idx, [(xx, 121), (xx + (xx - 55) // 6, 147)], osc("tabardo"), dentro=vis("tabardo"))
    V.linea(idx, [(26, 148), (80, 148)], rampa("oro", 3)[1], dentro=vis("tabardo"))
    idx[_poly(shape, [(55, 124), (59, 130), (55, 136), (51, 130)]) & vis("tabardo")] = rampa("oro", 3)[1]
    for nm in ("greba_l", "greba_r"):
        m = vis(nm)
        for yy in (172, 178, 184, 190):
            idx[m & (Y == yy)] = osc("acero")
        for yy in range(164, 197):
            xs = np.nonzero(m[yy])[0]
            if len(xs) > 4:
                idx[yy, int(xs.min() + 0.35 * (xs.max() - xs.min()))] = rampa("acero2")[-2]
    for yy in (40, 43, 46):
        idx[vis("puno") & (Y == yy) & (X >= 80) & (X <= 90)] = osc("acero2")
    for yy in (137, 140):
        idx[vis("guante_l") & (Y == yy)] = osc("acero2")
    for yy in (54, 59, 64):
        idx[vis("antebrazo_r") & (Y == yy)] = osc("acero")
    for yy in (112, 118, 124, 130):
        idx[vis("antebrazo_l") & (Y == yy)] = osc("acero")
    for nm, yy in (("hombrera_l", 80), ("hombrera_r", 84)):
        idx[vis(nm) & (Y == yy)] = osc("acero")
    for pts in ([(80, 92), (86, 110), (90, 130), (91, 152)], [(86, 95), (93, 112), (97, 134), (97, 154)], [(76, 100), (80, 118), (82, 140)]):
        V.linea(idx, pts, osc("capa"), dentro=vis("capa"))
    V.linea(idx, [(95, 16), (95, 27)], rampa("oro", 3)[1], dentro=vis("estandarte"))
    V.linea(idx, [(91, 21), (99, 21)], rampa("oro", 3)[1], dentro=vis("estandarte"))
    for sobre, bajo in (("hombrera_l", "manga_l"), ("hombrera_l", "peto_i"), ("hombrera_r", "peto_d"), ("hombrera_r", "manga_r"), ("gola", "peto_i"), ("gola", "peto_d"), ("cinturon", "tabardo"),
                        ("peto_i", "tabardo"), ("peto_d", "tabardo"), ("peto_i", "peto_d"), ("domo", "cara"), ("banda", "cara"), ("domo", "cofia"), ("cara", "cofia"), ("guante_l", "antebrazo_l"),
                        ("codal_l", "antebrazo_l"), ("codal_l", "manga_l"), ("codal_r", "antebrazo_r"), ("codal_r", "manga_r"), ("puno", "antebrazo_r"), ("rodillera_l", "cuisse_l"),
                        ("rodillera_l", "greba_l"), ("rodillera_r", "cuisse_r"), ("rodillera_r", "greba_r"), ("tabardo", "cuisse_l"), ("tabardo", "cuisse_r"), ("pluma", "domo"), ("guarda", "hoja"),
                        ("peto_i", "manga_l"), ("manga_l", "peto_i"), ("manga_r", "peto_d"), ("gola", "cofia"), ("nasal", "cara")):
        if sobre in por and bajo in por:                   # la pieza de abajo se oscurece en el borde que toca a la de arriba (como la línea oscura que A dibuja entre sus partes)
            idx[AF._toca(vis(sobre), vis(bajo))] = rampa(por[bajo]["ramp"], por[bajo]["nn"])[0]
    # ── contorno de DOS anillos con los colores de borde de A: el de afuera (el halo gris) y el de adentro (el oscuro), muestreados de A con sus frecuencias
    st = ndi.generate_binary_structure(2, 1)
    e1 = ndi.binary_erosion(M0, structure=st)
    ids1, c1 = np.unique(idx0[M0 & ~e1], return_counts=True)
    ids2, c2 = np.unique(idx0[e1 & ~ndi.binary_erosion(e1, structure=st)], return_counts=True)
    lab_a = D._hex_lab(list(a.palette))
    neutro = np.hypot(lab_a[:, 1], lab_a[:, 2]) < 4.0                         # el borde de A es gris y casi negro; los marrones y naranjas que aparecen en él son restos de las botas y el pelo de la vaquera, no del contorno
    ids1, c1 = ids1[neutro[ids1]], c1[neutro[ids1]]
    ids2, c2 = ids2[neutro[ids2]], c2[neutro[ids2]]
    eS1 = ndi.binary_erosion(S, structure=st, border_value=0)
    fino = por["asta"]["visible"]                                              # el asta (3 celdas de ancho) lleva un solo contorno oscuro a cada lado, no dos anillos
    sombra = g["sombra"] & S
    anillo1 = S & ~eS1 & ~fino & ~sombra
    anillo2 = eS1 & ~ndi.binary_erosion(eS1, structure=st, border_value=0) & ~fino & ~sombra
    pal_a = list(a.palette)
    for m_, ids_, c_ in ((anillo1, ids1, c1), (anillo2, ids2, c2)):
        ys, xs = np.nonzero(m_)
        idx[ys, xs] = rng.choice(np.array([P.id(pal_a[int(i)]) for i in ids_]), size=len(ys), p=c_ / c_.sum())
    for yy in np.nonzero(fino.any(1))[0]:                                      # asta: contorno oscuro | madera | contorno oscuro
        xs = np.nonzero(fino[yy])[0]
        idx[yy, xs] = rampa("asta")[-1]
        idx[yy, xs.min()] = idx[yy, xs.max()] = rampa("asta")[0]
    fuente = idx0.copy()                                                       # la sombra en el piso se queda tal como A la dibujó… salvo las celdas con color (suelas de las botas de la vaquera): esas toman el de la celda neutra más cercana
    con_color = sombra & ~neutro[np.maximum(idx0, 0)]
    neutras = sombra & ~con_color
    if con_color.any() and neutras.any():
        _, (iy_, ix_) = ndi.distance_transform_edt(~neutras, return_indices=True)
        fuente[con_color] = idx0[iy_[con_color], ix_[con_color]]
    ids_sombra = np.unique(fuente[sombra])
    for i_ in ids_sombra:
        idx[sombra & (fuente == i_)] = P.id(pal_a[int(i_)])
    idx[~S] = -1
    ajuste = AF._ajustar_a_estilo(P, idx, S, R["descriptores"], f_croma=F_CROMA, f_colores=F_COLORES)
    lab_p = D._hex_lab(P.pal)
    contorno = []                                          # los ids de la paleta nueva que son colores de borde de A (se conservan; todo lo demás se aleja de A)
    for h_ in [pal_a[int(i)] for i in np.concatenate([ids1, ids2, ids_sombra])]:
        dd = np.linalg.norm(lab_p - D._hex_lab([h_])[0], axis=1)
        if dd.min() < 1.0:
            contorno.append(int(np.argmin(dd)))
    pal_a_lab = D._hex_lab(pal_a)[np.unique(idx0[idx0 >= 0])]
    ajuste["colores_separados_de_A"] = AF._separar_de_a(P, idx, S, pal_a_lab, conservar=set(contorno))
    return idx, S, P, por, ajuste, R, sombra


def _etiquetas(S, por, idx0, parts0, names0) -> tuple:
    M0 = idx0 >= 0
    names = names0 + [nm for nm in NOMBRES_NUEVOS if nm not in names0]
    pid = {nm: i for i, nm in enumerate(names)}
    parts = np.full(idx0.shape, -1, np.int8)
    parts[M0 & S] = parts0[M0 & S]                         # el cuerpo conserva su etiqueta
    _, (iy, ix) = ndi.distance_transform_edt(~(M0 & S), return_indices=True)
    nuevo = S & ~M0
    parts[nuevo] = parts0[iy[nuevo], ix[nuevo]]            # lo nuevo toma la de la celda de cuerpo más cercana…
    hd = names0.index("head")
    for nm in ("domo", "pluma", "banda"):                  # …salvo el yelmo y la cofia, que el medidor cuenta como cabeza, y el equipo que sobresale
        m = por[nm]["visible"]
        parts[m & ~M0] = pid["casco"]
        parts[m & M0 & (parts0 == hd)] = pid["casco"]
    for nm in ("cofia", "gola"):
        m = por[nm]["visible"]
        parts[m & ~M0] = pid["cuello_tela"]
        parts[m & M0 & (parts0 == hd)] = pid["cuello_tela"]
    parts[por["capa"]["visible"] & ~M0] = pid["mochila"]
    for nm in ("asta", "punta", "estandarte", "hoja", "guarda", "pomo"):
        parts[por[nm]["visible"] & ~M0] = pid["fusil"]
    parts[~S] = -1
    return parts, names


def vestir_armadura(a, *, paleta: str = PALETA_POR_DEFECTO, semilla: int = 7) -> tuple:
    """-> (Seen del personaje nuevo, informe). Misma forma que `armario_filas.vestir_filas`, así que `resultado2_filas.compuertas` y `sellar_filas` sirven tal cual. Solo usa el MODELO de A.
    Levanta `NoSeVeste` (con el motivo) si el cuerpo no es aquel para el que se dibujó la receta."""
    if paleta not in PALETAS:
        raise ValueError(f"paleta desconocida: {paleta!r} (hay {', '.join(PALETAS)})")
    anc = anclas(a)
    dy, dx = anc["traslacion"]["dy"], anc["traslacion"]["dx"]
    d, idx0, parts0, names0 = _modelo(a)
    M0 = idx0 >= 0
    idx_d, parts_d = _trasladar(idx0, dy, dx, -1), _trasladar(parts0, dy, dx, -1)         # el cuerpo de A, en el cuadro donde se dibujó la receta
    idx_n, S_d, P, por_d, ajuste, R, sombra_d = _componer(idx_d, parts_d, names0, a, PALETAS[paleta], semilla)
    parts_n, names = _etiquetas(S_d, por_d, idx_d, parts_d, names0)
    H, W = idx0.shape
    if int(S_d.sum()) != int(_trasladar(_trasladar(S_d, -dy, -dx, False), dy, dx, False).sum()):
        raise NoSeVeste("la armadura no entra en la grilla de este personaje (se saldría del borde)")
    idx = _trasladar(idx_n, -dy, -dx, -1)                                                 # y de vuelta al cuadro de A
    parts = _trasladar(parts_n, -dy, -dx, -1)
    S = _trasladar(S_d, -dy, -dx, False)
    prendas = {k: _trasladar(v["visible"], -dy, -dx, False) for k, v in por_d.items() if v["visible"].any()}
    sombra = _trasladar(sombra_d, -dy, -dx, False)
    cubierto = np.logical_or.reduce(list(prendas.values()))
    sin_prenda = S & ~cubierto & ~sombra                                                  # lo que ninguna prenda cubre (se rellena con el color de la celda pintada más cercana de la silueta): se mide, no se supone
    dn = dict(d, idx=idx.tolist(), parts=parts.astype(int).tolist(), palette=list(P.pal), part_names=names, size=list(a.size))
    nuevo = V.seen_de_dict(dn)
    nuevo.notes = list(getattr(a, "notes", [])) + ["Resultado 2 (armario de armadura): otro personaje sobre el cuerpo de A; piezas calculadas sobre las anclas medidas del modelo y pintadas con las reglas de estilo medidas de A"]
    info = {"armario": "armadura (caballera)", "paleta": paleta, "anclas": anc, "hitos": anc["hitos"], "eje": anc["eje"], "mira": -1, "espejado": False,
            "reglas": {k: R[k] for k in ("rampa", "salto_de_luz", "desvio_de_tono", "contorno_luz", "croma")},
            "prendas": {k: int(v.sum()) for k, v in prendas.items()}, "celdas_antes": int(M0.sum()), "celdas_despues": int(S.sum()), "celdas_sin_prenda": int(sin_prenda.sum()), "sombra_del_piso": int(sombra.sum()),
            "celdas_quitadas": int((M0 & ~S).sum()), "celdas_agregadas": int((S & ~M0).sum()), "ajuste_de_estilo": ajuste,
            "inferido": {"cara_bajo_el_yelmo": int(prendas["cara"].sum()), "cofia_y_gola": int(prendas["cofia"].sum() + prendas["gola"].sum()), "mano_y_antebrazo_bajo_el_equipo": 0},
            "mascaras_de_prendas": prendas}
    return nuevo, info
