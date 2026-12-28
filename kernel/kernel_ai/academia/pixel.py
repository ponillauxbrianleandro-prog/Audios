"""Cómo dibuja el alumno un pixel art, en el orden de un dibujante: fondo → silueta → partes en plano → sombras y luces → contorno → detalles.

Cada cosa va como forma o como REGLA (si el cerebro ya la conoce): contorno alrededor, sombra del lado contrario a la luz. Lo que las reglas no explican
queda como forma; lo que las formas no explican, como detalle. Al terminar, el dibujo coincide píxel por píxel con lo que miró."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

from ..character.replica import vector
from . import lienzo, observar

CRUZ = observar.CRUZ
CUADRADO = np.ones((3, 3), bool)


def rgb_de(k) -> tuple:
    return (int(k) >> 16 & 255, int(k) >> 8 & 255, int(k) & 255)


class Banco:
    """El lienzo del alumno mientras anota: aplica cada nota apenas la escribe (las notas se agregan en orden de pintado)."""

    def __init__(self, cuaderno):
        self.cu = cuaderno
        self.lz = lienzo.Lienzo(cuaderno.size, cuaderno.paleta or [[0, 0, 0]])
        self.lz.paleta = cuaderno.paleta
        for op in cuaderno.instrucciones():
            self.lz.aplicar(op)

    def anotar(self, etapa, op, **kw):
        n = self.cu.anotar(etapa, op, **kw)
        self.lz.aplicar(n["op"])
        return n

    def probar(self, op, ref) -> tuple:
        """(píxeles que la instrucción dejaría bien, píxeles que arruinaría) sin aplicarla."""
        antes = self.lz.rgb.copy()
        partes = self.lz.partes.copy()
        self.lz.aplicar(op)
        cambio = (self.lz.rgb != antes).any(-1)
        despues = np.rint(self.lz.rgb).astype(np.uint8)
        bien = int((cambio & (despues == ref).all(-1)).sum())
        mal = int((cambio & (np.rint(antes).astype(np.uint8) == ref).all(-1)).sum())
        self.lz.rgb, self.lz.partes = antes, partes
        return bien, mal


def bordes(figura: np.ndarray, mapa: np.ndarray | None = None) -> np.ndarray:
    """El borde de la figura tal como lo pinta la instrucción «contorno» (con `mapa`, también entre partes)."""
    borde = np.zeros_like(figura)
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        borde |= figura & ~lienzo._desplazar(figura, dx, dy)
    if mapa is not None:
        for dx, dy in ((-1, 0), (0, -1)):
            vec = np.roll(mapa, (dy, dx), axis=(0, 1))
            borde |= figura & (vec >= 0) & (vec != mapa)
    return borde


def _dominante(k, m):
    cols, cnt = np.unique(k[m], return_counts=True)
    i = int(cnt.argmax())
    return cols[i], cnt[i] / max(1, int(m.sum()))


def anotar_dibujo(cu, ref: np.ndarray, obs: dict, cerebro=None, nivel: int = 1) -> dict:
    """Escribe las notas de un dibujo nuevo mirando `ref` (la vista que dio el visor). -> qué reglas del cerebro sirvieron y cuántas hipótesis probó."""
    h, w = ref.shape[:2]
    k = observar._claves(ref)
    fig = obs["figura"]
    mapa, nombres = observar.partes_de_color(ref, obs)
    banco = Banco(cu)
    usadas, probadas = [], 0
    cu.anclas = {n: [round(float(v[0]), 1), round(float(v[1]), 1)] for n, v in obs.get("puntos", {}).items() if not n.startswith(("mano", "cara_"))}

    # ---- fondo (lo que la figura tapa se completa por debajo, así las formas salen simples)
    fondo = ~fig
    if fondo.any():
        cols, cnt = np.unique(k[fondo], return_counts=True)
        orden = np.argsort(-cnt)
        banco.anotar("fondo", ["fondo", cu.color(rgb_de(cols[orden[0]]))], z=-1, nivel=nivel)
        for z, i in enumerate(orden[1:]):
            region = fondo & (k == cols[i])
            ext = region | (fig & ndi.binary_closing(region, structure=CUADRADO, iterations=3))
            banco.anotar("fondo", ["forma", -2, vector.rings_of(ext), cu.color(rgb_de(cols[i]))], z=z, nivel=nivel)
    else:
        banco.anotar("fondo", ["fondo", cu.color(rgb_de(_dominante(k, np.ones((h, w), bool))[0]))], z=-1, nivel=nivel)
    if not fig.any():
        arreglar(cu, ref, nivel=nivel, banco=banco)
        return {"reglas": usadas, "hipotesis": probadas}

    # ---- silueta: el boceto (se pinta entero encima)
    banco.anotar("silueta", ["forma", -3, vector.rings_of(fig), cu.color(rgb_de(_dominante(k, fig)[0]))], z=0, nivel=nivel)

    # ---- contorno: si ya conoce el patrón, esos píxeles quedan a cargo de la regla
    explicado = np.zeros((h, w), bool)
    contorno_op = None
    for modo in (cerebro.hipotesis_contorno() if cerebro else []):
        b = bordes(fig, mapa if modo == "partes" else None)
        color_, cuota = _dominante(k, b)
        probadas += 1
        if cuota >= 0.5:
            explicado = b & (k == color_)
            contorno_op = ["contorno", cu.color(rgb_de(color_)), modo]
            usadas.append(f"contorno:{modo}")
            break

    # ---- partes en plano, de atrás hacia adelante
    orden = observar.orden_de_partes(mapa, obs, len(nombres))
    ids = {}
    for z, i in enumerate(orden):
        ys, xs = np.nonzero(mapa == i)
        ids[i] = cu.parte(nombres[i][0], nombres[i][1], [xs.min(), ys.min(), xs.max() + 1, ys.max() + 1], z)
    despues = {}
    acumulado = np.zeros((h, w), bool)
    for z in reversed(range(len(orden))):
        despues[z] = acumulado.copy()
        acumulado |= mapa == orden[z]
    colores = {}
    for z, i in enumerate(orden):
        pm = mapa == i
        cols, cnt = np.unique(k[pm & ~explicado], return_counts=True) if (pm & ~explicado).any() else np.unique(k[pm], return_counts=True)
        colores[i] = [cols[j] for j in np.argsort(-cnt)]
        relleno = pm | (ndi.binary_fill_holes(pm) & despues[z])
        banco.anotar("partes", ["forma", ids[i], vector.rings_of(relleno), cu.color(rgb_de(colores[i][0]))], z=z, nivel=nivel, parte=ids[i])

    # ---- sombras y luces: primero las reglas conocidas, después las formas
    hipotesis = cerebro.hipotesis_sombra() if cerebro else []
    for z, i in enumerate(orden):
        pm = mapa == i
        resto_colores = colores[i][1:]
        for j, c in enumerate(resto_colores):
            region = pm & (k == c) & ~explicado
            total = int(region.sum())
            if not total:
                continue
            ci = cu.color(rgb_de(c))
            for tipo, lx, ly, n in hipotesis:
                if total < 6:
                    break
                op = [tipo, ids[i], ci, lx, ly, n]
                bien, mal = banco.probar(op, ref)
                probadas += 1
                if bien >= 0.6 * total and mal <= 0.15 * bien:
                    banco.anotar("sombras", op, z=z * 4096 + j, nivel=nivel, parte=ids[i])
                    usadas.append(f"{tipo}:{lx},{ly},{n}")
                    break
            mal_px = region & ~(np.rint(banco.lz.rgb).astype(np.uint8) == ref).all(-1)
            if mal_px.any():
                luego = pm & np.isin(k, np.array(resto_colores[j + 1:], dtype=k.dtype)) if resto_colores[j + 1:] else np.zeros((h, w), bool)
                ext = mal_px | (ndi.binary_closing(mal_px, structure=CRUZ) & luego)
                banco.anotar("sombras", ["forma", ids[i], vector.rings_of(ext), ci], z=z * 4096 + j, nivel=nivel, parte=ids[i])

    if contorno_op:
        banco.anotar("contorno", contorno_op, z=0, nivel=nivel)
    arreglar(cu, ref, nivel=nivel, banco=banco)
    return {"reglas": usadas, "hipotesis": probadas}


def arreglar(cu, ref: np.ndarray, *, nivel: int, mascara: np.ndarray | None = None, banco: Banco | None = None) -> int:
    """Compara lo dibujado con lo que está mirando y anota como detalle lo que esté mal (dentro de `mascara`). -> píxeles corregidos."""
    banco = banco or Banco(cu)
    img = banco.lz.imagen()
    mal = ~(img == ref).all(-1)
    if mascara is not None:
        mal &= mascara
    total = int(mal.sum())
    if not total:
        return 0
    k = observar._claves(ref)
    for c in np.unique(k[mal]):
        region = mal & (k == c)
        duenos = banco.lz.partes[region]
        duenos = duenos[duenos >= 0]
        parte = int(np.bincount(duenos).argmax()) if duenos.size else -1
        banco.anotar("detalle", ["detalle", vector.rings_of(region), cu.color(rgb_de(c))], z=0, nivel=nivel, parte=parte)
    return total
