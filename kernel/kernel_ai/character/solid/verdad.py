"""Verdad de cuerpo: una malla humana REAL (con licencia CC0) como referencia para medir el 3D por capas con una vista que `capas.construir` NO usó.

El problema: de un dibujo se ve UNA vista (de frente). Cuánto grosor tiene el cuerpo de costado no se puede comprobar contra el dibujo, y sin eso «más parecido a un cuerpo real» es una opinión.
Acá la prueba se arma al revés: se parte de un cuerpo cuya forma de costado se conoce (la malla base de MakeHuman, adulto joven, razas mezcladas en partes iguales: hombre y mujer de peso medio y las
cuatro variantes de peso mínimo y máximo, que cambian cintura y cadera ±10–14 %),
se saca SOLO su silueta de frente con las partes etiquetadas (cabeza, torso, brazos, manos, piernas, pies: lo que `seer` le da a `capas.construir` de un dibujo), se construye el 3D como si fuera un
personaje cualquiera, y se compara la silueta de ese 3D a 30°, 45°, 60° y 90° con la silueta REAL de la malla a esos mismos ángulos (IoU). Además, el grosor por fila y las secciones medidas
(profundidad y ancho ÷ estatura por parte del cuerpo) salen de la malla, no de una tabla de memoria.

* **Licencia:** los datos son los «assets» de MakeHuman (malla base y targets): CC0 1.0 (`LICENSE.md` §C y `LICENSE.ASSETS.md` del repositorio `makehumancommunity/makehuman`, revisado en a8bc2d5). El código de
  MakeHuman es AGPL y no se usa ni se copia: `regenerar` lee solo los archivos de datos. Se guarda lo mínimo (vértices, triángulos de la piel y la parte de cada vértice): `tests/fixtures/cuerpo_cc0/`.
* **Límites que hay que decir:** es UNA malla media (no un individuo medido: no hay variación entre personas, ni caricatura, ni dibujos estilizados con cabeza grande); está en A-pose (los brazos salen 38° de la
  vertical y un poco hacia adelante), así que la postura de los brazos FUERA del plano no se ve de frente y se mide aparte («sin brazos»); la partición en partes sale del hueso de mayor peso (bordes irregulares).
  Un IoU alto acá es necesario, no suficiente: no dice nada de textura, ropa ni pose.
* El alineado: el 3D por capas gira alrededor de un eje que pasa por el medio de su torso; la malla real, también (se le centra el torso en z = 0). Se informa el IoU con esa convención (traslación 0) y el de la
  mejor traslación horizontal (±12 % de la estatura): si difieren mucho, el cuerpo entero quedó corrido y no es un problema de forma.
Solo NumPy/SciPy/Pillow (como la app de Android)."""
from __future__ import annotations

import dataclasses
import json
from pathlib import Path

import numpy as np

PARTES = ("head", "torso", "arm_l", "arm_r", "hand_l", "hand_r", "leg_l", "leg_r", "foot_l", "foot_r")
CUERPOS = ("hombre", "mujer", "hombre_flaco", "hombre_robusto", "mujer_flaca", "mujer_robusta")      # peso mínimo / máximo de MakeHuman (músculo medio)
_BRAZOS = ("arm_l", "arm_r", "hand_l", "hand_r")
RUTA_DATOS = Path(__file__).resolve().parents[3] / "tests" / "fixtures" / "cuerpo_cc0" / "humano_cc0.npz"
FUENTE = {"repositorio": "https://github.com/makehumancommunity/makehuman", "commit": "a8bc2d5", "licencia_de_los_datos": "CC0 1.0 (LICENSE.md §C, LICENSE.ASSETS.md)",
          "archivos": ["makehuman/data/3dobjs/base.obj", "makehuman/data/targets/macrodetails/{african,asian,caucasian}-{female,male}-young.target", "makehuman/data/rigs/default_weights.mhw"],
          "construccion": "base + Σ_razas (1/3) · peso_género · target(raza, género, young) [+ peso_género · target universal de peso mínimo/máximo, músculo medio]; unidades: 1 = 1 dm; vértices en float16"}
# paleta solo para que el `Seen` tenga colores distintos por parte (las siluetas no dependen de ellos)
_PALETA = ["#c86464", "#6482c8", "#64c878", "#c8c864", "#c88c64", "#a064c8", "#64c8c8", "#c864a0", "#808080", "#dcdcdc"]
# alturas (fracción de la estatura desde el piso) donde se compara el grosor de costado
ESTACIONES = {"pie": 0.02, "pantorrilla": 0.20, "rodilla": 0.28, "muslo": 0.42, "cadera": 0.52, "cintura": 0.63, "pecho": 0.73, "cabeza": 0.93}


# --------------------------------------------------------------------------------------------------------------------------------- datos
def cargar(nombre: str = "hombre", ruta=None) -> dict:
    """{'V': (N,3) float64 en dm, 'T': (M,3) int32, 'lab': (N,) int8 índice en PARTES, 'nombre'}. `nombre` en `CUERPOS`. Lee el .npz compacto (`regenerar` lo arma desde MakeHuman)."""
    ruta = Path(ruta) if ruta else RUTA_DATOS
    if not ruta.exists():
        raise FileNotFoundError(f"no está {ruta}: es un dato de pruebas (tests/fixtures/cuerpo_cc0); se arma con `verdad.regenerar(<carpeta makehuman>)`")
    if nombre not in CUERPOS:
        raise ValueError(f"cuerpo: uno de {', '.join(CUERPOS)}")
    with np.load(ruta) as z:
        V, lab, T = z["V_" + nombre].astype(np.float64), z["lab"].astype(np.int8), z["T"].astype(np.int32)
    tz = V[lab == PARTES.index("torso"), 2]
    V[:, 2] -= (tz.max() + tz.min()) / 2.0               # el eje de giro pasa por el medio del torso (como el del 3D por capas: su torso está centrado en z = 0)
    return {"V": V, "T": T, "lab": lab, "nombre": nombre}


def _leer_obj(ruta):
    v, grupos, g = [], {}, None
    with open(ruta, encoding="utf-8") as f:
        for ln in f:
            if ln.startswith("v "):
                v.append([float(t) for t in ln.split()[1:4]])
            elif ln.startswith("g "):
                g = ln.split()[1]
                grupos.setdefault(g, [])
            elif ln.startswith("f ") and g is not None:
                idx = [int(t.split("/")[0]) - 1 for t in ln.split()[1:]]
                for k in range(1, len(idx) - 1):
                    grupos[g].append((idx[0], idx[k], idx[k + 1]))
    return np.array(v, np.float64), {k: np.array(t, np.int32) for k, t in grupos.items() if t}


def _leer_target(ruta):
    off = {}
    with open(ruta, encoding="utf-8") as f:
        for ln in f:
            if ln.strip() and not ln.startswith("#"):
                p = ln.split()
                off[int(p[0])] = (float(p[1]), float(p[2]), float(p[3]))
    return off


def _parte_de_hueso(h: str) -> str:
    """Hueso de MakeHuman -> parte de `seer`. El «.R» del personaje (su derecha) queda del lado IZQUIERDO de la imagen de frente: `seer` llama «_l» al lado izquierdo de la imagen."""
    lado = "l" if h.endswith(".R") else ("r" if h.endswith(".L") else "")
    b = h.split(".")[0]
    if b.startswith(("upperarm", "lowerarm")):
        return "arm_" + lado
    if b.startswith(("wrist", "metacarpal", "finger")):
        return "hand_" + lado
    if b.startswith(("upperleg", "lowerleg")):
        return "leg_" + lado
    if b.startswith(("foot", "toe")):
        return "foot_" + lado
    if b in ("head", "jaw", "neck02", "neck03") or b.startswith(("eye", "levator", "oculi", "orbicularis", "oris", "risorius", "temporalis", "special", "tongue")):
        return "head"
    return "torso"                       # columna, pelvis, clavícula, hombro, pecho, neck01, raíz


def regenerar(makehuman, destino=None) -> dict:
    """Arma el .npz compacto desde un checkout de MakeHuman (`<makehuman>/makehuman/data/...`). Devuelve un resumen (estaturas, vértices)."""
    datos = Path(makehuman) / "makehuman" / "data"
    V0, grupos = _leer_obj(datos / "3dobjs" / "base.obj")
    T0 = grupos["body"]
    usados = np.unique(T0)
    remap = np.full(len(V0), -1, np.int64)
    remap[usados] = np.arange(len(usados))
    T = remap[T0].astype(np.int32)
    with open(datos / "rigs" / "default_weights.mhw", encoding="utf-8") as f:
        peso = json.load(f)["weights"]
    mejor = np.zeros(len(V0))
    nombre = np.array(["torso"] * len(V0), dtype=object)
    for h, lst in peso.items():
        p = _parte_de_hueso(h)
        for i, w in lst:
            if i < len(V0) and w > mejor[i]:
                mejor[i], nombre[i] = w, p
    lab = np.array([PARTES.index(n) for n in nombre[usados]], np.int8)
    out = {"T": T, "lab": lab}
    resumen = {}
    razas = ("african", "asian", "caucasian")
    for nom in CUERPOS:
        g = 1.0 if nom.startswith("hombre") else 0.0
        peso = "minweight" if nom.endswith(("flaco", "flaca")) else ("maxweight" if nom.endswith(("robusto", "robusta")) else None)
        V = V0.copy()
        for r in razas:
            for gn, w in (("female", 1.0 - g), ("male", g)):
                if w > 0:
                    for i, d in _leer_target(datos / "targets" / "macrodetails" / f"{r}-{gn}-young.target").items():
                        V[i] += (w / len(razas)) * np.array(d)
        if peso:                                 # el target «universal» de peso medio está vacío: solo los extremos mueven vértices
            for gn, w in (("female", 1.0 - g), ("male", g)):
                if w > 0:
                    for i, d in _leer_target(datos / "targets" / "macrodetails" / f"universal-{gn}-young-averagemuscle-{peso}.target").items():
                        V[i] += w * np.array(d)
        Vu = V[usados].astype(np.float16)
        out["V_" + nom] = Vu
        resumen[nom] = {"vertices": int(len(usados)), "estatura_dm": round(float(Vu[:, 1].astype(np.float64).max() - Vu[:, 1].astype(np.float64).min()), 3)}
    destino = Path(destino) if destino else RUTA_DATOS
    destino.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(destino, **out)
    resumen["bytes"] = destino.stat().st_size
    return resumen


# --------------------------------------------------------------------------------------------------------------------------------- vistas
def _girar_y(V, grados):
    a = np.radians(grados)
    c, s = np.cos(a), np.sin(a)
    return V @ np.array([[c, 0, s], [0, 1, 0], [-s, 0, c]]).T


def vista(malla: dict, grados: float = 0.0, *, alto_px: int = 283, margen: int = 6, escala=None, origen=None, ancho_px=None, ss: int = 4, sin=()):
    """Cámara ortográfica a `grados` alrededor del eje vertical (0 = de frente; a 90 el cuerpo mira a la DERECHA de la imagen, como `mesh3d.view_matrix`). Gana el triángulo más cercano.
    `sin`: nombres de parte que NO se dibujan (el cuerpo real sin brazos: lo que tapan queda a la vista).
    -> (máscara bool H×W, partes int8 H×W con -1 afuera, info con la escala y el origen para repetir otra vista a la misma escala)."""
    from PIL import Image, ImageDraw
    V, T, lab = malla["V"], malla["T"], malla["lab"]
    W3 = _girar_y(V, grados)
    if escala is None:
        escala = (alto_px - 2 * margen) / float(V[:, 1].max() - V[:, 1].min())
    if origen is None:
        origen = (float(W3[:, 0].mean()), float(V[:, 1].max()))
    if ancho_px is None:
        ancho_px = int(np.ceil((W3[:, 0].max() - W3[:, 0].min()) * escala)) + 2 * margen + 4
    H, Wd = alto_px * ss, int(ancho_px) * ss
    px = (W3[:, 0] - origen[0]) * escala * ss + Wd / 2.0
    py = (origen[1] - W3[:, 1]) * escala * ss + margen * ss
    l0, l1, l2 = lab[T[:, 0]], lab[T[:, 1]], lab[T[:, 2]]
    ptri = np.where(l0 == l1, l0, np.where(l0 == l2, l0, np.where(l1 == l2, l1, l0))).astype(np.int64)
    orden = np.argsort(W3[T, 2].mean(1), kind="stable")                  # lejos primero: gana el más cercano
    if sin:
        orden = orden[~np.isin(ptri[orden], [PARTES.index(n) for n in sin])]
    img = Image.new("L", (Wd, H), 255)
    d = ImageDraw.Draw(img)
    for k in orden:
        a, b, c = T[k]
        d.polygon([(px[a], py[a]), (px[b], py[b]), (px[c], py[c])], fill=int(ptri[k]))
    a = np.asarray(img)
    parts = a.reshape(alto_px, ss, int(ancho_px), ss)[:, 0, :, 0].astype(np.int16)
    mask = (a != 255).reshape(alto_px, ss, int(ancho_px), ss).mean((1, 3)) >= 0.5
    parts = np.where(mask & (parts != 255), parts, -1).astype(np.int8)
    return mask, parts, {"escala_px_por_dm": float(escala), "origen": [float(origen[0]), float(origen[1])], "ancho_px": int(ancho_px), "alto_px": int(alto_px), "margen": int(margen)}


def seen_de_frente(mask: np.ndarray, parts: np.ndarray):
    """Un `seer.Seen` de una sola capa «personaje» con la silueta y las partes de la vista de frente (lo que `capas.construir` recibe de un dibujo)."""
    from ..replica import seer
    H, W = mask.shape
    idx = np.where(mask, parts.astype(np.int16), -1).astype(np.int16)
    layer = seer.LayerSeen(name="personaje", z=1, cell=1, offset=(0, 0), gx0=0, gy0=0, idx=idx, kind="pixel")
    ys, xs = np.nonzero(mask)
    return seer.Seen(size=(W, H), palette=list(_PALETA), layers=[layer], char_mask=mask.copy(), char_bbox=(int(xs.min()), int(ys.min()), int(xs.max()), int(ys.max())),
                     parts=np.where(mask, parts, -1).astype(np.int8), part_names=list(PARTES), bg_hex="#ffffff", grid={"personaje": {"cell": 1, "offset": [0, 0], "source": "modelo"}})


# --------------------------------------------------------------------------------------------------------------------------------- medidas
def iou_con_traslacion(real: np.ndarray, pred: np.ndarray, maximo: int) -> tuple:
    """IoU de dos máscaras del mismo tamaño con `pred` trasladada en horizontal. -> (iou con traslación 0, mejor iou, traslación que lo logra)."""
    uni = {}
    for dx in range(-maximo, maximo + 1):
        r = np.zeros_like(pred)
        if dx >= 0:
            r[:, dx:] = pred[:, :pred.shape[1] - dx]
        else:
            r[:, :dx] = pred[:, -dx:]
        uni[dx] = float((real & r).sum() / max(1, (real | r).sum()))
    mejor = max(uni, key=uni.get)
    return uni[0], uni[mejor], mejor


def trasladar(mask: np.ndarray, dx: int) -> np.ndarray:
    r = np.zeros_like(mask)
    if dx >= 0:
        r[:, dx:] = mask[:, :mask.shape[1] - dx]
    else:
        r[:, :dx] = mask[:, -dx:]
    return r


def grosor_por_fila(mask: np.ndarray) -> np.ndarray:
    """Ancho horizontal (en px) de la silueta en cada fila."""
    out = np.zeros(mask.shape[0])
    for y in range(mask.shape[0]):
        xs = np.nonzero(mask[y])[0]
        out[y] = (xs.max() - xs.min() + 1) if len(xs) else 0.0
    return out


def comparar_grosor(real: np.ndarray, pred: np.ndarray, *, margen: int, estatura_px: float, banda: float = 0.012) -> dict:
    """Grosor de costado (fracción de la estatura) del cuerpo real y del 3D en las `ESTACIONES`, promediado en ±`banda` de estatura. -> {estación: {real, modelo, modelo_sobre_real}}"""
    gr, gm = grosor_por_fila(real), grosor_por_fila(pred)
    alto = real.shape[0]
    out = {}
    for nom, h in ESTACIONES.items():
        y = margen + (1.0 - h) * estatura_px
        a, b = int(round(y - banda * estatura_px)), int(round(y + banda * estatura_px)) + 1
        a, b = max(0, a), min(alto, b)
        r, m = float(gr[a:b].mean()) / estatura_px, float(gm[a:b].mean()) / estatura_px
        out[nom] = {"real": round(r, 4), "modelo": round(m, 4), "modelo_sobre_real": round(m / r, 3) if r > 0 else None}
    return out


def grosor_por_altura(real: np.ndarray, pred: np.ndarray, *, margen: int, estatura_px: float, tramos: int = 40) -> list:
    """Grosor de costado (fracción de la estatura) del cuerpo real y del 3D por tramos de altura, de la coronilla (altura 1,0) al piso (0,0): [{altura, real, modelo, modelo_sobre_real}]. Es la versión fina de
    `comparar_grosor`: dice DÓNDE se separa el 3D del cuerpo real."""
    gr, gm = grosor_por_fila(real), grosor_por_fila(pred)
    out = []
    for k in range(tramos):
        h1, h0 = 1.0 - k / tramos, 1.0 - (k + 1) / tramos
        a = max(0, int(round(margen + (1.0 - h1) * estatura_px)))
        b = min(len(gr), max(a + 1, int(round(margen + (1.0 - h0) * estatura_px))))
        r, m = float(gr[a:b].mean()) / estatura_px, float(gm[a:b].mean()) / estatura_px
        out.append({"altura": round((h0 + h1) / 2.0, 3), "real": round(r, 4), "modelo": round(m, 4), "modelo_sobre_real": round(m / r, 3) if r > 0 else None})
    return out


def _sin_brazos(modelo):
    return dataclasses.replace(modelo, parts=[p for p in modelo.parts if not p.name.startswith(("upperarm", "forearm"))])


def inflado(seen):
    """La LÍNEA DE BASE: el 3D por capas con el cuerpo «inflado» de la silueta. Es `capas.construir(seen, perfil="inflado")` si esa opción existe y `capas.construir(seen)` si no, así la línea de base sigue
    siendo esta aunque el valor por defecto de `construir` cambie."""
    import inspect
    from . import capas
    if "perfil" in inspect.signature(capas.construir).parameters:
        return capas.construir(seen, perfil="inflado")
    return capas.construir(seen)


def aplanar(modelo):
    """Control negativo: el MISMO modelo sin grosor (las dos caras de cada pieza en el plano medio). De frente se ve igual; de costado tiene que desaparecer."""
    partes = []
    for p in modelo.parts:
        v = p.verts.copy()
        n = len(v) // 2
        medio = (v[:n, 2] + v[n:, 2]) / 2.0
        v[:n, 2] = medio
        v[n:, 2] = medio
        partes.append(dataclasses.replace(p, verts=v))
    return dataclasses.replace(modelo, parts=partes)


def cabezona(malla: dict, k: float) -> dict:
    """La misma malla con la cabeza (y el cuello alto) agrandada `k` veces en 3D alrededor de su base: un cuerpo de dibujo (cabeza grande, tronco corto) del que SÍ se conoce la forma de costado."""
    V = malla["V"].copy()
    cab = malla["lab"] == PARTES.index("head")
    base = np.array([V[cab, 0].mean(), V[cab, 1].min(), (V[cab, 2].max() + V[cab, 2].min()) / 2.0])
    V[cab] = base + (V[cab] - base) * k
    return {**malla, "V": V}


def evaluar(construir=None, *, cuerpo: str = "hombre", alto_px: int = 283, yaws=(30, 45, 60, 90), margen: int = 6, ruta=None, devolver_imagenes: bool = False, deformar=None, por_altura: bool = False) -> dict:
    """Silueta de FRENTE de la malla -> 3D por capas -> IoU contra la silueta real a otros ángulos.
    `construir(seen) -> (Model, ex)` (por defecto `capas.construir` tal como esté; la línea de base fija es `inflado`; un perfil distinto se pasa como `lambda s: capas.construir(s, perfil=...)`). `deformar(malla) -> malla`: cambia el cuerpo de referencia
    antes de medir (p. ej. `lambda m: cabezona(m, 1.8)`). `por_altura=True` suma `grosor_por_altura` (40 tramos de altura, sin brazos, a `max(yaws)`).
    -> {'vistas': {yaw: {'iou_mejor_traslacion', 'iou_traslacion_0', 'dx_px', 'razon_de_area', 'sin_brazos': {...}}}, 'grosor_de_costado': {...}, 'controles': {...}}"""
    from .. import mesh3d
    from . import capas
    malla = cargar(cuerpo, ruta)
    if deformar is not None:
        malla = deformar(malla)
    mask, parts, info = vista(malla, 0.0, alto_px=alto_px, margen=margen)
    modelo, ex = (construir or capas.construir)(seen_de_frente(mask, parts))
    estatura_px = float(alto_px - 2 * margen)
    ancho = int(alto_px * 0.9)
    off = ((ancho - mask.shape[1]) / 2.0, 0.0)
    pmax = int(0.12 * estatura_px)

    def render(m, yaw):
        T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
        _, al = mesh3d.render(m, T0, size=(ancho, alto_px), offset=off, yaw=float(yaw), mode="3d2d", supersample=2)
        return al > 0.5

    sb = _sin_brazos(modelo)
    plano = aplanar(modelo)
    res = {"cuerpo": cuerpo, "alto_px": alto_px, "estatura_px": estatura_px, "vistas": {}, "controles": {}}
    imgs = {}
    for yaw in (0,) + tuple(yaws):
        real = vista(malla, float(yaw), alto_px=alto_px, margen=margen, escala=info["escala_px_por_dm"], origen=tuple(info["origen"]), ancho_px=ancho)[0]
        pred = render(modelo, yaw)
        i0, ib, dx = iou_con_traslacion(real, pred, pmax)
        real_sb, pred_sb = vista(malla, float(yaw), alto_px=alto_px, margen=margen, escala=info["escala_px_por_dm"], origen=tuple(info["origen"]), ancho_px=ancho, sin=_BRAZOS)[0], render(sb, yaw)
        j0, jb, jdx = iou_con_traslacion(real_sb, pred_sb, pmax)
        res["vistas"][int(yaw)] = {"iou_mejor_traslacion": round(ib, 4), "iou_traslacion_0": round(i0, 4), "dx_px": int(dx), "razon_de_area": round(float(pred.sum() / max(1, real.sum())), 3),
                                   "sin_brazos": {"iou_mejor_traslacion": round(jb, 4), "iou_traslacion_0": round(j0, 4), "dx_px": int(jdx)}}
        if yaw == max(yaws):
            res["grosor_de_costado"] = comparar_grosor(real_sb, trasladar(pred_sb, jdx), margen=margen, estatura_px=estatura_px)
            if por_altura:
                res["grosor_por_altura"] = grosor_por_altura(real_sb, trasladar(pred_sb, jdx), margen=margen, estatura_px=estatura_px)
            p_plano = render(plano, yaw)
            res["controles"]["plano_sin_grosor"] = {"yaw": int(yaw), "iou_mejor_traslacion": round(iou_con_traslacion(real, p_plano, pmax)[1], 4)}
            res["controles"]["otro_angulo"] = {"comparado_con_yaw": 0, "iou_mejor_traslacion": round(iou_con_traslacion(vista(malla, 0.0, alto_px=alto_px, margen=margen, escala=info["escala_px_por_dm"],
                                                                                                                                origen=tuple(info["origen"]), ancho_px=ancho)[0], pred, pmax)[1], 4)}
        if devolver_imagenes:
            imgs[int(yaw)] = {"real": real, "modelo": pred, "dx": dx}                  # sin trasladar: es la convención de las cifras (iou_traslacion_0)
    if devolver_imagenes:
        res["_imagenes"] = imgs
    return res


def _superponer(real: np.ndarray, pred: np.ndarray) -> np.ndarray:
    ov = np.full(real.shape + (3,), 255, np.uint8)
    ov[real & pred] = (120, 200, 120)
    ov[real & ~pred] = (60, 90, 220)
    ov[~real & pred] = (230, 70, 60)
    return np.pad(ov, ((18, 0), (0, 6), (0, 0)), constant_values=255)


def hoja_comparada(columnas, destino) -> Path:
    """PNG ×2 con una columna por `(título, real, modelo)` (máscaras del mismo tamaño): verde = coinciden, azul = solo en el cuerpo real (al 3D le falta), rojo = solo en el 3D (sobra)."""
    from PIL import Image, ImageDraw
    cols = [_superponer(r, m) for _, r, m in columnas]
    sheet = Image.fromarray(np.concatenate(cols, 1))
    sheet = sheet.resize((sheet.width * 2, sheet.height * 2), Image.NEAREST)
    d = ImageDraw.Draw(sheet)
    x = 0
    for (tit, _, _), c in zip(columnas, cols):
        d.text((x + 6, 4), tit, fill=(0, 0, 0))
        x += c.shape[1] * 2
    destino = Path(destino)
    destino.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destino)
    return destino


def hoja(imagenes: dict, destino, *, titulo: str = "") -> Path:
    """PNG con una columna por ángulo (de `evaluar(..., devolver_imagenes=True)["_imagenes"]`): verde = coinciden, azul = solo en el cuerpo real, rojo = solo en el 3D. ×2."""
    ys = sorted(imagenes)
    return hoja_comparada([(f"{y}°" + (f"  {titulo}" if y == ys[0] else ""), imagenes[y]["real"], imagenes[y]["modelo"]) for y in ys], destino)


def secciones(malla: dict) -> dict:
    """Ancho y profundidad ÷ estatura por altura, medidos en 3D sobre la malla (no en una silueta): cabeza, torso y pierna por cortes horizontales; brazo por cortes perpendiculares a su eje
    (en A-pose el brazo no es vertical). -> {'estatura_dm', parte: [{altura, ancho, prof, prof_sobre_ancho, z_centro}]}"""
    V, lab = malla["V"], malla["lab"]
    ymin, ymax = float(V[:, 1].min()), float(V[:, 1].max())
    est = ymax - ymin
    out = {"estatura_dm": round(est, 3)}

    def ext(P, a):
        return float(P[:, a].max() - P[:, a].min())

    for nombre in ("head", "torso", "leg_l", "foot_l"):
        P = V[lab == PARTES.index(nombre)]
        lo, hi = float(P[:, 1].min()), float(P[:, 1].max())
        filas, n = [], 14
        for k in range(n):
            a, b = lo + (hi - lo) * k / n, lo + (hi - lo) * (k + 1) / n
            q = P[(P[:, 1] >= a) & ((P[:, 1] < b) | (k == n - 1))]
            if len(q) < 6:
                continue
            w, d = ext(q, 0), ext(q, 2)
            filas.append({"altura": round(((a + b) / 2 - ymin) / est, 3), "ancho": round(w / est, 4), "prof": round(d / est, 4), "prof_sobre_ancho": round(d / max(w, 1e-9), 3),
                          "z_centro": round(float(q[:, 2].max() + q[:, 2].min()) / 2 / est, 4)})
        out[nombre] = filas
    P = V[lab == PARTES.index("arm_l")]
    top, bot = P[P[:, 1] > np.percentile(P[:, 1], 92)].mean(0), P[P[:, 1] < np.percentile(P[:, 1], 8)].mean(0)
    eje = (bot - top)[:2]
    largo = float(np.linalg.norm(eje))
    eje = eje / largo
    nrm = np.array([-eje[1], eje[0]])
    t = (P[:, :2] - top[:2]) @ eje / largo
    filas = []
    for k in range(10):
        q = P[(t >= k / 10) & (t < (k + 1) / 10)]
        if len(q) < 6:
            continue
        w = float((q[:, :2] @ nrm).max() - (q[:, :2] @ nrm).min())
        d = ext(q, 2)
        filas.append({"t": round((k + 0.5) / 10, 2), "ancho": round(w / est, 4), "prof": round(d / est, 4), "prof_sobre_ancho": round(d / max(w, 1e-9), 3)})
    out["arm_l"] = {"angulo_con_la_vertical_grados": round(float(np.degrees(np.arctan2(abs(eje[0]), -eje[1]))), 1), "largo_sobre_estatura": round(largo / est, 4), "cortes": filas}
    return out


# --------------------------------------------------------------------------------------------------------------------------------- perfil de grosor medido (propuesta con evidencia)
_PIEZAS_DE_CUERPO = ("head", "torso", "thigh", "shin")
_CONTENEDORES = 60
_NU = 24


def perfil_absoluto(nombres=("hombre", "mujer"), *, ruta=None) -> dict:
    """VARIANTE (no se propone): dónde está la cara de ADELANTE y la de ATRÁS del cuerpo sin brazos a cada altura (60 contenedores, fracción de la estatura desde el piso, z ÷ estatura, medio del torso en 0).
    Promedia los cuerpos de `nombres`. Sirve para cuerpos con proporciones de persona; un dibujo de cabeza grande tendría la cabeza fina."""
    suma_min, suma_max, cuenta = np.zeros(_CONTENEDORES), np.zeros(_CONTENEDORES), np.zeros(_CONTENEDORES)
    for nom in nombres:
        m = cargar(nom, ruta)
        V, lab = m["V"], m["lab"]
        est = V[:, 1].max() - V[:, 1].min()
        P = V[~np.isin(lab, [PARTES.index(n) for n in _BRAZOS])]
        k = np.clip(((P[:, 1] - V[:, 1].min()) / est * _CONTENEDORES).astype(int), 0, _CONTENEDORES - 1)
        for b in range(_CONTENEDORES):
            q = P[k == b, 2]
            if len(q):
                suma_min[b] += q.min() / est
                suma_max[b] += q.max() / est
                cuenta[b] += 1
    ok = cuenta > 0
    x = np.arange(_CONTENEDORES)
    return {"tipo": "absoluto", "cuerpos": list(nombres), "zmin": [round(float(v), 5) for v in np.interp(x, x[ok], suma_min[ok] / cuenta[ok])],
            "zmax": [round(float(v), 5) for v in np.interp(x, x[ok], suma_max[ok] / cuenta[ok])]}


def perfil_relativo(nombres=("hombre", "mujer"), *, construir=None, ruta=None) -> dict:
    """PROPUESTA: el grosor de costado de cada pieza del CUERPO (cabeza, torso, muslo, pantorrilla con el pie) a lo largo de la pieza (24 tramos, u = 0 arriba, 1 abajo) en ANCHOS LOCALES de la propia
    pieza: profundidad ÷ ancho y centro (adelante +) ÷ ancho. Como depende del ancho que ya se ve de frente y de la posición dentro de la pieza (no de la estatura), vale también para proporciones de
    dibujo (cabeza grande, tronco corto).
    Se mide SOBRE LA HUELLA de cada pieza: para cada cuerpo de `nombres` se arma el 3D con `construir` (por defecto `inflado`) desde su silueta de frente y, por cada tramo de cada pieza, se toma el
    z de los vértices de la malla real (sin brazos) que caen dentro de la huella de la pieza de frente. Así el perfil describe lo que la pieza tiene que cubrir, no una etiqueta de la malla (medido en un
    primer intento por etiquetas de hueso: el muslo, que en `capas` arranca en la cadera, salía 1,22 veces más grueso en la cadera y la pantorrilla 1,37 en un cuerpo robusto; por huella quedan todas las
    estaciones a ±10 %). Si cambia el reparto de piezas de `construir`, se vuelve a medir con el nuevo."""
    from scipy import ndimage as ndi
    construir = construir or inflado
    acc = {h: {"dp": np.zeros(_NU), "c": np.zeros(_NU), "n": np.zeros(_NU)} for h in _PIEZAS_DE_CUERPO}
    for nom in nombres:
        malla = cargar(nom, ruta)
        mask, parts, info = vista(malla, 0.0)
        modelo, _ = construir(seen_de_frente(mask, parts))
        esc, (ox, oy) = info["escala_px_por_dm"], info["origen"]
        V, lab = malla["V"], malla["lab"]
        sin_brazos = ~np.isin(lab, [PARTES.index(n) for n in _BRAZOS])
        xm, ym, zm = (V[:, 0] - ox) * esc + info["ancho_px"] / 2.0, (oy - V[:, 1]) * esc + info["margen"], V[:, 2] * esc      # la malla en los píxeles del modelo
        fv = np.floor(ym).astype(int)
        for p in modelo.parts:
            if not p.name.startswith(_PIEZAS_DE_CUERPO):
                continue
            hueso = "head" if p.name == "head" else ("torso" if p.name == "torso" else p.name.split("_")[0])
            v, n, fila, _ = _filas(p)
            filas = np.unique(fila)
            xmin = {r: float(v[:n, 0][fila == r].min()) for r in filas}
            xmax = {r: float(v[:n, 0][fila == r].max()) for r in filas}
            tramo = {r: min(_NU - 1, int((r - filas.min()) / max(1, filas.max() - filas.min()) * _NU)) for r in filas}
            cand = np.nonzero(sin_brazos & np.isin(fv, filas))[0]
            cand = cand[[xmin[fv[i]] - 0.5 <= xm[i] <= xmax[fv[i]] + 0.5 for i in cand]]
            tb = np.array([tramo[fv[i]] for i in cand], dtype=int)
            for b in range(_NU):
                sel = cand[tb == b]
                filas_b = [r for r in filas if tramo[r] == b]
                if len(sel) < 4 or not filas_b:
                    continue
                w = float(np.mean([xmax[r] - xmin[r] for r in filas_b]))
                if w < 2.0:
                    continue
                zmin, zmax = float(zm[sel].min()), float(zm[sel].max())
                acc[hueso]["dp"][b] += (zmax - zmin) / w
                acc[hueso]["c"][b] += (zmax + zmin) / 2.0 / w
                acc[hueso]["n"][b] += 1
    x = np.arange(_NU)
    out = {"tipo": "relativo", "cuerpos": list(nombres), "tramos": _NU}
    for h, a in acc.items():
        ok = a["n"] > 0
        # un tramo tiene pocos vértices: el extremo de z de un tramo es ruidoso. Se suaviza a lo largo de la pieza (σ = 1 tramo, bordes reflejados) para que no salgan picos de una fila.
        out[h] = {"profundidad_sobre_ancho": [round(float(v), 4) for v in ndi.gaussian_filter1d(np.interp(x, x[ok], a["dp"][ok] / a["n"][ok]), 1.0, mode="nearest")],
                  "centro_sobre_ancho": [round(float(v), 4) for v in ndi.gaussian_filter1d(np.interp(x, x[ok], a["c"][ok] / a["n"][ok]), 1.0, mode="nearest")]}
    return out


def _suave(valores: dict, ancho: int = 5) -> dict:
    """Mediana móvil de un valor por fila (las filas de un hueso son consecutivas): saca los picos de una fila con una celda suelta."""
    ks = sorted(valores)
    a = np.array([valores[k] for k in ks], np.float64)
    r = ancho // 2
    out = np.array([np.median(a[max(0, i - r):i + r + 1]) for i in range(len(a))])
    return dict(zip(ks, out))


def _filas(p):
    v = p.verts
    n = len(v) // 2
    fila = np.floor(v[:n, 1]).astype(int)                          # los nodos de la rejilla están en centros de celda (k + 0,5): `round` los empareja de a dos según el redondeo par
    z0 = np.abs(v[:n, 2] - v[n:, 2]) / 2.0
    return v, n, fila, z0


# COTAS DE PLAUSIBILIDAD. El perfil se midió en cuerpos humanos, donde el ancho de una fila es un ancho humano. En un dibujo no: el «head» de la vaquera incluye el ala del sombrero y la melena, su «shin» incluye
# las botas y la sombra del piso. Con «profundidad = razón × ancho de la fila» esas piezas salían con 0,54 y 0,85 de la estatura de profundidad (una seta). Las cotas son relativas a la ALTURA DE LA PROPIA PIEZA
# (así un personaje de cabeza grande, cuya cabeza es alta, sigue pudiendo tenerla profunda) y valen 1,25 × el máximo que dieron los seis cuerpos reales con el perfil (head 0,76 · shin 0,57 · thigh 0,51 · torso 0,51);
# el desplazamiento adelante/atrás del centro de una pieza, 1,25 × el máximo medido (0,043 de la estatura) y redondeado.
COTAS = {"head": 0.95, "torso": 0.64, "thigh": 0.64, "shin": 0.72}
COTA_DESPLAZAMIENTO = 0.055


# ASPECTO HUMANO: ancho mediano de las filas ÷ altura de la pieza, medido en los seis cuerpos (head 0,40–0,45 · torso 0,33–0,42 · thigh 0,24–0,34 · shin 0,16–0,18) y abierto ×0,7 / ×1,3. Una pieza fuera de la franja
# no tiene proporciones de cuerpo humano (la vaquera: head 0,94, shin 0,44; el soldado: torso 0,79) y el perfil medido, que es un a priori de cuerpos humanos, NO se le aplica: queda el inflado de su silueta.
ASPECTO_HUMANO = {"head": (0.28, 0.585), "torso": (0.23, 0.55), "thigh": (0.17, 0.44), "shin": (0.11, 0.23)}


def aspecto(pieza) -> float:
    """Ancho mediano de las filas de una pieza ÷ su altura."""
    v, n, fila, _ = _filas(pieza)
    anchos = [max(float(np.ptp(v[:n, 0][fila == r])), 1.0) for r in np.unique(fila)]
    return float(np.median(anchos)) / max(float(np.ptp(v[:, 1])), 1e-6)


def piezas_humanas_de(pieza) -> bool:
    lo, hi = ASPECTO_HUMANO[_tipo_de_pieza(pieza.name)]
    return lo <= aspecto(pieza) <= hi


def piezas_humanas(modelo) -> dict:
    """{nombre de pieza del cuerpo: ¿su aspecto cae en la franja de los cuerpos reales?}"""
    out = {}
    for p in modelo.parts:
        if p.name.startswith(_PIEZAS_DE_CUERPO):
            lo, hi = ASPECTO_HUMANO[_tipo_de_pieza(p.name)]
            out[p.name] = lo <= aspecto(p) <= hi
    return out


def _tipo_de_pieza(nombre: str) -> str:
    return "head" if nombre == "head" else ("torso" if nombre == "torso" else nombre.split("_")[0])


def plausibilidad(modelo, omitir=()) -> dict:
    """Mira un `Model` (el cuerpo: head, torso, thigh_*, shin_*) contra las `COTAS`: profundidad ÷ altura de cada pieza y desplazamiento del centro ÷ estatura. -> {"piezas": {nombre: {...}}, "violaciones": [texto]}.
    No dice si el cuerpo se PARECE al real (eso lo dice `evaluar`): dice si alguna pieza salió con un grosor o una posición que ningún cuerpo humano medido tiene. Solo mira EXCESOS (no detecta una pieza aplanada).
    `omitir`: piezas que no son lo que dice su nombre (las «piernas» de un personaje con vestido, que `pintadas.huesos_tapados` bloquea): no se evalúan."""
    cuerpo = [p for p in modelo.parts if p.name.startswith(_PIEZAS_DE_CUERPO)]
    est = float(np.ptp(np.concatenate([p.verts[:, 1] for p in cuerpo])))
    piezas, malas = {}, []
    for p in cuerpo:
        if p.name in omitir:
            continue
        v = p.verts
        n = len(v) // 2
        prof = float(np.abs(v[:n, 2] - v[n:, 2]).max())
        desp = float(np.abs((v[:n, 2] + v[n:, 2]) / 2.0).max())
        alto = max(float(np.ptp(v[:, 1])), 1e-6)
        t = _tipo_de_pieza(p.name)
        r = {"profundidad_sobre_altura": round(prof / alto, 3), "cota": COTAS[t], "profundidad_sobre_estatura": round(prof / est, 3), "desplazamiento_sobre_estatura": round(desp / est, 3)}
        piezas[p.name] = r
        if r["profundidad_sobre_altura"] > COTAS[t]:
            malas.append(f"{p.name}: profundidad {r['profundidad_sobre_altura']:.2f} de su altura (cota {COTAS[t]:.2f})")
        if r["desplazamiento_sobre_estatura"] > COTA_DESPLAZAMIENTO:
            malas.append(f"{p.name}: centro corrido {r['desplazamiento_sobre_estatura']:.3f} de la estatura (cota {COTA_DESPLAZAMIENTO})")
    return {"piezas": piezas, "violaciones": malas}


def aplicar_perfil(modelo, perfil: dict, *, acotar: bool = True):
    """Devuelve el `Model` con las piezas del CUERPO (las que se llaman head, torso, thigh_*, shin_*) llevadas al perfil medido (`perfil_relativo` o `perfil_absoluto`): en cada fila la profundidad y la posición
    adelante/atrás salen del perfil y la forma de la sección (qué tan redonda es a lo ancho) sigue siendo la del inflado. Brazos y ropa no se tocan. `acotar=True` (lo normal) limita la profundidad y el desplazamiento de cada pieza a las `COTAS`
    (sin eso, en un dibujo con sombrero, melena o sombra de piso el perfil se desbarata: ver `plausibilidad`) y deja el inflado en las piezas que no tienen proporciones de cuerpo humano (`piezas_humanas`). En los seis cuerpos
    reales nada de eso pesa (mismo resultado); en un dibujo, la pieza que pasa la franja pero igual se excede se achica entera (sin recortarla fila por fila). OJO: la ropa se arma sobre el grosor del cuerpo, así que en un
    personaje vestido esto tiene que pasar ADENTRO de `capas.construir`, antes de las prendas; acá sirve para medir cuánto sube el IoU del cuerpo desnudo."""
    absoluto = perfil.get("tipo") == "absoluto"
    cuerpo = [p for p in modelo.parts if p.name.startswith(_PIEZAS_DE_CUERPO)]
    ys = np.concatenate([p.verts[:, 1] for p in cuerpo])
    suelo, est = float(ys.max()), float(ys.max() - ys.min())
    nuevas = []
    for p in modelo.parts:
        if not p.name.startswith(_PIEZAS_DE_CUERPO) or (acotar and not piezas_humanas_de(p)):
            nuevas.append(p)
            continue
        v, n, fila, z0 = _filas(p)
        v = v.copy()
        filas = np.unique(fila)
        maxfila = {r: max(float(z0[fila == r].max()), 1e-6) for r in filas}
        forma = z0 / np.array([maxfila[r] for r in fila])
        if absoluto:
            zmin, zmax = np.array(perfil["zmin"]), np.array(perfil["zmax"])
            k = np.clip((np.clip((suelo - v[:n, 1]) / est, 0, 0.9999) * len(zmin)).astype(int), 0, len(zmin) - 1)
            zn, zm = zmin[k] * est, zmax[k] * est
            c, mitad = (zn + zm) / 2.0, (zm - zn) / 2.0
        else:
            hueso = "head" if p.name == "head" else ("torso" if p.name == "torso" else p.name.split("_")[0])
            ancho = _suave({r: max(float(np.ptp(v[:n, 0][fila == r])), 1.0) for r in filas})
            w = np.array([ancho[r] for r in fila])
            u = (fila - filas.min()) / max(1, filas.max() - filas.min())
            nt = perfil["tramos"]
            pos = np.clip(u * nt - 0.5, 0, nt - 1)                        # interpolación lineal entre centros de tramo (sin escalones)
            c = np.interp(pos, np.arange(nt), perfil[hueso]["centro_sobre_ancho"]) * w
            mitad = np.interp(pos, np.arange(nt), perfil[hueso]["profundidad_sobre_ancho"]) * w / 2.0
        if acotar:                                                           # se ACHICA toda la pieza por igual (no se recorta fila por fila): así conserva el afinado de la coronilla y de la punta del pie en vez de volverse una caja
            tope = COTAS[_tipo_de_pieza(p.name)] * float(np.ptp(v[:, 1]))
            mitad = mitad * min(1.0, tope / max(2.0 * float(mitad.max()), 1e-9))
            c = c * min(1.0, COTA_DESPLAZAMIENTO * est / max(float(np.abs(c).max()), 1e-9))
        v[:n, 2] = c + mitad * forma
        v[n:, 2] = c - mitad * forma
        nuevas.append(dataclasses.replace(p, verts=v))
    return dataclasses.replace(modelo, parts=nuevas)


def con_perfil(perfil: dict, construir=None, *, acotar: bool = True):
    """`construir` (por defecto `inflado`) seguido de `aplicar_perfil`: para pasarlo a `evaluar`."""
    base = construir or inflado

    def f(seen):
        m, ex = base(seen)
        return aplicar_perfil(m, perfil, acotar=acotar), ex
    return f


def informe(construir=None, *, alto_px: int = 283, yaws=(30, 45, 60, 90), ruta=None, cuerpos=CUERPOS) -> dict:
    """Todas las mallas con todas las medidas; `construir` como en `evaluar`."""
    return {c: evaluar(construir, cuerpo=c, alto_px=alto_px, yaws=yaws, ruta=ruta) for c in cuerpos}


def medir_un_perfil(construir, *, etiqueta: str, cuerpos=CUERPOS, no_vistos=("hombre_flaco", "hombre_robusto", "mujer_flaca", "mujer_robusta"), dibujos: dict | None = None, cabezas=(1.8, 2.4), alto_px: int = 283) -> dict:
    """Todo lo que este arnés le mide a un `construir(seen) -> (Model, info)`, en un solo diccionario para pasárselo a otro chat o al PR: IoU de costado (90, 60, 45 y 30°) por cuerpo y su media en `no_vistos`; grosor de
    costado por estación y por altura (media de los no vistos y sus peores tramos); el control de cabeza grande (`cabezas`, sobre el hombre robusto); y, si se pasan `dibujos` ({nombre: Seen}), la guarda de plausibilidad y la
    franja humana sobre esos personajes con ESTE constructor. Es la medida de un 3D de cuerpo desnudo contra mallas humanas: no dice si el dibujo se parece a su costado real (no se conoce)."""
    inf = {c: evaluar(construir, cuerpo=c, por_altura=True, alto_px=alto_px) for c in cuerpos}
    nv = [c for c in no_vistos if c in inf]
    yaws = (90, 60, 45, 30)
    out = {"etiqueta": etiqueta, "cuerpos": list(cuerpos), "no_vistos": nv,
           "iou_por_cuerpo": {c: {str(y): inf[c]["vistas"][y]["iou_traslacion_0"] for y in yaws} for c in cuerpos},
           "iou_media_en_no_vistos": {str(y): _media(inf, nv, y) for y in yaws},
           "iou_media_en_no_vistos_sin_brazos": {str(y): _media({c: {"vistas": {yy: v["sin_brazos"] for yy, v in inf[c]["vistas"].items()}} for c in nv}, nv, y) for y in yaws},
           "grosor_por_estacion_modelo_sobre_real": {e: {"media": round(float(np.mean([inf[c]["grosor_de_costado"][e]["modelo_sobre_real"] for c in nv])), 3),
                                                         "min": round(min(inf[c]["grosor_de_costado"][e]["modelo_sobre_real"] for c in nv), 3), "max": round(max(inf[c]["grosor_de_costado"][e]["modelo_sobre_real"] for c in nv), 3)} for e in ESTACIONES}}
    tramos = []
    for k in range(len(inf[nv[0]]["grosor_por_altura"])):
        t = [inf[c]["grosor_por_altura"][k] for c in nv]
        tramos.append({"altura": t[0]["altura"], "real": round(float(np.mean([x["real"] for x in t])), 4), "modelo_sobre_real": round(float(np.mean([x["modelo_sobre_real"] for x in t])), 3)})
    out["grosor_por_altura"] = tramos
    out["error_medio_por_altura"] = round(float(np.mean([abs(t["modelo_sobre_real"] - 1.0) for t in tramos])), 3)
    out["peores_tramos"] = [{"altura": t["altura"], "modelo_sobre_real": t["modelo_sobre_real"]} for t in sorted(tramos, key=lambda t: -abs(t["modelo_sobre_real"] - 1.0))[:6]]
    if "hombre_robusto" in cuerpos:
        out["cabeza_grande_en_hombre_robusto"] = {}
        for k in (1.0,) + tuple(cabezas):
            r = evaluar(construir, cuerpo="hombre_robusto", yaws=(90, 60), alto_px=alto_px, deformar=(lambda m, _k=k: cabezona(m, _k)))
            out["cabeza_grande_en_hombre_robusto"][str(k)] = {"iou_90": r["vistas"][90]["iou_traslacion_0"], "iou_60": r["vistas"][60]["iou_traslacion_0"], "cabeza_modelo_sobre_real": r["grosor_de_costado"]["cabeza"]["modelo_sobre_real"]}
    if dibujos:
        out["dibujos"] = {}
        for nombre, seen in dibujos.items():
            m = construir(seen)[0]
            pl = plausibilidad(m)
            out["dibujos"][nombre] = {"violaciones": pl["violaciones"], "piezas_humanas": piezas_humanas(m), "profundidad_sobre_altura": {k: v["profundidad_sobre_altura"] for k, v in pl["piezas"].items()},
                                      "profundidad_sobre_estatura": {k: v["profundidad_sobre_estatura"] for k, v in pl["piezas"].items()},
                                      "aspecto": {p.name: round(aspecto(p), 2) for p in m.parts if p.name.startswith(_PIEZAS_DE_CUERPO)}}
    return out


def _media(rep: dict, nombres, yaw: int, clave: str = "iou_traslacion_0") -> float:
    return round(float(np.mean([rep[c]["vistas"][yaw][clave] for c in nombres])), 4)


def evidencia(salida) -> dict:
    """Corre todo y deja en `salida`: `verdad_de_cuerpo.json` (todas las cifras) y tres hojas PNG. -> el resumen."""
    import hashlib
    salida = Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    rel, ab = perfil_relativo(), perfil_absoluto()
    vistos = ("hombre", "mujer")
    no_vistos = tuple(c for c in CUERPOS if c not in vistos)
    constructores = {"inflado": inflado, "perfil_absoluto": con_perfil(ab), "perfil_relativo": con_perfil(rel)}
    informes = {n: informe(f) for n, f in constructores.items()}
    resumen = {"fuente": FUENTE, "sha256_del_dato": hashlib.sha256(RUTA_DATOS.read_bytes()).hexdigest(), "cuerpos_con_los_que_se_midio_el_perfil": list(vistos), "cuerpos_no_vistos": list(no_vistos),
               "iou_media_en_no_vistos": {n: {str(y): _media(r, no_vistos, y) for y in (90, 60, 45, 30)} for n, r in informes.items()},
               "iou_media_en_no_vistos_sin_brazos": {n: {str(y): _media({c: {"vistas": {yy: v["sin_brazos"] for yy, v in r[c]["vistas"].items()}} for c in no_vistos}, no_vistos, y) for y in (90, 60, 45, 30)}
                                                     for n, r in informes.items()}}
    cabezas = {}
    for k in (1.0, 1.8, 2.4):
        cabezas[str(k)] = {n: evaluar(f, cuerpo="hombre_robusto", deformar=(lambda m, _k=k: cabezona(m, _k))) for n, f in constructores.items()}
    resumen["cabeza_grande"] = {k: {n: {"iou_90": r["vistas"][90]["iou_traslacion_0"], "iou_60": r["vistas"][60]["iou_traslacion_0"], "cabeza_modelo_sobre_real": r["grosor_de_costado"]["cabeza"]["modelo_sobre_real"]}
                                    for n, r in d.items()} for k, d in cabezas.items()}
    doc = {"resumen": resumen, "informes": informes, "perfil_relativo": rel, "secciones": {c: secciones(cargar(c)) for c in vistos}}
    (salida / "verdad_de_cuerpo.json").write_text(json.dumps(doc, indent=1, ensure_ascii=False), encoding="utf-8")
    h = evaluar(inflado, cuerpo="hombre", devolver_imagenes=True)
    hoja(h["_imagenes"], salida / "hoja_inflado_hombre.png", titulo="3D inflado (hombre, visto)")
    r = evaluar(con_perfil(rel), cuerpo="mujer_robusta", devolver_imagenes=True)
    hoja(r["_imagenes"], salida / "hoja_perfil_relativo_mujer_robusta.png", titulo="perfil relativo (mujer robusta, NO vista)")
    b = evaluar(inflado, cuerpo="mujer_robusta", devolver_imagenes=True)
    hoja(b["_imagenes"], salida / "hoja_inflado_mujer_robusta.png", titulo="3D inflado (mujer robusta)")
    cols = []
    for n, f in constructores.items():
        e = evaluar(f, cuerpo="hombre_robusto", yaws=(90,), deformar=lambda m: cabezona(m, 2.4), devolver_imagenes=True)
        cols.append((f"{n}: cabeza x2,4, 90 grados, IoU {e['vistas'][90]['iou_traslacion_0']:.3f}", e["_imagenes"][90]["real"], e["_imagenes"][90]["modelo"]))
    hoja_comparada(cols, salida / "hoja_cabeza_grande_90.png")
    return resumen


if __name__ == "__main__":
    import sys
    r = evidencia(sys.argv[1] if len(sys.argv) > 1 else "verdad_de_cuerpo")
    print(json.dumps({k: r[k] for k in ("iou_media_en_no_vistos", "cabeza_grande")}, indent=1, ensure_ascii=False))
