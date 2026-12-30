"""Cómo mira el alumno: de lo que ve (una vista de la referencia que le dio el visor) saca la figura, sus partes, los puntos del cuerpo y qué está adelante.

Todo lo que devuelve son máscaras y posiciones que sirven para ORGANIZAR el dibujo (qué se pinta primero, qué es de qué); la igualdad con la referencia la
logra el dibujo, no esto."""
from __future__ import annotations

import numpy as np
from scipy import ndimage as ndi

CRUZ = ndi.generate_binary_structure(2, 1)


def _claves(rgb):
    v = rgb.astype(np.int32)
    return (v[..., 0] << 16) | (v[..., 1] << 8) | v[..., 2]


def fondo_de(rgb: np.ndarray, sil: np.ndarray | None) -> np.ndarray:
    """El fondo de un dibujo de pocos colores: lo que se alcanza desde el borde sin salir de colores que viven afuera de la silueta."""
    k = _claves(rgb)
    uni, inv = np.unique(k, return_inverse=True)
    inv = inv.reshape(k.shape)
    total = np.bincount(inv.ravel(), minlength=len(uni)).astype(float)
    if sil is not None and sil.any() and not sil.all():
        dentro = np.bincount(inv.ravel(), weights=sil.ravel().astype(float), minlength=len(uni))
        es_fondo = (dentro / total) < 0.25
    else:
        borde = np.concatenate([inv[0], inv[-1], inv[:, 0], inv[:, -1]])
        es_fondo = np.zeros(len(uni), bool)
        es_fondo[np.unique(borde)] = True
    cand = es_fondo[inv]
    etiquetas, _ = ndi.label(cand, structure=CRUZ)
    orilla = np.unique(np.concatenate([etiquetas[0], etiquetas[-1], etiquetas[:, 0], etiquetas[:, -1]]))
    return np.isin(etiquetas, orilla[orilla > 0])


def observar(rgb: np.ndarray, *, modo: str = "pixel", ojos: bool = True, conocidas=None) -> dict:
    h, w = rgb.shape[:2]
    vista: dict = {}
    if ojos:
        from ..ojos import mirar, sesion
        if sesion.disponible("silueta_foto") or sesion.disponible("silueta_dibujo"):
            # en píxel las partes solo ponen nombre (la forma sale de los colores), así que alcanza con menos cobertura
            vista = mirar.mirar(rgb, conocidas=conocidas, suficiente=0.6 if modo == "pixel" else 0.85)
    sil = vista.get("silueta")
    if modo == "pixel":
        bg = fondo_de(rgb, sil)
        figura = ~bg
        if sil is not None and sil.any():
            cerca = sil.copy()
            for p in vista.get("partes", {}).values():
                cerca |= p["mascara"]
            figura &= ndi.binary_dilation(cerca, structure=CRUZ, iterations=max(3, w // 60))
        if figura.sum() < 16 or figura.mean() > 0.97:
            figura = sil if sil is not None and sil.any() else np.zeros((h, w), bool)
    else:
        figura = sil if sil is not None else np.zeros((h, w), bool)
        if not figura.any():
            figura = ~fondo_de((rgb >> 4) << 4, None)
    partes = []
    for nombre, p in vista.get("partes", {}).items():
        m = p["mascara"] & figura
        if m.sum() >= 6:
            partes.append((nombre, nombre, m))
    from ..ojos.mirar import ES
    partes = [(n, ES.get(n, n), m) for n, _, m in partes]
    z = vista.get("profundidad")
    return {"figura": figura, "partes": partes, "puntos": vista.get("puntos", {}), "profundidad": z, "silueta": sil,
            "cuadricula": vista.get("cuadricula"), "caja": _caja(figura), "buscadas": vista.get("buscadas", 0)}


def _caja(m):
    ys, xs = np.nonzero(m)
    if not len(xs):
        return [0, 0, m.shape[1], m.shape[0]]
    return [int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1]


def _misma_rampa(a, b) -> bool:
    """Dos colores (OKLab) que parecen tonos de la misma cosa: mismo matiz aunque uno sea mucho más oscuro."""
    ca, cb = float(np.hypot(a[1], a[2])), float(np.hypot(b[1], b[2]))
    if abs(a[0] - b[0]) > 0.34:
        return False
    if ca < 0.035 or cb < 0.035:
        return ca < 0.05 and cb < 0.05 and abs(a[0] - b[0]) <= 0.24
    ang = abs(np.degrees(np.arctan2(a[2], a[1]) - np.arctan2(b[2], b[1]))) % 360
    return min(ang, 360 - ang) <= 28 and abs(ca - cb) <= 0.09


def color_de_contorno(k: np.ndarray, figura: np.ndarray):
    """El color de la línea que rodea la figura, si la tiene (domina su borde)."""
    borde = figura & ~ndi.binary_erosion(figura, structure=CRUZ)
    if not borde.any():
        return None
    cols, cnt = np.unique(k[borde], return_counts=True)
    i = int(cnt.argmax())
    return cols[i] if cnt[i] >= 0.5 * borde.sum() else None


def partes_de_color(rgb: np.ndarray, obs: dict) -> tuple:
    """Partes de un pixel art: manchas de colores de la misma familia que se tocan (cada prenda con su rampa), separadas por la línea de contorno.
    Cada una toma el nombre del objeto de los ojos que más la cubre. -> (mapa int (−1 afuera), [(nombre, es)])."""
    from ..vision.color import rgb_to_oklab
    figura = obs["figura"]
    h, w = figura.shape
    k = _claves(rgb)
    linea = color_de_contorno(k, figura)
    nucleo = figura & (k != linea) if linea is not None else figura
    comp = np.zeros((h, w), np.int32)
    colores = []
    n = 0
    for c in np.unique(k[nucleo]):
        lab, m = ndi.label(nucleo & (k == c), structure=CRUZ)
        if m:
            comp[lab > 0] = lab[lab > 0] + n
            rgbc = np.array([[c >> 16 & 255, c >> 8 & 255, c & 255]], np.float32) / 255.0
            colores += [rgb_to_oklab(rgbc[None])[0, 0]] * m
            n += m
    if not n:
        return np.where(figura, 0, -1).astype(np.int32), [("figura", "figura")]
    padre = list(range(n + 1))

    def raiz(i):
        while padre[i] != i:
            padre[i] = padre[padre[i]]
            i = padre[i]
        return i

    pares = set()
    for a, b in ((comp[:, :-1], comp[:, 1:]), (comp[:-1], comp[1:])):
        m = (a > 0) & (b > 0) & (a != b)
        pares |= set(zip(a[m].tolist(), b[m].tolist()))
    for a, b in sorted(pares):
        ra, rb = raiz(a), raiz(b)
        if ra != rb and _misma_rampa(colores[a - 1], colores[b - 1]):
            padre[rb] = ra
    tabla = np.array([raiz(i) if i else 0 for i in range(n + 1)])
    grupos = tabla[comp]
    # la línea de contorno queda con la parte de arriba o de la izquierda (así la pinta la regla «contorno entre partes»)
    pend = figura & (grupos == 0)
    for dy, dx in ((0, 1), (1, 0), (0, 1), (1, 0)):
        vec = np.zeros_like(grupos)
        vec[dy:, dx:] = grupos[:h - dy, :w - dx]
        toma = pend & (vec > 0)
        grupos[toma] = vec[toma]
        pend &= ~toma
    if pend.any() and (grupos > 0).any():
        _, (iy, ix) = ndi.distance_transform_edt(grupos == 0, return_indices=True)
        grupos[pend] = grupos[iy[pend], ix[pend]]
    # las miguitas (menos de 6 px) se suman a la parte vecina más grande
    ids, cnt = np.unique(grupos[figura], return_counts=True)
    tam = dict(zip(ids.tolist(), cnt.tolist()))
    for i in ids:
        if i and tam[int(i)] < 6:
            m = grupos == i
            alrededor = grupos[ndi.binary_dilation(m, structure=CRUZ) & ~m]
            alrededor = alrededor[alrededor > 0]
            if alrededor.size:
                grupos[m] = max(np.unique(alrededor).tolist(), key=lambda j: tam.get(j, 0))
    ids = [i for i in np.unique(grupos[figura]).tolist() if i]
    mapa = np.full((h, w), -1, np.int32)
    nombres, usados = [], {}
    for j, i in enumerate(sorted(ids, key=lambda i: -int((grupos == i).sum()))):
        m = (grupos == i) & figura
        mapa[m] = j
        mejor, cubre = "forma", 0.0
        for nombre, es, pm in obs["partes"]:
            c = float((m & pm).sum()) / max(1, int(m.sum()))
            if c > cubre and c >= 0.5:
                mejor, cubre = nombre, c
        usados[mejor] = usados.get(mejor, 0) + 1
        es = next((e for nm, e, _ in obs["partes"] if nm == mejor), "forma")
        nombres.append((mejor if usados[mejor] == 1 else f"{mejor} {usados[mejor]}", es))
    return mapa, nombres


def _manchas(k: np.ndarray, figura: np.ndarray) -> np.ndarray:
    """Un número por cada grupo de píxeles de la figura del mismo color y pegados por un lado (todos los colores de una vez)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    h, w = k.shape
    i = np.arange(h * w).reshape(h, w)
    der = figura[:, :-1] & figura[:, 1:] & (k[:, :-1] == k[:, 1:])
    aba = figura[:-1] & figura[1:] & (k[:-1] == k[1:])
    de = np.concatenate([i[:, :-1][der], i[:-1][aba]])
    a = np.concatenate([i[:, 1:][der], i[1:][aba]])
    g = coo_matrix((np.ones(len(de), np.int8), (de, a)), shape=(h * w, h * w))
    return connected_components(g, directed=False)[1].reshape(h, w)


def mapa_de_partes(rgb: np.ndarray, obs: dict) -> tuple:
    """Cada píxel de la figura queda en exactamente una parte. -> (mapa int (−1 afuera), [(nombre, es)])."""
    figura = obs["figura"]
    h, w = figura.shape
    partes = sorted(obs["partes"], key=lambda p: -int(p[2].sum()))
    if not partes:
        mapa = np.where(figura, 0, -1)
        return mapa.astype(np.int32), [("figura", "figura")]
    lab = np.full((h, w), -1, np.int32)
    for i, (_, _, m) in enumerate(partes):              # las chicas quedan encima
        lab[m] = i
    lab[~figura] = -1
    sin = figura & (lab < 0)
    if sin.any():
        if (lab >= 0).any():
            _, (iy, ix) = ndi.distance_transform_edt(lab < 0, return_indices=True)
            lab[sin] = lab[iy[sin], ix[sin]]
        else:
            lab[sin] = 0
    # cada mancha de un mismo color va entera a la parte que más la cubre (bordes de parte más limpios)
    areas = np.bincount(lab[lab >= 0].ravel(), minlength=len(partes))
    mancha = _manchas(_claves(rgb), figura)[figura]
    if mancha.size:
        _, mancha = np.unique(mancha, return_inverse=True)
        n, npartes = int(mancha.max()) + 1, len(partes)
        votos = np.bincount(mancha * npartes + lab[figura], minlength=n * npartes).reshape(n, npartes)
        gana, tam = votos.argmax(1), votos.sum(1)
        va = (votos[np.arange(n), gana] >= 0.6 * tam) & (tam <= 0.5 * np.maximum(1, areas[gana]))
        lab[figura] = np.where(va[mancha], gana[mancha], lab[figura])
    # partes vacías fuera y renumeradas
    usadas = [i for i in range(len(partes)) if (lab == i).any()]
    nuevo = np.full_like(lab, -1)
    nombres = []
    for j, i in enumerate(usadas):
        nuevo[lab == i] = j
        nombres.append((partes[i][0], partes[i][1]))
    return nuevo, nombres


def orden_de_partes(mapa: np.ndarray, obs: dict, n: int) -> list:
    """De atrás hacia adelante: por profundidad estimada (más chico = más lejos); sin ella, las grandes primero."""
    z = obs.get("profundidad")
    if z is not None:
        return sorted(range(n), key=lambda i: (float(np.median(z[mapa == i])) if (mapa == i).any() else 0.0, -int((mapa == i).sum())))
    return sorted(range(n), key=lambda i: -int((mapa == i).sum()))
