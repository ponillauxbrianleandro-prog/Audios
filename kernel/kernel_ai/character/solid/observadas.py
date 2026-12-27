"""Prendas OBSERVADAS de un personaje pixel ORIGINAL (G6 a): las que se ven en la imagen, no las que se le ponen.

Una imagen original solo trae partes genéricas (`head, torso, arm_*, hand_*, leg_*, foot_*`), así que el sólido en capas no podía separar prendas (`prendas: []`). Acá se leen de lo que SE VE,
con reglas que usan solo el modelo del personaje (paleta, máscara, partes y los hitos por filas de `style/cuerpo_filas.py`), nunca coordenadas escritas para una imagen:

1. **Regiones.** Si el sprite tiene un contorno de un solo color (el color más usado en el borde de la silueta es ≥ 45 % de ese borde), las regiones son las componentes conexas de lo que NO es
   contorno; si no tiene (pintura con sombreado suave), se agrupan los colores de la paleta en familias (ΔE OKLab×100 < 4) y las regiones son las componentes de cada familia.
2. **Reglas por región** (solo con lo que se mide de ella: arriba/abajo del cuerpo, ancho, forma, color, si sobresale del cuerpo):
   * `casco` / `sombrero`: la región que toca la coronilla, recortada en la línea de la frente (60 % de la altura de la cabeza); con ala (más ancha que la cara ≥ 1,3×) es sombrero.
   * `arma`: región alargada (ancho ≥ 1,8 × alto) que sobresale del cuerpo del lado al que mira, más lo que sobresale pegado a ella (el caño del mismo color que el contorno).
   * `bolsillo`: región chica y de color vivo (croma OKLab×100 ≥ 9) fuera de la cabeza y que no es piel ni arma.
   * `rodilleras`: regiones chicas y más claras que la tela de alrededor a la altura de la rodilla, a los dos lados del eje.
   El contorno que rodea a cada prenda se le asigna a la prenda con la que más celdas toca.
3. **Lo que NO se puede separar se dice** (`notas`): una tela del mismo color que el contorno (chaleco, pantalón, pasamontañas del soldado) no se distingue del contorno por color; no se inventa.

Cada prenda sale con su máscara (celdas del personaje), disjunta de las otras; `capas.construir(seen, prendas=...)` las pone encima del cuerpo sin borrarlo. La puerta de calidad es contra
máscaras anotadas a mano aparte (`tests/test_observadas.py`): una prenda cuyo IoU con la anotación no llega a la puerta no se usa (`[]` con nota)."""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy import ndimage as ndi

from ...style import descriptores as D
from ...style.cuerpo_filas import Cuerpo, medir_seen

ESTR4 = ndi.generate_binary_structure(2, 1)
ESTR8 = np.ones((3, 3), bool)
UMBRAL_CONTORNO = 0.45                # parte del borde de la silueta que tiene que cubrir el color de contorno para decir «este sprite tiene contorno»
DE_CONTORNO = 6.0                     # ΔE (OKLab×100) para tomar un color como «el del contorno»
DE_FAMILIA = 4.0                      # ΔE para agrupar colores de la paleta en una familia cuando no hay contorno
CROMA_VIVO = 9.0                      # croma OKLab×100 desde el que un color se considera vivo (accesorios)


@dataclass
class Region:
    mask: np.ndarray
    area: int
    y0: int
    y1: int
    x0: int
    x1: int
    luz: float                        # luminosidad media (OKLab ×100)
    croma: float                      # croma medio (OKLab ×100)
    parte: str                        # parte del cuerpo con más celdas dentro de la región
    paleta: dict                      # {índice de paleta: celdas}

    @property
    def alto(self) -> int:
        return self.y1 - self.y0 + 1

    @property
    def ancho(self) -> int:
        return self.x1 - self.x0 + 1


def _colores(seen):
    idx = D._layer(seen).idx
    lab = np.asarray(D._hex_lab(seen.palette), np.float64)
    return idx, lab, np.hypot(lab[:, 1], lab[:, 2]), lab[:, 0]


def contorno_de(idx, lab):
    """(máscara de celdas de contorno | None, {color, parte_del_borde}). None = el sprite no tiene un contorno de un solo color."""
    m = idx >= 0
    borde = m & ndi.binary_dilation(~m, structure=ESTR8)
    cnt = np.bincount(idx[borde], minlength=len(lab))
    oc = int(cnt.argmax())
    parte = float(cnt[oc] / max(1, cnt.sum()))
    if parte < UMBRAL_CONTORNO:
        return None, {"color": None, "parte_del_borde": round(parte, 3)}
    de = np.sqrt(((lab - lab[oc]) ** 2).sum(1))
    cont = m & (de < DE_CONTORNO)[np.maximum(idx, 0)]
    return cont, {"color_idx": oc, "parte_del_borde": round(parte, 3), "celdas": int(cont.sum())}


def _familias(idx, lab, de=DE_FAMILIA):
    """Índice de familia por color de paleta (agrupa por frecuencia, ΔE < de)."""
    m = idx >= 0
    cnt = np.bincount(idx[m], minlength=len(lab))
    fam = -np.ones(len(lab), int)
    reps = []
    for i in np.argsort(-cnt):
        if cnt[i] == 0:
            continue
        for f, r in enumerate(reps):
            if np.sqrt(((lab[i] - lab[r]) ** 2).sum()) < de:
                fam[i] = f
                break
        else:
            fam[i] = len(reps)
            reps.append(int(i))
    return fam


def regiones(seen, c: Cuerpo, *, minimo: int = 3) -> tuple:
    """-> (lista de Region, contorno | None, info). Con contorno: componentes 4-conexas de lo que no es contorno; sin contorno: componentes 8-conexas de cada familia de color."""
    idx, lab, croma, luz = _colores(seen)
    m = idx >= 0
    parts = np.asarray(seen.parts)
    names = list(seen.part_names)
    cont, info = contorno_de(idx, lab)
    out = []

    def agregar(mk):
        s = int(mk.sum())
        if s < minimo:
            return
        ys, xs = np.nonzero(mk)
        ii = idx[mk]
        pl = parts[mk]
        pl = pl[pl >= 0]
        parte = names[int(np.bincount(pl, minlength=len(names)).argmax())] if len(pl) else "-"
        out.append(Region(mk, s, int(ys.min()), int(ys.max()), int(xs.min()), int(xs.max()), float(luz[ii].mean()), float(croma[ii].mean()), parte,
                          {int(k): int(v) for k, v in zip(*np.unique(ii, return_counts=True))}))

    if cont is not None:
        cc, n = ndi.label(m & ~cont, structure=ESTR4)
        for k in range(1, n + 1):
            agregar(cc == k)
        info["modo"] = "contorno"
    else:
        fam = _familias(idx, lab)
        F = np.where(m, fam[np.maximum(idx, 0)], -1)
        for f in range(int(fam.max()) + 1):
            cc, n = ndi.label(F == f, structure=ESTR8)
            for k in range(1, n + 1):
                agregar(cc == k)
        info["modo"] = "familias"
    out.sort(key=lambda r: -r.area)
    return out, cont, info


def _es_piel(luz, croma, hue) -> bool:
    """Piel de tono durazno (OKLab ×100: luminosidad ≥ 60, croma 5–10, tono 60–90°): medida con la paleta de la vaquera; el soldado no muestra piel."""
    return bool(luz >= 60 and 5.0 <= croma <= 10.0 and 60.0 <= hue <= 90.0)


def _tono(lab_row) -> float:
    return float(np.degrees(np.arctan2(lab_row[2], lab_row[1])) % 360.0)


def _clases_de_paleta(lab, croma, luz):
    """Clase de cada color de la paleta (OKLab ×100): «piel», «vivo» (dorado, rojo…), «marron» (croma ≥ 2) o «gris»."""
    hue = np.degrees(np.arctan2(lab[:, 2], lab[:, 1])) % 360.0
    piel = np.array([_es_piel(luz[i], croma[i], hue[i]) for i in range(len(lab))])
    vivo = (croma >= CROMA_VIVO) & ~piel
    marron = (croma >= 2.0) & ~piel & ~vivo
    return piel, vivo, marron


def _componente_que_toca(mascara, filas):
    """La componente 8-conexa más grande de `mascara` que tiene alguna celda en `filas` (lista de filas), o None."""
    cc, n = ndi.label(mascara, structure=ESTR8)
    ids = np.unique(cc[list(filas)][cc[list(filas)] > 0])
    if not len(ids):
        return None
    mejor = max(ids, key=lambda k: int((cc == k).sum()))
    return cc == mejor


def observar(seen, *, c: Cuerpo | None = None) -> dict:
    """Prendas observadas de un `Seen` pixel: {«prendas»: {nombre: máscara}, «notas»: [...], «regiones»: n, «contorno»: {...}}. Solo con lo que se mide; lo que no se separa queda en `notas`.
    Los nombres son los que entiende `capas.construir(prendas=)`: casco/sombrero, fusil (el arma que sea), bolsillo (bolsillo o funda), rodilleras, chaleco, pantalon, botas."""
    c = c or medir_seen(seen)
    idx, lab, croma, luz = _colores(seen)
    m = idx >= 0
    regs, cont, info = regiones(seen, c)
    H, W = m.shape
    notas: list = []
    prendas: dict = {}
    usado = np.zeros_like(m)
    ip = np.maximum(idx, 0)
    piel_p, vivo_p, marron_p = _clases_de_paleta(lab, croma, luz)
    piel, vivo, marron = piel_p[ip] & m, vivo_p[ip] & m, marron_p[ip] & m
    h = c.hitos
    corona, menton = h["corona"], h["menton"]
    frente = corona + int(round(0.6 * (menton - corona)))
    cabeza = c.parte("head")
    filas_cara = [y for y in range(frente + 1, menton + 1) if c.ext(y, "head")]
    ancho_cara = int(np.median([c.ext(y, "head")[1] - c.ext(y, "head")[0] + 1 for y in filas_cara])) if filas_cara else max(1, c.ancho_max("head"))
    cc_piel, n_piel = ndi.label(cabeza & piel, structure=ESTR8)                              # si se ve la cara, su ancho es el de la mayor mancha de piel de la cabeza (el pelo y el brazo levantado ensanchan «la cabeza»)
    if n_piel:
        tam = np.bincount(cc_piel.ravel())[1:]
        if tam.max() >= 30:
            xs_p = np.nonzero((cc_piel == int(tam.argmax()) + 1).any(0))[0]
            ancho_cara = int(xs_p.max() - xs_p.min() + 1)
    tor = c.parte("torso")
    xs_t = np.nonzero(tor.any(0))[0]
    mira = c.mira
    borde_t = int(xs_t.min()) if mira < 0 else int(xs_t.max())
    ancho_t = int(xs_t.max() - xs_t.min() + 1)
    cols = np.arange(W)[None, :]

    def anotar(nombre, g, texto):
        g = g & ~usado
        if g.sum() == 0:
            return
        prendas[nombre] = g
        usado[:] = usado | g
        notas.append(f"{nombre}: {texto}; {int(g.sum())} celdas")

    # ── 1. tocado de la cabeza (casco o sombrero)
    g = None
    if cont is not None:                                                                    # sprite con contorno: la región que toca la coronilla, recortada en la frente
        cab = [r for r in regs if r.y0 <= corona + 1 and r.area >= 20]
        if cab:
            g = max(cab, key=lambda r: r.area).mask.copy()
    else:                                                                                   # pintura: lo de la cabeza sobre la frente que no es piel ni pelo (color vivo) ni marrón (flequillo)
        base = cabeza & ~piel & ~vivo & ~marron
        base[frente + 1:] = False
        g = _componente_que_toca(base, [corona, corona + 1])
    if g is not None:
        g = g.copy()
        g[frente + 1:] = False
        if g.sum() >= 20:
            ys, xs = np.nonzero(g)
            ancho = int(xs.max() - xs.min() + 1)
            nombre = "sombrero" if ancho >= 1.3 * ancho_cara else "casco"
            anotar(nombre, g, f"lo que toca la coronilla (fila {corona}), recortado en la frente (fila {frente}); ancho {ancho} contra {ancho_cara} de cara")
    if "casco" not in prendas and "sombrero" not in prendas:
        notas.append("sin tocado: ninguna región de ≥ 20 celdas toca la coronilla")

    # ── 2. el arma: lo que sobresale del cuerpo del lado al que mira
    if cont is not None:                                                                    # región alargada + el caño (lo que sobresale pegado a ella, del color que sea)
        cand = [r for r in regs if r.area >= 25 and r.ancho >= 8 and r.ancho >= 1.8 * r.alto and h["hombro"] <= r.y0 and r.y1 <= h["entrepierna"] + 2
                and ((borde_t - r.x0) if mira < 0 else (r.x1 - borde_t)) >= 3]
        if cand:
            r = max(cand, key=lambda r: r.area)
            g = r.mask & ~usado
            ext = m & ~usado & ~tor & ((cols < borde_t - 1) if mira < 0 else (cols > borde_t + 1))
            cc, n = ndi.label(ext | g, structure=ESTR8)
            ids = np.unique(cc[g])
            ids = ids[ids > 0]
            if len(ids):
                g = (np.isin(cc, ids) & ext) | g
            anotar("fusil", g, f"región alargada de {r.ancho}×{r.alto} que sobresale {((borde_t - r.x0) if mira < 0 else (r.x1 - borde_t))} celdas del torso hacia donde mira, con el caño")
    else:                                                                                   # pintura: lo que sobresale de la franja del torso, que no es piel, entre los hombros y las rodillas
        margen = max(3, int(round(0.25 * ancho_t)))
        lim = (cols <= borde_t - margen) if mira < 0 else (cols >= borde_t + margen)
        fuera = m & ~usado & ~piel & lim
        fuera[:h["hombro"]] = False
        fuera[h["rodilla"]:] = False
        nucleo = ndi.binary_opening(fuera, structure=np.ones((5, 5), bool))                  # saca las líneas finas (el contorno del antebrazo): solo queda lo que tiene cuerpo
        fuera = ndi.binary_dilation(nucleo, structure=ESTR8, iterations=2) & fuera
        cc, n = ndi.label(fuera, structure=ESTR8)
        if n:
            tam = np.bincount(cc.ravel())[1:]
            k = int(tam.argmax()) + 1
            if tam[k - 1] >= 25:
                anotar("fusil", cc == k, f"lo que sobresale ≥ {margen} celdas del torso hacia donde mira, sin piel (arma o lo que sostiene)")

    # ── 3. accesorios de color vivo fuera de la cabeza: bolsillo (con contorno) / lo vivo que no es pelo ni piel
    if cont is not None:
        acc = [r for r in regs if 6 <= r.area <= 80 and r.croma >= CROMA_VIVO and r.y0 > menton and not (r.mask & usado).any()
               and not _es_piel(r.luz, r.croma, _tono(lab[max(r.paleta, key=r.paleta.get)]))]
        if acc:
            g = np.zeros_like(m)
            for r in acc:
                g |= r.mask
            anotar("bolsillo", g, f"{len(acc)} región(es) chica(s) de color vivo (croma ≥ {CROMA_VIVO:g}) fuera de la cabeza")

    # ── 4. rodilleras: manchas más claras que la tela de alrededor, en la banda de la rodilla, a los dos lados del eje
    ent, tob = h["entrepierna"], h["tobillo"]
    ya, yb = int(round(ent + 0.40 * (tob - ent))), int(round(ent + 0.85 * (tob - ent)))
    banda = np.zeros_like(m)
    banda[ya:yb + 1] = True
    piernas = c.parte("leg_l", "leg_r") & banda & ~usado & (~cont if cont is not None else True)
    if cont is not None and piernas.any():
        fondo = float(np.median(luz[idx[piernas]]))
        gris = croma[ip] < 2.0                                                               # una rodillera es gris: la correa marrón o la hebilla de abajo no cuentan (decidido después de ver que a mano las dejé afuera)
        semillas = piernas & gris & (luz[ip] >= fondo + 9.0)
        cerca = ndi.binary_dilation(semillas, structure=ESTR8) & piernas & gris & (luz[ip] >= fondo - 1.0)
        cc, n = ndi.label(cerca, structure=ESTR8)
        lados = {"izq": [], "der": []}
        for k in range(1, n + 1):
            mk = cc == k
            if mk.sum() < 4:
                continue
            xs = np.nonzero(mk.any(0))[0]
            lados["izq" if (xs.min() + xs.max()) / 2 < c.eje else "der"].append(mk)
        if lados["izq"] and lados["der"]:
            mi = max(lados["izq"], key=lambda t: t.sum())
            md = max(lados["der"], key=lambda t: t.sum())
            if 0.5 <= mi.sum() / md.sum() <= 2.0 and abs(np.nonzero(mi)[0].mean() - np.nonzero(md)[0].mean()) <= 3.0:
                anotar("rodilleras", mi | md, f"dos manchas grises ({int(mi.sum())} y {int(md.sum())}), con un centro ≥ 9 más claro que la tela (mediana L {fondo:.0f}), a los dos lados del eje, filas {ya}–{yb}")

    # ── 5. pintura sin contorno: botas (marrón en la parte baja de la pierna), funda (marrón grande en la cadera), pantalón (lo oscuro de las piernas) y chaleco (lo del torso que no es piel)
    if cont is None:
        piernas_p = c.parte("leg_l", "leg_r", "foot_l", "foot_r")
        fila_b = None
        for y in range(h["rodilla"], h["suelo"] + 1):
            fila = piernas_p[y]
            if fila.sum() >= 4 and (marron[y] & fila).sum() >= 0.5 * fila.sum():
                fila_b = y
                break
        if fila_b is not None:
            anotar("botas", piernas_p & marron & (np.arange(H)[:, None] >= fila_b), f"marrón en las piernas desde la fila {fila_b} (primera con ≥ 50 % marrón bajo la rodilla, fila {h['rodilla']})")
        tope = fila_b if fila_b is not None else h["tobillo"]
        abajo_cinto = h["cintura"] + int(round(0.9 * (h["entrepierna"] - h["cintura"])))
        cinto = np.zeros_like(m)
        cinto[h["cintura"]:abajo_cinto + 1] = True
        g = cinto & (tor | piernas_p) & ~usado & ~piel & ((luz[ip] < 50) | vivo)
        g = ndi.binary_fill_holes(g | (cinto & vivo & (tor | piernas_p))) & (tor | piernas_p) & ~usado & ~piel & cinto    # la hebilla dorada queda adentro
        anotar("cinturon", g, f"franja de la cintura (filas {h['cintura']}–{abajo_cinto}), oscura o con color vivo (hebilla), sin piel")
        cadera = np.zeros_like(m)
        cadera[abajo_cinto + 1:h["rodilla"]] = True
        gr = m & marron & cadera & ~usado & (tor | piernas_p)
        cc, n = ndi.label(gr, structure=ESTR8)
        if n:
            tam = np.bincount(cc.ravel())[1:]
            k = int(tam.argmax()) + 1
            if tam[k - 1] >= 30:
                anotar("bolsillo", cc == k, "mayor mancha marrón entre el cinturón y la rodilla (funda o bolsillo grande)")
        pant = np.zeros_like(m)
        pant[abajo_cinto + 1:tope] = True
        anotar("pantalon", pant & (c.parte("leg_l", "leg_r") | tor) & ~piel & ~vivo, f"piernas entre el cinturón y la fila {tope}, sin piel")
        cam = np.zeros_like(m)
        cam[h["hombro"]:h["cintura"] - 2] = True
        g = cam & tor & ~piel & ~usado
        g = ndi.binary_fill_holes(g) & tor & ~usado & ~piel                                  # el emblema dorado queda adentro de la prenda
        anotar("chaleco", g, f"torso entre el hombro (fila {h['hombro']}) y la cintura (−2), sin piel")

    # ── 6. el contorno pegado a cada prenda se le asigna a la prenda con la que más celdas toca
    if cont is not None and prendas:
        nombres = list(prendas)
        libres = cont & ~usado
        puntaje = np.stack([ndi.convolve(prendas[n].astype(np.int32), np.ones((3, 3), np.int32), mode="constant") for n in nombres])
        mejor, hay = puntaje.argmax(0), puntaje.max(0) > 0
        for k, n in enumerate(nombres):
            prendas[n] = prendas[n] | (libres & hay & (mejor == k))
        notas.append("el contorno pegado a cada prenda se le asigna a la que más celdas toca")
        notas.append("telas del color del contorno (chaleco, pantalón, pasamontañas…): no se distinguen del contorno por color; no se separan ni se inventan")
    return {"prendas": {k: v for k, v in prendas.items() if v.any()}, "notas": notas, "regiones": len(regs), "contorno": info, "hitos": dict(h), "frente": frente}


# ------------------------------------------------------------------------------------------------------------------ el sólido en capas con las prendas observadas
PRENDAS_3D = ("casco", "sombrero", "fusil", "bolsillo", "rodilleras", "botas", "pantalon", "cinturon", "chaleco")


def solido_observado(seen, salida=None, *, nombre: str = "personaje", usar=None, zoom: int = 4, n_barrido: int = 30) -> dict:
    """El personaje ORIGINAL en 3D por capas con sus prendas observadas (`observar`): el cuerpo sale de las partes de la réplica y cada prenda tiene su propia silueta y su cáscara encima (el cuerpo
    no la atraviesa). `usar` limita las prendas (por ejemplo, solo las que pasaron la puerta contra la anotación a mano). Mide lo mismo que el armario por filas: frente 3D contra la grilla 2D, choques
    en reposo y en poses, barrido de poses al azar y, de CONTROL NEGATIVO, la misma medida con la pieza de ropa más grande hundida 6 px (tiene que dar choques de sobra). Con `salida` escribe la hoja
    de vistas (frente, ¾, costado, espalda y dos poses) y el JSON."""
    import json
    from pathlib import Path

    from .. import mesh3d
    from ...style.resultado2_filas import POSES_3D
    from . import capas
    obs = observar(seen)
    usadas = {k: v for k, v in obs["prendas"].items() if k in PRENDAS_3D and (usar is None or k in usar)}
    sin_cuerpo = [k for k in usadas if k not in capas.ROPA]
    for k in sin_cuerpo:
        usadas.pop(k)
    if not usadas:
        return {"hecho": False, "motivo": "no se observó ninguna prenda separable: el sólido queda con el cuerpo solo", "notas": obs["notas"], "prendas": []}
    m, ex = capas.construir(seen, prendas=usadas)
    mb = D._layer(seen).idx >= 0
    H, W = mb.shape
    T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
    rgb0, al0 = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=2)
    iou = float(((al0 > .5) & mb).sum() / max(1, ((al0 > .5) | mb).sum()))
    res, marcos = {}, []
    bg = np.array([70, 72, 92], np.uint8)

    def foto(T, yaw):
        r, al = mesh3d.render(m, T, size=(W * zoom, H * zoom), offset=(0, 0), yaw=yaw, mode="3d2d", supersample=2, zoom=float(zoom))
        return (r * 255 * al[..., None] + bg * (1 - al[..., None])).astype(np.uint8)

    if salida is not None:
        for yaw in (0.0, 35.0, 90.0, 180.0):
            marcos.append(foto(T0, yaw))
    for nom, d in POSES_3D.items():
        T = capas.matrices(m, capas.pose_relativa(m, d), ex)
        T2, inf = capas.resolver(m, T, ex)
        antes, despues = capas.penetraciones(m, T, ex, desglose=True), capas.penetraciones(m, T2, ex)
        res[nom] = {"atraviesa": antes["atraviesa"], "invade_antes": antes["invade"], "restante_tras_empuje": despues["total"], "sin_resolver": inf["sin_resolver"],
                    "quien_choca": {k: v["por_parte"] for k, v in antes["por_prenda"].items() if v.get("por_parte")}}
        if salida is not None and nom != "reposo":
            marcos.append(foto(T2, 25.0))
    ropa = [p for p in m.parts if ex["piezas"].get(p.name, {}).get("tipo") == "ropa"]
    pieza = max(ropa, key=lambda p: ex["piezas"][p.name].get("celdas", 0)) if ropa else None
    if pieza is not None:
        a_ok, _ = capas._choques(m, pieza, pieza.name, T0, ex, 1.0)
        a_mal, _ = capas._choques(m, pieza, pieza.name, T0, ex, 1.0, extra=(0, 0, -6.0))
    else:
        a_ok = a_mal = None
    rep = capas.informe(m, ex)
    barrido = capas.barrido_de_poses(m, ex, n_barrido)
    prendas_3d = sorted({v["prenda"] for v in ex["piezas"].values() if v.get("tipo") == "ropa"})
    doc = {"hecho": True, "nombre": nombre, "prendas_observadas": sorted(obs["prendas"]), "prendas_3d": prendas_3d, "celdas_por_prenda": {k: int(v.sum()) for k, v in usadas.items()},
           "iou_frente_vs_2d": iou, "cuerpo_celdas": ex["cuerpo_celdas"], "inferidas_bajo_ropa": ex["inferidas_bajo_ropa"], "choques": res,
           "control_pieza_hundida_6px": {"pieza": None if pieza is None else pieza.name, "atraviesa_en_su_lugar": a_ok, "atraviesa_hundida": a_mal, "ok": bool(a_ok == 0 and a_mal is not None and a_mal > 20)},
           "texturas_incompletas": capas.texturas_incompletas(rep), "barrido_de_poses": {k: v for k, v in barrido.items() if k != "malas"}, "notas": obs["notas"]}
    doc["ok"] = bool(len(prendas_3d) >= 3 and iou >= 0.95 and res["reposo"]["atraviesa"] == 0 and res["reposo"]["restante_tras_empuje"] == 0 and doc["control_pieza_hundida_6px"]["ok"]
                     and not doc["texturas_incompletas"])
    doc["ok_en_poses"] = bool(all(r["restante_tras_empuje"] == 0 for r in res.values()) and barrido["tasa"] >= 0.8)          # «ok» mide el reposo y el control; esto, que la ropa aguante poses (la vaquera NO)
    if salida is not None:
        salida = Path(salida)
        salida.mkdir(parents=True, exist_ok=True)
        from PIL import Image
        Image.fromarray(np.concatenate(marcos, 1)).save(salida / f"{nombre}_3d_observadas_vistas.png")
        (salida / f"{nombre}_3d_observadas_medidas.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return doc


# ------------------------------------------------------------------------------------------------------------------ demostración (esta parte SÍ abre las imágenes de referencia)
COLORES = {"casco": (230, 70, 70), "sombrero": (230, 70, 70), "fusil": (80, 220, 90), "bolsillo": (245, 215, 40), "rodilleras": (70, 150, 250), "botas": (210, 125, 45),
           "pantalon": (160, 80, 230), "cinturon": (250, 130, 200), "chaleco": (30, 215, 215)}


def hoja_de_prendas(seen, obs=None, *, k: int = 8):
    """Imagen: el personaje celda por celda | cada prenda observada pintada de un color (sobre el personaje atenuado), con la leyenda. -> array RGB."""
    import unicodedata

    from PIL import Image, ImageDraw

    from ...style import vestir as V
    obs = obs or observar(seen)
    img = V.render(seen)
    m = D._layer(seen).idx >= 0
    ys, xs = np.nonzero(m)
    sl = (slice(max(0, ys.min() - 1), ys.max() + 2), slice(max(0, xs.min() - 1), xs.max() + 2))
    mapa = (img.astype(np.float32) * 0.40).astype(np.uint8)
    for n, mk in obs["prendas"].items():
        mapa[mk] = COLORES.get(n, (255, 0, 255))
    A = np.kron(img[sl], np.ones((k, k, 1), np.uint8))
    B = np.kron(mapa[sl], np.ones((k, k, 1), np.uint8))
    ley = Image.new("RGB", (190, A.shape[0]), (28, 28, 34))
    dr = ImageDraw.Draw(ley)
    y = 8
    for n, mk in obs["prendas"].items():
        dr.rectangle([8, y, 22, y + 14], fill=COLORES.get(n, (255, 0, 255)))
        dr.text((30, y + 1), unicodedata.normalize("NFKD", f"{n} ({int(mk.sum())})").encode("ascii", "ignore").decode(), fill=(235, 235, 235))
        y += 22
    return np.concatenate([A, B, np.asarray(ley)], 1)


def demo(refs_dir, salida, *, anotado: dict | None = None, ventana: dict | None = None, usar: dict | None = None) -> dict:
    """Prendas observadas de la vaquera y el soldado originales: hoja de prendas, sólido en capas (vistas y medidas) y un JSON con lo medido. `anotado` = {nombre_del_archivo: {prenda: [(fila, x0, x1)…]}}
    (anotación a mano, para el IoU); `ventana` = {prenda: columna máxima}; `usar` = {nombre_del_archivo: [prendas para el 3D]}."""
    import json
    from pathlib import Path

    from PIL import Image

    from ..replica import seer
    refs, salida = Path(refs_dir), Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    out = {}
    for fn in ("img3_pixel_soldado_logo.jpg", "img1_pixel_vaquera.jpg"):
        base = "soldado" if "soldado" in fn else "vaquera"
        a = seer.see(np.asarray(Image.open(refs / fn).convert("RGB")))
        obs = observar(a)
        Image.fromarray(hoja_de_prendas(a, obs, k=10 if base == "soldado" else 4)).save(salida / f"{base}_prendas_observadas.png")
        sol = solido_observado(a, salida, nombre=base, usar=(usar or {}).get(fn), zoom=5 if base == "soldado" else 3)
        iou = {}
        if anotado and fn in anotado:
            idx = D._layer(a).idx
            cont, _ = contorno_de(idx, np.asarray(D._hex_lab(a.palette)))
            for n, spans in anotado[fn].items():
                t = np.zeros(idx.shape, bool)
                for y, x0, x1 in spans:
                    t[y, x0:x1 + 1] = True
                p = (obs["prendas"][n] & ~cont) if n in obs["prendas"] else np.zeros_like(t)
                if ventana and n in ventana:
                    lim = np.arange(idx.shape[1])[None, :] <= ventana[n]
                    p, t = p & lim, t & lim
                iou[n] = round(float((p & t).sum() / max(1, (p | t).sum())), 4)
        out[base] = {"archivo": fn, "prendas": {k: int(v.sum()) for k, v in obs["prendas"].items()}, "notas": obs["notas"], "contorno": obs["contorno"], "regiones": obs["regiones"],
                     "iou_contra_anotacion_a_mano": iou or None, "solido_3d": {k: v for k, v in sol.items() if k not in ("notas", "piezas")}}
    (salida / "prendas_observadas.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return out
