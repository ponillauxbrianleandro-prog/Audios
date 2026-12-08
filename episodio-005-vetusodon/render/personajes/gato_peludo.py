#!/usr/bin/env python3
"""Gato gordo y peludo (la nueva mascota del canal) — dibujado por código con skia, en el estilo del dibujo del autor (ronda 4).

Reglas del diseño del autor, que este módulo hace cumplir (y `verificar.py gato` mide):
  · mismos colores que el libro (PAL: granate de la tapa, crema de las hojas, dorado de la mano, verde-negro de los ojos y el «3»)
  · pelaje de color crema-de-hojas en cachetes, panza y muslos; las patas NO llevan pelo (echado en «pan» parece un libro en reposo; parado, un libro con patas)
  · en el pecho (de frente) y el costado (de perfil): pata de oso dorada de 6 almohadillas con el «3» (que sigue siendo un 3)
  · estilos intercambiables con la misma paleta y el mismo carisma: peluche (astillas planas, ojos grandes: el dibujo del autor), realista (mechones redondeados,
    ojos chicos, sombreado suave), toon3d (formas lisas con brillo) y variantes «meme» genéricas por proporciones (hamster_triste, shiba_reojo, capibara_zen)

Cuerpo en perfil (mira a +x) con la cabeza de 3/4 hacia la cámara (como en los dibujos animados): se ven los dos ojos aunque el cuerpo esté de lado.
Unidad: 1,0 = largo del cuerpo; el origen es el suelo bajo el centro del cuerpo (y hacia arriba al construir; skia usa y hacia abajo y se convierte al dibujar).

  from gato_peludo import Gato
  g = Gato(estilo="realista", px=420)            # px = alto de pantalla de 1,0 unidad
  img = g.dibujar(pose, ancho, alto, ancla=(x, y_suelo))   → RGBA uint8 (alto, ancho, 4)
"""
import math
import numpy as np
import skia

PAL = dict(
    granate=(86, 42, 41), granate_osc=(66, 32, 32), granate_cla=(104, 52, 50), granate_prof=(52, 26, 27),
    crema=(179, 172, 160), crema_osc=(150, 143, 133),
    oro=(182, 168, 64), oro_osc=(140, 128, 48),
    tinta=(28, 42, 41), oliva=(134, 132, 64), nariz=(60, 34, 30), ceja=(74, 8, 8), blanco=(250, 250, 250), lengua=(120, 52, 52),
)


def desmultiplicar(img):
    """RGBA premultiplicado (skia) → RGBA directo uint8."""
    a = img[..., 3:4].astype(np.float32)
    rgb = np.where(a > 0, img[..., :3].astype(np.float32) * 255.0 / np.maximum(a, 1), 0)
    return np.concatenate([np.clip(rgb, 0, 255).astype(np.uint8), img[..., 3:4]], axis=2)


def col(c, a=255, k=1.0):
    return skia.Color(int(max(0, min(255, c[0] * k))), int(max(0, min(255, c[1] * k))), int(max(0, min(255, c[2] * k))), int(a))


def mezcla(a, b, t):
    return tuple(a[i] * (1 - t) + b[i] * t for i in range(3))


# ----------------------------------------------------------------------------------------------------------------------------- estilos
ESTILOS = {
    "peluche": dict(pelo="astillas", largo=1.0, ojo=1.0, brillo=2, sombreado=0.0, cejas=True, hojas=True, contorno=0.0, cabeza=1.0, cuerpo=(1.0, 1.0), orejas=1.0, mejillas=1.0, iris=1.0),
    "realista": dict(pelo="mechones", largo=0.85, ojo=0.66, brillo=1, sombreado=0.55, cejas=False, hojas=False, contorno=0.0, cabeza=1.0, cuerpo=(1.0, 1.0), orejas=1.0, mejillas=1.0, iris=1.0),
    "toon3d": dict(pelo="liso", largo=0.45, ojo=0.85, brillo=2, sombreado=0.35, cejas=False, hojas=False, contorno=0.014, cabeza=1.05, cuerpo=(0.97, 1.03), orejas=1.0, mejillas=1.0, iris=1.0),
    "hamster_triste": dict(pelo="mechones", largo=0.6, ojo=1.15, brillo=2, sombreado=0.3, cejas=True, hojas=False, contorno=0.01, cabeza=1.32, cuerpo=(0.92, 1.08), orejas=0.45, mejillas=1.5, iris=1.0),
    "shiba_reojo": dict(pelo="astillas", largo=0.8, ojo=0.7, brillo=1, sombreado=0.2, cejas=True, hojas=True, contorno=0.0, cabeza=1.12, cuerpo=(1.0, 0.95), orejas=0.75, mejillas=1.2, iris=1.0, reojo=True),
    "capibara_zen": dict(pelo="liso", largo=0.4, ojo=0.4, brillo=0, sombreado=0.3, cejas=False, hojas=False, contorno=0.01, cabeza=1.1, cuerpo=(1.12, 0.92), orejas=0.4, mejillas=1.0, iris=1.0, zen=True),
}


# ----------------------------------------------------------------------------------------------------------------------------- geometría
def spline_cerrada(pts, n=160, tension=0.5):
    """Catmull-Rom cerrada → (n,2)."""
    P = np.asarray(pts, float)
    m = len(P)
    out = []
    por = n / m
    for i in range(m):
        p0, p1, p2, p3 = P[(i - 1) % m], P[i], P[(i + 1) % m], P[(i + 2) % m]
        for k in range(int(round(por))):
            t = k / round(por)
            t2, t3 = t * t, t * t * t
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 + (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
    return np.array(out)


def spline_abierta(pts, n=40):
    P = np.asarray(pts, float)
    P = np.vstack([P[0] * 2 - P[1], P, P[-1] * 2 - P[-2]])
    out = []
    por = max(2, n // (len(P) - 3))
    for i in range(1, len(P) - 2):
        p0, p1, p2, p3 = P[i - 1], P[i], P[i + 1], P[i + 2]
        for k in range(por):
            t = k / por
            out.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
    out.append(P[-2])
    return np.array(out)


def normales(P):
    """Normales hacia afuera de un contorno cerrado (y hacia arriba): (N,2)."""
    T = np.roll(P, -1, axis=0) - np.roll(P, 1, axis=0)
    T = T / (np.linalg.norm(T, axis=1, keepdims=True) + 1e-9)
    N = np.stack([T[:, 1], -T[:, 0]], axis=1)
    area = 0.5 * np.sum(P[:, 0] * np.roll(P[:, 1], -1) - np.roll(P[:, 0], -1) * P[:, 1])
    return (N if area > 0 else -N), T


def a_path(P, cerrar=True):
    p = skia.Path()
    p.moveTo(float(P[0][0]), float(P[0][1]))
    for q in P[1:]:
        p.lineTo(float(q[0]), float(q[1]))
    if cerrar:
        p.close()
    return p


class Pelaje:
    """Polígonos de pelo de UNA parte, generados una sola vez con semilla fija (no «hierven» entre cuadros): [(color, [(x,y),…]) …] en coordenadas locales (y arriba)."""

    def __init__(self):
        self.capas = []                         # flequillo (fuera del contorno): (orden, color, a, puntos)
        self.dentro = []                        # astillas interiores y banda crema: se recortan al contorno

    def add(self, orden, color, a, pts):
        self.capas.append((orden, color, a, pts))

    def add_dentro(self, orden, color, a, pts):
        self.dentro.append((orden, color, a, pts))


def generar_pelo(P, estilo, semilla, zonas_crema=(), flujo=(-0.35, -0.9), largo=0.06, ancho=0.05, paso=2, interior=70, escala_inf=1.0, zonas_dom=(), largo_zona=(), tonos_interior=None):
    """Capa de pelo de una parte cuyo contorno es P. zonas_crema: [(t0, t1)] fracciones del contorno donde el flequillo es crema (hojas). Devuelve Pelaje."""
    rng = np.random.RandomState(semilla)
    N, T = normales(P)
    n = len(P)
    pel = Pelaje()
    st = ESTILOS[estilo]
    L0 = largo * st["largo"]
    fl = np.array(flujo, float)
    fl = fl / np.linalg.norm(fl)

    def es_crema(i):
        t = i / n
        return any(a <= t <= b if a <= b else (t >= a or t <= b) for a, b in zonas_crema)
    def mult_largo(i):
        t = i / n
        m = 1.0
        for a, b, k in largo_zona:
            if (a <= t <= b if a <= b else (t >= a or t <= b)):
                m = max(m, k)
        return m

    def es_dom(i):                                              # zonas donde el pelo de adelante también es crema (panza, muslos)
        t = i / n
        return any(a <= t <= b if a <= b else (t >= a or t <= b) for a, b in zonas_dom)
    modo = st["pelo"]
    # 1) flequillo: crema detrás, granate delante
    for pasada, (orden, largo_k, tono) in enumerate([(1, 1.25, "crema"), (2, 1.0, "osc"), (3, 0.72, "mid"), (4, 0.5, "cla")]):
        for i in range(0, n, paso if pasada else max(1, paso - 1)):
            crema = es_crema(i)
            if tono == "crema" and not crema:
                continue
            if tono != "crema" and rng.rand() < (0.18 if crema else 0.0):
                continue
            p0 = P[i]
            nn = N[i]
            tg = T[i]
            d = nn * 0.75 + fl * 0.45 * (1 if np.dot(nn, fl) > -0.2 else 0.5)
            d = d / (np.linalg.norm(d) + 1e-9)
            lg = L0 * largo_k * (0.55 + 0.9 * rng.rand()) * escala_inf * mult_largo(i)
            w = ancho * (0.55 + 0.7 * rng.rand()) * (1.0 if modo != "mechones" else 1.3)
            base1 = p0 - tg * w / 2 - nn * 0.012
            base2 = p0 + tg * w / 2 - nn * 0.012
            tip = p0 + d * lg + tg * (rng.rand() - 0.5) * w * 0.8
            c = {"crema": PAL["crema"] if rng.rand() > 0.15 else PAL["crema_osc"], "osc": PAL["granate_osc"], "mid": PAL["granate"], "cla": PAL["granate_cla"]}[tono]
            if tono != "crema" and es_dom(i) and rng.rand() < 0.78:
                c = PAL["crema"] if rng.rand() > 0.35 else PAL["crema_osc"]
            if modo == "astillas":
                pts = [tuple(base1), tuple(tip), tuple(base2)]
            elif modo == "mechones":                              # gota de punta redonda
                m1 = base1 * 0.45 + tip * 0.55 + tg * w * 0.42
                m2 = base2 * 0.45 + tip * 0.55 - tg * w * 0.42
                pts = [tuple(base1), tuple(m1), tuple(tip + tg * w * 0.2 + d * w * 0.1), tuple(tip + d * w * 0.22), tuple(tip - tg * w * 0.2 + d * w * 0.1), tuple(m2), tuple(base2)]
            else:                                                 # liso: solo un borde apenas dentado
                tip = p0 + nn * L0 * 0.4 * (0.6 + 0.4 * rng.rand())
                pts = [tuple(base1), tuple(tip), tuple(base2)]
            pel.add(orden, c, 255, pts)
    # 2) astillas interiores translúcidas (el «apilado» de capas del dibujo del autor)
    cen = P.mean(axis=0)
    xmin, ymin = P.min(axis=0)
    xmax, ymax = P.max(axis=0)
    import cv2
    cnt = P.astype(np.float32).reshape(-1, 1, 2)
    k = 0
    while k < interior:
        p = np.array([xmin + (xmax - xmin) * rng.rand(), ymin + (ymax - ymin) * rng.rand()])
        if cv2.pointPolygonTest(cnt, (float(p[0]), float(p[1])), False) < 0:
            continue
        ang = math.atan2(fl[1], fl[0]) + (rng.rand() - 0.5) * 1.2
        lg = (0.05 + 0.10 * rng.rand()) * (xmax - xmin) / 1.0 * (0.5 if modo == "liso" else 1.0)
        w = lg * (0.12 + 0.12 * rng.rand())
        d = np.array([math.cos(ang), math.sin(ang)])
        pp = np.array([-d[1], d[0]])
        pts = [tuple(p - pp * w), tuple(p + d * lg), tuple(p + pp * w)]
        tono = (PAL["granate_osc"] if rng.rand() < 0.5 else PAL["granate_cla"]) if tonos_interior is None else tonos_interior[rng.randint(len(tonos_interior))]
        pel.add_dentro(1, tono, int(60 + 60 * rng.rand()), pts)
        k += 1
    return pel


def _dibujar_grupos(c, capas):
    grupos = {}
    for orden, color, a, pts in capas:
        grupos.setdefault((orden, color, a), []).append(pts)
    for (orden, color, a), lst in sorted(grupos.items(), key=lambda kv: kv[0][0]):
        p = skia.Path()
        for pts in lst:
            p.moveTo(*pts[0])
            for q in pts[1:]:
                p.lineTo(*q)
            p.close()
        c.drawPath(p, skia.Paint(AntiAlias=True, Color=col(color, a)))


def dibujar_pelaje(c, pel, contorno=None):
    """Interior recortado al contorno (astillas y banda) y después el flequillo (que sobresale). Agrupa por (orden, color) para no pagar un Paint por polígono."""
    if pel.dentro:
        c.save()
        if contorno is not None:
            c.clipPath(a_path(contorno), skia.ClipOp.kIntersect, True)
        _dibujar_grupos(c, pel.dentro)
        c.restore()
    _dibujar_grupos(c, pel.capas)


def banda_crema(pel, P, estilo, y_corte, semilla, paso=0.034):
    """Banda inferior de hojas (panza): astillas crema que suben hacia el granate y dientes granate que bajan sobre el crema (todo dentro del contorno)."""
    rng = np.random.RandomState(semilla)
    st = ESTILOS[estilo]
    x0, x1 = P[:, 0].min(), P[:, 0].max()
    x = x0
    while x < x1:
        w = paso * (0.7 + 0.8 * rng.rand())
        alt = (0.04 + 0.08 * rng.rand()) * st["largo"] * 1.2
        sesgo = -0.02 - 0.03 * rng.rand()
        pel.add_dentro(0, PAL["crema"] if rng.rand() > 0.25 else PAL["crema_osc"], 255, [(x, y_corte - 0.02), (x + sesgo, y_corte + alt + 0.02), (x + w, y_corte - 0.02)])
        w2 = paso * (0.6 + 0.8 * rng.rand())
        alt2 = (0.03 + 0.07 * rng.rand()) * st["largo"] * 1.2
        pel.add_dentro(0, PAL["granate"] if rng.rand() > 0.3 else PAL["granate_cla"], 255, [(x + w * 0.4, y_corte + 0.025), (x + w * 0.4 + sesgo, y_corte - alt2 - 0.02), (x + w * 0.4 + w2, y_corte + 0.025)])
        x += w * 0.85


# ----------------------------------------------------------------------------------------------------------------------------- piezas sueltas
def hoja_pelo(c, cx, cy, tam, rot, color, a=255, petalos=5, abre=0.55):
    """Mechón con forma de hoja de 5 puntas (las marcas crema de las orejas y las cejas del dibujo del autor)."""
    p = skia.Path()
    for k in range(petalos):
        ang = math.radians(rot + (k - (petalos - 1) / 2) * 30 * abre * 2 / (petalos - 1) * 2)
        d = np.array([math.cos(ang), math.sin(ang)])
        pp = np.array([-d[1], d[0]])
        base = np.array([cx, cy])
        p.moveTo(*(base - pp * tam * 0.07))
        p.lineTo(*(base + d * tam * (0.75 + 0.25 * (k % 2))))
        p.lineTo(*(base + pp * tam * 0.07))
        p.close()
    c.drawPath(p, skia.Paint(AntiAlias=True, Color=col(color, a)))


def sombra_suave(c, cx, cy, rx, ry, a=90):
    pa = skia.Paint(AntiAlias=True, Color=col((0, 0, 0), a))
    pa.setMaskFilter(skia.MaskFilter.MakeBlur(skia.kNormal_BlurStyle, 0.02))
    c.drawOval(skia.Rect(cx - rx, cy - ry, cx + rx, cy + ry), pa)


def elipse(c, cx, cy, rx, ry, color, a=255, rot=0.0):
    c.save()
    c.translate(cx, cy)
    c.rotate(rot)
    c.drawOval(skia.Rect(-rx, -ry, rx, ry), skia.Paint(AntiAlias=True, Color=col(color, a)))
    c.restore()


def trazo(c, pts, ancho, color, a=255, redondo=True):
    p = skia.Path()
    p.moveTo(*pts[0])
    for q in pts[1:]:
        p.lineTo(*q)
    pa = skia.Paint(AntiAlias=True, Color=col(color, a), Style=skia.Paint.kStroke_Style, StrokeWidth=ancho)
    pa.setStrokeCap(skia.Paint.kRound_Cap)
    pa.setStrokeJoin(skia.Paint.kRound_Join)
    c.drawPath(p, pa)


# «3» del dibujo del autor, vectorizado (contorno de la letra, 61 puntos, caja normalizada 0..1; el autor autorizó copiar su forma de dibujar). Aspecto ancho/alto = 0.8447
TRES_AUTOR = [[0.4258, 0.0], [0.4194, 0.0082], [0.3355, 0.0218], [0.1355, 0.0845], [0.0387, 0.1308], [0.0, 0.1417], [0.0, 0.1608], [0.0129, 0.1662], [0.0516, 0.2153], [0.0839, 0.2371], [0.1613, 0.1935], [0.3548, 0.1362], [0.3806, 0.1226], [0.4581, 0.109], [0.5226, 0.109], [0.6065, 0.1226], [0.6677, 0.1417], [0.7161, 0.1662], [0.7516, 0.2071], [0.7484, 0.2316], [0.7129, 0.2779], [0.6097, 0.3324], [0.4806, 0.3815], [0.3935, 0.4278], [0.3839, 0.4414], [0.3968, 0.4768], [0.4387, 0.5313], [0.4581, 0.5286], [0.6742, 0.4387], [0.7806, 0.4087], [0.8226, 0.4087], [0.8419, 0.4169], [0.8677, 0.4469], [0.8645, 0.5177], [0.8516, 0.5695], [0.8129, 0.6458], [0.7806, 0.6866], [0.6516, 0.7929], [0.4581, 0.8992], [0.4613, 0.9183], [0.5032, 0.9973], [0.5194, 0.9973], [0.529, 0.9864], [0.7742, 0.8501], [0.8419, 0.7984], [0.8968, 0.7411], [0.9548, 0.6594], [0.9871, 0.5695], [0.9968, 0.564], [0.9968, 0.4114], [0.9839, 0.4033], [0.9548, 0.3569], [0.9258, 0.3324], [0.8613, 0.297], [0.8806, 0.2425], [0.8806, 0.1771], [0.8516, 0.1253], [0.8129, 0.0926], [0.7097, 0.0381], [0.5774, 0.0082], [0.571, 0.0]]
TRES_ASPECTO = 0.8447


def tres(c, cx, cy, tam, color, rot=-4.0):
    """El «3» del autor (contorno vectorizado de su dibujo). Marco y hacia abajo; alto total = 1,5·tam; centrado en (cx, cy)."""
    H = 1.5 * tam
    c.save()
    c.translate(cx, cy)
    c.rotate(rot)
    p = skia.Path()
    for k, (u, v) in enumerate(TRES_AUTOR):
        x, y = (u - 0.5) * TRES_ASPECTO * H, (v - 0.5) * H
        p.moveTo(x, y) if k == 0 else p.lineTo(x, y)
    p.close()
    c.drawPath(p, skia.Paint(AntiAlias=True, Color=col(color)))
    c.restore()


def parche_pata(c, cx, cy, tam, estilo, semilla=5, rot=0.0):
    """Pata de oso dorada de 6 almohadillas con el «3» (reemplaza a la mano de 6 dedos del libro). tam = ancho total."""
    st = ESTILOS[estilo]
    rng = np.random.RandomState(semilla)
    c.save()
    c.translate(cx, cy)
    c.rotate(rot)
    oro, oro_o = PAL["oro"], PAL["oro_osc"]
    elipse(c, 0.0, -0.06 * tam, 0.34 * tam, 0.27 * tam, oro)                     # almohadilla central
    elipse(c, -0.12 * tam, -0.02 * tam, 0.2 * tam, 0.2 * tam, oro)
    elipse(c, 0.14 * tam, -0.03 * tam, 0.2 * tam, 0.2 * tam, oro)
    for k in range(6):                                                           # 6 almohadillas: tres a cada lado, escalonadas
        ang = math.radians(192 + k * 31.2)                                       # arco superior (marco y hacia abajo): dedos arriba, como la mano del libro
        r = (0.40 + 0.05 * math.sin(k * 1.9)) * tam
        elipse(c, math.cos(ang) * r * 1.05, math.sin(ang) * r * 0.86 - 0.04 * tam, (0.098 + 0.012 * (k % 2)) * tam, (0.098 + 0.012 * (k % 2)) * tam, oro)
    if st["sombreado"] > 0:
        elipse(c, 0.0, -0.14 * tam, 0.30 * tam, 0.14 * tam, oro_o, a=int(110 * st["sombreado"] + 50))
    tres(c, 0.02 * tam, 0.0, 0.34 * tam, PAL["tinta"])
    # mechones granates que tapan un poco el dorado (el pelo cae sobre la pata)
    for _ in range(7 if st["pelo"] == "astillas" else 4):                          # el pelo cae sobre el dorado, pero DENTRO de la pata (no se salen mechones sueltos)
        ang = rng.rand() * 2 * math.pi
        rr = (0.04 + 0.22 * rng.rand()) * tam
        hoja_pelo(c, math.cos(ang) * rr, math.sin(ang) * rr * 0.8 - 0.04 * tam, 0.10 * tam, math.degrees(ang) + 90 + 20 * (rng.rand() - 0.5), PAL["granate"], petalos=5, abre=0.6)
    c.restore()


def ojo(c, cx, cy, r, st, mirada=(0.0, 0.0), parp=0.0, fx=1.0, fy=1.0, zen=False, rot=0.0):
    """Ojo (marco y = arriba). peluche: grande, oscuro, anillo oliva y brillos (el del dibujo del autor); realista/shiba: chico, con iris oliva y pupila vertical.
    fx/fy = escorzo de la cabeza; parp 0..1 = párpado (granate) que baja desde arriba."""
    c.save()
    c.translate(cx, cy)
    c.rotate(rot)
    c.scale(fx, fy)
    k = st["ojo"]
    rx, ry = r * k, r * 0.92 * k
    if zen:                                                                         # ojo cerrado en arco (capibara zen)
        trazo(c, [(-rx * 1.1, 0.0), (-rx * 0.5, -ry * 0.55), (rx * 0.5, -ry * 0.55), (rx * 1.1, 0.0)], r * 0.22, PAL["tinta"])
        c.restore()
        return
    mx, my = mirada
    if st["brillo"] >= 2:
        elipse(c, 0, -0.04 * ry, rx * 1.08, ry * 1.06, PAL["oliva"])                  # anillo oliva (media luna de abajo)
        elipse(c, mx * rx * 0.22, my * ry * 0.22 + 0.06 * ry, rx, ry * 0.96, PAL["tinta"])
        elipse(c, -0.28 * rx + mx * rx * 0.1, 0.42 * ry + my * ry * 0.1, 0.42 * rx, 0.24 * ry, PAL["blanco"], rot=18)
        elipse(c, 0.18 * rx + mx * rx * 0.1, 0.02 * ry + my * ry * 0.1, 0.2 * rx, 0.10 * ry, PAL["blanco"], rot=30)
    else:
        elipse(c, 0, 0, rx * 1.12, ry * 1.12, PAL["tinta"])                           # borde oscuro del ojo
        elipse(c, 0, 0, rx * 0.98, ry * 0.98, PAL["oliva"])                           # iris
        elipse(c, mx * rx * 0.2, my * ry * 0.2, rx * 0.34, ry * 0.9, PAL["tinta"])    # pupila vertical (se mueve con la mirada)
        elipse(c, -0.32 * rx + mx * rx * 0.1, 0.36 * ry + my * ry * 0.1, 0.22 * rx, 0.2 * ry, PAL["blanco"])
    if parp > 0.02:
        pa = skia.Paint(AntiAlias=True, Color=col(PAL["granate"]))
        c.save()
        c.clipRect(skia.Rect(-rx * 1.5, -ry * 1.3, rx * 1.5, ry * 1.3))
        y0 = ry * 1.05 - 2.5 * ry * parp
        c.drawOval(skia.Rect(-rx * 1.6, y0, rx * 1.6, y0 + 2.7 * ry), pa)
        c.restore()
        if parp > 0.6:
            trazo(c, [(-rx * 1.0, ry * 1.05 - 2.5 * ry * parp), (0, ry * 1.05 - 2.5 * ry * parp - ry * 0.15), (rx * 1.0, ry * 1.05 - 2.5 * ry * parp)], r * 0.12, PAL["granate_prof"])
    c.restore()


# ----------------------------------------------------------------------------------------------------------------------------- rig
R_CAB, RV_CAB = 0.235, 0.195                      # «esfera» de la cara (para el escorzo de los rasgos al girar la cabeza)

TORSO_PERFIL = [(-0.52, 0.02), (-0.47, 0.20), (-0.30, 0.29), (-0.05, 0.31), (0.25, 0.30), (0.45, 0.25), (0.54, 0.08), (0.52, -0.12),
                (0.40, -0.25), (0.15, -0.30), (-0.15, -0.31), (-0.38, -0.27), (-0.50, -0.15)]
TORSO_PAN = [(-0.52, -0.02), (-0.48, 0.14), (-0.32, 0.22), (0.0, 0.245), (0.30, 0.23), (0.48, 0.17), (0.55, 0.0), (0.52, -0.16),
             (0.40, -0.23), (0.0, -0.25), (-0.38, -0.23), (-0.50, -0.14)]
TORSO_FRENTE = [(-0.30, 0.02), (-0.28, 0.20), (-0.17, 0.30), (0.0, 0.32), (0.17, 0.30), (0.28, 0.20), (0.31, 0.02), (0.30, -0.14),
                (0.20, -0.26), (0.0, -0.29), (-0.20, -0.26), (-0.29, -0.14)]
MUSLO = [(-0.19, 0.0), (-0.16, 0.12), (0.0, 0.17), (0.17, 0.12), (0.21, 0.0), (0.15, -0.13), (0.0, -0.18), (-0.15, -0.13)]
CABEZA = [(-0.245, 0.02), (-0.225, 0.125), (-0.16, 0.19), (-0.08, 0.222), (0.0, 0.23), (0.08, 0.222), (0.16, 0.19), (0.225, 0.125), (0.25, 0.02),
          (0.27, -0.09), (0.20, -0.17), (0.07, -0.20), (-0.07, -0.20), (-0.20, -0.17), (-0.27, -0.09)]
OREJA = [(-0.085, 0.0), (-0.078, 0.07), (-0.04, 0.15), (0.012, 0.215), (0.05, 0.165), (0.085, 0.07), (0.092, 0.0), (0.0, -0.03)]
L1, L2 = 0.165, 0.165                              # huesos de las patas


def rot(p, deg):
    a = math.radians(deg)
    ca, sa = math.cos(a), math.sin(a)
    return (p[0] * ca - p[1] * sa, p[0] * sa + p[1] * ca)


def ik2(H, F, l1, l2, lado):
    """Cinemática inversa de 2 huesos (marco y arriba). lado=+1: la rodilla se dobla hacia +x (para un pie debajo de la cadera)."""
    H = np.array(H, float)
    F = np.array(F, float)
    v = F - H
    d = max(float(np.linalg.norm(v)), 1e-6)
    dm = min(d, l1 + l2 - 1e-4)
    u = v / d
    a = (l1 * l1 - l2 * l2 + dm * dm) / (2 * dm)
    h = math.sqrt(max(l1 * l1 - a * a, 0.0))
    perp = np.array([-u[1], u[0]])
    return H + u * a + perp * h * lado, H + u * dm


def proy(u, v, ya, pa):
    """Rasgo en (u,v) sobre la cara frontal → posición con la cabeza girada ya (rad, + hacia +x) y cabeceada pa (rad, + hacia abajo): (x, y, fx, fy, visible)."""
    th0 = math.asin(max(-0.97, min(0.97, u / R_CAB)))
    th = th0 + ya
    ph0 = math.asin(max(-0.97, min(0.97, v / RV_CAB)))
    ph = ph0 - pa
    vis = abs(th) < math.radians(82) and abs(ph) < math.radians(82)
    fx = max(0.22, math.cos(th) / max(0.25, math.cos(th0)))
    fy = max(0.22, math.cos(ph) / max(0.25, math.cos(ph0)))
    return R_CAB * math.sin(th), RV_CAB * math.sin(ph), fx, fy, vis


def punto_en_cara(pts, ya, pa):
    return [proy(u, v, ya, pa)[:2] for u, v in pts]


class Gato:
    def __init__(self, estilo="realista", px=420, semilla=11):
        self.estilo, self.st, self.px, self.sem = estilo, ESTILOS[estilo], px, semilla
        st = self.st
        kx, ky = st["cuerpo"]
        esc = lambda pts: [(x * kx, y * ky) for x, y in pts]
        e = estilo
        sem = semilla
        self.P_perfil = spline_cerrada(esc(TORSO_PERFIL), 170)
        self.pel_perfil = generar_pelo(self.P_perfil, e, sem + 1, zonas_crema=[(0.58, 1.0), (0.0, 0.03)], zonas_dom=[(0.64, 0.97)], flujo=(-0.6, -0.5), largo=0.056, ancho=0.062, interior=130, largo_zona=[(0.58, 1.0, 1.15), (0.0, 0.04, 1.3), (0.25, 0.5, 1.1)])
        banda_crema(self.pel_perfil, self.P_perfil, e, -0.15 * ky, sem + 2)
        self.P_pan = spline_cerrada(esc(TORSO_PAN), 160)
        self.pel_pan = generar_pelo(self.P_pan, e, sem + 3, zonas_crema=[(0.55, 1.0), (0.0, 0.03)], zonas_dom=[(0.62, 0.97)], flujo=(-0.6, -0.5), largo=0.046, ancho=0.062, interior=100, largo_zona=[(0.55, 1.0, 1.1), (0.0, 0.04, 1.2)])
        banda_crema(self.pel_pan, self.P_pan, e, -0.12 * ky, sem + 4)
        self.P_frente = spline_cerrada(esc(TORSO_FRENTE), 150)
        self.pel_frente = generar_pelo(self.P_frente, e, sem + 5, zonas_crema=[(0.52, 1.0), (0.0, 0.03)], zonas_dom=[(0.62, 0.95)], flujo=(0.0, -0.9), largo=0.055, ancho=0.058, interior=100, largo_zona=[(0.5, 1.0, 1.35), (0.1, 0.4, 1.15)])
        banda_crema(self.pel_frente, self.P_frente, e, -0.15 * ky, sem + 6)
        self.P_muslo = spline_cerrada(MUSLO, 90)
        self.pel_muslo = generar_pelo(self.P_muslo, e, sem + 7, zonas_crema=[(0.0, 1.0)], zonas_dom=[(0.0, 1.0)], flujo=(-0.6, -0.7), largo=0.052, ancho=0.056, interior=80, tonos_interior=(PAL["crema_osc"], PAL["crema_osc"], PAL["granate_cla"]))
        self.P_cab = spline_cerrada(CABEZA, 126)
        self.pel_cab = generar_pelo(self.P_cab, e, sem + 8, zonas_crema=[(0.50, 0.78), (0.80, 1.0), (0.0, 0.04)], zonas_dom=[(0.58, 0.74), (0.86, 0.97)],
                                    flujo=(0.0, -1.0), largo=0.034 * st["mejillas"] ** 0.5, ancho=0.046, interior=50,
                                    largo_zona=[(0.46, 0.78, 1.9), (0.80, 1.0, 1.9), (0.0, 0.04, 1.7)])
        self.P_oreja = spline_cerrada(OREJA, 56)
        self.pel_oreja = generar_pelo(self.P_oreja, e, sem + 9, flujo=(0.0, 1.0), largo=0.026, ancho=0.04, interior=6)

    # ---------------------------------------------------------------------------------------------------------- partes
    def _torso(self, c, P, pel, banda_y, estilo_sombra=True):
        c.drawPath(a_path(P), skia.Paint(AntiAlias=True, Color=col(PAL["granate"])))
        c.save()
        c.clipPath(a_path(P), skia.ClipOp.kIntersect, True)
        c.drawRect(skia.Rect(-1, -1, 1, banda_y), skia.Paint(AntiAlias=True, Color=col(PAL["crema"])))
        c.restore()
        dibujar_pelaje(c, pel, P)
        st = self.st
        if st["sombreado"] > 0:                                                    # sombreado suave: abajo más oscuro, arriba un toque más claro
            c.save()
            c.clipPath(a_path(P), skia.ClipOp.kIntersect, True)
            y0, y1 = P[:, 1].min(), P[:, 1].max()
            sh = skia.GradientShader.MakeLinear([(0, y1), (0, y0)], [col(PAL["granate_cla"], int(70 * st["sombreado"])), col(PAL["granate_prof"], 0), col(PAL["granate_prof"], int(105 * st["sombreado"]))], [0.0, 0.45, 1.0])
            c.drawRect(skia.Rect(P[:, 0].min(), y0, P[:, 0].max(), y1), skia.Paint(Shader=sh))
            c.restore()
        if st["contorno"] > 0:
            pa = skia.Paint(AntiAlias=True, Color=col(PAL["granate_prof"]), Style=skia.Paint.kStroke_Style, StrokeWidth=st["contorno"])
            c.drawPath(a_path(P), pa)

    def _muslo(self, c, x, y, esc=1.0, rot_=0.0):
        c.save()
        c.translate(x, y)
        c.rotate(rot_)
        c.scale(esc, esc)
        c.save(); c.scale(0.95, 0.95); c.drawPath(a_path(self.P_muslo), skia.Paint(AntiAlias=True, Color=col(PAL["crema"]))); c.restore()
        dibujar_pelaje(c, self.pel_muslo, self.P_muslo)
        c.restore()

    def _pata(self, c, H, F, lado, lejana, grosor=0.076):
        K, F2 = ik2(H, F, L1, L2, lado)
        ink = mezcla(PAL["tinta"], PAL["granate_prof"], 0.45) if lejana else PAL["tinta"]
        pa = skia.Paint(AntiAlias=True, Color=col(ink), Style=skia.Paint.kStroke_Style, StrokeWidth=grosor)
        pa.setStrokeCap(skia.Paint.kRound_Cap)
        pa.setStrokeJoin(skia.Paint.kRound_Join)
        p = skia.Path()
        p.moveTo(float(H[0]), float(H[1]))
        p.lineTo(float(K[0]), float(K[1]))
        p.lineTo(float(F2[0]), float(F2[1]))
        c.drawPath(p, pa)
        # pie: óvalo hacia adelante, con dos deditos marcados
        elipse(c, F2[0] + 0.03, F2[1] + 0.012, 0.062, 0.036, ink)
        if not lejana:
            toe = mezcla(PAL["tinta"], PAL["crema"], 0.22)
            for k in (-1, 1):
                trazo(c, [(F2[0] + 0.055 + 0.0 * k, F2[1] + 0.012 + 0.011 * k), (F2[0] + 0.08, F2[1] + 0.012 + 0.011 * k)], 0.006, toe, a=170)

    def _cola(self, c, base, cola, lejana=False):
        a0 = cola.get("a0", 150.0)
        curl = cola.get("curl", -10.0)
        ola = cola.get("ola", 0.0)
        fase = cola.get("fase", 0.0)
        n = 6
        L = cola.get("largo", 0.09)
        pts = [np.array(base, float)]
        ang = a0
        for k in range(n):
            ang += curl * (1.35 - 0.62 * k) + ola * math.sin(fase * 2 * math.pi - k * 0.9)       # curvatura que cambia de signo: cola en S, no un palo
            pts.append(pts[-1] + L * np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang))]))
        izq, der = [], []
        for k, q in enumerate(pts):
            if k == 0:
                d = pts[1] - pts[0]
            elif k == len(pts) - 1:
                d = pts[-1] - pts[-2]
            else:
                d = pts[k + 1] - pts[k - 1]
            d = d / (np.linalg.norm(d) + 1e-9)
            nn = np.array([-d[1], d[0]])
            w = (0.058 - 0.022 * (k / n)) * cola.get("grosor", 1.0) * (1.15 if k == len(pts) - 1 else 1.0)
            izq.append(q + nn * w)
            der.append(q - nn * w)
        dtip = pts[-1] - pts[-2]
        dtip = dtip / (np.linalg.norm(dtip) + 1e-9)
        tip = [pts[-1] + dtip * 0.045 + (izq[-1] - pts[-1]) * 0.45, pts[-1] + dtip * 0.045 - (izq[-1] - pts[-1]) * 0.45]
        ctrl = izq + tip + der[::-1]
        P = spline_cerrada(ctrl, 4 * len(ctrl))
        pel = generar_pelo(P, self.estilo, self.sem + 21, zonas_crema=[(0.36, 0.64)], zonas_dom=[(0.42, 0.58)], flujo=(-dtip[0], -dtip[1]), largo=0.036, ancho=0.05, interior=0)
        base_col = mezcla(PAL["granate"], PAL["granate_prof"], 0.35) if lejana else PAL["granate"]
        c.drawPath(a_path(P), skia.Paint(AntiAlias=True, Color=col(base_col)))
        dibujar_pelaje(c, pel, P)

    def _oreja(self, c, x, y, lado, fx, rot_, color_dentro=True):
        st = self.st
        c.save()
        c.translate(x, y)
        c.rotate(rot_)
        c.scale(lado * fx * st["orejas"], st["orejas"])
        c.drawPath(a_path(self.P_oreja), skia.Paint(AntiAlias=True, Color=col(PAL["granate_osc"])))
        dibujar_pelaje(c, self.pel_oreja, self.P_oreja)
        if color_dentro:
            if st["hojas"]:                                                          # marca de hojas crema dentro de la oreja (dibujo del autor)
                elipse(c, 0.012, 0.075, 0.048, 0.07, PAL["crema_osc"], a=95, rot=-12)
                hoja_pelo(c, 0.0, 0.03, 0.17, 78, PAL["crema"], petalos=5, abre=0.55)
                hoja_pelo(c, 0.03, 0.05, 0.09, 40, PAL["crema"], petalos=3, abre=0.5)
            else:
                elipse(c, 0.008, 0.062, 0.04, 0.068, PAL["crema_osc"], a=int(70 + 40 * st["sombreado"]), rot=-8)
                elipse(c, 0.008, 0.052, 0.026, 0.046, PAL["granate_prof"], a=120, rot=-8)
        c.restore()

    def _cabeza(self, c, cab):
        """Cabeza en su propio marco (origen en el centro, y arriba). cab: yaw (−1..1 ≈ ±45°), pitch (grados, + mira abajo), roll, boca 0..1, parp 0..1, mirada, ladeo."""
        st = self.st
        k = st["cabeza"]
        ya = math.radians(cab.get("yaw", 0.0) * 46)
        pa = math.radians(cab.get("pitch", 0.0))
        boca = cab.get("boca", 0.0)
        parp = cab.get("parp", 0.0)
        mir = cab.get("mirada", (0.0, 0.0))
        if st.get("reojo"):
            mir = (0.9, 0.15)
            parp = max(parp, 0.28)
        c.save()
        c.rotate(cab.get("roll", 0.0))
        c.scale(k, k)
        try:
            m = c.getTotalMatrix()
            pt = m.mapXY(0.0, -0.10)
            self.boca_px = (float(pt.x()), float(pt.y()))
            pt2 = m.mapXY(0.0, 0.0)
            self.cabeza_px = (float(pt2.x()), float(pt2.y()))
        except Exception:
            self.boca_px = None
        # orejas (detrás de la cabeza). Se desplazan con el giro; con cabeza baja se echan un poco adelante.
        for lado in (-1, 1):
            th0 = math.asin(0.62 * lado)
            th = th0 + ya
            if abs(th) < math.radians(88):
                fx = max(0.3, math.cos(th) / math.cos(th0))
                x = R_CAB * 0.95 * math.sin(th)
                y = 0.145 - 0.012 * (1 - fx) + 0.02 * math.sin(pa)
                er = cab.get("oreja", (0.0, 0.0))[0 if lado < 0 else 1]
                self._oreja(c, x, y, lado, fx, -lado * 14 + er - cab.get("yaw", 0) * 6 * lado, True)
        c.drawPath(a_path(self.P_cab), skia.Paint(AntiAlias=True, Color=col(PAL["granate"])))
        dibujar_pelaje(c, self.pel_cab, self.P_cab)
        if st["sombreado"] > 0:
            c.save()
            c.clipPath(a_path(self.P_cab), skia.ClipOp.kIntersect, True)
            sh = skia.GradientShader.MakeLinear([(0, 0.2), (0, -0.21)], [col(PAL["granate_cla"], int(60 * st["sombreado"])), col(PAL["granate_prof"], 0), col(PAL["granate_prof"], int(120 * st["sombreado"]))], [0.0, 0.5, 1.0])
            c.drawRect(skia.Rect(-0.27, -0.21, 0.27, 0.21), skia.Paint(Shader=sh))
            c.restore()
        if st["contorno"] > 0:
            c.drawPath(a_path(self.P_cab), skia.Paint(AntiAlias=True, Color=col(PAL["granate_prof"]), Style=skia.Paint.kStroke_Style, StrokeWidth=st["contorno"]))
        if st["mejillas"] > 1.2:                                                     # cachetes inflados (hámster)
            for lado in (-1, 1):
                x, y, fx, fy, vis = proy(lado * 0.17, -0.07, ya, pa)
                if vis:
                    elipse(c, x, y, 0.1 * st["mejillas"] * 0.62 * fx, 0.085 * st["mejillas"] * 0.62, PAL["crema"], a=235)
        # --- marcas de la frente (peluche / shiba / hámster): óvalos crema sobre los ojos, cejas oscuras y la «V» del dibujo
        if st["cejas"]:
            for lado in (-1, 1):
                x, y, fx, fy, vis = proy(lado * 0.105, 0.088, ya, pa)
                if vis:
                    elipse(c, x, y, 0.05 * fx, 0.026 * fy, PAL["crema"], rot=-lado * 6)
                x, y, fx, fy, vis = proy(lado * 0.15, 0.125, ya, pa)
                if vis:
                    trazo(c, [(x - 0.03 * fx, y - 0.004), (x, y + 0.012), (x + 0.03 * fx, y + 0.006)], 0.012, PAL["ceja"])
            if st["hojas"]:
                for lado in (-1, 1):
                    x0, y0, _, _, v0 = proy(lado * 0.04, 0.045, ya, pa)
                    x1, y1, _, _, v1 = proy(lado * 0.085, 0.135, ya, pa)
                    if v0 and v1:
                        trazo(c, [(x0, y0), (x1, y1)], 0.006, PAL["crema"])
        # --- ojos
        zen = st.get("zen", False)
        ro = 0.056
        for lado in (-1, 1):
            x, y, fx, fy, vis = proy(lado * 0.108, -0.006, ya, pa)
            if vis:
                ojo(c, x, y, ro, st, mirada=mir, parp=parp, fx=fx, fy=fy, zen=zen)
        # --- nariz, boca, bigotes
        xn, yn, fxn, fyn, visn = proy(0.0, -0.064, ya, pa)
        if visn:
            p = skia.Path()
            p.moveTo(xn - 0.03 * fxn, yn + 0.012)
            p.lineTo(xn + 0.03 * fxn, yn + 0.012)
            p.lineTo(xn, yn - 0.02)
            p.close()
            pa_n = skia.Paint(AntiAlias=True, Color=col(PAL["nariz"]))
            c.drawPath(p, pa_n)
            c.drawPath(p, skia.Paint(AntiAlias=True, Color=col(PAL["nariz"]), Style=skia.Paint.kStroke_Style, StrokeWidth=0.014, StrokeJoin=skia.Paint.kRound_Join))
            if st["brillo"] <= 1 and not zen:
                elipse(c, xn - 0.008 * fxn, yn + 0.006, 0.008 * fxn, 0.004, PAL["crema"], a=140)
        izq = punto_en_cara([(-0.105, -0.088), (-0.078, -0.114), (-0.04, -0.108), (0.0, -0.082)], ya, pa)
        der = punto_en_cara([(0.0, -0.082), (0.04, -0.108), (0.078, -0.114), (0.105, -0.088)], ya, pa)
        if boca > 0.05:
            xm, ym, fxm, fym, _ = proy(0.0, -0.1, ya, pa)
            wm = (0.062 + 0.02 * boca) * fxm
            hm = (0.012 + 0.108 * boca) * fym
            p = skia.Path()
            p.moveTo(xm - wm, ym + 0.01)
            p.cubicTo(xm - wm * 0.9, ym - hm * 1.05, xm + wm * 0.9, ym - hm * 1.05, xm + wm, ym + 0.01)
            p.cubicTo(xm + wm * 0.5, ym + 0.026, xm - wm * 0.5, ym + 0.026, xm - wm, ym + 0.01)
            c.drawPath(p, skia.Paint(AntiAlias=True, Color=col(PAL["nariz"])))
            c.save()
            c.clipPath(p, skia.ClipOp.kIntersect, True)
            elipse(c, xm, ym - hm * 0.88, wm * 0.62, hm * 0.4, PAL["lengua"])
            for lado in (-1, 1):
                q = skia.Path()
                q.moveTo(xm + lado * wm * 0.55, ym + 0.014)
                q.lineTo(xm + lado * wm * 0.34, ym - 0.036 * (0.4 + boca))
                q.lineTo(xm + lado * wm * 0.14, ym + 0.014)
                q.close()
                c.drawPath(q, skia.Paint(AntiAlias=True, Color=col(PAL["blanco"], 235)))
            c.restore()
            trazo(c, [(xm - wm, ym + 0.01), (xm, ym + 0.026), (xm + wm, ym + 0.01)], 0.008, PAL["nariz"])
        else:
            for tr in (izq, der):
                trazo(c, [tuple(q) for q in spline_abierta(tr, 16)], 0.011, PAL["nariz"])
            xs, ys = proy(0.0, -0.082, ya, pa)[:2]
            trazo(c, [(xn, yn - 0.02), (xs, ys)], 0.01, PAL["nariz"])
        # bigotes crema (3 por lado)
        for lado in (-1, 1):
            xr, yr, _, _, vr = proy(lado * 0.085, -0.07, ya, pa)
            if not vr:
                continue
            for j, dy in enumerate((0.03, -0.01, -0.05)):
                xt, yt, _, _, vt = proy(lado * 0.225, -0.07 + dy * 1.2, ya, pa)
                if vt:
                    ex = lado * (0.04 + 0.03 * j * 0.0)
                    trazo(c, [(xr, yr), ((xr + xt) / 2, (yr + yt) / 2 + 0.014 + 0.004 * j), (xt + ex, yt - 0.01 * j)], 0.0045 if st["pelo"] == "mechones" else 0.006, PAL["crema"], a=220)
        c.restore()

    # ---------------------------------------------------------------------------------------------------------- ensamblado
    def _pata_pos(self, pose, vista, pan):
        if pan:
            return {}
        pp = pose.get("patas", {})
        d = dict(ta=(-0.27, 0.0), tf=(-0.18, 0.0), da=(0.36, 0.0), df=(0.44, 0.0))
        d.update(pp)
        return d

    def _dibujar_perfil(self, c, pose, pan):
        st = self.st
        alt = pose.get("alt", 0.25 if pan else 0.50)
        pitch = pose.get("pitch", 0.0)
        cab = pose.get("cabeza", {})
        pos = self._pata_pos(pose, "perfil", pan)
        ky = st["cuerpo"][1]
        rad = math.radians(pitch)
        a_raiz = lambda p: (alt + 0.0 and (0.0 + p[0] * math.cos(rad) - p[1] * math.sin(rad)), alt + p[0] * math.sin(rad) + p[1] * math.cos(rad))
        if not pan:
            hip = dict(ta=(-0.30, -0.20), tf=(-0.22, -0.19), da=(0.28, -0.20), df=(0.36, -0.19))
            for clave, lejana, lado in (("tf", True, 1), ("df", True, -1), ("ta", False, 1), ("da", False, -1)):
                H = a_raiz((hip[clave][0], hip[clave][1] * ky))
                self._pata(c, H, pos[clave], lado, lejana)
        else:                                                                          # «pan»: solo asoman las puntas de las patitas delanteras
            for dx, lejana in ((0.50, True), (0.58, False)):
                col_i = mezcla(PAL["tinta"], PAL["granate_prof"], 0.45) if lejana else PAL["tinta"]
                elipse(c, dx, 0.035, 0.07, 0.04, col_i)
        c.save()
        c.translate(0, alt)
        c.rotate(pitch)
        sq = pose.get("respira", 0.0)
        c.scale(1 + 0.012 * sq, 1 + 0.02 * sq)
        # cola (sale por detrás del cuerpo)
        cola = dict(pose.get("cola", {}))
        if pan:
            cola.setdefault("a0", 200.0)
            cola.setdefault("curl", 14.0)
        self._cola(c, (-0.50, 0.04 if pan else 0.08), cola)
        P, pel = (self.P_pan, self.pel_pan) if pan else (self.P_perfil, self.pel_perfil)
        self._torso(c, P, pel, -0.12 * ky if pan else -0.15 * ky)
        # muslo trasero (crema) y hombro delantero
        self._muslo(c, -0.30, -0.06 if not pan else -0.03, 0.82 if not pan else 0.76, 8)
        self._muslo(c, 0.33, -0.15 if not pan else -0.12, 0.46, -8)
        # pata de oso de 6 almohadillas con el «3», sobre el costado (sin espejar)
        c.save()
        c.translate(0.03, -0.01 if not pan else 0.0)
        c.scale(1.0 * pose.get("_dir", 1), -1.0)
        parche_pata(c, 0.0, 0.0, 0.36, self.estilo, semilla=5, rot=pose.get("_dir", 1) * -6)
        c.restore()
        # cabeza (3/4 hacia la cámara)
        hx, hy = (0.50, 0.17) if not pan else (0.50, 0.10)
        hx += cab.get("dx", 0.0)
        hy += cab.get("dy", 0.0)
        c.save()
        c.translate(hx, hy)
        self._cabeza(c, cab)
        c.restore()
        c.restore()

    def _dibujar_frente(self, c, pose):
        st = self.st
        alt = pose.get("alt", 0.48)
        cab = pose.get("cabeza", {})
        pos = dict(da=(-0.19, 0.0), df=(0.19, 0.0))
        pos.update(pose.get("patas", {}))
        sx = pose.get("ancho", 1.0)
        for clave, lado in (("da", 1), ("df", -1)):
            H = (pos[clave][0] * 0.9, alt - 0.20)
            F = (pos[clave][0], pos[clave][1])
            K, F2 = ik2(H, F, L1, L2, 0)
            pa = skia.Paint(AntiAlias=True, Color=col(PAL["tinta"]), Style=skia.Paint.kStroke_Style, StrokeWidth=0.085)
            pa.setStrokeCap(skia.Paint.kRound_Cap)
            c.drawPath(a_path([H, F2], cerrar=False), pa)
            elipse(c, F2[0], F2[1] + 0.012, 0.06, 0.035, PAL["tinta"])
        c.save()
        c.translate(0, alt)
        cola = dict(pose.get("cola", {}))
        cola.setdefault("a0", 20.0)
        self._cola(c, (0.18, -0.12), cola, lejana=True)
        self._torso(c, self.P_frente, self.pel_frente, -0.15 * st["cuerpo"][1])
        c.save()
        c.translate(0.0, -0.07)
        c.scale(pose.get("_dir", 1), -1.0)
        parche_pata(c, 0.0, 0.0, 0.46, self.estilo, semilla=5)
        c.restore()
        hx, hy = cab.get("dx", 0.0), 0.35 + cab.get("dy", 0.0)
        c.save()
        c.translate(hx, hy)
        self._cabeza(c, cab)
        c.restore()
        c.restore()

    # ---------------------------------------------------------------------------------------------------------- API
    def dibujar_en(self, c, pose, ancla, direccion=1, vista="perfil", pan=False):
        """Dibuja en un canvas skia. ancla = (x, y_suelo) en píxeles del cuerpo; direccion ±1 (mira a +x del cuadro si es 1)."""
        pose = dict(pose)
        pose["_dir"] = direccion
        c.save()
        c.translate(ancla[0], ancla[1])
        c.scale(direccion * self.px, -self.px)
        sq = pose.get("sq", (1.0, 1.0))
        piv = pose.get("pivote", 0.0)
        c.translate(0, piv)
        c.scale(sq[0], sq[1])
        c.translate(0, -piv)
        if vista == "frente":
            self._dibujar_frente(c, pose)
        else:
            self._dibujar_perfil(c, pose, pan)
        c.restore()

    def dibujar(self, pose, ancho, alto, ancla, direccion=1, vista="perfil", pan=False, fondo=None):
        surf = skia.Surface.MakeRaster(skia.ImageInfo.Make(ancho, alto, skia.kRGBA_8888_ColorType, skia.kPremul_AlphaType))
        c = surf.getCanvas()
        c.clear(skia.Color(0, 0, 0, 0) if fondo is None else skia.Color(*fondo))
        self.dibujar_en(c, pose, ancla, direccion, vista, pan)
        return desmultiplicar(np.frombuffer(surf.makeImageSnapshot().tobytes(), np.uint8).reshape(alto, ancho, 4))
