"""Animación del modelo armado: movimientos propios (o tomados de un video como referencia), estilos y control cuadro por cuadro.

Las proporciones no se tocan: solo giran articulaciones. La caminata planta los pies (cinemática inversa en el plano de la marcha) y la cámara
acompaña; el piso se extiende con el dibujo del fondo para que no se termine. Cartoon (aplastar, estirar, brillos) solo si se pide: es la única
excepción a «mismas proporciones en cada cuadro», conserva el volumen y vuelve a 1."""
from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from . import juez, posar, prueba2, suelo
from .tresde import raster as R
from .tresde.construir import bordes_limpios

FPS = 24
MOVIMIENTOS = ("respirar", "saludar", "caminar")
ESTILOS = {"natural": {"sostener": 1}, "anime": {"sostener": 2}, "anime_3": {"sostener": 3}, "pose_a_pose": {"sostener": 6},
           "cartoon": {"sostener": 1, "aplastar": 0.09, "brillos": True}}


def _suave(t: float) -> float:
    return t * t * (3 - 2 * t)


def _rot(**k) -> dict:
    return posar.en_radianes({b.replace("_", "."): g for b, g in k.items()})


def _mezcla(a: dict, b: dict, t: float) -> dict:
    cero = np.zeros(3)
    return {k: a.get(k, cero) * (1 - t) + b.get(k, cero) * t for k in set(a) | set(b)}


# ------------------------------------------------------------------------------------------------ movimientos
def respirar(fase: float) -> dict:
    s = math.sin(2 * math.pi * fase)
    return {"pose": posar.en_radianes({"spine03": (1.6 * s, 0, 0), "neck02": (-0.8 * s, 0, 0), "head": (-0.6 * s, 0, 1.2 * s),
                                       "upperarm01.L": (0, 0, 2.2 * s), "upperarm01.R": (0, 0, -2.2 * s)}), "raiz": (0.0, 0.03 * s, 0.0)}


def saludar(fase: float) -> dict:
    """0 → 0,25 levanta el brazo, 0,25 → 0,8 saluda con el antebrazo, 0,8 → 1 baja."""
    arriba = posar.en_radianes(posar.POSES["saludo"])
    sube = _suave(min(1.0, fase / 0.25)) if fase < 0.8 else 1 - _suave((fase - 0.8) / 0.2)
    pose = _mezcla({}, arriba, sube)
    if 0.25 <= fase <= 0.8:
        onda = math.sin(2 * math.pi * 3 * (fase - 0.25) / 0.55)
        pose["lowerarm01.R"] = posar.en_radianes({"x": (0, 0, -88 + 22 * onda)})["x"]
        pose["head"] = posar.en_radianes({"x": (0, 0, 5 + 3 * onda)})["x"]
    return {"pose": pose, "raiz": (0.0, 0.0, 0.0)}


def _pierna(esc, lado: str) -> dict:
    idx = {b: i for i, b in enumerate(esc.huesos["nombres"])}
    P = np.asarray(esc.huesos["cabeza"], float)
    cadera, rodilla, tobillo = P[idx["upperleg01" + lado]], P[idx["lowerleg01" + lado]], P[idx["foot" + lado]]
    d1, d2 = rodilla - cadera, tobillo - rodilla
    return {"cadera": cadera, "tobillo": tobillo, "l1": float(np.hypot(d1[1], d1[2])), "l2": float(np.hypot(d2[1], d2[2])),
            "a1": math.atan2(d1[2], -d1[1]), "a2": math.atan2(d2[2], -d2[1])}                 # ángulo desde la vertical, hacia adelante (+z)


def marcha(esc) -> dict:
    """Medidas de la marcha según SUS piernas: largo de paso, altura del pie al pasar, velocidad."""
    pierna = [_pierna(esc, lado) for lado in (".L", ".R")]
    largo = float(np.mean([p["l1"] + p["l2"] for p in pierna]))
    zancada = 0.9 * largo                                                                  # dos pasos
    return {"piernas": pierna, "largo": largo, "zancada": zancada, "apoyo": 0.62, "alzada": 0.12 * largo, "periodo": 1.1}


def _pie(m: dict, fase: float) -> tuple:
    """(z relativo a la cadera, altura sobre el apoyo) del pie en la fase dada: apoyado va hacia atrás a velocidad constante (queda quieto en
    el mundo); en el aire vuelve adelante y despega y aterriza a esa misma velocidad (toca el piso quieto, sin resbalar)."""
    paso = m["zancada"] * m["apoyo"]
    if fase < m["apoyo"]:
        return paso / 2 - m["zancada"] * fase, 0.0
    t = (fase - m["apoyo"]) / (1 - m["apoyo"])
    pendiente = -m["zancada"] * (1 - m["apoyo"])                       # dz/dt de un pie quieto en el mundo, en la escala de t
    h10, h01, h11 = t ** 3 - 2 * t ** 2 + t, 3 * t ** 2 - 2 * t ** 3, t ** 3 - t ** 2
    z = -paso / 2 * (1 - h01) + paso / 2 * h01 + pendiente * (h10 + h11)
    return z, m["alzada"] * math.sin(math.pi * t)


def _ik(p: dict, z: float, y: float) -> tuple:
    """Ángulos (muslo, pantorrilla) desde la vertical para poner el tobillo en (z adelante, y arriba) respecto de la cadera en reposo."""
    dz, dy = z, y
    d = min(math.hypot(dz, dy), 0.9995 * (p["l1"] + p["l2"]))
    alfa = math.atan2(dz, -dy)
    beta = math.acos(np.clip((p["l1"] ** 2 + d ** 2 - p["l2"] ** 2) / (2 * p["l1"] * d), -1, 1))
    muslo = alfa + beta                                                                   # la rodilla va adelante
    rodilla_z, rodilla_y = p["l1"] * math.sin(muslo), -p["l1"] * math.cos(muslo)
    escala = d / max(math.hypot(dz, dy), 1e-9)
    pant = math.atan2(dz * escala - rodilla_z, -(dy * escala - rodilla_y))
    return muslo, pant


def caminar(m: dict, fase: float) -> dict:
    """`fase` en ciclos (puede pasar de 1): los pies quedan clavados en el mundo mientras apoyan y el cuerpo avanza."""
    f = fase % 1.0
    pies = [_pie(m, (f + k * 0.5) % 1.0) for k in (0, 1)]
    # la cadera baja lo justo para que los dos pies lleguen (así sube y baja sola a cada paso)
    bajada = 0.0
    for p, (z, alto) in zip(m["piernas"], pies):
        rel_y = p["tobillo"][1] - p["cadera"][1] + alto
        alcance = 0.996 * (p["l1"] + p["l2"])
        dz = z + p["tobillo"][2] - p["cadera"][2]
        if alto == 0.0:
            bajada = min(bajada, -math.sqrt(max(alcance ** 2 - dz ** 2, 0.0)) - rel_y)
    pose = {}
    for (p, (z, alto)), lado in zip(zip(m["piernas"], pies), (".L", ".R")):
        rel_z = z + p["tobillo"][2] - p["cadera"][2]
        rel_y = p["tobillo"][1] - p["cadera"][1] + alto - bajada
        muslo, pant = _ik(p, rel_z, rel_y)
        g1 = -(muslo - p["a1"])                                                         # girar en +x lleva hacia atrás
        g2 = -(pant - p["a2"])
        pose["upperleg01" + lado] = np.array([g1, 0.0, 0.0])
        pose["lowerleg01" + lado] = np.array([g2 - g1, 0.0, 0.0])
        punta = 0.35 * math.sin(math.pi * (((f + (0 if lado == ".L" else 0.5)) % 1.0) - m["apoyo"]) / (1 - m["apoyo"])) if alto > 0 else 0.0
        pose["foot" + lado] = np.array([-g2 + punta, 0.0, 0.0])                             # el pie apoyado queda plano
    onda = math.sin(2 * math.pi * f)
    pose.update(posar.en_radianes({"upperarm01.L": (22 * onda, 0, 0), "upperarm01.R": (-22 * onda, 0, 0), "lowerarm01.L": (-10 - 8 * onda, 0, 0),
                                   "lowerarm01.R": (-10 + 8 * onda, 0, 0), "spine03": (0, 4 * onda, 0), "head": (0, -3 * onda, 0)}))
    return {"pose": pose, "raiz": (0.0, bajada, m["zancada"] * fase)}


def cuadros_de(esc, movimiento: str, segundos: float) -> list:
    n = max(2, int(round(segundos * FPS)))
    if movimiento == "respirar":
        return [respirar(k / n * max(1, round(segundos / 3))) for k in range(n)]
    if movimiento == "saludar":
        return [saludar(k / (n - 1)) for k in range(n)]
    if movimiento == "caminar":
        m = marcha(esc)
        return [caminar(m, k / FPS / m["periodo"]) for k in range(n)]
    raise ValueError(f"movimiento desconocido: {movimiento} (hay {', '.join(MOVIMIENTOS)})")


# ------------------------------------------------------------------------------------------------ posar cada cuadro
def posados(esc, secuencia: list) -> list:
    """La escena de cada cuadro: mismas piezas y proporciones, con los pies (o el asiento) donde corresponden."""
    base_piso = min(float(np.percentile(m.V[:, 1], 0.2)) for m in esc.mallas if "bi" in m.extra)
    out = []
    for c in secuencia:
        M = posar.transformaciones(esc, c["pose"], root_t=c["raiz"]) if "M" not in c else c["M"]
        p = posar.aplicar(esc, M)
        if c.get("al_piso", True):                              # corrige el milímetro que sobre o falte (los pies son rígidos)
            piso = min(float(np.percentile(m.V[:, 1], 0.2)) for m in p.mallas if "bi" in m.extra)
            M = M.copy()
            M[:, 1, 3] += base_piso - piso
            p = posar.aplicar(esc, M)
        p = posar.relajar(esc, p, vueltas=6)
        p.informe = {**p.informe, "M": M, "raiz": list(c.get("raiz", (0, 0, 0)))}
        out.append(p)
    return out


def camaras_de(esc, escenas: list, *, giro: float = 25.0, subida: float = 0.0, tam: tuple | None = None, seguir: bool = True,
               orbita: tuple | None = None) -> list:
    """Una sola cámara para toda la toma (no cambia el tamaño del personaje de un cuadro a otro); si camina, acompaña. `orbita`: (desde, hasta)
    grados que la cámara gira alrededor del personaje durante la toma."""
    tam = tam or esc.cam.size
    ancla = posar.Escena(esc.cam, [m for e in escenas[:: max(1, len(escenas) // 8)] for m in e.mallas if "bi" in m.extra], esc.huesos, {})
    raiz0 = np.array(escenas[0].informe.get("raiz", (0, 0, 0)), float)
    base = posar.camara(ancla, giro=giro if orbita is None else max(orbita, key=abs), subida=subida, tam=tam, margen=0.06)
    out = []
    n = len(escenas)
    for k, e in enumerate(escenas):
        d = np.array(e.informe.get("raiz", (0, 0, 0)), float) - raiz0 if seguir else np.zeros(3)
        d[1] = 0.0                                                                     # la cámara no salta con cada paso
        g = base.giro if orbita is None else math.radians(orbita[0] + (orbita[1] - orbita[0]) * _suave(k / max(1, n - 1)))
        out.append(R.Camara(base.f, base.dist + d[2], base.x + d[0], base.y, base.size, giro=g,
                            pivote=tuple(np.asarray(base.pivote) + d), subida=base.subida))
    return out


def piso_extendido(esc, hasta_z: float, tex: np.ndarray | None = None) -> list:
    """El piso de la referencia se termina cerca de la cámara: se continúa repitiendo (espejado) su propio dibujo hasta `hasta_z`."""
    piso = next((m for m in esc.mallas if m.nombre == "piso"), None)
    if piso is None:
        return []
    y = float(np.median(piso.V[:, 1]))
    z0 = float(np.percentile(piso.V[:, 2], 20))
    x0, x1 = float(piso.V[:, 0].min()), float(piso.V[:, 0].max())
    if hasta_z <= float(piso.V[:, 2].max()) + 0.5:
        return []
    # un parche limpio del piso (lejos del personaje y por debajo del horizonte) como mosaico
    base = piso.tex if tex is None else tex
    h, w = base.shape[:2]
    y_uv = piso.UV[:, 1]
    fila0, fila1 = int(np.percentile(y_uv, 45) * h), int(np.percentile(y_uv, 70) * h)
    parche = base[fila0:max(fila1, fila0 + 8), : max(32, w // 6)]
    lado_x, lado_z = 6.0, 6.0
    V, F, UV = [], [], []
    nx, nz = int(math.ceil((x1 - x0) / lado_x)), int(math.ceil((hasta_z - z0) / lado_z))
    for j in range(nz):
        for i in range(nx):
            k = len(V)
            xa, za = x0 + i * lado_x, z0 + j * lado_z
            V += [[xa, y - 0.01, za], [xa + lado_x, y - 0.01, za], [xa + lado_x, y - 0.01, za + lado_z], [xa, y - 0.01, za + lado_z]]
            u0, u1 = (0.0, 1.0) if i % 2 == 0 else (1.0, 0.0)
            v0, v1 = (0.0, 1.0) if j % 2 == 0 else (1.0, 0.0)
            UV += [[u0, v0], [u1, v0], [u1, v1], [u0, v1]]
            F += [[k, k + 1, k + 2], [k, k + 2, k + 3]]
    extra = {"clase": "fondo", **({"vecino": True} if piso.extra.get("vecino") else {})}
    return [R.Malla(np.array(V), np.array(F), np.array(UV), np.ascontiguousarray(parche), "piso_extendido", extra)]


# ------------------------------------------------------------------------------------------------ estilo: cartoon y brillos
def _aplastar(p, factor: float):
    """Aplasta o estira desde los pies conservando el volumen (solo cartoon)."""
    cuerpo = [m for m in p.mallas if "bi" in m.extra]
    piso = min(float(np.percentile(m.V[:, 1], 0.2)) for m in cuerpo)
    centro = np.mean(np.concatenate([m.V for m in cuerpo]), 0)
    k = 1.0 / math.sqrt(factor)
    mallas = []
    for m in p.mallas:
        if "bi" not in m.extra:
            mallas.append(m)
            continue
        V = m.V.copy()
        V[:, 1] = piso + (V[:, 1] - piso) * factor
        V[:, 0] = centro[0] + (V[:, 0] - centro[0]) * k
        V[:, 2] = centro[2] + (V[:, 2] - centro[2]) * k
        mallas.append(R.Malla(V, m.F, m.UV, m.tex, m.nombre, m.extra))
    return posar.Escena(p.cam, mallas, p.huesos, p.informe)


def factores_cartoon(n: int, cantidad: float) -> list:
    """Anticipa (se achica), se estira y rebota hasta quedar en 1."""
    out = []
    for k in range(n):
        t = k / max(1, n - 1)
        if t < 0.18:
            f = 1 - cantidad * math.sin(math.pi * t / 0.18)
        else:
            f = 1 + cantidad * math.sin(2 * math.pi * 2.2 * (t - 0.18)) * math.exp(-3.5 * (t - 0.18))
        out.append(float(f))
    return out


def _brillo(img: np.ndarray, x: float, y: float, r: float) -> None:
    h, w = img.shape[:2]
    yy, xx = np.mgrid[max(0, int(y - r)):min(h, int(y + r) + 1), max(0, int(x - r)):min(w, int(x + r) + 1)]
    if not yy.size:
        return
    dx, dy = np.abs(xx - x), np.abs(yy - y)
    estrella = ((dx <= max(0.6, r * 0.16)) & (dy <= r)) | ((dy <= max(0.6, r * 0.16)) & (dx <= r)) | (dx + dy <= r * 0.45)
    img[yy[estrella], xx[estrella]] = (255, 250, 214)


LUCES = {"atardecer": (1.10, 0.94, 0.78), "noche": (0.62, 0.70, 0.95), "frio": (0.90, 0.98, 1.10)}


def _tenir(mallas: list, color: tuple) -> list:
    """Otra luz sobre la pintura: todo (personaje y entorno) toma el mismo tinte."""
    out = []
    for m in mallas:
        tex = m.tex.copy()
        tex[..., :3] = np.clip(tex[..., :3] * np.asarray(color, np.float32), 0, 255).astype(np.uint8)
        out.append(R.Malla(m.V, m.F, m.UV, tex, m.nombre, m.extra))
    return out


def brillos_en(img: np.ndarray, p, cam, k: int, marca: str = "ojo_d") -> np.ndarray:
    """Destellos de cartoon junto a un ojo: aparecen y titilan cada pocos cuadros (solo si se pidió cartoon)."""
    if k % 4 >= 2:
        return img
    marcas = posar.marcas(p)
    if marca not in marcas:
        return img
    uv, _z = cam.proyectar(marcas[marca][None])
    img = img.copy()
    escala = cam.size[1] / 420.0
    for dx, dy, r in ((-14, -18, 6), (12, -26, 4), (18, 2, 3)):
        _brillo(img, uv[0, 0] + dx * escala, uv[0, 1] + dy * escala, r * escala * (1.0 if k % 8 < 4 else 0.7))
    return img


def limpiador(esc):
    """Los bordes limpios dependen solo de las texturas: se calculan una vez y se le ponen a cada cuadro."""
    texturas = {m.nombre: m.tex for m in bordes_limpios(esc.mallas)}

    def limpias(p) -> list:
        return [R.Malla(m.V, m.F, m.UV, texturas.get(m.nombre, m.tex), m.nombre, m.extra) for m in p.mallas]

    return limpias


def en_paralelo(f, n: int) -> list:
    """f(0..n−1) en hilos (mismo resultado, menos espera)."""
    with ThreadPoolExecutor(max_workers=max(1, min(4, os.cpu_count() or 1))) as equipo:
        return list(equipo.map(f, range(n)))


def dibujar_cuadros(esc, escenas: list, camaras: list, *, fondo_extra: list | None = None, ss: int = 3, luz: str | None = None,
                    sombra: dict | None = None) -> list:
    """3D+2D: textura pintada sin luces, cuadro a cuadro. `sombra` (de `suelo.preparar`): la sombra de contacto sigue a los pies."""
    tinte = LUCES.get(luz) if luz else None
    limpias = limpiador(esc)
    extra = fondo_extra or []

    def cuadro(k: int):
        mallas = suelo.poner(sombra, limpias(escenas[k])) + extra
        if tinte:
            mallas = _tenir(mallas, tinte)
        if not sombra or not sombra["fuerza"]:
            return R.dibujar(mallas, camaras[k], ss=ss, fondo=prueba2.FONDO)
        img, buf = R.dibujar(mallas, camaras[k], ss=ss, fondo=prueba2.FONDO, buffers=True)
        return suelo.sombrear(img, buf, camaras[k], mallas, sombra, escenas[k])

    return en_paralelo(cuadro, len(escenas))


# ------------------------------------------------------------------------------------------------ control cuadro por cuadro
SEGMENTOS = prueba2.SEGMENTOS


def _capsula(marcas: dict, a: str, b: str, p: np.ndarray) -> float:
    A, B = marcas[a], marcas[b]
    t = float(np.clip((p - A) @ (B - A) / max((B - A) @ (B - A), 1e-9), 0, 1))
    return float(np.linalg.norm(p - (A + t * (B - A))))


def _flexion(m: dict, lado: str) -> float:
    """Grados del muslo respecto de la vertical."""
    d = m["rodilla" + lado] - m["cadera" + lado]
    return math.degrees(math.acos(float(np.clip(-d[1] / max(np.linalg.norm(d), 1e-9), -1, 1))))


ALTO_CONTROL = 420                                                               # los umbrales en píxeles son para esta altura


def reducida(cam: R.Camara, img: np.ndarray) -> tuple:
    """La misma toma a la altura de control (si el video es más grande)."""
    k = ALTO_CONTROL / cam.size[1]
    if k >= 1.0:
        return cam, img
    from PIL import Image
    tam = (int(round(cam.size[0] * k)), ALTO_CONTROL)
    chica = np.asarray(Image.fromarray(img).resize(tam, Image.BOX))
    return R.Camara(cam.f * k, cam.dist, cam.x, cam.y, tam, cam.giro, cam.pivote, cam.subida), chica


def controlar(esc, escenas: list, camaras: list, imagenes: list, *, sostener: int = 1, aplastes: list | None = None) -> dict:
    """Proporciones, pies que patinan o flotan, miembros que atraviesan el cuerpo, parpadeo de colores y de la cara."""
    ref = posar.marcas(esc)
    largos_ref = {f"{a}-{b}": float(np.linalg.norm(ref[a] - ref[b])) for a, b in SEGMENTOS if a in ref and b in ref}
    piso = min(float(np.percentile(m.V[:, 1], 0.2)) for m in esc.mallas if "bi" in m.extra)
    ancho_caderas = float(np.linalg.norm(ref["cadera_i"] - ref["cadera_d"]))
    radio_torso = 0.45 * ancho_caderas
    tronco_ref = 0.5 * (ref["hombro_i"] + ref["hombro_d"]), 0.5 * (ref["cadera_i"] + ref["cadera_d"])
    prof_reposo = {w: _capsula({"a": tronco_ref[0], "b": tronco_ref[1]}, "a", "b", ref[w]) for w in ("muneca_i", "muneca_d") if w in ref}
    peor = {"proporciones": 0.0, "estiramiento": 1.0, "patina_px": 0.0, "piso_dm": 0.0, "interseccion_dm": 0.0, "color_de": 0.0, "cara_ssim": 1.0,
            "ropa_atravesada": 0.0}
    fallas: list = []
    anterior = None
    colores_prev: dict = {}
    limpias = limpiador(esc)
    for k, (p, cam, img) in enumerate(zip(escenas, camaras, imagenes)):
        cam, img = reducida(cam, img)
        m = posar.marcas(p)
        for nombre, largo in largos_ref.items():
            a, b = nombre.split("-")
            dif = abs(float(np.linalg.norm(m[a] - m[b])) - largo) / max(largo, 1e-6)
            if aplastes is None:
                peor["proporciones"] = max(peor["proporciones"], dif)
                if dif > 0.01:
                    fallas.append({"cuadro": k, "que": "proporciones", "donde": nombre, "cuanto": round(dif, 4)})
        estira = prueba2._estiramiento(esc, p)
        if aplastes is None:
            peor["estiramiento"] = max(peor["estiramiento"], estira)
            if estira > prueba2.UMBRAL["estiramiento"]:
                fallas.append({"cuadro": k, "que": "deformacion", "cuanto": estira})
        cuerpo = [x for x in p.mallas if "bi" in x.extra]
        bajo = min(float(np.percentile(x.V[:, 1], 0.2)) for x in cuerpo) - piso
        peor["piso_dm"] = max(peor["piso_dm"], abs(bajo))
        if abs(bajo) > 0.25:
            fallas.append({"cuadro": k, "que": "piso", "cuanto": round(bajo, 3)})
        if anterior is not None:
            for pie in ("tobillo_i", "tobillo_d"):
                alto, alto_prev = m[pie][1] - ref[pie][1], anterior[pie][1] - ref[pie][1]
                if alto < 0.06 and alto_prev < 0.06:                              # apoyado en los dos cuadros: quieto en el mundo
                    corre = float(np.hypot(m[pie][0] - anterior[pie][0], m[pie][2] - anterior[pie][2]))
                    px = corre * cam.f / cam.dist
                    peor["patina_px"] = max(peor["patina_px"], px)
                    if px > 2.0:
                        fallas.append({"cuadro": k, "que": "pie_patina", "donde": pie, "cuanto": round(px, 2)})
        hombros, caderas = 0.5 * (m["hombro_i"] + m["hombro_d"]), 0.5 * (m["cadera_i"] + m["cadera_d"])
        for w, reposo in prof_reposo.items():
            d = _capsula({"a": hombros, "b": caderas}, "a", "b", m[w])
            dentro = min(radio_torso, reposo * 0.6) - d
            peor["interseccion_dm"] = max(peor["interseccion_dm"], max(0.0, dentro))
            if dentro > 0.15:
                fallas.append({"cuadro": k, "que": "atraviesa", "donde": w, "cuanto": round(dentro, 3)})
        if float(np.linalg.norm(m["tobillo_i"] - m["tobillo_d"])) < 0.25 * ancho_caderas:
            fallas.append({"cuadro": k, "que": "atraviesa", "donde": "pies"})
        if max(_flexion(m, lado) for lado in ("_i", "_d")) < 50:                 # sentado, el muslo pasa delante del faldón: está bien
            tasa, _mal = posar.atraviesan(esc, p, cam)
            peor["ropa_atravesada"] = max(peor["ropa_atravesada"], tasa)
            if tasa > 0.01:
                fallas.append({"cuadro": k, "que": "ropa_atravesada", "cuanto": round(tasa, 3)})
        anterior = m
        # parpadeo: color de cada pieza visible contra el cuadro anterior (misma cámara relativa)
        _img, buf = R.dibujar(limpias(p), cam, ss=1, fondo=prueba2.FONDO, buffers=True)
        lab = juez.lab(img)
        colores = {}
        for i, x in enumerate(p.mallas):
            sel = buf["pieza"] == i
            if "bi" in x.extra and int(sel.sum()) >= 80:
                colores[x.nombre] = np.median(lab[sel], 0)
        if colores_prev and k % sostener == 0:
            for nombre, c in colores.items():
                if nombre in colores_prev:
                    de = float(juez.de2000(c[None], colores_prev[nombre][None])[0])
                    peor["color_de"] = max(peor["color_de"], de)
                    if de > 6.0:
                        fallas.append({"cuadro": k, "que": "parpadeo", "donde": nombre, "cuanto": round(de, 2)})
        colores_prev = colores
        if aplastes is None and k % 6 == 0:
            cara = prueba2._cara(esc, p, p.informe.get("M", np.tile(np.eye(3, 4), (len(esc.huesos["nombres"]), 1, 1))))
            if cara.get("medida"):
                peor["cara_ssim"] = min(peor["cara_ssim"], cara["ssim"])
                if cara["ssim"] < prueba2.UMBRAL["cara_ssim"]:
                    fallas.append({"cuadro": k, "que": "cara", "cuanto": cara["ssim"]})
    if aplastes is not None:
        if abs(aplastes[-1] - 1) > 0.02 or max(aplastes) > 1.25 or min(aplastes) < 0.75:
            fallas.append({"cuadro": len(aplastes) - 1, "que": "cartoon_no_vuelve", "cuanto": round(aplastes[-1], 3)})
    puertas = {que: not any(f["que"] == que for f in fallas) for que in
               ("proporciones", "deformacion", "piso", "pie_patina", "atraviesa", "ropa_atravesada", "parpadeo", "cara")}
    if aplastes is not None:
        puertas["cartoon_vuelve_a_su_forma"] = not any(f["que"] == "cartoon_no_vuelve" for f in fallas)
    return {"ok": all(puertas.values()), "puertas": puertas, "peor": {k: round(v, 4) for k, v in peor.items()}, "fallas": fallas[:60],
            "cuadros": len(imagenes)}


# ------------------------------------------------------------------------------------------------ reconocer el estilo de un video
def reconocer_estilo(imagenes: list) -> dict:
    """Natural, anime (un dibujo cada 2 o 3 cuadros), pose a pose o cartoon, mirando el video: repeticiones y aplastes con brillos."""
    if len(imagenes) < 6:
        return {"estilo": None, "motivo": "muy corto"}
    grises = [np.asarray(x, np.float32).mean(-1) for x in imagenes]
    iguales = [float(np.abs(a - b).max()) < 8 for a, b in zip(grises, grises[1:])]
    repetidos = sum(iguales) / len(iguales)
    rachas, actual = [], 1
    for ig in iguales:
        if ig:
            actual += 1
        else:
            rachas.append(actual)
            actual = 1
    rachas.append(actual)
    tipico = float(np.median(rachas))
    # aplastes: el alto de lo que se mueve cambia al revés que su ancho (volumen constante)
    fondo = np.median(np.stack(grises[:: max(1, len(grises) // 12)]), 0)
    altos, anchos = [], []
    for g in grises:
        m = np.abs(g - fondo) > 24
        if m.sum() > 30:
            ys, xs = np.nonzero(m)
            altos.append(np.percentile(ys, 99) - np.percentile(ys, 1))
            anchos.append(np.percentile(xs, 99) - np.percentile(xs, 1))
    amarillo = [int(((x[..., 0] > 245) & (x[..., 1] > 238) & (x[..., 2] > 190) & (x[..., 2] < 232)).sum()) for x in map(np.asarray, imagenes)]
    brillos = max(amarillo) - min(amarillo) > 12
    info = {"repetidos": round(repetidos, 3), "cuadros_por_dibujo": tipico, "brillos": bool(brillos)}
    if brillos:
        return {"estilo": "cartoon", **info}
    if tipico >= 5:
        estilo = "pose_a_pose"
    elif tipico >= 2.5:
        estilo = "anime_3"
    elif tipico >= 1.5:
        estilo = "anime"
    else:
        estilo = "natural"
    return {"estilo": estilo, **info}


# ------------------------------------------------------------------------------------------------ video como referencia del movimiento
def leer_video(ruta, maximo: int = 240) -> list:
    """Cuadros RGB de un video (o de una carpeta de PNG)."""
    from pathlib import Path

    from PIL import Image
    ruta = Path(ruta)
    if ruta.is_dir():
        return [np.asarray(Image.open(p).convert("RGB")) for p in sorted(ruta.glob("*.png"))[:maximo]]
    import cv2
    v = cv2.VideoCapture(str(ruta))
    out = []
    while len(out) < maximo:
        ok, f = v.read()
        if not ok:
            break
        out.append(cv2.cvtColor(f, cv2.COLOR_BGR2RGB))
    v.release()
    if not out:
        raise ValueError(f"no pude leer cuadros de {ruta.name}")
    return out


def movimiento_de_video(esc, imagenes: list, *, cam=None) -> list:
    """El video solo dice CÓMO moverse: de cada cuadro se toman los puntos del cuerpo y se ajustan los giros del modelo propio (sus
    proporciones no cambian). -> secuencia con la matriz de cada cuadro."""
    from ..ojos import pose
    cam = cam or esc.cam
    base = posar.marcas(esc)
    utiles = ("nariz", "ojo_i", "ojo_d", "hombro_i", "hombro_d", "codo_i", "codo_d", "muneca_i", "muneca_d", "cadera_i", "cadera_d",
              "rodilla_i", "rodilla_d", "tobillo_i", "tobillo_d")
    vistos = []
    for img in imagenes:
        d = pose.como_dict(pose.puntos(img), umbral=0.35)
        vistos.append({n: d[n][:2] for n in utiles if n in d and n in base})
    # suavizado en el tiempo (mediana de 3) de cada punto
    suaves = []
    for k in range(len(vistos)):
        ventana = vistos[max(0, k - 1):k + 2]
        suaves.append({n: np.median([v[n] for v in ventana if n in v], 0).tolist() for n in vistos[k]})
    secuencia = []
    quieto = {"pose": {}, "raiz_giro": np.zeros(3), "raiz_t": np.zeros(3)}
    for k, p in enumerate(suaves):
        if len(p) < 6:
            secuencia.append(dict(secuencia[-1]) if secuencia else {"ajuste": quieto, "raiz": (0.0, 0.0, 0.0)})
            continue
        aj = posar.ajustar_a_posiciones(esc, p, cam=cam, iteraciones=60)
        # el tamaño del video es de su cámara; el personaje se mueve en su propio mundo con sus proporciones
        secuencia.append({"ajuste": aj, "raiz": (0.0, 0.0, 0.0), "error_px": aj["max_px"], "zoom": aj["cam"].f / cam.f})
    # sin temblor: se suavizan los GIROS de cada articulación (no las matrices: promediarlas estira los huesos) y se rearma la cadena
    giros = _suavizar_giros([c["ajuste"] for c in secuencia])
    for c, g in zip(secuencia, giros):
        c["M"] = posar.transformaciones(esc, g["pose"], g["raiz_giro"], g["raiz_t"])
        del c["ajuste"]
    return secuencia


def _suavizar_giros(ajustes: list, pesos=(0.25, 0.5, 0.25)) -> list:
    """Media móvil de 3 cuadros de cada giro (en el espacio de rotaciones) y de la traslación del cuerpo."""
    from scipy.spatial.transform import Rotation
    huesos = sorted({b for a in ajustes for b in a["pose"]})
    n = len(ajustes)

    def mezcla(vs, k):
        if k in (0, n - 1):
            return np.asarray(vs[k], float)
        return Rotation.from_rotvec(np.stack(vs[k - 1:k + 2])).mean(np.asarray(pesos)).as_rotvec()

    cero = np.zeros(3)
    por_hueso = {b: [np.asarray(a["pose"].get(b, cero), float) for a in ajustes] for b in huesos}
    raiz = [np.asarray(a["raiz_giro"], float) for a in ajustes]
    t = np.stack([np.asarray(a["raiz_t"], float) for a in ajustes]) if ajustes else np.zeros((0, 3))
    out = []
    for k in range(n):
        tk = t[k] if k in (0, n - 1) else pesos[0] * t[k - 1] + pesos[1] * t[k] + pesos[2] * t[k + 1]
        out.append({"pose": {b: mezcla(v, k) for b, v in por_hueso.items()}, "raiz_giro": mezcla(raiz, k), "raiz_t": tk})
    return out


# ------------------------------------------------------------------------------------------------ guardar
def guardar_clip(imagenes: list, carpeta, nombre: str, *, ampliar: int = 1) -> dict:
    """WebP animado (se ve en la app) y MP4 (si OpenCV puede escribirlo). `ampliar`: el píxel art se agranda sin suavizar."""
    from pathlib import Path

    from PIL import Image
    carpeta = Path(carpeta)
    carpeta.mkdir(parents=True, exist_ok=True)
    if ampliar > 1:
        imagenes = [np.repeat(np.repeat(x, ampliar, 0), ampliar, 1) for x in imagenes]
    pil = [Image.fromarray(x) for x in imagenes]
    webp = carpeta / f"{nombre}.webp"
    pil[0].save(webp, save_all=True, append_images=pil[1:], duration=int(round(1000 / FPS)), loop=0, lossless=True)
    out = {"webp": str(webp)}
    try:
        import cv2
        h, w = imagenes[0].shape[:2]
        mp4 = carpeta / f"{nombre}.mp4"
        v = cv2.VideoWriter(str(mp4), cv2.VideoWriter_fourcc(*"mp4v"), FPS, (w, h))
        if v.isOpened():
            for x in imagenes:
                v.write(cv2.cvtColor(x, cv2.COLOR_RGB2BGR))
            v.release()
            out["mp4"] = str(mp4)
    except ImportError:
        pass
    return out


def sostener_cuadros(cuadros: list, cada: int) -> list:
    """Un dibujo cada `cada` cuadros (anime, pose a pose)."""
    return [cuadros[(k // cada) * cada] for k in range(len(cuadros))]
