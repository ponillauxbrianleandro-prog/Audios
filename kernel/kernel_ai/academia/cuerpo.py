"""Cuerpo completo: si la referencia está cortada (cabeza, busto, cintura, cadera o rodillas), se completa lo que falta.

1. Detecta dónde corta. 2. Saca las proporciones con la anatomía (escala por hombros/torso, estilo por el tamaño de la cabeza, o lo aprendido de
personajes enteros del mismo estilo). 3. Infiere la ropa de abajo y el calzado (conocimiento de vestuario, lo que dijiste y, si hay red, una búsqueda
en tu idioma) con alternativas: todo queda marcado como INFERIDO y se puede cambiar. 4. Amplía el lienzo y el fondo. 5. Lo pinta con pinceladas, con
la misma luz y el mismo grano. 6. Controla la coherencia (costura, fondo, piel, apoyo, proporciones).
La parte que se ve queda idéntica, píxel por píxel, al dibujo aprobado."""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image
from scipy import ndimage as ndi

from ..core.jsonio import write_json
from ..vision import color as C
from . import pintura
from .cuaderno import Cuaderno
from .pixel import Banco
from .tresde import construir as T
from .tresde import raster as R

# alturas de la anatomía de referencia en decímetros (y hacia arriba): ojos, hombros, cadera, rodilla, tobillo, piso
OJOS, HOMBRO, CADERA, RODILLA, TOBILLO, PISO, ANCHO_HOMBROS, MENTON = 6.82, 4.56, 0.03, -3.69, -7.5, -8.45, 3.1, 5.81

ABAJO = ("pantalón", "jean", "falda", "piernas")
CALZADO = ("botas", "zapatos", "zapatillas", "sandalias")
PALABRAS = {"pantalón": ("pantalón", "pantalon", "trousers", "pants", "calça", "pantalone"), "jean": ("jean", "vaquero", "denim"),
            "falda": ("falda", "pollera", "skirt", "saia", "gonna"), "piernas": ("shorts", "bermuda", "piernas descubiertas", "bare legs"),
            "botas": ("bota", "boots", "botín", "borcego", "borceguí"), "zapatos": ("zapato", "shoes", "mocasín"),
            "zapatillas": ("zapatilla", "sneaker", "tenis"), "sandalias": ("sandalia", "sandal", "ojota")}


# ---------------------------------------------------------------------------------------------- 1. el recorte
def _punto(puntos: dict, nombre: str, minimo: float = 0.35):
    v = puntos.get(nombre)
    return np.array(v[:2], float) if v and v[2] >= minimo else None


def _medio(puntos: dict, a: str, b: str, minimo: float = 0.35):
    pa, pb = _punto(puntos, a, minimo), _punto(puntos, b, minimo)
    if pa is not None and pb is not None:
        return (pa + pb) / 2
    return pa if pa is not None else pb


def recorte(figura: np.ndarray, puntos: dict) -> dict:
    """¿Hasta dónde se ve el personaje? -> {"nivel", "recortado", "bordes"}."""
    h, w = figura.shape
    ys, xs = np.nonzero(figura)
    ancho = int(xs.max() - xs.min() + 1) if len(xs) else w
    toca = int(figura[max(0, h - 2):].any(0).sum())
    bordes = [n for n, m in (("arriba", figura[:2]), ("izquierda", figura[:, :2]), ("derecha", figura[:, -2:]), ("abajo", figura[-2:])) if m.any()]

    def visto(*nombres):
        return any((p := _punto(puntos, n, 0.45)) is not None and p[1] < h - max(3, 0.02 * h) for n in nombres)

    if visto("tobillo_i", "tobillo_d") or toca < max(3, 0.06 * ancho):
        nivel = "completo"
    elif visto("rodilla_i", "rodilla_d"):
        nivel = "rodillas"
    elif visto("cadera_i", "cadera_d"):
        nivel = "cadera"
    elif visto("codo_i", "codo_d"):
        nivel = "cintura"
    elif visto("hombro_i", "hombro_d"):
        nivel = "pecho"
    else:
        nivel = "cabeza"
    return {"nivel": nivel, "recortado": nivel != "completo", "bordes": bordes}


# ---------------------------------------------------------------------------------------------- 2. proporciones
def proporciones(figura: np.ndarray, puntos: dict, *, nivel: str | None = None, piernas: float | None = None, torso: float | None = None) -> dict:
    """Escala (px por dm), tamaño de cabeza relativo y dónde caen cadera, rodillas, tobillos y piso."""
    h = figura.shape[0]
    ojos, hombros = _medio(puntos, "ojo_i", "ojo_d"), _medio(puntos, "hombro_i", "hombro_d")
    nivel = nivel or recorte(figura, puntos)["nivel"]
    cadera = _medio(puntos, "cadera_i", "cadera_d", 0.45) if nivel in ("cadera", "rodillas", "completo") else None
    menton = _punto(puntos, "cara_8", 0.3)
    medidas = {}
    hi, hd = _punto(puntos, "hombro_i"), _punto(puntos, "hombro_d")
    if hi is not None and hd is not None:
        medidas["hombros"] = float(np.linalg.norm(hi - hd)) / ANCHO_HOMBROS
    if ojos is not None and hombros is not None:
        medidas["ojos_hombros"] = float(hombros[1] - ojos[1]) / (OJOS - HOMBRO)
    if ojos is not None and cadera is not None:
        medidas["ojos_cadera"] = float(cadera[1] - ojos[1]) / (OJOS - CADERA)
    s_cabeza = float(menton[1] - ojos[1]) / (OJOS - MENTON) if menton is not None and ojos is not None and menton[1] > ojos[1] else None
    ys = np.nonzero(figura.any(1))[0]
    s = float(np.median(list(medidas.values()))) if medidas else (s_cabeza or (ys.max() - ys.min()) / 5.0)
    k = float(np.clip((s_cabeza or s) / max(s, 1e-6), 0.6, 2.2))          # > 1: cabeza grande para el cuerpo (estilo)
    f = float(np.clip(k ** -0.7, 0.62, 1.08))
    hombro_s = medidas.get("hombros", s)                  # lo aprendido va en anchos de hombros: se mide igual con la imagen cortada
    ojo_y = float(ojos[1]) if ojos is not None else float(ys.min() + 1.1 * s)
    if cadera is not None and nivel != "completo" and cadera[1] > h - 1.6 * s:          # pegada al corte: el detector la sube
        cadera = None
    cadera_y = float(cadera[1]) if cadera is not None else ojo_y + (OJOS - CADERA) * (hombro_s * torso if torso is not None else s)
    if piernas is not None:
        f = hombro_s * piernas / s
    rodilla_y = cadera_y + (CADERA - RODILLA) * s * f
    tobillo_y = rodilla_y + (RODILLA - TOBILLO) * s * f
    piso_y = tobillo_y + (TOBILLO - PISO) * s * f
    origen = "aprendido del estilo" if piernas is not None else "anatomía corregida por el tamaño de la cabeza"
    if nivel == "completo":
        piso_y = float(ys.max())
        if cadera is not None:
            f, origen = float(np.clip((piso_y - cadera[1]) / ((CADERA - PISO) * s), 0.4, 1.4)), "medido en la imagen"
    torso_h = float(np.clip((cadera_y - ojo_y) / ((OJOS - CADERA) * hombro_s), 0.6, 1.8))
    piernas_h = float(np.clip((piso_y - cadera_y) / ((CADERA - PISO) * hombro_s), 0.4, 1.6))
    return {"px_por_dm": round(s, 3), "cabeza_relativa": round(k, 3), "piernas": round(f, 3), "torso_en_hombros": round(torso_h, 3),
            "piernas_en_hombros": round(piernas_h, 3), "ojo_y": round(ojo_y, 1), "cadera_y": round(cadera_y, 1),
            "rodilla_y": round(rodilla_y, 1), "tobillo_y": round(tobillo_y, 1), "piso_y": round(piso_y, 1), "medidas": {k_: round(v, 2) for k_, v in medidas.items()},
            "origen_piernas": origen}


# ---------------------------------------------------------------------------------------------- 3. el vestuario
def _oklab(rgb):
    return C.rgb_to_oklab(np.asarray(rgb, np.float32) / 255.0)


def _rgb(lab):
    return [int(v) for v in np.clip(np.rint(C.oklab_to_rgb(np.asarray(lab, np.float32)) * 255.0), 0, 255)]


def _nombre_color(rgb) -> str:
    L, a, b = [float(v) for v in _oklab(rgb)]
    if math.hypot(a, b) < 0.035:
        return "negro" if L < 0.3 else "gris" if L < 0.75 else "blanco"
    tono = math.degrees(math.atan2(b, a)) % 360
    nombres = [(20, "rosa"), (45, "rojo"), (75, "naranja"), (115, "amarillo"), (170, "verde"), (230, "turquesa"), (290, "azul"), (335, "violeta"), (361, "rosa")]
    base = next(n for lim, n in nombres if tono <= lim)
    return "marrón" if base in ("naranja", "rojo") and L < 0.55 else base


def buscar_votos(prendas: list, idioma: str, client=None, texto: str = "") -> dict:
    """Busca con qué se usan las prendas vistas y cuenta qué aparece en los títulos. Sin red, lo dice y no vota."""
    from ..research import investigate as I
    from ..research import sources as S
    client = client or I.default_client()
    votos, hechas, errores = {}, [], []
    consultas = [f"{p} {'con pantalón y calzado' if idioma == 'es' else 'full body outfit'}" for p in prendas[:2]]
    consultas += [f"{p} outfit full body" for p in prendas[:2] if idioma != "en"]
    if texto:
        consultas.insert(0, I.clean_query(texto))
    for q in consultas[:4]:
        q = I.clean_query(q)
        try:
            res, err = S.search(client, q, ("openverse", "wikimedia"), 8, public_domain_only=False)
        except Exception as e:  # noqa: BLE001 — sin red se sigue con el conocimiento propio
            errores.append(str(e)[:120])
            continue
        errores += [f"{k}: {v}"[:120] for k, v in (err or {}).items()]
        titulos = [c.title.lower() for c in res]
        hechas.append({"consulta": q, "resultados": len(titulos)})
        for clave, palabras in PALABRAS.items():
            n = sum(any(p in t for p in palabras) for t in titulos)
            if n:
                votos[clave] = votos.get(clave, 0) + n
    return {"consultas": hechas, "votos": votos, "errores": errores[:4]}


def inferir_atuendo(piezas: list, *, texto: str = "", idioma: str = "es", buscar: bool = True, client=None, elecciones: dict | None = None) -> dict:
    """Con qué se completa: parte de abajo y calzado, con alternativas, colores y por qué."""
    elecciones = elecciones or {}
    clases = {p["clase"] for p in piezas}
    mayor = max((p for p in piezas if p["clase"] in ("torso", "vestido", "capa")), key=lambda p: p["area"], default=None)
    abajo = {"pantalón": 3.0, "jean": 1.5, "falda": 0.5, "piernas": 0.3}
    calzado = {"botas": 2.0, "zapatos": 2.0, "zapatillas": 1.0, "sandalias": 0.2}
    motivos = []
    if "vestido" in clases:
        abajo["piernas"] += 5
        calzado["zapatos"] += 2
        motivos.append("con vestido se ven las piernas")
    if "capa" in clases or (mayor and mayor["area"] > 0.25 * sum(p["area"] for p in piezas)):
        calzado["botas"] += 1.5
        motivos.append("un abrigo largo o una capa suelen ir con botas")
    if clases & {"casco", "objeto"}:
        calzado["botas"] += 2
        motivos.append("con casco o armas, botas")
    t = texto.lower()
    for clave, palabras in PALABRAS.items():
        if any(p in t for p in palabras):
            (abajo if clave in abajo else calzado)[clave] += 10
            motivos.append(f"lo dijiste: {clave}")
    nombres = [f"{p['es']} {_nombre_color(p['color'])}" for p in sorted(piezas, key=lambda p: -p["area"]) if p["clase"] in ("torso", "vestido", "capa", "sombrero")]
    busqueda = buscar_votos(nombres, idioma, client, texto) if buscar else {"consultas": [], "votos": {}, "errores": ["búsqueda desactivada"]}
    for k, n in busqueda["votos"].items():
        (abajo if k in abajo else calzado)[k] += min(2.0, 0.25 * n)
    cabeza = [p for p in piezas if p["clase"] in ("cara", "piel", "mano")]
    piel = max(cabeza, key=lambda p: p["area"])["color"] if cabeza else [205, 160, 130]
    visto = next((p for p in piezas if p["clase"] == "pierna"), None)
    if visto:
        color_abajo, de_donde = visto["color"], "visto en la imagen"
    else:
        base = _oklab((mayor or {"color": [90, 90, 90]})["color"])
        color_abajo = _rgb([min(0.40, float(base[0]) * 0.75), float(base[1]) * 0.3, float(base[2]) * 0.3 - 0.025])
        de_donde = "más oscuro y apagado que la prenda de arriba"
    cuero = next((p for p in piezas if p["clase"] in ("cinturon", "bolso")), None)
    base_c = _oklab(cuero["color"]) if cuero else np.array([0.34, 0.035, 0.035])
    color_calzado = _rgb([max(0.18, min(0.42, float(base_c[0]) * 0.8)), float(base_c[1]), float(base_c[2])])
    orden_a = sorted(abajo, key=lambda k: -abajo[k])
    orden_c = sorted(calzado, key=lambda k: -calzado[k])
    out = {"abajo": {"prenda": elecciones.get("abajo") or orden_a[0], "color": elecciones.get("color_abajo") or color_abajo, "alternativas": orden_a[1:3],
                     "color_de": de_donde, "inferido": visto is None},
           "calzado": {"prenda": elecciones.get("calzado") or orden_c[0], "color": elecciones.get("color_calzado") or color_calzado, "alternativas": orden_c[1:3],
                       "color_de": "el cuero del cinturón o bolso" if cuero else "cuero oscuro", "inferido": True},
           "piel": piel, "motivos": motivos or ["lo más usual para lo que se ve"], "busqueda": busqueda, "elegido_por_vos": sorted(elecciones)}
    return out


# ---------------------------------------------------------------------------------------------- 4-5. completar y pintar
def _ajustar_en(lienzo_fig: np.ndarray, puntos: dict, prop: dict) -> "T.Cuerpo":
    """El cuerpo de anatomía en el lienzo grande, parado natural (pies casi bajo las caderas, no abiertos como en la pose base)."""
    c = T.ajustar_cuerpo(lienzo_fig, puntos, s=prop["px_por_dm"], pies_y=prop["piso_y"], piernas=prop["piernas"])
    a = c.a
    grupos = np.array([T._grupo(b) for b in a["bones"]])
    for lado in (".L", ".R"):
        es = np.isin(grupos, ("pierna" + lado, "pie" + lado))
        cad = c.cabeza[a["index"]["upperleg01" + lado]]
        tob = c.cabeza[a["index"]["foot" + lado]]
        corr = (cad[0] + 0.12 * (tob[0] - cad[0])) - tob[0]                # cuánto acercar el tobillo para quedar casi a plomo
        def mover(X, peso):
            t = np.clip((cad[1] - X[:, 1]) / max(cad[1] - tob[1], 1e-6), 0.0, 1.15)
            X = X.copy()
            X[:, 0] += corr * np.minimum(t, 1.0) * peso
            return X
        c.V = mover(c.V, (a["bw"] * es[a["bi"]]).sum(1))
        sel = es.astype(float)
        c.cabeza, c.cola = mover(c.cabeza, sel), mover(c.cola, sel)
    return c


def _silueta_anatomica(cuerpo, grupos_si: tuple, size: tuple, *, bajo_y: float | None = None) -> np.ndarray:
    """La parte de la anatomía (ya ajustada) de ciertos grupos, proyectada como máscara."""
    a = cuerpo.a
    W, H = size
    grupos = np.array([T._grupo(b) for b in a["bones"]])
    es = np.isin(grupos[a["bi"][:, 0]], grupos_si)
    caras = a["f_body"]
    caras = caras[es[caras].all(1)]
    tri = T._triangulos(caras)
    uv, _ = cuerpo.cam.proyectar(cuerpo.V)
    p, _, _ = R._fragmentos(uv[tri], W, H)
    m = np.zeros(W * H, bool)
    m[p] = True
    m = m.reshape(H, W)
    if bajo_y is not None:
        m[: int(bajo_y)] = False
    return m


def _engordar(m: np.ndarray, px: float) -> np.ndarray:
    return ndi.binary_closing(ndi.distance_transform_edt(~m) <= px, iterations=1) if m.any() else m


def _extensiones(img: np.ndarray, mapa: np.ndarray, piezas: list, prop: dict, H: int, W: int, x0: int, cuerpo, piel: list, puntos: dict) -> list:
    """Lo que el corte dejó a medias (abrigo, camisa, mangas) sigue hacia abajo con sus mismos bordes y colores."""
    h, w = mapa.shape
    fila = h - 2
    clase_de = {p["id"]: p["clase"] for p in piezas}
    s = prop["px_por_dm"]
    # las cosas chicas (bolsa, hebilla, mano) no alargan la prenda: en el borde se mira la prenda que tienen debajo y se completan aparte
    img_orig, mapa_orig, mapa, img = img, mapa, mapa.copy(), img.copy()
    hom = np.array([cuerpo.cabeza[cuerpo.a["index"][b]] for b in ("upperarm01.L", "upperarm01.R")])
    uv, _ = cuerpo.cam.proyectar(hom)
    hom_x = sorted([float(uv[0, 0]) - x0, float(uv[1, 0]) - x0])
    centro, ancho_h = sum(hom_x) / 2, max(hom_x[1] - hom_x[0], 2.0 * s)
    chicas, manos = _cosas_en_el_borde(img, mapa, piezas, piel, s, centro, ancho_h)
    _sacar_chicas(img, mapa, chicas, ndi.binary_dilation(manos, iterations=2), range(max(0, fila - int(2.5 * s)), h))
    # el tronco va entre los hombros (con margen); lo que queda afuera son brazos
    borde_i, borde_d = hom_x[0] - 0.12 * ancho_h, hom_x[1] + 0.12 * ancho_h
    cols_fig = np.nonzero(mapa[fila] >= 0)[0]
    abrigo = any(p["clase"] == "cinturon" for p in piezas)
    tronco_alto = h < prop["cadera_y"] - 0.6 * s                          # cortado arriba de la cadera: los bordes de abajo no dicen nada
    capas = []

    def extender(cols, x_fin_i, x_fin_d, fin, tipo, z, lerp):
        a_, b_ = int(cols[0]), int(cols[-1]) + 1
        muestra = img[max(0, fila - 8):fila + 1, a_:b_].reshape(-1, b_ - a_, 3).astype(float)
        columna = ndi.gaussian_filter1d(np.median(muestra, axis=0), 1.6, axis=0, mode="nearest")          # el degradé de lado a lado, sin rayas
        mask, rgb = np.zeros((H, W), bool), np.zeros((H, W, 3))
        fin = min(H, int(round(fin)))
        for y in range(h, fin):
            xa, xb = lerp(y)
            i0, i1 = max(0, int(round(xa)) + x0), min(W, int(round(xb)) + x0)
            if i1 - i0 < 2:
                break
            mask[y, i0:i1] = True
            fuente = np.clip(((np.arange(i0, i1) - x0 + 0.5 - xa) / max(xb - xa, 1e-6) * (b_ - a_)).astype(int), 0, b_ - a_ - 1)
            rgb[y, i0:i1] = columna[fuente]
        if mask.any():
            capas.append({"nombre": tipo, "mask": mask, "rgb": rgb, "sombrear": False, "z": z})

    def pendientes(a_, b_):
        filas = np.arange(max(0, fila - int(max(8, 2.0 * s))), fila + 1)
        izq, der = [], []
        for y in filas:
            seg = np.nonzero((mapa[y] >= 0) & (np.arange(w) >= a_ - 3 * (fila - y) - 2) & (np.arange(w) < b_ + 3 * (fila - y) + 2))[0]
            if len(seg):
                izq.append((y, seg.min()))
                der.append((y, seg.max() + 1))
        pi = float(np.clip(np.polyfit(*zip(*izq), 1)[0], -0.45, 0.45)) if len(izq) > 3 else 0.0
        pd = float(np.clip(np.polyfit(*zip(*der), 1)[0], -0.45, 0.45)) if len(der) > 3 else 0.0
        return pi, pd

    def tramos(cols):
        if not len(cols):
            return []
        corte_ = np.nonzero(np.diff(cols) > 1)[0] + 1
        return [t for t in np.split(cols, corte_) if len(t) >= 3]

    def clase_de_tramo(t):
        ids = mapa[fila, t]
        return clase_de.get(int(np.bincount(ids[ids >= 0]).argmax()), "torso")

    # --- el tronco (abrigo, camisa, vestido)
    dentro = cols_fig[(cols_fig >= borde_i) & (cols_fig < borde_d)]
    for t in tramos(dentro):
        clase = clase_de_tramo(t)
        if clase not in ("torso", "vestido", "capa", "pieza", "pierna"):
            continue
        a_, b_ = int(t[0]), int(t[-1]) + 1
        if clase == "vestido":
            fin, tipo = prop["rodilla_y"] + 0.35 * (prop["tobillo_y"] - prop["rodilla_y"]), "vestido"
        elif clase == "pierna":
            fin, tipo = prop["cadera_y"], "resto"
        else:
            largo = 0.55 if abrigo or clase == "capa" else 0.2
            fin, tipo = prop["cadera_y"] + largo * (prop["rodilla_y"] - prop["cadera_y"]), "faldon"
        pi, pd = pendientes(a_, b_)
        if tronco_alto:                                                   # hacia el ancho de la cadera, con un poco de vuelo abajo
            cad = max(1e-6, prop["cadera_y"] - fila)
            ancho_c = max(0.85 * ancho_h, 0.9 * (borde_d - borde_i))
            meta_a = centro + (a_ - centro) / max(borde_d - borde_i, 1) * ancho_c
            meta_b = centro + (b_ - centro) / max(borde_d - borde_i, 1) * ancho_c

            def lerp(y, a_=a_, b_=b_, meta_a=meta_a, meta_b=meta_b, cad=cad):
                t_ = min(1.0, (y - fila) / cad)
                vuelo = max(0.0, (y - prop["cadera_y"]) / max(1.0, prop["rodilla_y"] - prop["cadera_y"])) * 0.06 * ancho_h
                return a_ + (meta_a - a_) * t_ - vuelo, b_ + (meta_b - b_) * t_ + vuelo
        else:
            def lerp(y, a_=a_, b_=b_, pi=pi, pd=pd):
                return a_ + pi * (y - fila), b_ + pd * (y - fila)
        extender(t, None, None, fin, tipo, 2, lerp)
    # --- los brazos: hasta la muñeca, colgando natural (o siguiendo el codo que se vio), y la mano
    muneca_y = prop["cadera_y"] + 0.15 * s
    fuera = cols_fig[(cols_fig < borde_i) | (cols_fig >= borde_d)]
    for t in tramos(fuera):
        clase = clase_de_tramo(t)
        if clase not in ("torso", "brazo", "capa", "pieza", "vestido") or muneca_y <= h + 0.4 * s:
            continue
        a_, b_ = int(t[0]), int(t[-1]) + 1
        lado = -1.0 if (a_ + b_) / 2 < centro else 1.0
        nombre = "d" if lado < 0 else "i"
        codo, hombro = _punto(puntos, f"codo_{nombre}"), _punto(puntos, f"hombro_{nombre}")
        medio = (a_ + b_) / 2
        if codo is not None and hombro is not None and codo[1] < h - 2:
            pend = float(np.clip((codo[0] - hombro[0]) / max(codo[1] - hombro[1], 1.0), -0.4, 0.4))
        else:
            pend = float(np.clip((centro + lado * (ancho_h / 2 + 0.45 * s) - medio) / max(muneca_y - fila, 1.0), -0.35, 0.35))
        ancho = float(np.clip(b_ - a_, 0.6 * s, 1.3 * s))

        def lerp(y, medio=medio, pend=pend, ancho=ancho):
            u = (y - fila) / max(muneca_y - fila, 1.0)
            c = medio + pend * (y - fila)
            m = ancho * (1.0 - 0.2 * u) / 2
            return c - m, c + m
        extender(t, None, None, muneca_y, "manga", 3, lerp)
        mano = np.zeros((H, W), bool)
        cx = medio + pend * (muneca_y - fila) + x0
        rx, ry = 0.4 * s, 0.6 * s
        yy, xx = np.mgrid[0:H, 0:W]
        mano[((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - (muneca_y + ry * 0.8)) / ry) ** 2 <= 1.0] = True
        mano[:h] = False
        if mano.any():
            capas.append({"nombre": "mano", "mask": mano, "color": piel, "sombrear": True, "z": 6})
    return capas + _cosas_cortadas(img_orig, mapa_orig, piezas, chicas, manos, piel, H, W, x0, s)


CHICAS = ("mano", "guante", "bolso", "accesorio", "cinturon", "objeto", "bufanda")


def _cosas_en_el_borde(img: np.ndarray, mapa: np.ndarray, piezas: list, piel: list, s: float, centro: float, ancho_h: float) -> tuple:
    """(ids de cosas chicas, máscara de manos cortadas). Chica: por su clase, o pequeña y de otro color que la prenda principal.
    Manos: manchas de color piel que llegan al borde y no son más anchas que una mano."""
    grande = max((p for p in piezas if p["clase"] in ("torso", "vestido", "capa")), key=lambda p: p["area"], default=None)
    total = sum(p["area"] for p in piezas) or 1
    base = _oklab(grande["color"]) if grande else None
    a_un_lado = lambda p: abs((p["bbox"][0] + p["bbox"][2]) / 2 - centro) > 0.2 * ancho_h          # la camisa del medio es prenda, no cosa
    chicas = {p["id"] for p in piezas if p["clase"] in CHICAS
              or (base is not None and p["area"] < 0.1 * total and a_un_lado(p) and float(np.linalg.norm(_oklab(p["color"]) - base)) > 0.1)}
    lab = _oklab(img)
    ref = _oklab(piel)
    cerca = (np.linalg.norm(lab - ref, axis=-1) < 0.06) & (mapa >= 0)
    cerca[: max(0, mapa.shape[0] - int(2.5 * s))] = False
    manchas, n = ndi.label(cerca)
    manos = np.zeros(mapa.shape, bool)
    color_de = {p["id"]: _oklab(p["color"]) for p in piezas}
    for k in range(1, n + 1):
        m = manchas == k
        ys, xs = np.nonzero(m)
        if ys.max() < mapa.shape[0] - 3 or len(xs) < 0.1 * s * s or not 0.3 * s <= xs.max() - xs.min() + 1 <= 1.3 * s:
            continue
        ids = mapa[m]
        pieza = int(np.bincount(ids[ids >= 0]).argmax())
        propia = color_de.get(pieza)
        # una camisa clara no es una mano: la mancha tiene que ser piel aparte de la prenda que la contiene
        if propia is None or np.linalg.norm(propia - ref) < 0.06 or np.linalg.norm(np.median(lab[m], 0) - propia) > 0.1:
            manos |= m
    return chicas, manos


def _sacar_chicas(img: np.ndarray, mapa: np.ndarray, chicas: set, manos: np.ndarray, filas) -> None:
    """En cada fila, un tramo de cosas chicas se rellena con la prenda que tiene al lado (las manos, solo si hay prenda a los dos lados)."""
    w = mapa.shape[1]
    for y in filas:
        fila = mapa[y]
        es = (np.isin(fila, list(chicas)) | manos[y]) & (fila >= 0)
        lab, n = ndi.label(es)
        for k in range(1, n + 1):
            cols = np.nonzero(lab == k)[0]
            a, b = int(cols[0]), int(cols[-1]) + 1
            lados = [q for q in (a - 1, b) if 0 <= q < w and fila[q] >= 0 and not es[q]]
            if not lados or (manos[y, cols].mean() > 0.5 and len(lados) < 2):
                mapa[y, cols] = -1
                continue
            t = np.linspace(0, 1, len(cols))[:, None]
            c0, c1 = img[y, lados[0]].astype(float), img[y, lados[-1]].astype(float)
            img[y, cols] = np.rint(c0 * (1 - t) + c1 * t).astype(np.uint8)
            mapa[y, cols] = fila[lados[0]]


def _media_elipse(H: int, W: int, x0: int, h: int, ys, xs, s: float) -> np.ndarray:
    """Completa hacia abajo una mano de la que solo se ve la parte de arriba: la elipse que mejor continúa las filas visibles."""
    alto = ys.min()
    filas = np.arange(0, ys.max() - alto + 1)
    medios = np.array([(xs[ys == alto + t].max() - xs[ys == alto + t].min() + 1) / 2 if (ys == alto + t).any() else 0.0 for t in filas])
    cx = float(np.mean([xs[ys == alto + t].mean() for t in filas if (ys == alto + t).any()][-3:])) + 0.5 + x0
    mejor = None
    for ry in np.linspace(0.45 * s, 0.85 * s, 9):
        for rx in np.linspace(0.3 * s, 0.6 * s, 13):
            modelo = rx * np.sqrt(np.clip(1 - ((filas + 0.5 - ry) / ry) ** 2, 0, None))
            err = float(((medios - modelo) ** 2)[medios > 0].sum()) + 0.05 * ((rx - 0.45 * s) ** 2 + (ry - 0.65 * s) ** 2)
            if mejor is None or err < mejor[0]:
                mejor = (err, rx, ry)
    _, rx, ry = mejor
    yy, xx = np.mgrid[0:H, 0:W]
    forma = ((xx + 0.5 - cx) / rx) ** 2 + ((yy + 0.5 - (alto + ry)) / ry) ** 2 <= 1.0
    forma[:h] = False
    return forma


def _cosas_cortadas(img: np.ndarray, mapa: np.ndarray, piezas: list, chicas: set, manos: np.ndarray, piel: list, H: int, W: int, x0: int, s: float) -> list:
    """Lo chico que el corte partió (una mano, una bolsa) se completa con su propia forma."""
    h = mapa.shape[0]
    capas = []
    lab, n = ndi.label(manos)
    for k in range(1, n + 1):
        forma = _media_elipse(H, W, x0, h, *np.nonzero(lab == k), s)
        if forma.any():
            capas.append({"nombre": "mano", "mask": forma, "color": piel, "sombrear": True, "z": 6})
    for p in piezas:
        if p["id"] not in chicas or p["clase"] in ("mano", "guante"):
            continue
        en_borde = mapa[h - 1] == p["id"]
        if en_borde.sum() < 3 or (np.linalg.norm(_oklab(img[h - 1][en_borde]) - _oklab(p["color"]), axis=-1) < 0.09).sum() < 3:
            continue
        ys, xs = np.nonzero((mapa == p["id"]) & ~manos)
        if len(xs) < 6:
            continue
        forma = np.zeros((H, W), bool)
        if p["clase"] == "bufanda" or (ys.max() - ys.min()) > 1.3 * (xs.max() - xs.min() + 1):     # una tira sigue con su ancho y su caída
            filas = [y for y in range(max(ys.min(), h - 12), h) if (ys == y).sum() > 1]
            centros = [xs[ys == y].mean() for y in filas]
            ancho = float(np.median([(ys == y).sum() for y in filas])) if filas else 4.0
            pend = float(np.polyfit(filas, centros, 1)[0]) if len(filas) > 3 else 0.0
            for y in range(h, min(H, h + int(ys.max() - ys.min()) + 2)):
                c = (centros[-1] if centros else xs.mean()) + pend * (y - h + 1) + 0.5 + x0
                forma[y, max(0, int(c - ancho / 2)):min(W, int(c + ancho / 2 + 0.5))] = True
        else:
            rx = max(1.5, (xs.max() - xs.min() + 1) / 2)
            cx = float(xs[ys == ys.max()].mean()) + 0.5 + x0
            fondo = int(ys.min() + max(ys.max() - ys.min() + 2, rx * 1.6))
            forma[h:min(H, fondo), max(0, int(cx - rx)):min(W, int(cx + rx))] = True
        if forma.any():
            capas.append({"nombre": p["es"], "mask": forma, "color": p["color"], "sombrear": True, "z": 5})
    return capas


def _grano(img: np.ndarray, mapa: np.ndarray) -> float:
    """Grano del estilo: desvío robusto (mediana) del detalle fino, medido dentro de cada pieza (sin contar los bordes entre piezas)."""
    L = img.astype(float) @ np.array([0.299, 0.587, 0.114])
    alto = L - ndi.gaussian_filter(L, 1.5)
    borde = (ndi.maximum_filter(mapa, 5) != ndi.minimum_filter(mapa, 5)) | (mapa < 0)
    v = alto[~borde]
    return float(1.4826 * np.median(np.abs(v - np.median(v)))) if v.size > 50 else 2.0


def _luz_2d(luz_ojos: dict | None) -> np.ndarray:
    if luz_ojos and luz_ojos.get("available") and luz_ojos.get("azimuth_coherence", 0) > 0.12:
        az = math.radians(float(luz_ojos["azimuth_deg"]))
        return np.array([math.cos(az), -math.sin(az), 0.8]) / math.hypot(1, 0.8)
    return np.array([-0.45, -0.65, 0.61])


def _normales_volumen(mask: np.ndarray) -> np.ndarray:
    t = ndi.gaussian_filter(T.grosor_de(mask, pendiente=2.5), 1.0)
    gy, gx = np.gradient(t)
    n = np.stack([-gx, -gy, np.ones_like(t)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def _contraste(img: np.ndarray, mapa: np.ndarray, piezas: list, luz: np.ndarray) -> float:
    """Cuánto aclara la luz en este estilo: pendiente de la claridad contra la orientación del volumen en lo que se ve."""
    mejor = None
    for p in sorted(piezas, key=lambda p: -p["area"])[:3]:
        m = mapa == p["id"]
        if m.sum() < 80:
            continue
        nl = _normales_volumen(m)[m] @ luz
        L = _oklab(img[m])[:, 0]
        if nl.std() > 1e-3:
            pend = float(np.polyfit(nl, L, 1)[0])
            mejor = pend if mejor is None else (mejor + pend) / 2
    return float(np.clip(mejor if mejor is not None else 0.1, 0.02, 0.22))


def _sombrear(rgb: list, mask: np.ndarray, luz: np.ndarray, contraste: float) -> np.ndarray:
    n = _normales_volumen(mask)
    nl = n @ luz
    base = _oklab(np.array(rgb))
    L = base[0] + contraste * (nl - float(nl[mask].mean() if mask.any() else 0.5))
    lab = np.zeros(mask.shape + (3,), np.float32)
    lab[..., 0], lab[..., 1], lab[..., 2] = np.clip(L, 0.02, 0.98), base[1], base[2]
    return np.clip(C.oklab_to_rgb(lab) * 255.0, 0, 255)


def _fondo_extendido(img: np.ndarray, figura: np.ndarray, H: int, W: int, x0: int, rng) -> np.ndarray:
    """El mismo fondo seguido hacia abajo y a los costados: color por columna con su degradé y su grano."""
    h, w = figura.shape
    libre = ~ndi.binary_dilation(figura, iterations=3)
    out = np.zeros((H, W, 3))
    out[:h, x0:x0 + w] = img
    franja = slice(max(0, h - 40), h)
    peso = libre[franja].astype(float)
    cols = (img[franja].astype(float) * peso[..., None]).sum(0) / np.maximum(peso.sum(0), 1)[:, None]
    hay = peso.sum(0) > 4
    if hay.any():
        for c in range(3):
            cols[:, c] = np.interp(np.arange(w), np.nonzero(hay)[0], cols[hay, c])
    else:
        cols[:] = np.median(img[libre], axis=0) if libre.any() else 128
    cols = ndi.uniform_filter1d(cols, 15, axis=0, mode="nearest")
    filas = np.array([np.median(img[y][libre[y]], axis=0) if libre[y].sum() > 5 else [np.nan] * 3 for y in range(max(0, h - 80), h)], float)
    buenas = ~np.isnan(filas[:, 0])
    pend = np.zeros(3)
    if buenas.sum() > 10:
        pend = np.array([np.polyfit(np.nonzero(buenas)[0], filas[buenas, c], 1)[0] for c in range(3)])
    pend = np.clip(pend, -0.25, 0.25)
    altos = img[libre].astype(float) - ndi.uniform_filter(img.astype(float), (5, 5, 1))[libre]
    grande = np.concatenate([np.repeat(cols[:1], x0, 0), cols, np.repeat(cols[-1:], W - x0 - w, 0)], 0)
    medio = 20.0
    for y in range(H):
        desde = h - medio
        fila = grande + pend * min(y - desde, 120.0)
        if y >= h:
            out[y] = fila
        else:
            out[y, :x0] = fila[:x0]
            out[y, x0 + w:] = fila[x0 + w:]
    nuevo = np.ones((H, W), bool)
    nuevo[:h, x0:x0 + w] = False
    if len(altos):
        out[nuevo] += altos[rng.integers(0, len(altos), int(nuevo.sum()))]
    return np.clip(out, 0, 255)


def _sin_huecos_de_fondo(dibujo: np.ndarray, figura: np.ndarray) -> np.ndarray:
    """El detector de silueta a veces rellena un hueco por el que se ve el fondo (entre los faldones, bajo un brazo) cuando el borde lo corta:
    lo que llega al corte y tiene el color del fondo de su fila no es personaje."""
    from .tresde.construir import rellenar_por_filas
    fondo = rellenar_por_filas(dibujo, ndi.binary_dilation(figura, iterations=3))
    a_ = ndi.gaussian_filter(dibujo.astype(np.float64), (1.2, 1.2, 0))
    b_ = ndi.gaussian_filter(fondo.astype(np.float64), (1.2, 1.2, 0))
    igual = figura & (np.linalg.norm(_oklab(a_) - _oklab(b_), axis=-1) < 0.05)
    lab, n = ndi.label(ndi.binary_opening(igual))
    out = figura.copy()
    h = figura.shape[0]
    for k in range(1, n + 1):
        ys, xs = np.nonzero(lab == k)
        if len(xs) >= 10 and ys.max() >= h - 3:
            out[ndi.binary_dilation(lab == k) & igual] = False
    return out


def completar(dibujo: np.ndarray, *, obs: dict | None = None, piezas: list | None = None, mapa: np.ndarray | None = None, texto: str = "", idioma: str = "es",
              elecciones: dict | None = None, buscar: bool = True, client=None, piernas: float | None = None, ojos: bool = True, modo: str = "pintado",
              cerebro=None) -> dict:
    """Del dibujo (cortado) al personaje de cuerpo entero. -> {"imagen", "ventana", "capas", "recorte", "proporciones", "atuendo", "controles", "cuaderno"}."""
    from . import observar
    from .tresde import partes as P
    dibujo = np.asarray(dibujo, np.uint8)[..., :3]
    h, w = dibujo.shape[:2]
    obs = obs or observar.observar(dibujo, modo=modo, ojos=ojos)
    figura, puntos = obs["figura"], obs["puntos"]
    corte = recorte(figura, puntos)
    if corte["recortado"]:
        figura = _sin_huecos_de_fondo(dibujo, figura)
    if mapa is None:
        mapa = P.segmentar(dibujo, figura, usar_sam=ojos)
    if piezas is None:
        mapa, forzadas = P.refinar(dibujo, mapa, puntos)
        piezas = P.nombrar(dibujo, mapa, puntos, [(n, es, m) for n, es, m in obs.get("partes", [])], forzadas)
    prop = proporciones(figura, puntos, nivel=corte["nivel"], piernas=piernas)
    aprendido = cerebro.proporciones_para(prop["cabeza_relativa"]) if corte["recortado"] and cerebro is not None else None
    if aprendido:                                                   # de personajes enteros del mismo estilo de proporciones
        prop = proporciones(figura, puntos, nivel=corte["nivel"], piernas=piernas if piernas is not None else aprendido["piernas"],
                            torso=aprendido["torso"])
    atuendo = inferir_atuendo(piezas, texto=texto, idioma=idioma, buscar=buscar and corte["recortado"], client=client, elecciones=elecciones)
    if not corte["recortado"]:
        return {"imagen": dibujo.copy(), "ventana": [0, 0, w, h], "capas": [], "recorte": corte, "proporciones": prop, "atuendo": atuendo,
                "controles": {"completo": True}, "cuaderno": None}
    rng = np.random.default_rng(7)
    s = prop["px_por_dm"]
    H = int(math.ceil(prop["piso_y"] + max(10, 1.2 * s)))
    H = max(H, h)
    ys, xs = np.nonzero(figura)
    ancho_extra = 0
    hombros = _medio(puntos, "hombro_i", "hombro_d")
    if hombros is not None:
        medio_brazos = 2.9 * s
        ancho_extra = int(max(0, medio_brazos - hombros[0], hombros[0] + medio_brazos - w))
    W, x0 = w + 2 * ancho_extra, ancho_extra
    # el cuerpo de anatomía en el lienzo grande
    fig_g = np.zeros((H, W), bool)
    fig_g[:h, x0:x0 + w] = figura
    puntos_g = {n: (v[0] + x0, v[1], v[2]) for n, v in puntos.items()}
    cuerpo = _ajustar_en(fig_g, puntos_g, prop)
    luz = _luz_2d(obs.get("luz"))
    if not obs.get("luz"):
        from ..vision import lighting
        luz = _luz_2d(lighting.estimate(dibujo.astype(np.float32) / 255.0, figura.astype(np.float32)))
    contraste = _contraste(dibujo, mapa, piezas, luz)
    capas = []
    prenda, calz = atuendo["abajo"]["prenda"], atuendo["calzado"]["prenda"]
    piernas_m = _silueta_anatomica(cuerpo, ("pierna.L", "pierna.R"), (W, H))
    cadera_m = _silueta_anatomica(cuerpo, ("torso",), (W, H), bajo_y=prop["cadera_y"] - 1.6 * s)
    pies_m = _silueta_anatomica(cuerpo, ("pie.L", "pie.R"), (W, H))
    holgura = {"pantalón": 0.22, "jean": 0.16, "falda": 0.3, "piernas": 0.0}[prenda] * s
    if prenda == "falda":
        falda = np.zeros((H, W), bool)
        uv_h, _ = cuerpo.cam.proyectar(np.array([cuerpo.cabeza[cuerpo.a["index"][b]] for b in ("upperleg01.L", "upperleg01.R")]))
        cx, medio_c = float(uv_h[:, 0].mean()), float(abs(uv_h[0, 0] - uv_h[1, 0])) / 2 + 0.8 * s
        for y in range(int(prop["cadera_y"] - 1.0 * s), int(min(H, prop["rodilla_y"]))):
            t = (y - (prop["cadera_y"] - 1.0 * s)) / max(1.0, prop["rodilla_y"] - prop["cadera_y"] + s)
            a_ = medio_c * (1.0 + 0.45 * t)
            falda[y, max(0, int(cx - a_)):min(W, int(cx + a_))] = True
        capas.append({"nombre": "piernas", "mask": _engordar(piernas_m, 1.0), "color": atuendo["piel"], "sombrear": True, "z": 0})
        capas.append({"nombre": "falda", "mask": falda, "color": atuendo["abajo"]["color"], "sombrear": True, "z": 1})
    else:
        base = piernas_m | cadera_m
        color = atuendo["piel"] if prenda == "piernas" else atuendo["abajo"]["color"]
        capas.append({"nombre": prenda, "mask": _engordar(base, max(1.0, holgura)), "color": color, "sombrear": True, "z": 0})
    bota_desde = prop["tobillo_y"] - (0.45 if calz == "botas" else 0.05) * (prop["tobillo_y"] - prop["rodilla_y"])
    zona = np.zeros((H, W), bool)
    zona[int(max(0, bota_desde)):] = True
    calzado_m = _engordar((pies_m | (piernas_m & zona)), max(1.0, (0.28 if calz == "botas" else 0.18) * s))
    calzado_m[: int(max(0, bota_desde))] = False
    calzado_m[int(round(prop["piso_y"])) + 1:] = False
    capas.append({"nombre": calz, "mask": calzado_m, "color": atuendo["calzado"]["color"], "sombrear": True, "z": 1})
    capas += _extensiones(dibujo, mapa, piezas, prop, H, W, x0, cuerpo, atuendo["piel"], puntos)
    manos_vistas = any(p["clase"] in ("mano", "guante") for p in piezas) or any(c["nombre"] == "mano" for c in capas)
    if not manos_vistas:
        manos = _engordar(_silueta_anatomica(cuerpo, ("mano.L", "mano.R"), (W, H)), 0.08 * s)
        manos[:h] = False
        if manos.any():
            capas.append({"nombre": "manos", "mask": manos, "color": atuendo["piel"], "sombrear": True, "z": 4})
    # --- componer el objetivo (inferido) con la misma luz y el mismo grano
    objetivo = _fondo_extendido(dibujo, figura, H, W, x0, rng)
    inferido = np.ones((H, W), bool)
    inferido[:h, x0:x0 + w] = False
    piso = int(round(prop["piso_y"]))
    yy, xx = np.mgrid[0:H, 0:W]
    pies_x = np.nonzero(calzado_m.any(0))[0]
    if len(pies_x):
        cx, rx = float(pies_x.mean()), max(4.0, (pies_x.max() - pies_x.min()) * 0.75)
        ry = max(2.0, 0.35 * s)
        d2 = ((xx - cx) / rx) ** 2 + ((yy - piso) / ry) ** 2
        sombra = 1.0 - 0.28 * np.exp(-d2 * 1.6)
        objetivo[inferido] *= sombra[inferido, None]
    grano = _grano(dibujo, mapa)
    figura_inf = np.zeros((H, W), bool)
    for capa in sorted(capas, key=lambda c: c["z"]):
        m = capa["mask"] & inferido
        if not m.any():
            capa["mask"] = m
            continue
        rgb = _sombrear(capa["color"], capa["mask"], luz, contraste) if capa["sombrear"] else capa["rgb"]
        ruido = ndi.gaussian_filter(rng.standard_normal((H, W)), 0.8)
        ruido *= grano / max(float(ruido.std()), 1e-6)
        objetivo[m] = np.clip(rgb[m] + ruido[m, None], 0, 255)
        capa["mask"] = m
        figura_inf |= m
    contorno = _contorno(dibujo, figura)
    if contorno is not None:
        todo = figura_inf | fig_g
        borde = todo & ~ndi.binary_erosion(todo) & inferido
        objetivo[borde] = contorno
    objetivo = np.clip(np.rint(objetivo), 0, 255).astype(np.uint8)
    # --- pintarlo: pinceladas sobre su propio boceto, sin tocar lo observado
    cu = Cuaderno((W, H), modo)
    banco = Banco(cu)
    banco.anotar("fondo", ["fondo", cu.color(np.rint(objetivo[inferido].mean(0)).astype(int))], z=-1)
    from ..character.replica import vector
    if modo == "pixel":
        for col in np.unique(objetivo[inferido].reshape(-1, 3), axis=0):
            m = inferido & (objetivo == col).all(-1)
            banco.anotar("partes", ["forma", -3, vector.rings_of(m), cu.color(col)])
    else:
        pintura._degradado(banco, "fondo", -2, objetivo, inferido & ~figura_inf, 0, 1)
        for i, capa in enumerate(sorted(capas, key=lambda c: c["z"])):
            if capa["mask"].sum() >= 12:
                pid = cu.parte(f"{capa['nombre']}_{i}", capa["nombre"])
                pintura._degradado(banco, "partes", pid, objetivo, capa["mask"], i, 1)
        for paso, (radio, umbral, largo) in enumerate(zip(pintura.RADIOS, pintura.UMBRALES, pintura.LARGOS)):
            pintura.pinceladas(banco, objetivo, radio, umbral, nivel=1, paso=paso, mascara=inferido, largo=largo)
    pintado = cu.dibujar()
    imagen = pintado.copy()
    imagen[:h, x0:x0 + w] = dibujo                                       # lo observado queda intacto
    controles = controlar(imagen, dibujo, [x0, 0, w, h], figura, figura_inf, capas, prop, atuendo, luz)
    return {"imagen": imagen, "ventana": [x0, 0, w, h], "capas": capas, "recorte": corte, "proporciones": prop, "atuendo": atuendo,
            "controles": controles, "cuaderno": cu, "figura": fig_g | figura_inf}


def _contorno(img: np.ndarray, figura: np.ndarray):
    """Color del contorno si el estilo dibuja el borde oscuro; None si no."""
    borde = figura & ~ndi.binary_erosion(figura)
    adentro = ndi.binary_erosion(figura) & ~ndi.binary_erosion(figura, iterations=4)
    if borde.sum() < 30 or adentro.sum() < 30:
        return None
    L = _oklab(img)[..., 0]
    if float(np.median(L[borde])) > float(np.median(L[adentro])) - 0.14:
        return None
    return np.median(img[borde & (L <= np.median(L[borde]))], axis=0)


# ---------------------------------------------------------------------------------------------- 6. coherencia
def controlar(imagen: np.ndarray, dibujo: np.ndarray, ventana: list, figura: np.ndarray, figura_inf: np.ndarray, capas: list, prop: dict,
              atuendo: dict, luz: np.ndarray) -> dict:
    """Lo que nunca se vio no se puede comparar: se controla que sea coherente con lo visto. -> {"ok", "controles": {nombre: {...}}}."""
    x0, _, w, h = ventana
    H, W = imagen.shape[:2]
    out = {}
    out["observado_intacto"] = {"ok": bool(np.array_equal(imagen[:h, x0:x0 + w], dibujo))}
    img = imagen.astype(float)
    todo = np.zeros((H, W), bool)
    todo[:h, x0:x0 + w] = figura
    todo |= figura_inf
    if H > h + 2:
        fondo = ~ndi.binary_dilation(todo, iterations=2)
        sigue = np.zeros((H, W), bool)
        for c in capas:
            if c["nombre"] in ("faldon", "manga", "vestido", "mano", "resto"):
                sigue |= c["mask"]
        sigue[:h, x0:x0 + w] = figura
        for nombre, sel, cols in (("costura_fondo", fondo, fondo[h - 1] & fondo[h]), ("costura_figura", sigue, sigue[h - 1] & sigue[h])):
            saltos = [np.abs(img[y] - img[y - 1])[sel[y] & sel[y - 1]].mean() for y in range(max(1, h - 30), min(H, h + 30)) if (sel[y] & sel[y - 1]).sum() > 3 and y != h]
            if cols.sum() > 3 and saltos:
                salto = float(np.median(np.abs(img[h] - img[h - 1])[cols].mean(-1)))
                normal = float(np.median([np.median(x) for x in saltos]))
                out[nombre] = {"ok": salto <= max(1.8 * normal, normal + 6.0), "salto": round(salto, 2), "normal": round(normal, 2)}
    piel = [c for c in capas if c["nombre"] in ("manos", "mano", "piernas")]
    if piel:
        m = np.any([c["mask"] for c in piel], axis=0)
        a_ = _oklab(np.median(imagen[m], axis=0))
        b_ = _oklab(np.array(atuendo["piel"]))
        d = float(np.hypot(a_[1] - b_[1], a_[2] - b_[2]))
        out["piel"] = {"ok": d <= 0.03, "diferencia_de_tono": round(d, 4)}
    pie = figura_inf & np.isin(np.arange(H), range(int(prop["piso_y"]) - 1, int(prop["piso_y"]) + 3))[:, None]
    bajo = np.nonzero(figura_inf.any(1))[0]
    out["apoyo"] = {"ok": bool(len(bajo) and abs(int(bajo.max()) - prop["piso_y"]) <= 3), "piso": prop["piso_y"],
                    "pie_mas_bajo": int(bajo.max()) if len(bajo) else None, "pixeles_en_el_piso": int(pie.sum())}
    altura = prop["piso_y"] - (prop["ojo_y"] - 1.1 * prop["px_por_dm"] * prop["cabeza_relativa"])
    cabeza = 2.11 * prop["px_por_dm"] * prop["cabeza_relativa"]
    cabezas = altura / max(cabeza, 1e-6)
    out["proporciones"] = {"ok": 3.5 <= cabezas <= 8.6, "alto_en_cabezas": round(float(cabezas), 2)}
    return {"ok": all(v.get("ok", True) for v in out.values()), "controles": out}


def guardar(res: dict, carpeta) -> dict:
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    Image.fromarray(res["imagen"]).save(carpeta / "cuerpo_completo.png")
    if res.get("cuaderno") is not None:
        write_json(carpeta / "cuaderno_cuerpo.json", res["cuaderno"].a_dict(), indent=None)
    if res.get("figura") is not None:
        Image.fromarray(res["figura"].astype(np.uint8) * 255).save(carpeta / "figura.png")
    info = {"recorte": res["recorte"], "proporciones": res["proporciones"], "atuendo": res["atuendo"], "ventana": res["ventana"], "controles": res["controles"],
            "capas": [{"nombre": c["nombre"], "pixeles": int(c["mask"].sum())} for c in res["capas"]],
            "aviso": "todo lo que está fuera de la ventana original es INFERIDO: podés cambiarlo (--cambiar abajo=falda, calzado=zapatos…)"}
    write_json(carpeta / "inferencia.json", info)
    return info
