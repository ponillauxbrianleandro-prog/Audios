"""Resultado 2 de una imagen PINTADA (la realista): el MISMO cuerpo —cara, pelo, orejas, cuello y la piel de las manos, con los píxeles de la réplica sin tocar— con ropa y equipo nuevos
(abrigo, cinturón, botones, puños, boina, linterna en lugar del revólver, y un bolso de cuero con su bandolera: el equipo nuevo que baja la silueta bajo la guarda de novedad), pintados con el estilo medido de la propia imagen
(grano de tela del vestido, luz clave, gradación de la escena; los mandos del estilo los fija `ajustar_estilo` midiendo la imagen, no la mano de nadie).
Se diseña por capas, de la silueta al detalle, igual que el resto de Kernel: 1) silueta nueva a partir de las partes del modelo (nunca más chica que la ropa vieja: no destapa el fondo),
2) relieve (cúpula inflada + pliegues radiales desde la cintura + arrugas de manga) y luz, 3) rampa de color con la gradación de la escena, 4) grano del estilo, 5) detalles con su propio relieve.
La salida es la imagen-objetivo que después se repinta a pinceladas (`pintado.fit`) y se sella repintando el modelo SIN la imagen. Nada de IA generativa: todo es geometría, luz y pincel propios."""
from __future__ import annotations

import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from ..character.replica.pintado import inpaint_background

ENTALLE_PX = 4.5                                                            # franja exterior que se talla de las mangas (manga entallada en lugar de globo)
CAMPANA_PX = 22.0                                                           # cuánto se abre el ruedo a cada lado, respecto del vestido original
LUZ = np.array([-0.45, -0.55, 0.70], np.float32)
LUZ /= np.linalg.norm(LUZ)
PARTES_CUERPO = ("cara", "pelo_y_orejas", "cuello")
PARTES_PEDIDAS = ("manos", "revolver", "cuello_y_broche", "cara", "pelo_y_orejas", "cuello", "manga_izquierda", "manga_derecha", "vestido")
LATON = np.array([156, 120, 54], np.float32)
ISLA_MIN_PX = 12                                                            # un resto de cuerpo (8-conexo) de menos píxeles que esto, suelto dentro de la tela, es un resto del contorno viejo, no cuerpo
CULATA_MIN_PX = 40                                                          # mancha oscura y neutra, dentro de la mano, a partir de la cual es la culata del arma vieja (y no el borde sombreado de la mano)


def rasterizar(model: dict) -> tuple:
    """Las partes del modelo (anillos [x, y]; los huecos entran por XOR) -> ({nombre: máscara bool}, (W, H))."""
    W, H = (int(v) for v in model["size"])
    out = {}
    for p in model["parts"]:
        m = np.zeros((H, W), bool)
        for ring in p["region"]:
            im = Image.new("1", (W, H), 0)
            ImageDraw.Draw(im).polygon([tuple(q) for q in ring], fill=1)
            m ^= np.asarray(im, bool)
        out[p["name"]] = m
    return out, (W, H)


def _inflar(mask, R):
    d = ndi.distance_transform_edt(mask)
    t = np.clip(d / R, 0.0, 1.0)
    return np.sqrt(1.0 - (1.0 - t) ** 2) * R


def _rampa(t, paradas):
    xs = np.array([p[0] for p in paradas], np.float32)
    cs = np.array([p[1] for p in paradas], np.float32)
    return np.stack([np.interp(t, xs, cs[:, c]) for c in range(3)], -1)


def _linea(pts, w, size):
    im = Image.new("L", size, 0)
    ImageDraw.Draw(im).line([tuple(p) for p in pts], fill=255, width=w)
    return np.asarray(im) > 127


def _normales(h, suave=1.0):
    gy, gx = np.gradient(ndi.gaussian_filter(h, suave))
    n = np.stack([-gx, -gy, np.ones_like(h)], -1)
    return n / np.linalg.norm(n, axis=-1, keepdims=True)


def _liso(mask, sigma=1.3):
    return ndi.gaussian_filter(mask.astype(np.float32), sigma) > 0.5


def _alfa(mask, sigma: float = 1.2):
    """Cobertura 0–1 de `mask` con el borde antialias a SUBPÍXEL. La máscara binaria tiene escalones: se la desenfoca y se lee la distancia con signo al contorno de 0,5 como (s − 0,5)/|∇s|
    (la rampa mide ≈ 1,2 px). Así el contorno de la prenda no queda «a escalerita» como el de la máscara: sobre rectas inclinadas el error de posición del borde baja de 0,29 px (binaria) a 0,14 px (medido; ver test_ropa_pintada)."""
    s = ndi.gaussian_filter(mask.astype(np.float32), sigma)
    gy, gx = np.gradient(s)
    g = np.maximum(np.hypot(gx, gy), 1e-3)
    return np.clip(0.5 + (s - 0.5) / (1.2 * g), 0.0, 1.0)


def _componer(out, color, mask):
    """Pone `color` donde `mask` con el borde fundido a subpíxel; lo de afuera es lo que ya había."""
    a = _alfa(mask)[..., None]
    return a * color + (1.0 - a) * out


def grano_del_estilo(A, region, rng=None, desvio: float = 9.0):
    """El grano de tela del estilo: se MIDE el espectro radial de potencia del residuo de alta frecuencia de la luminancia dentro del INTERIOR de `region` (a más de 5 px del borde, donde el residuo
    sería el borde del vestido contra el fondo y no la tela) y se sintetiza ruido con ese mismo espectro y fase al azar para toda la imagen (sin costuras ni repeticiones). Desvío normalizado a `desvio` niveles."""
    rng = rng or np.random.default_rng(0)
    H, W = A.shape[:2]
    gris = A @ np.array([0.299, 0.587, 0.114], np.float32)
    res = ndi.gaussian_filter(gris, 0.8) - ndi.gaussian_filter(gris, 2.0)
    valido = ndi.binary_erosion(region, iterations=5)
    ys, xs = np.nonzero(valido)
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    parche = np.where(valido[y0:y1, x0:x1], res[y0:y1, x0:x1], 0.0)
    ventana = np.hanning(parche.shape[0])[:, None] * np.hanning(parche.shape[1])[None, :]
    P = np.abs(np.fft.fft2(parche * ventana)) ** 2
    r = np.hypot(np.fft.fftfreq(parche.shape[0])[:, None], np.fft.fftfreq(parche.shape[1])[None, :])
    cortes = np.linspace(0.0, 0.5, 26)
    perfil = np.array([P[(r >= a) & (r < c)].mean() if ((r >= a) & (r < c)).any() else 0.0 for a, c in zip(cortes[:-1], cortes[1:])])
    centros = (cortes[:-1] + cortes[1:]) / 2.0
    R = np.hypot(np.fft.fftfreq(H)[:, None], np.fft.fftfreq(W)[None, :])
    amp = np.sqrt(np.interp(R, centros, perfil))
    ruido = np.fft.ifft2(np.fft.fft2(rng.standard_normal((H, W))) * amp).real.astype(np.float32)
    return np.clip(ruido * (desvio / (ruido.std() + 1e-9)), -2.5 * desvio, 2.5 * desvio)


def sombreado_heredado(A, mk, ropa_vieja, sigma: float = 6.0):
    """La luz de BAJA frecuencia del vestido original, normalizada por pieza (vestido, manga izquierda, manga derecha: el color y la tela son de la prenda, la forma y la luz son del cuerpo que está debajo).
    -> factor multiplicativo (≈ 0,5–1,6) en toda la imagen; fuera de la ropa vieja (ruedo en campana, solapa) toma el del vecino más cercano y se apaga hacia 1."""
    L = np.asarray(A, np.float32) @ np.array([0.299, 0.587, 0.114], np.float32)
    s = np.ones(L.shape, np.float32)
    asignada = np.zeros(L.shape, bool)
    for nombre in ("manga_izquierda", "manga_derecha", "vestido"):
        m = mk[nombre] & ropa_vieja & ~asignada
        if m.sum() < 50:
            continue
        low = ndi.gaussian_filter(L * m, sigma) / np.maximum(ndi.gaussian_filter(m.astype(np.float32), sigma), 1e-3)
        s = np.where(m, np.clip(low / float(L[m].mean()), 0.35, 2.0), s)
        asignada |= m
    s = ndi.gaussian_filter(s * asignada, 3.0) / np.maximum(ndi.gaussian_filter(asignada.astype(np.float32), 3.0), 1e-3)         # sin costuras entre piezas
    d, (iy, ix) = ndi.distance_transform_edt(~asignada, return_indices=True)
    ext = s[iy, ix]
    return np.where(asignada, s, 1.0 + (ext - 1.0) * np.exp(-d / 25.0)).astype(np.float32)


def cuerpo_intacto(A, mk):
    """Lo que NO se toca: cara, pelo, orejas, cuello y la piel de las manos. Lo que el boceto mete en el cuerpo y es ropa o equipo viejo se reemplaza: lo que no es piel en la mano (la culata del arma: una mancha
    oscura y neutra, la piel —aun en sombra— es rojiza) y el ala clara del cuello blanco del vestido, que asoma por el boceto del cuello."""
    r, g, b = A[..., 0], A[..., 1], A[..., 2]
    L = A @ np.array([0.299, 0.587, 0.114], np.float32)
    manos = mk["manos"]
    piel = manos & ((r - b) > 22) & (r > 70) & (r >= g)
    piel = ndi.binary_opening(piel, iterations=1) | (manos & ndi.binary_erosion(manos, iterations=3))
    piel = ndi.binary_closing(piel, iterations=2) & manos
    lab, n = ndi.label(manos & (L < 120) & (np.abs(r - b) < 22) & (np.abs(r - g) < 22))
    if n:
        tam = ndi.sum(np.ones(lab.shape, np.float32), lab, range(1, n + 1))
        culata = np.isin(lab, 1 + np.nonzero(tam >= CULATA_MIN_PX)[0])
        piel = ndi.binary_opening(piel & ~ndi.binary_dilation(culata, iterations=1), iterations=1)
    cuerpo = piel.copy()
    for nombre in PARTES_CUERPO:
        cuerpo |= mk[nombre]
    ala = mk["cuello"] & (L > 140) & ((np.abs(r - b) < 25) | (g - r >= 10))                      # blanco de cuello o su tinte menta (en la realista la piel del cuello tiene g − r ≤ 9; el ala, ≥ 10)
    cuerpo &= ~(ndi.binary_dilation(ala, iterations=1) & mk["cuello"] & ~mk["cara"] & ~mk["pelo_y_orejas"])
    lab, n = ndi.label(cuerpo, np.ones((3, 3)))                                                   # islas: lo que quedó suelto al sacar el ala (p. ej. 3 px de la costura oscura del cuello viejo)
    if n:
        tam = ndi.sum(cuerpo, lab, range(1, n + 1))
        cuerpo = np.isin(lab, 1 + np.nonzero(tam >= ISLA_MIN_PX)[0])
        piel &= cuerpo
    return cuerpo, piel


def _segmento(pts, ancho, shape, k: int = 4):
    """Cobertura 0–1 de una polilínea gruesa dibujada a k× y reducida por área (borde antialias exacto)."""
    H, W = shape
    im = Image.new("L", (W * k, H * k), 0)
    ImageDraw.Draw(im).line([(x * k, y * k) for x, y in pts], fill=255, width=max(int(round(ancho * k)), 1), joint="curve")
    return np.asarray(im.resize((W, H), Image.BOX), np.float32) / 255.0


def _bolso_y_correa(out, abrigo, cuerpo, grano, ruido, anclas, shape, forro):
    """Equipo con silueta propia, calculado de las anclas del cuerpo (no de coordenadas): un bolso de cuero a caballo del borde derecho del abrigo, a la altura de la cadera, y la bandolera que sube en diagonal
    por el pecho hasta el hombro. Devuelve (imagen, bolso, correa) con las dos máscaras binarias. El bolso baja la intersección de la silueta con la del original (es equipo nuevo, no cuerpo)."""
    H, W = shape
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    esc = anclas["escala"]
    cintura, menton, c0 = anclas["cintura"], anclas["menton"], anclas["cuello_x"][0]
    bw, bh = 52.0 * esc, 66.0 * esc
    fila = int(min(cintura + 34 * esc, H - 1))
    cols = np.nonzero(abrigo[fila])[0]
    if cols.size == 0:                                                        # el abrigo no llega a la cadera (imagen cortada arriba): sin bolso
        vacio = np.zeros((H, W), bool)
        return out, vacio, vacio
    bx, by = float(cols.max()) + 5.0 * esc, cintura + 9.0 * esc + bh / 2.0
    th = np.deg2rad(-7.0)                                                     # el bolso cuelga de la correa: se ladea hacia afuera
    u = (xx - bx) * np.cos(th) + (yy - by) * np.sin(th)
    v = -(xx - bx) * np.sin(th) + (yy - by) * np.cos(th)
    rr = 8.0 * esc
    qx, qy = np.abs(u) - (bw / 2 - rr), np.abs(v) - (bh / 2 - rr)
    sdf = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - rr            # < 0 adentro
    cuerpo_b = np.clip(0.5 - sdf, 0.0, 1.0) * ~cuerpo
    bolso = cuerpo_b > 0.5
    # ---- bandolera: del borde superior del bolso al hombro izquierdo, con una panza suave
    pa = np.array([bx - bw * 0.32, by - bh / 2.0 + 3.0 * esc])
    pb = np.array([c0 + 10.0 * esc, menton + 10.0 * esc])
    m = (pa + pb) / 2.0
    d = pb - pa
    nrm = np.array([-d[1], d[0]]) / np.linalg.norm(d)
    if nrm[0] > 0:
        nrm = -nrm
    ctrl = m + nrm * 11.0 * esc
    t = np.linspace(0.0, 1.0, 80)[:, None]
    camino = (1 - t) ** 2 * pa + 2 * (1 - t) * t * ctrl + t ** 2 * pb
    ancho = 7.0 * esc
    a_corr = _segmento([tuple(q) for q in camino], ancho, (H, W)) * ~cuerpo * (ndi.binary_dilation(abrigo, iterations=1))
    correa = a_corr > 0.5
    # ---- sombras proyectadas (luz arriba a la izquierda): sobre el abrigo y sobre la pared
    for masc, dx, dy, sg, k in ((a_corr, 2.0, 3.0, 2.0, 0.45), (cuerpo_b, 3.5, 5.0, 3.5, 0.55)):
        desp = ndi.shift(masc, (dy, dx), order=1, mode="nearest")
        cast = ndi.gaussian_filter(desp, sg) * (1.0 - masc) * ~cuerpo
        out = out * (1.0 - k * cast[..., None])
    # ---- cuero de la correa: relieve cilíndrico, puntadas, remache
    hs = _inflar(correa, ancho / 2.0)
    ns = _normales(hs, 0.8)
    ls = np.clip(0.28 + 0.85 * np.clip(ns @ LUZ, 0, 1) + 0.04 * ruido(1.5), 0, 1.1)
    cs = _rampa(ls, [(0.0, (8, 6, 5)), (0.4, (34, 22, 15)), (0.8, (72, 48, 30)), (1.1, (116, 80, 50))]) * (1 + 0.30 * grano[..., None] / 40.0) * (1.0 - 0.62 * forro[..., None])
    dent = ndi.distance_transform_edt(correa)
    punt = correa & (dent > 1.3) & (dent < 2.3) & (((xx + yy) % 4.0) < 2.2)
    cs = np.where(punt[..., None], np.minimum(cs * 1.5 + 8.0, 255), cs)
    out = a_corr[..., None] * cs + (1.0 - a_corr[..., None]) * out
    # ---- cuero del bolso: cuerpo + solapa con su borde curvo, sombra bajo la solapa, puntadas, hebilla de latón
    v_solapa = -bh / 2.0 + 0.40 * bh + 7.0 * esc * (1.0 - np.clip(u / (bw / 2.0), -1, 1) ** 2)
    solapa = bolso & (v < v_solapa)
    hb = _inflar(bolso, 5.0 * esc) + 1.4 * ndi.gaussian_filter(solapa.astype(np.float32), 1.0)
    nb = _normales(hb, 0.8)
    lb = 0.30 + 0.88 * np.clip(nb @ LUZ, 0, 1) + 0.05 * ruido(2.0)
    bajo = np.clip(1.0 - (v - v_solapa) / 6.0, 0.0, 1.0) * (v >= v_solapa)
    lb = lb - 0.34 * bajo - 0.20 * np.clip(1.0 - np.abs(sdf) / 4.0, 0, 1) * (sdf < 0)
    cb = _rampa(np.clip(lb, 0, 1.1), [(0.0, (10, 7, 5)), (0.35, (38, 24, 16)), (0.7, (78, 51, 31)), (1.1, (124, 86, 53))]) * (1 + 0.32 * grano[..., None] / 40.0)
    cb = np.where(solapa[..., None], cb * 1.08, cb)
    dash = (((xx * 0.9 + yy * 0.9) % 4.0) < 2.2)
    punt_b = ((sdf > -4.4) & (sdf < -3.2) & dash) | (np.abs(v - (v_solapa - 3.4)) < 0.7) & dash & solapa
    cb = np.where(punt_b[..., None] & bolso[..., None], np.minimum(cb * 1.5 + 10.0, 255), cb)
    hebilla = (np.abs(u) <= 5.5 * esc) & (np.abs(v - (-bh / 2.0 + 0.40 * bh + 7.0 * esc - 1.0)) <= 4.2 * esc) & bolso
    marco = hebilla & ~((np.abs(u) <= 3.0 * esc) & (np.abs(v - (-bh / 2.0 + 0.40 * bh + 7.0 * esc - 1.0)) <= 1.8 * esc))
    brillo_h = np.clip(0.80 + 0.30 * (-u * 0.5 - (v + bh * 0.4 - 7.0 * esc) * 0.5) / (5.0 * esc), 0.60, 1.05)
    cb = np.where(marco[..., None], LATON * brillo_h[..., None] * 0.95, cb)
    cb = np.where((hebilla & ~marco)[..., None], cb * 0.35, cb)
    out = cuerpo_b[..., None] * cb + (1.0 - cuerpo_b[..., None]) * out
    return out, bolso, correa


def disenar(A: np.ndarray, mk: dict, *, semilla: int = 5, grano: float = 0.42, relieve: float = 1.0, luz_k: float = 0.86, forma: float = 0.0, equipo_nuevo: bool = True) -> dict:
    """A: réplica R1 (H, W, 3) -> {'img': uint8, 'capas': {...}, 'anclas': {...}}. `grano`, `relieve`, `luz_k` y `forma` son los mandos del estilo (los fija `ajustar_estilo` midiendo la propia imagen); `equipo_nuevo=False` deja afuera el bolso y la bandolera (el primer intento: solo ropa, boina y linterna). `forma` ∈ [0, 1] es cuánto de la luz de baja frecuencia del vestido original (la forma del cuerpo bajo la tela: cintura, brazo, pecho) pasa al abrigo. Las anclas salen de las PARTES (no de coordenadas fijas): la cintura, por ejemplo, es el codo del brazo que sostiene el objeto."""
    A = np.asarray(A, np.float32)
    H, W = A.shape[:2]
    faltan = [n for n in PARTES_PEDIDAS if n not in mk or not mk[n].any()]
    if faltan:
        raise ValueError(f"el R2 por capas pide estas partes en el modelo y faltan o están vacías: {', '.join(faltan)}")
    yy, xx = np.mgrid[:H, :W].astype(np.float32)
    rng = np.random.default_rng(semilla)

    def ruido(sigma):
        n = ndi.gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), sigma)
        return n / (n.std() + 1e-6)

    cuerpo, piel = cuerpo_intacto(A, mk)
    pelo, cara, cuello = mk["pelo_y_orejas"], mk["cara"], mk["cuello"]
    menton = int(np.nonzero(cara.any(1))[0].max())
    cuello_x = np.nonzero(cuello.any(0))[0]
    c0, c1 = int(cuello_x.min()), int(cuello_x.max())
    cmid = (c0 + c1) / 2.0
    y_corte = menton - 4                                                    # lo que está por encima del mentón no es ropa (el vestido trae el halo de la silueta alrededor del pelo)
    ropa_vieja = (mk["vestido"] | mk["manga_izquierda"] | mk["manga_derecha"] | mk["cuello_y_broche"]) & ~cuerpo & (yy >= y_corte)
    lab_rv, n_rv = ndi.label(ropa_vieja)
    sueltas = np.zeros_like(ropa_vieja)
    if n_rv > 1:
        tam = ndi.sum(ropa_vieja, lab_rv, range(1, n_rv + 1))
        grande = 1 + int(np.argmax(tam))
        sueltas = ropa_vieja & (lab_rv != grande)
        ropa_vieja = ropa_vieja & (lab_rv == grande)
    manga_l = mk["manga_izquierda"]
    cintura = int(np.nonzero(manga_l.any(1))[0].max()) + 14                 # el codo apoya en la cintura
    base_y = H - 1

    # ---- 1) silueta del abrigo: la falda se abre en campana desde la cintura, las mangas se entallan (se talla la franja exterior de la manga vieja) y la solapa alta sube a los lados del cuello
    equipo_prev = mk["revolver"] | (mk["manos"] & ~piel) | sueltas
    sil_vieja = ropa_vieja | cuerpo | equipo_prev
    d_dentro = ndi.distance_transform_edt(sil_vieja)
    mangas_v = (mk["manga_izquierda"] | mk["manga_derecha"]) & ropa_vieja
    tallado = mangas_v & (d_dentro <= ENTALLE_PX)
    dfuera = ndi.distance_transform_edt(~ropa_vieja)
    xp = np.minimum([y_corte, cintura - 30, cintura + 20, cintura + 60, base_y], base_y).astype(float)
    if not np.all(np.diff(xp) > 0):                                            # imagen corta: los puntos se aprietan contra el borde de abajo
        xp = np.maximum.accumulate(xp) + np.arange(5) * 1e-3
    margen = np.interp(yy[:, 0], xp, [0, 0, 3, 10, CAMPANA_PX])[:, None]
    abrigo = ((dfuera <= np.maximum(margen, 0.5)) & ~cuerpo) | ropa_vieja
    abrigo = _liso(abrigo & ~tallado, 1.5)
    y_top = (menton - 6) - 0.10 * np.abs(xx - cmid)
    solapa = (xx >= c0 - 9) & (xx <= c1 + 9) & (yy >= y_top) & (yy <= menton + 14) & ~cuerpo
    solapa &= ndi.binary_dilation(abrigo, iterations=12)
    abrigo = _liso(abrigo | _liso(solapa, 1.2), 1.6) & ~cuerpo & (yy >= y_top.min())
    abrigo &= ~tallado
    lab_a, n_a = ndi.label(abrigo)
    if n_a > 1:                                                               # piezas sueltas (< 5 % del abrigo): se descartan, no flotan
        tam_a = ndi.sum(abrigo, lab_a, range(1, n_a + 1))
        abrigo = np.isin(lab_a, 1 + np.nonzero(tam_a >= 0.05 * tam_a.max())[0])
    mangas = (mk["manga_izquierda"] | mk["manga_derecha"]) & abrigo
    # lo que la ropa vieja tapaba y el abrigo ya no: pared (el vecino más cercano de afuera, suavizado, con el grano de la imagen)
    sobrante = ndi.binary_dilation(ropa_vieja | sueltas, iterations=2) & ~abrigo & ~cuerpo                # +2 px: el antialias del vestido viejo cae fuera de su polígono
    A_u8 = np.rint(A).astype(np.uint8)
    pared_ext = inpaint_background(A_u8, ndi.binary_dilation(sobrante | abrigo | cuerpo | mk["revolver"] | (mk["manos"] & ~piel), iterations=3)).astype(np.float32)
    grano_pared = grano_del_estilo(A, mk["vestido"] & ~cuerpo & (yy >= cintura - 120), np.random.default_rng(semilla + 1), 3.0)
    fondo = A.copy()
    fondo[sobrante] = pared_ext[sobrante] + grano_pared[sobrante][:, None]

    # ---- 2) relieve y luz
    h = ndi.gaussian_filter(_inflar(abrigo, 46.0), 1.5)
    filas_falda = [y for y in range(min(cintura + 20, base_y - 8), base_y, 8) if abrigo[y].any()] or [int(np.nonzero(abrigo.any(1))[0].max())]
    cx_falda = float(np.mean([np.nonzero(abrigo[y])[0].mean() for y in filas_falda]))
    ang = np.arctan2(xx - cx_falda, np.maximum(yy - cintura + 40.0, 1.0))
    abajo = np.clip((yy - cintura) / 120.0, 0.0, 1.0)
    pliegues = relieve * np.sin(ang * 15.0 + 0.9 * ruido(18)) * (1.2 + 3.4 * abajo) * (yy > cintura)
    w_manga = ndi.gaussian_filter(mangas.astype(np.float32), 3.0)
    codo = np.exp(-((yy - (cintura - 30)) / 22.0) ** 2)
    arrugas = ndi.gaussian_filter(rng.standard_normal((H, W)).astype(np.float32), (1.0, 6.0))
    arrugas /= arrugas.std()
    pecho = relieve * np.sin(xx * 0.09 + 1.6 * ruido(22)) * 0.9 * (yy <= cintura) * (1 - w_manga)
    h = h + pliegues * abrigo + pecho * abrigo + relieve * 2.4 * arrugas * w_manga * codo
    n = _normales(h)
    dif = np.clip(n @ LUZ, 0.0, 1.0)
    dab = ndi.distance_transform_edt(abrigo)
    borde = np.clip(1 - dab / 9.0, 0, 1)
    filo = (dab < 3.0) * (xx > xx[abrigo].mean())
    oclusion = np.clip((ndi.gaussian_filter(h, 6.0) - h) / 3.0, 0, 1)
    luz = 0.30 + luz_k * dif - 0.30 * borde + 0.10 * filo - 0.08 * abajo - 0.30 * oclusion
    luz = np.clip(luz * (1 + 0.05 * ruido(30)), 0, 1.15)
    col = _rampa(luz, [(0.0, (9, 14, 14)), (0.30, (34, 18, 22)), (0.62, (84, 34, 36)), (0.90, (126, 64, 54)), (1.15, (164, 102, 82))])
    if forma > 0:
        col = col * (sombreado_heredado(A, mk, ropa_vieja) ** forma)[..., None]
    sombra = np.clip(1.0 - luz / 0.6, 0.0, 1.0)[..., None]                   # gradación de la escena: las sombras se van al verde oscuro
    col = col + sombra * np.array([-6.0, 10.0, 8.0], np.float32)

    # ---- 2b) forro del cuello: sombra de la solapa sobre la tela que rodea el cuello y el mentón (la piel no se toca)
    d_cuello = ndi.distance_transform_edt(~(cuello | (cara & (yy >= menton - 6))))
    forro = np.clip(1.0 - d_cuello / 7.0, 0.0, 1.0) ** 1.3
    col = col * (1.0 - 0.62 * forro[..., None])

    # ---- 3) grano del estilo (medido en el vestido de la imagen)
    vest = mk["vestido"] & ~cuerpo & (yy >= cintura - 120)
    grano_k, grano = grano, grano_del_estilo(A, vest, rng)
    col = col * (1 + grano_k * grano[..., None] / 40.0)
    out = _componer(fondo, col, abrigo)

    # ---- 4) detalles con su relieve: puños siguiendo la mano, costura, solapas, cinturón, hebilla, botones
    d_mano = ndi.distance_transform_edt(~piel)
    puno = manga_l & abrigo & (d_mano <= 15)
    hp = _inflar(puno, 7.0)
    lp = np.clip(0.3 + 0.9 * np.clip(np.gradient(-ndi.gaussian_filter(hp, 0.8), axis=0) * 0.7 + 0.45, 0, 1), 0, 1.1)
    cp = _rampa(lp, [(0.0, (5, 6, 6)), (0.5, (26, 18, 14)), (1.1, (70, 50, 36))]) * (1 + 0.5 * grano[..., None] / 40.0)
    out = _componer(out, cp, puno)
    out[manga_l & abrigo & (np.abs(d_mano - 15.5) < 0.7)] *= 0.5
    cx = np.array([cmid + (cx_falda - cmid) * float(np.clip((y - menton) / max(cintura - menton, 1), 0, 1)) ** 2 * (3 - 2 * float(np.clip((y - menton) / max(cintura - menton, 1), 0, 1))) for y in range(H)])
    eje = [(float(cx[y]), float(y)) for y in range(menton + 14, base_y + 1, 6)]
    costura = _linea(eje, 2, (W, H)) & abrigo
    out[costura] *= 0.62
    luz_costura = _linea([(x + 2.0, y) for x, y in eje], 1, (W, H)) & abrigo & ~costura
    out[luz_costura] = np.minimum(out[luz_costura] * 1.25 + 4.0, 255)
    yb = cintura + 0.0012 * (xx - cx_falda) ** 2
    cinto = (np.abs(yy - yb) <= 7) & abrigo & ~mangas
    hb = _inflar(cinto, 7.0)
    lb = np.clip(0.30 + 0.9 * (np.gradient(-ndi.gaussian_filter(hb, 0.8), axis=0) * 0.5 + 0.5), 0, 1.1)
    cb = _rampa(lb, [(0.0, (6, 6, 6)), (0.5, (30, 18, 14)), (1.1, (80, 52, 32))]) * (1 + 0.4 * grano[..., None] / 40.0)
    a_cinto = (np.clip(7.5 - np.abs(yy - yb), 0.0, 1.0) * (abrigo & ~mangas))[..., None]       # borde antialias continuo (la banda curva por la campana de la falda)
    out = a_cinto * cb + (1.0 - a_cinto) * out
    pespunte = 0.5 * np.clip(1.1 - np.abs(yy - (yb - 4.5)), 0, 1) + 0.5 * np.clip(1.1 - np.abs(yy - (yb + 4.5)), 0, 1)       # pespuntes con borde antialias
    out = out * (1.0 + pespunte[..., None] * a_cinto)
    hx = cx_falda - 2
    hebilla = (np.abs(xx - hx) <= 9) & (np.abs(yy - cintura) <= 8) & abrigo
    anillo = hebilla & ~((np.abs(xx - hx) <= 5) & (np.abs(yy - cintura) <= 4))
    out[anillo] = (150, 118, 52)
    out[hebilla & ~anillo] *= 0.5
    for y in list(range(menton + 36, cintura - 12, 22)) + list(range(cintura + 26, base_y - 6, 26)):
        for sg in (-1, 1):
            bx, by = float(cx[y]) + sg * 9, float(y)
            d = np.hypot(xx - bx, yy - by)
            bt = (d <= 3.2) & abrigo
            sombra_b = (np.hypot(xx - bx - 1.2, yy - by - 1.6) <= 3.8) & abrigo & ~bt
            out[sombra_b] *= 0.7
            tono = np.clip(0.55 + 0.45 * (-(xx - bx) * 0.5 - (yy - by) * 0.7) / 3.2, 0.2, 1.0)
            out[bt] = LATON * tono[bt][:, None] * 0.9
            out[(np.hypot(xx - (bx - 1.0), yy - (by - 1.2)) <= 1.0) & bt] = (236, 214, 150)

    detalles = cinto | hebilla | costura | luz_costura | puno
    for y in list(range(menton + 36, cintura - 12, 22)) + list(range(cintura + 26, base_y - 6, 26)):
        for sg in (-1, 1):
            detalles |= np.hypot(xx - (float(cx[y]) + sg * 9), yy - float(y)) <= 5.5
    detalles = ndi.binary_dilation(detalles, iterations=2) & abrigo

    # ---- 4b) equipo nuevo con silueta propia: bolso de cuero a caballo del borde del abrigo + bandolera
    cima0 = int(np.nonzero(pelo.any(1))[0].min())
    esc = max((menton - cima0) / 88.0, 0.3)
    anclas_b = {"escala": esc, "cintura": cintura, "menton": menton, "cuello_x": [c0, c1]}
    if equipo_nuevo:
        rng_b = np.random.default_rng(semilla + 7)                           # su propio azar: encender o apagar el equipo no cambia el grano de la boina ni de nada más

        def ruido_b(sigma):
            n = ndi.gaussian_filter(rng_b.standard_normal((H, W)).astype(np.float32), sigma)
            return n / (n.std() + 1e-6)
        out, bolso, correa = _bolso_y_correa(out, abrigo, cuerpo, grano, ruido_b, anclas_b, (H, W), forro)
    else:
        bolso = correa = np.zeros((H, W), bool)
    if equipo_nuevo:
        detalles |= (ndi.binary_dilation(correa, iterations=8) | ndi.binary_dilation(bolso, iterations=14)) & abrigo         # la correa, el bolso y sus sombras proyectadas no son «tela»

    # ---- 5) la linterna toma el lugar del revólver; el tubo sigue por detrás de los dedos
    rev = mk["revolver"]
    ys, xs = np.nonzero(rev)
    pts = np.stack([xs, ys], 1).astype(np.float64)
    c = pts.mean(0)
    eje_rev = np.linalg.svd(pts - c, full_matrices=False)[2][0]
    if eje_rev[1] < 0:
        eje_rev = -eje_rev
    ext = (pts - c) @ eje_rev
    p0 = c + eje_rev * ext.min()
    p1 = c + eje_rev * (ext.max() + 26.0)                                      # baja por la empuñadura hasta debajo del puño
    ax = (p1 - p0) / np.linalg.norm(p1 - p0)
    rel = np.stack([xx - p0[0], yy - p0[1]], -1)
    t = rel @ ax
    s = rel @ np.array([-ax[1], ax[0]])
    largo = float(np.linalg.norm(p1 - p0))
    radio = np.where(t < 18, 8.4, 5.4)
    dentro = (t >= 0) & (t <= largo) & (np.abs(s) <= radio)
    nxs = np.clip(s / radio, -1, 1)
    nrm = np.stack([nxs * (-ax[1]), nxs * ax[0], np.sqrt(1 - nxs ** 2)], -1)
    ld = np.clip(nrm @ LUZ, 0, 1)
    hv = LUZ + np.array([0, 0, 1.0], np.float32)
    hv /= np.linalg.norm(hv)
    espec = np.clip(nrm @ hv, 0, 1) ** 20
    lc = np.clip(0.22 + 0.78 * ld, 0, 1)
    metal = _rampa(lc + 0.7 * espec, [(0.0, (5, 6, 7)), (0.4, (28, 30, 34)), (0.8, (84, 90, 98)), (1.4, (214, 220, 226))])
    metal = np.where(((np.sin(t * 1.3) > 0.55) & (t > 30) & (t < 70))[..., None], metal * 0.72, metal)
    metal = np.where(((t > 15) & (t < 19.5))[..., None], metal * 0.55 + np.array([40, 34, 20], np.float32), metal)
    equipo_viejo = equipo_prev
    hueco = ndi.binary_dilation(equipo_viejo, iterations=4) & ~cuerpo & ~abrigo                           # +4 px: el halo suave del revólver viejo cae fuera de su polígono
    out[hueco] = (pared_ext + grano_pared[..., None])[hueco]
    obj = dentro & ~piel & ~cara & ~pelo
    metal = np.where((t < 4.0)[..., None], np.array([255, 246, 214], np.float32), metal)
    radio_f = 5.4 + 3.0 * np.clip(18.5 - t, 0.0, 1.0)                           # el escalón del cabezal al tubo, a subpíxel
    a_obj = np.clip(radio_f - np.abs(s) + 0.5, 0.0, 1.0) * np.clip(t + 0.5, 0.0, 1.0) * np.clip(largo - t + 0.5, 0.0, 1.0) * ~(piel | cara | pelo)
    out = a_obj[..., None] * metal + (1.0 - a_obj[..., None]) * out
    halo = np.exp(-(np.hypot(xx - p0[0], yy - p0[1]) / 20.0) ** 2)
    libre = ~(cuerpo | abrigo | obj)
    out = np.where(libre[..., None], out + (halo * 90)[..., None] * np.array([1.0, 0.94, 0.72], np.float32), out)

    # ---- 6) boina de paño sobre la coronilla: se pega a la cabeza (el cerco baja a los lados y sube al frente) y no toca la cara
    cima = int(np.nonzero(pelo.any(1))[0].min())
    cols = np.nonzero(pelo[cima:cima + 10].any(0))[0]
    cxm = (cols.min() + cols.max()) / 2.0
    th = np.deg2rad(-9.0)
    u = (xx - (cxm + 5)) * np.cos(th) + (yy - (cima + 17)) * np.sin(th)
    v = -(xx - (cxm + 5)) * np.sin(th) + (yy - (cima + 17)) * np.cos(th)
    cara_top = np.where(cara.any(0), np.argmax(cara, 0), 9999).astype(np.float32)
    cerco = np.minimum(cara_top[None, :] - 2.0, cima + 40.0 + 0.010 * (xx - cxm) ** 2)
    boina = (((u / 47.0) ** 2 + (v / 19.0) ** 2) <= 1.0) & (yy <= cerco) & ~cara & ~cuello
    boina |= np.hypot(xx - (cxm + 1), yy - (cima - 4)) <= 2.8                  # el rabillo
    boina = _liso(boina, 0.9)
    boina &= ~cara
    hg = ndi.gaussian_filter(_inflar(boina, 22.0), 0.8)
    lg = np.clip(0.26 + 0.86 * np.clip(_normales(hg) @ LUZ, 0, 1) + 0.05 * ruido(2), 0, 1.2)
    cg = _rampa(lg, [(0.0, (9, 12, 11)), (0.4, (36, 44, 38)), (0.8, (78, 90, 70)), (1.2, (126, 138, 108))]) * (1 + 0.7 * grano[..., None] / 40.0)
    out = _componer(out, cg, boina)
    banda = boina & (yy > cerco - 6.0)
    out[banda] *= 0.62

    # ---- 7) el cuerpo queda como estaba (salvo la coronilla tapada por la boina)
    tocar = cuerpo & ~boina
    out[tocar] = A[tocar]
    out = np.clip(out, 0, 255)
    silueta = abrigo | boina | obj | cuerpo | bolso | correa
    return {"img": np.rint(out).astype(np.uint8), "capas": {"abrigo": abrigo, "boina": boina, "linterna": obj, "bolso": bolso, "correa": correa, "cuerpo": cuerpo, "ropa_vieja": ropa_vieja, "equipo_viejo": equipo_viejo, "detalles": detalles, "silueta": silueta},
            "anclas": {"menton": menton, "cintura": cintura, "cuello_x": [c0, c1], "eje_falda_x": round(cx_falda, 1), "escala": round(esc, 3), "linterna": [[round(float(p0[0]), 1), round(float(p0[1]), 1)], [round(float(p1[0]), 1), round(float(p1[1]), 1)]]}}


def tela(capas: dict, erosion: int = 5):
    """Solo la tela del abrigo (sin cinturón, botones, costura ni puño), a más de `erosion` px del borde: lo que se compara contra el vestido original."""
    return ndi.binary_erosion(capas["abrigo"] & ~capas["detalles"], iterations=erosion)


def ajustar_estilo(A, mk, *, semilla: int = 5, grano=(0.18, 0.25, 0.3, 0.45), relieve=(0.4, 0.5, 0.65, 0.9), luz_k=(0.6, 0.8, 1.0), forma=(0.0, 0.8, 0.9)) -> dict:
    """Aprende los mandos del estilo MIDIENDO la imagen: prueba la grilla y se queda con el diseño cuya TELA tiene los descriptores retenidos (pendiente espectral, gradientes, coherencia, contraste
    local 2/4/8/16) más cerca de los del vestido original. -> {'mandos', 'distancia', 'tabla': [(mandos, distancia)], 'borde_de_la_grilla': {mando: 'min'|'max'}, 'resultado': disenar(...)}. `borde_de_la_grilla` nombra los mandos cuyo mejor valor cae en un extremo de la grilla (el óptimo puede estar más allá: se informa, no se persigue). OJO: la distancia que queda es el RESIDUO de este ajuste
    (la misma medida que se optimiza); lo que la hace creíble son los controles (ruido blanco, abrigo liso, otra textura de la imagen) y la medida independiente sobre las pinceladas finales."""
    from . import descriptores as D
    A = np.asarray(A, np.float32)
    ref = D.retenidos(np.rint(A).astype(np.uint8), ndi.binary_erosion(mk["vestido"] & ~cuerpo_intacto(A, mk)[0], iterations=5))
    tabla, mejor = [], None
    for g in grano:
        for r in relieve:
            for lk in luz_k:
                for f in forma:
                    res = disenar(A, mk, semilla=semilla, grano=g, relieve=r, luz_k=lk, forma=f)
                    d = D.distancia_retenidos(ref, D.retenidos(res["img"], tela(res["capas"])))
                    tabla.append(({"grano": g, "relieve": r, "luz_k": lk, "forma": f}, round(float(d), 4)))
                    if mejor is None or d < mejor[0]:
                        mejor = (d, {"grano": g, "relieve": r, "luz_k": lk, "forma": f}, res)
    grillas = {"grano": grano, "relieve": relieve, "luz_k": luz_k, "forma": forma}
    borde = {k: ("min" if mejor[1][k] == min(v) else "max") for k, v in grillas.items() if len(v) > 1 and mejor[1][k] in (min(v), max(v))}
    return {"mandos": mejor[1], "distancia": round(float(mejor[0]), 4), "tabla": tabla, "borde_de_la_grilla": borde, "resultado": mejor[2]}


# ------------------------------------------------------------------------------------------------------------------ medidas (cada una puede FALLAR; los controles están en las pruebas y en el informe)
def _lab(u8):
    from ..character.replica import seer
    return seer.to_lab100(np.asarray(u8, np.uint8))


def paleta_compartida(a_u8, ma, b_u8, mb, paso: float = 12.0) -> float:
    """Intersección de histogramas (0 = nada en común, 1 = igual) de los colores de dos zonas, en cajas de `paso` unidades de Lab. Es la medida de «misma paleta»."""
    def hist(u8, m):
        q = np.floor(_lab(u8)[m] / paso).astype(int)
        k, c = np.unique(q, axis=0, return_counts=True)
        return {tuple(x): v / c.sum() for x, v in zip(k, c)}
    ha, hb = hist(a_u8, ma), hist(b_u8, mb)
    return float(sum(min(v, hb.get(k, 0.0)) for k, v in ha.items()))


def correlacion_de_estructura(a_u8, b_u8, mask, sigma: float = 1.0) -> float:
    """Pearson de la magnitud del gradiente (luminancia) de dos imágenes dentro de `mask`: ≈ 1 si la segunda es la primera recoloreada (mismos bordes, mismos pliegues); baja si la estructura es otra."""
    def grad(u8):
        g = np.asarray(u8, np.float64) @ np.array([0.299, 0.587, 0.114])
        g = ndi.gaussian_filter(g, sigma)
        return np.hypot(ndi.sobel(g, 0), ndi.sobel(g, 1))
    ga, gb = grad(a_u8)[mask], grad(b_u8)[mask]
    if ga.std() < 1e-9 or gb.std() < 1e-9:
        return 0.0
    return float(np.corrcoef(ga, gb)[0, 1])


def componentes(mask, minimo: int = 12) -> int:
    lab, n = ndi.label(mask)
    return int(sum(1 for i in range(1, n + 1) if (lab == i).sum() >= minimo))


def flotantes(mask, apoyo, minimo: int = 12, holgura: int = 2) -> int:
    """Piezas de `mask` (de al menos `minimo` px) que no tocan nada de `apoyo` (a `holgura` px): lo que flota. Un objeto tapado por los dedos puede verse en dos trozos y ninguno flota: ambos tocan la mano."""
    lab, n = ndi.label(mask)
    return int(sum(1 for i in range(1, n + 1) if (lab == i).sum() >= minimo and not (ndi.binary_dilation(lab == i, iterations=holgura) & apoyo).any()))


def medir(A_u8, R2_u8, capas: dict, mk: dict) -> dict:
    """Las medidas del R2 contra la réplica original `A_u8` (mismo tamaño). `capas`: lo que devuelve `disenar` (con la silueta ORIGINAL en `silueta_original` si se la pasa; si no, la unión de las partes)."""
    from . import descriptores as D
    cuerpo, abrigo, boina, lint = capas["cuerpo"], capas["abrigo"], capas["boina"], capas["linterna"]
    ropa_vieja = capas["ropa_vieja"]
    sil_a = capas.get("silueta_original")
    if sil_a is None:
        sil_a = np.zeros_like(cuerpo)
        for k in ("vestido", "manga_izquierda", "manga_derecha", "cuello_y_broche", "manos", "revolver", "cara", "pelo_y_orejas", "cuello"):
            sil_a |= mk[k]
    sil_b = capas["silueta"]
    toca = cuerpo & ~boina
    d = np.abs(np.asarray(R2_u8, np.int16) - np.asarray(A_u8, np.int16)).max(-1)
    de_cuerpo = np.linalg.norm(_lab(R2_u8) - _lab(A_u8), axis=2)[toca]
    ropa_nueva = abrigo | boina | lint
    bolso, correa = capas.get("bolso", np.zeros_like(abrigo)), capas.get("correa", np.zeros_like(abrigo))
    equipo = bolso | correa
    sil_0 = abrigo | boina | lint | cuerpo                                    # la silueta sin el equipo nuevo (la del primer intento: solo ropa, boina y linterna)
    prendas_a = sil_a & ~cuerpo
    prendas_b = ropa_nueva | equipo
    interior_vieja = ndi.binary_erosion(mk["vestido"] & ~cuerpo, iterations=5)
    interior_nueva = tela(capas)
    ret_v, ret_n = D.retenidos(np.asarray(A_u8), interior_vieja), D.retenidos(np.asarray(R2_u8), interior_nueva)
    comun = ropa_vieja & abrigo & ndi.binary_erosion(abrigo, iterations=3)
    return {
        "cuerpo_px": int(toca.sum()), "cuerpo_px_cambiados": int((d[toca] > 0).sum()), "cuerpo_de_medio": round(float(de_cuerpo.mean()), 3), "cuerpo_de_p95": round(float(np.percentile(de_cuerpo, 95)), 3),
        "silueta_iou_con_la_original": round(float((sil_a & sil_b).sum() / max(1, (sil_a | sil_b).sum())), 4),
        "silueta_px": {"original": int(sil_a.sum()), "nueva": int(sil_b.sum())},
        "silueta_iou_sin_bolso_ni_correa": round(float((sil_a & sil_0).sum() / max(1, (sil_a | sil_0).sum())), 4),
        "silueta_iou_solo_prendas_y_equipo": round(float((prendas_a & prendas_b).sum() / max(1, (prendas_a | prendas_b).sum())), 4),
        "paleta_compartida_ropa": round(paleta_compartida(A_u8, ropa_vieja, R2_u8, abrigo), 3),
        "retenidos": {"distancia": round(D.distancia_retenidos(ret_v, ret_n), 4), "vestido": {k: round(v, 4) for k, v in ret_v.items()}, "abrigo": {k: round(v, 4) for k, v in ret_n.items()}},
        "estructura_correlacion": round(correlacion_de_estructura(A_u8, R2_u8, comun), 3),
        "piezas": {"abrigo": componentes(abrigo), "boina": componentes(boina), "linterna": componentes(lint), "bolso": componentes(bolso), "correa": componentes(correa)},
        "flotantes": {"abrigo": flotantes(abrigo, cuerpo | boina), "boina": flotantes(boina, cuerpo | abrigo), "linterna": flotantes(lint, cuerpo | abrigo), "bolso": flotantes(bolso, cuerpo | abrigo), "correa": flotantes(correa, cuerpo | abrigo | bolso)},
        "ropa_nueva_px": int(ropa_nueva.sum()), "equipo_nuevo_px": int(equipo.sum()), "ropa_vieja_px": int(ropa_vieja.sum()),
    }


# ------------------------------------------------------------------------------------------------------------------ demostración completa (reproducible)
def _controles(A, R2, capas, mk) -> dict:
    """Los controles negativos de las medidas, calculados sobre la propia imagen (cada uno tiene que dar el resultado que lo hace servir)."""
    from . import descriptores as D
    cuerpo, abrigo, viejo = capas["cuerpo"], capas["abrigo"], capas["ropa_vieja"]
    ref = D.retenidos(A, ndi.binary_erosion(mk["vestido"] & ~cuerpo, iterations=5))
    tela_m = tela(capas)
    rng = np.random.default_rng(0)
    base = ndi.gaussian_filter(R2.astype(np.float32), (4, 4, 0))
    sd = float((R2.astype(np.float32) - base)[tela_m].std())
    blanco = base.copy()
    blanco[tela_m] += rng.standard_normal((int(tela_m.sum()), 1)) * sd
    liso = np.where(abrigo[..., None], base, R2.astype(np.float32))
    H, W = A.shape[:2]
    yy, xx = np.mgrid[:H, :W]
    pared = ndi.binary_erosion(~ndi.binary_dilation(capas["silueta"], iterations=10) & (yy < 0.7 * H), iterations=3)
    d = lambda img, m: round(float(D.distancia_retenidos(ref, D.retenidos(np.clip(img, 0, 255).astype(np.uint8), m))), 4)  # noqa: E731
    rec = A.astype(np.float32).copy()
    rec[viejo] = rec[viejo][:, ::-1]
    rec = np.clip(rec, 0, 255).astype(np.uint8)
    comun = viejo & abrigo & ndi.binary_erosion(abrigo, iterations=3)
    return {"retenidos_vestido_contra_si_mismo": d(A, ndi.binary_erosion(mk["vestido"] & ~cuerpo, iterations=5)), "retenidos_con_ruido_blanco_del_mismo_desvio": d(blanco, tela_m),
            "retenidos_con_el_abrigo_liso": d(liso, tela_m), "retenidos_contra_otra_textura_de_la_imagen_pared": d(A, pared) if pared.sum() > 500 else None,
            "estructura_del_control_recoloreado": round(correlacion_de_estructura(A, rec, comun), 3), "paleta_del_control_recoloreado": round(paleta_compartida(A, viejo, rec, viejo), 3),
            "paleta_del_vestido_contra_si_mismo": round(paleta_compartida(A, viejo, A, viejo), 3),
            "cuerpo_px_cambiados_con_el_cuerpo_corrido_1px": int((np.abs(np.roll(R2, 1, 1).astype(np.int16) - A.astype(np.int16)).max(-1)[cuerpo & ~capas["boina"]] > 0).sum())}


def regiones_del_informe(r: dict, mk: dict, shape) -> dict:
    """Cajas [x0, y0, x1, y1] donde el informe del ajuste mide por separado (cara, boina, linterna, pecho y falda del abrigo). Salen de las capas y de las anclas del diseño, no de coordenadas fijas."""
    c, anc = r["capas"], r["anclas"]
    H, W = shape

    def caja(m, pad):
        ys, xs = np.nonzero(m)
        return [max(int(xs.min()) - pad, 0), max(int(ys.min()) - pad, 0), min(int(xs.max()) + 1 + pad, W), min(int(ys.max()) + 1 + pad, H)]

    def filas(m, y0, y1):
        f = np.zeros_like(m)
        f[max(y0, 0):max(y1, 0)] = m[max(y0, 0):max(y1, 0)]
        return f
    reg = {"cara": caja(mk["cara"], 2), "boina": caja(c["boina"], 2), "linterna": caja(c["linterna"], 2)}
    if c["bolso"].any():
        reg["bolso"] = caja(c["bolso"], 2)
    return {**reg,
            "abrigo_pecho": caja(filas(c["abrigo"], anc["menton"] + 10, anc["cintura"] - 20), 0), "falda": caja(filas(c["abrigo"], anc["cintura"] + 20, H), 0)}


def hoja_de_tres(paneles, rotulos, caja, salida, k: int = 2):
    """Hoja lado a lado de los `paneles` (arreglos RGB del mismo tamaño) recortados a `caja` = (x0, y0, x1, y1) y ampliados `k` veces, cada uno con su rótulo."""
    from PIL import ImageFont
    fuente = None
    for ruta in ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf", "DejaVuSans.ttf"):
        try:
            fuente = ImageFont.truetype(ruta, 15)
            break
        except OSError:
            continue
    fuente = fuente or ImageFont.load_default()
    hojas = []
    for arr, rot in zip(paneles, rotulos):
        c = Image.fromarray(np.asarray(arr, np.uint8)).crop(tuple(caja)).resize(((caja[2] - caja[0]) * k, (caja[3] - caja[1]) * k), Image.LANCZOS)
        p = Image.new("RGB", (c.width, c.height + 30), (24, 24, 24))
        ImageDraw.Draw(p).text((8, 6), rot, fill=(235, 235, 235), font=fuente)
        p.paste(c, (0, 30))
        hojas.append(p)
    lienzo = Image.new("RGB", (sum(p.width for p in hojas) + 8 * (len(hojas) - 1), max(p.height for p in hojas)), (255, 255, 255))
    x = 0
    for p in hojas:
        lienzo.paste(p, (x, 0))
        x += p.width + 8
    lienzo.save(salida)
    return lienzo.size


def demo(modelo_gz, salida, *, ajustar_pinceladas: bool = True, mandos: dict | None = None, ref_png=None, original=None) -> dict:
    """De la réplica R1 (modelo de pinceladas, gz) al R2: repinta R1 SIN la imagen, calibra el estilo contra el vestido, diseña la ropa nueva, mide con controles y (opcional) la ajusta a pinceladas con el pintor de
    siempre y la sella repintando el modelo sin la imagen. Deja en `salida` el objetivo, el R2, la hoja de comparación y las medidas. `ref_png`: R1 ya repintada (si no, se repinta: ≈ 35 s).
    `original`: la imagen de referencia del usuario (solo para la hoja «original | R1 | R2»; el modelo nunca la ve)."""
    import gzip
    import json
    import time

    from ..character.replica import model as M
    from ..character.replica import paint, report
    salida = __import__("pathlib").Path(salida)
    salida.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    with gzip.open(modelo_gz, "rt", encoding="utf-8") as f:
        modelo = M.expand(json.load(f))
    A = np.asarray(Image.open(ref_png).convert("RGB")) if ref_png else paint.repaint_painted(modelo)
    mk, _ = rasterizar(modelo)
    aj = ajustar_estilo(A, mk) if mandos is None else {"mandos": mandos, "distancia": None, "tabla": []}
    r = disenar(A, mk, **aj["mandos"])
    objetivo = r["img"]
    Image.fromarray(objetivo).save(salida / "img2_realista_R2_objetivo.png")
    out = {"mandos": aj["mandos"], "calibracion": {"distancia_retenidos": aj["distancia"], "grilla": len(aj["tabla"]), "peor_de_la_grilla": max((d for _, d in aj["tabla"]), default=None), "borde_de_la_grilla": aj.get("borde_de_la_grilla", {})},
           "diseno": medir(A, objetivo, r["capas"], mk), "controles": _controles(A, objetivo, r["capas"], mk), "anclas": r["anclas"]}
    final = objetivo
    if ajustar_pinceladas:
        c = r["capas"]
        regiones = regiones_del_informe(r, mk, A.shape[:2])
        rep = report.replicate_painted(salida / "img2_realista_R2_objetivo.png", None, salida, name="img2_realista_R2", mask=c["silueta"], regions=regiones, do_verify=True)
        final = np.asarray(Image.open(salida / "img2_realista_R2_replica.png").convert("RGB"))
        de_cuerpo = np.linalg.norm(_lab(final) - _lab(A), axis=2)[c["cuerpo"] & ~c["boina"]]
        out["pinceladas"] = {"pinceladas": rep["pinceladas"], "segundos": rep["segundos_de_entrenamiento"], "final": rep["final"], "metas_cumplidas": rep["metas_cumplidas"], "verify": rep["verify"],
                             "cuerpo_tras_repintar": {"de_medio": round(float(de_cuerpo.mean()), 3), "de_p95": round(float(np.percentile(de_cuerpo, 95)), 3)},
                             "medidas_del_resultado_final": medir(A, final, c, mk)}
    Image.fromarray(np.concatenate([A, final], 1)).save(salida / "img2_realista_R1_y_R2.png")
    if original is not None:
        ys_, xs_ = np.nonzero(r["capas"]["silueta"] | mk["vestido"] | mk["manos"] | mk["revolver"])
        caja_h = (max(int(xs_.min()) - 25, 0), 0, min(int(xs_.max()) + 26, A.shape[1]), A.shape[0])
        hoja_de_tres([np.asarray(Image.open(original).convert("RGB")), A, final], ["Original (referencia)", "R1: réplica por pinceladas", "R2: mismo cuerpo, ropa y equipo nuevos"], caja_h, salida / "img2_realista_R1_R2_hoja.png")
    out["segundos_totales"] = round(time.time() - t0)
    (salida / "img2_realista_R2_puertas.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=float), encoding="utf-8")
    return out


if __name__ == "__main__":                                                                  # python -m kernel_ai.style.ropa_pintada MODELO.replica.json.gz SALIDA/  [--sin-pinceladas]
    import sys
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if len(args) != 2:
        raise SystemExit("uso: python -m kernel_ai.style.ropa_pintada MODELO.replica.json.gz CARPETA_DE_SALIDA [--sin-pinceladas]")
    res = demo(args[0], args[1], ajustar_pinceladas="--sin-pinceladas" not in sys.argv)
    print(__import__("json").dumps({k: v for k, v in res.items() if k != "anclas"}, ensure_ascii=False, indent=1, default=float)[:4000])
