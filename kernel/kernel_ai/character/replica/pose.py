"""Otras poses de una réplica: las partes giran alrededor de sus articulaciones y los TRAZOS se deforman con ellas; después se repinta con el mismo pincel (no se mueve ni un píxel de la imagen).
Solo NumPy. La entrada es un modelo (JSON); la salida es otro modelo que el repintador de siempre pinta. «Pose cero» = el mismo modelo, byte por byte.

Coordenadas locales: `a_local` expresa cada trazo respecto de la articulación de su parte (`rig[parte].pivot`) y `de_local` lo devuelve al mundo; la pose se aplica sobre lo local, así que un trazo
viaja con su parte y con las partes de las que cuelga (mano → brazo → torso)."""
from __future__ import annotations

import copy
import math

import numpy as np
from scipy import ndimage as ndi

from . import vector

# padre de cada parte (por nombre). Lo que no está aquí es raíz.
PADRE_PIXEL = {"head": "torso", "arm_l": "torso", "arm_r": "torso", "hand_l": "arm_l", "hand_r": "arm_r", "leg_l": "torso", "leg_r": "torso", "foot_l": "leg_l", "foot_r": "leg_r"}
PADRE_PINTADO = {"cuello": "vestido", "cuello_y_broche": "vestido", "cara": "cuello", "pelo_y_orejas": "cara", "manga_izquierda": "vestido", "manga_derecha": "vestido",
                 "manos": "manga_izquierda", "revolver": "manos"}


def _anillos_de(model: dict, nombre: str):
    for p in model.get("parts", []):
        if isinstance(p, dict) and p.get("name") == nombre:
            return p.get("region")
    return None


def mascaras(model: dict, layer: str = "personaje") -> dict:
    """{parte: bool (gh, gw)} de lo que cubre cada parte: de su región (réplica pintada) o de su bloque de la etapa «partes» (pixel art)."""
    from . import paint
    L = next(l for l in model["layers"] if l["name"] == layer)
    gx0, gy0, gw, gh, *_ = paint.lattice(L, model["size"])
    out = {}
    for p in model.get("parts", []):
        nombre = p["name"] if isinstance(p, dict) else p
        if isinstance(p, dict) and p.get("region"):
            rings = [[[x - gx0, y - gy0] for x, y in r] for r in p["region"]]
            out[nombre] = vector.fill_rings(rings, gw, gh)
    if not out:
        for s in model["strokes"]:
            if s["l"] == layer and s["st"] == "partes" and s["t"] == "poly":
                rings = [[[x - gx0, y - gy0] for x, y in r] for r in s["r"]]
                out[s["p"]] = out.get(s["p"], np.zeros((gh, gw), bool)) | vector.fill_rings(rings, gw, gh)
    return out


def auto_rig(model: dict, layer: str = "personaje", padres: dict | None = None) -> dict:
    """{parte: {parent, pivot:[x,y]}}: la articulación de una parte es el centro de la zona de contacto con su padre (celdas de la parte que tocan al padre); la raíz gira alrededor de su centro de masa."""
    mk = mascaras(model, layer)
    if padres is None:
        padres = PADRE_PINTADO if any(n in mk for n in PADRE_PINTADO) else PADRE_PIXEL
    from . import paint
    L = next(l for l in model["layers"] if l["name"] == layer)
    gx0, gy0, *_ = paint.lattice(L, model["size"])
    c = int(L["cell"])
    rig = {}
    for nombre, m in mk.items():
        if not m.any():
            continue
        padre = padres.get(nombre)
        if padre not in mk:
            padre = None
        if padre is None:
            ys, xs = np.nonzero(m)
            piv = (xs.mean() + 0.5, ys.mean() + 0.5)
        else:
            cerca = ndi.binary_dilation(m, iterations=2) & mk[padre]
            if not cerca.any():
                cerca = m
                ys, xs = np.nonzero(m)
                piv = (xs.mean() + 0.5, ys.mean() + 0.5)
            else:
                ys, xs = np.nonzero(cerca)
                piv = (xs.mean() + 0.5, ys.mean() + 0.5)
        rig[nombre] = {"parent": padre, "pivot": [round(float(piv[0] + gx0), 3), round(float(piv[1] + gy0), 3)], "cell": c}
    return rig


def _orden(rig: dict) -> list:
    hecho, out = set(), []
    while len(out) < len(rig):
        for n, r in rig.items():
            if n not in hecho and (r["parent"] is None or r["parent"] in hecho):
                hecho.add(n)
                out.append(n)
    return out


def transformaciones(rig: dict, angulos: dict, mover: dict | None = None) -> dict:
    """Matriz 3×3 (mundo ← mundo) de cada parte: gira su ángulo alrededor de su articulación (ya movida por el padre) y compone con la del padre."""
    mover = mover or {}
    T = {}
    for n in _orden(rig):
        r = rig[n]
        a = math.radians(float(angulos.get(n, 0.0)))
        px, py = r["pivot"]
        co, si = math.cos(a), math.sin(a)
        loc = np.array([[co, -si, px - co * px + si * py], [si, co, py - si * px - co * py], [0, 0, 1.0]])
        dx, dy = mover.get(n, (0.0, 0.0))
        loc[0, 2] += dx
        loc[1, 2] += dy
        T[n] = (T[r["parent"]] @ loc) if r["parent"] else loc
    return T


def _es_identidad(M) -> bool:
    return bool(np.allclose(M, np.eye(3), atol=1e-12))


def _pasar(M, pts):
    P = np.asarray(pts, np.float64).reshape(-1, 2)
    Q = P @ M[:2, :2].T + M[:2, 2]
    return Q


def partes_de_trazos(model: dict, layer: str = "personaje") -> list:
    """Parte de cada trazo del modelo (lista alineada con `model["strokes"]`; None = otra capa). Pixel art: la que escribió el constructor; pintada: la del punto medio de la pincelada."""
    from . import partes as _partes
    names = [p["name"] if isinstance(p, dict) else p for p in model.get("parts", [])]
    out = []
    brush_idx = None
    if any(s["t"] == "brush" and s["l"] == layer for s in model["strokes"]):
        brush_idx = iter(_partes.assign(model, layer))
    for s in model["strokes"]:
        if s["l"] != layer:
            out.append(None)
        elif s["t"] == "brush":
            i = next(brush_idx)
            out.append(names[i] if 0 <= i < len(names) else None)
        else:
            out.append(s.get("p"))
    return out


def fondo_pintada(model: dict, layer: str = "personaje") -> dict:
    """COMPLETA lo tapado de una réplica pintada: para cada parte, el color con que seguir la capa de abajo bajo ella (el de la celda pintada más cercana FUERA de la parte). Una parte que se mueve deja al
    descubierto lo que tapaba y ahí no hay pinceladas (solo el color liso de la silueta): estos son los trazos «fondo» que `posar` pone debajo de todo. Cuesta un repintado: se calcula una vez por modelo.
    -> {parte: (ys, xs, rgb uint8 (n,3))} en píxeles."""
    from . import paint
    W, H = model["size"]
    rgb, _ = paint.paint_layers_painted(model, only_layers=[layer])[layer]
    own, strokes = paint.visible_owners(model, layer)
    es_pincel = np.array([s["t"] == "brush" for s in strokes] + [False])
    pintado = (own >= 0) & es_pincel[own]
    nombres_t = partes_de_trazos(model, layer)
    por_id = {id(t): n for t, n in zip(model["strokes"], nombres_t)}
    lista = sorted({n for n in por_id.values() if n and n != "silueta"})
    clase = np.array([lista.index(por_id.get(id(st))) if por_id.get(id(st)) in lista else -1 for st in strokes] + [-1], np.int16)
    out = {"_pintado": pintado, "_visible_de": (np.where(own >= 0, clase[own], -1), lista)}
    # pinceladas de «partes»/«volumen» que casi no se ven en la imagen (las tapan otras): si viajan con su parte aparecen como manchas lisas donde nunca estuvieron
    vis = np.bincount(own[own >= 0], minlength=len(strokes))
    ocultas = set()
    for i, st in enumerate(strokes):
        if st["t"] == "brush" and st["st"] in ("partes", "volumen"):
            area = paint.stroke_length(st["p"]) * st["w"] / 10.0 + 3.14159 * (st["w"] / 20.0) ** 2
            if vis[i] < 0.6 * area:
                ocultas.add((st["l"], st["st"], st.get("z", 0), st.get("o", 0)))
    out["_ocultas"] = ocultas
    for nom, mk in mascaras(model, layer).items():
        fuera = pintado & ~mk
        if not fuera.any() or not (mk & pintado).any():
            continue
        _, (iy, ix) = ndi.distance_transform_edt(~fuera, return_indices=True)
        ys, xs = np.nonzero(mk)
        # el vecino más cercano solo hace cuñas lisas: se suaviza (la luz baja de la capa de abajo continúa) y se le pone la TEXTURA de la zona (muestras vecinas con corrimiento, sin su parte lisa)
        vor = rgb[iy, ix]
        suave = np.stack([ndi.gaussian_filter(vor[..., c], 5.0) for c in range(3)], -1)
        rng = np.random.default_rng(len(nom) * 7919 + 17)
        dy, dx = rng.integers(-6, 7, (2, H, W))
        yy, xx = np.clip(iy + dy, 0, H - 1), np.clip(ix + dx, 0, W - 1)
        okm = fuera[yy, xx]
        mues = np.where(okm[..., None], rgb[yy, xx], vor)
        textura = mues - np.stack([ndi.gaussian_filter(mues[..., c], 3.0) for c in range(3)], -1)
        col = suave + textura
        out[nom] = (ys, xs, np.clip(np.rint(col[ys, xs]), 0, 255).astype(np.uint8))
    return out


def planos_pintada(model: dict, layer: str = "personaje") -> dict:
    """Cuánto de la silueta de una réplica pintada QUEDÓ LISO (se ve la base de «partes» o el color de la silueta, sin pincelada de detalle): lo que una pose deja descubierto sin completar. -> {planos_px, silueta_px, pct}."""
    from . import paint
    own, strokes = paint.visible_owners(model, layer)
    sil = np.zeros(own.shape, bool)
    for t in model["strokes"]:
        if t["l"] == layer and t["st"] == "silueta" and t["t"] == "poly":
            sil |= vector.fill_rings(t["r"], own.shape[1], own.shape[0])
    plano = np.array([not (st["t"] == "brush" and st["st"] == "detalle") and st.get("p") != "fondo" for st in strokes] + [True])
    n = int((sil & plano[own]).sum())
    return {"planos_px": n, "silueta_px": int(sil.sum()), "pct": 100.0 * n / max(1, int(sil.sum()))}


def fantasmas_pintada(model0: dict, model1: dict, base: np.ndarray, im: np.ndarray, layer: str = "personaje") -> int:
    """Píxeles que CAMBIARON respecto de la pose cero fuera de donde las partes que se mueven estaban o quedaron (con ellas, sus manos y objetos): lo que no tiene dueño es un fantasma."""
    mo, mp = mascaras(model0, layer), mascaras(model1, layer)
    mueven = {n for n, a in (model1.get("_pose") or {}).get("angulos", {}).items() if abs(a) > 1e-3}
    hijos = {n for n in mo if _ancestro_en(model1, n, mueven)}
    union = np.zeros(base.shape[:2], bool)
    for n in mueven | hijos:
        for mk in (mo.get(n), mp.get(n)):
            if mk is not None and mk.shape == union.shape:
                union |= mk
    return int(((im != base).any(-1) & ~union).sum())


def residuo_pintada(model0: dict, model1: dict, base: np.ndarray, im: np.ndarray, layer: str = "personaje") -> dict:
    """Lo que una parte (y sus hijas: manos, revólver) dejó ATRÁS en su lugar original: de los píxeles que la parte desocupó, cuántos siguen a menos de 60 (suma de canales) de su color original. Un revólver
    punteado que queda donde estaba cuenta aquí. -> {vacado_px, residuo_px, pct}."""
    mo, mp = mascaras(model0, layer), mascaras(model1, layer)
    mueven = {n for n, a in (model1.get("_pose") or {}).get("angulos", {}).items() if abs(a) > 1e-3}
    vac = np.zeros(base.shape[:2], bool)
    for n in mo:
        if _ancestro_en(model1, n, mueven) and n in mp and mo[n].shape == vac.shape:
            vac |= mo[n] & ~mp[n]
    for n in mo:                                                  # lo que otra parte (cara, pelo) cubre sigue siendo de ella
        if n not in mueven and not _ancestro_en(model1, n, mueven) and mo[n].shape == vac.shape:
            vac &= ~mo[n]
    d = np.abs(im.astype(np.int32) - base.astype(np.int32)).sum(-1)
    r = int((vac & (d < 60)).sum())
    return {"vacado_px": int(vac.sum()), "residuo_px": r, "pct": 100.0 * r / max(1, int(vac.sum()))}


def _ancestro_en(model: dict, nombre: str, conjunto: set) -> bool:
    rig = model.get("rig") or {}
    while nombre:
        if nombre in conjunto:
            return True
        nombre = (rig.get(nombre) or {}).get("parent")
    return False


def posar(model: dict, angulos: dict, mover: dict | None = None, *, layer: str = "personaje", rig: dict | None = None, rellenar: bool = True, fondo: dict | None = None) -> dict:
    """Modelo nuevo con la pose dada (`angulos` en grados por parte, `mover` en celdas). No toca `model`. Con todos los ángulos en 0 devuelve un modelo IGUAL (mismos trazos, mismos bytes al repintar)."""
    rig = rig or model.get("rig") or auto_rig(model, layer)
    T = transformaciones(rig, angulos, mover)
    out = copy.deepcopy(model)
    out["rig"] = rig
    out["_pose"] = {"angulos": dict(angulos), "mover": {k: list(v) for k, v in (mover or {}).items()}}
    nombres = partes_de_trazos(model, layer)
    if all(_es_identidad(M) for M in T.values()):
        return out
    nuevos = []
    if out.get("mode") == "painted" and fondo is None and any(not np.allclose(M, np.eye(3), atol=1e-4) for M in T.values()):
        fondo = fondo_pintada(model, layer)
    for s, nom in zip(out["strokes"], nombres):
        if s["l"] == layer and s["st"] == "silueta" and s["t"] == "poly" and out.get("mode") == "painted":
            sil_c = s["c"]
            sil_z, sil_o = s.get("z", 0), s.get("o", 0)
            continue
        if s["l"] == layer and s["st"] == "silueta" and s["t"] == "poly":      # el croquis de silueta de la pose cero ya no vale: la silueta nueva son las partes giradas
            continue
        if nom is None or nom not in T:
            nuevos.append(s)
            continue
        M = T[nom]
        if _es_identidad(M):
            nuevos.append(s)
            continue
        if out.get("mode") == "painted" and s["t"] == "brush" and fondo is not None and not np.allclose(M, np.eye(3), atol=1e-4) and (s["l"], s["st"], s.get("z", 0), s.get("o", 0)) in fondo.get("_ocultas", ()):
            continue
        if s["t"] == "poly":
            if s["st"] == "silueta":                      # el croquis de silueta se rehace con las partes ya giradas: aquí no vale
                continue
            s["r"] = [[[round(float(x), 3), round(float(y), 3)] for x, y in _pasar(M, r)] for r in s["r"]]
        elif s["t"] == "dot":
            c = _pasar(M, [[s["x"] + 0.5, s["y"] + 0.5]])[0]
            h = 0.5
            s.update({"t": "poly", "r": [[[round(c[0] - h, 3), round(c[1] - h, 3)], [round(c[0] + h, 3), round(c[1] - h, 3)], [round(c[0] + h, 3), round(c[1] + h, 3)], [round(c[0] - h, 3), round(c[1] + h, 3)]]]})
            s.pop("x", None)
            s.pop("y", None)
        elif s["t"] == "brush":
            Q = _pasar(M, np.asarray(s["p"], np.float64).reshape(3, 2) / 4.0)
            s["p"] = [int(round(v * 4.0)) for v in Q.ravel()]
        nuevos.append(s)
    if out.get("mode") == "painted":
        # la silueta de una réplica pintada es el RECORTE de la capa. Se REPARTE la silueta original entre las partes (cada celda va a la parte que la contiene o, si ninguna, a la más cercana): la unión
        # en pose cero es la silueta original EXACTA; cada trozo gira con su parte. (Antes se usaba la región de cada parte, que no coincide con la silueta: 356 px de diferencia en pose cero.)
        from . import paint
        Lc = next(l for l in model["layers"] if l["name"] == layer)
        gx0, gy0, gw, gh, *_ = paint.lattice(Lc, model["size"])
        orig = [t for t in model["strokes"] if t["l"] == layer and t["st"] == "silueta" and t["t"] == "poly"]
        sil = np.zeros((gh, gw), bool)
        for t in orig:
            sil |= vector.fill_rings([[[x - gx0, y - gy0] for x, y in r] for r in t["r"]], gw, gh)
        mov = [n for n in T if not np.allclose(T[n], np.eye(3), atol=1e-4)]      # menos de ≈ 0,1 px de corrimiento no deja nada al descubierto
        if mov and fondo is None:
            fondo = fondo_pintada(model, layer)
        regs = mascaras(model, layer)
        dueno = np.full((gh, gw), -1, np.int32)
        nombres_r = [n for n in regs if n in T]
        if fondo is not None and "_visible_de" in fondo:      # dueño de cada celda = la parte cuya pincelada se VE ahí (no la región más cercana): la silueta de una parte que se mueve lleva solo lo que ella pinta
            vd, lista = fondo["_visible_de"]
            for j, n in enumerate(nombres_r):
                if n in lista:
                    dueno[(vd == lista.index(n)) & (dueno < 0)] = j
        for j, n in enumerate(nombres_r):
            dueno[regs[n] & (dueno < 0)] = j
        if nombres_r and (dueno >= 0).any():
            _, (iy, ix) = ndi.distance_transform_edt(dueno < 0, return_indices=True)
            dueno = np.where(dueno < 0, dueno[iy, ix], dueno)
        def corridas(trozo):
            anillos = []
            for y in range(trozo.shape[0]):
                fila = trozo[y]
                if not fila.any():
                    continue
                d = np.diff(np.concatenate([[0], fila.view(np.int8), [0]]))
                for x0, x1 in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
                    anillos.append([[float(x0 + gx0), float(y + gy0)], [float(x1 + gx0), float(y + gy0)], [float(x1 + gx0), float(y + gy0 + 1)], [float(x0 + gx0), float(y + gy0 + 1)]])
            return anillos
        estatico = sil.copy() if mov else np.zeros_like(sil)      # la silueta ORIGINAL queda como base (lo que la parte dejó libre lo completa el fondo): sin agujeros por donde se vea la escena
        if mov:
            nuevos.append({"t": "poly", "l": layer, "st": "silueta", "c": sil_c, "r": corridas(estatico), "z": sil_z, "o": sil_o, "p": "silueta"})
            estatico = np.zeros_like(sil)
        for j, nom in enumerate(nombres_r):
            trozo = sil & (dueno == j)
            if nom in mov and fondo is not None:               # lo que la parte «posee» pero no tiene pinceladas (el vestido bajo la manga) no viaja con ella: se queda quieto y el fondo lo completa
                estatico |= trozo & ~fondo["_pintado"]
                trozo = trozo & fondo["_pintado"]
            if not trozo.any():
                continue
            anillos = corridas(trozo)
            nuevos.append({"t": "poly", "l": layer, "st": "silueta", "c": sil_c, "r": [[[round(float(x), 3), round(float(y), 3)] for x, y in _pasar(T[nom], ring)] for ring in anillos], "z": sil_z, "o": sil_o, "p": "silueta"})
        # lo tapado se completa ANTES de mover: bajo cada parte que se mueve, trazos «fondo» (no se mueven) con el color de la capa de abajo
        if mov:
            fz = min([t.get("z", 0) for t in model["strokes"] if t["l"] == layer] or [0])
            pal = out["palette"]
            idx = {h: i for i, h in enumerate(pal)}
            for nom in mov:
                if nom not in fondo:
                    continue
                ys, xs, cs = fondo[nom]
                q = (cs.astype(np.int32) >> 2 << 2) + 2                     # 6 bits por canal (la textura necesita matices)
                for y in np.unique(ys):
                    f = ys == y
                    x_f, q_f = xs[f], q[f]
                    o_ = np.argsort(x_f)
                    x_f, q_f = x_f[o_], q_f[o_]
                    i0 = 0
                    while i0 < len(x_f):
                        i1 = i0 + 1
                        while i1 < len(x_f) and x_f[i1] == x_f[i1 - 1] + 1 and (q_f[i1] == q_f[i0]).all():
                            i1 += 1
                        h = "#%02x%02x%02x" % tuple(int(v) for v in q_f[i0])
                        if h not in idx:
                            idx[h] = len(pal)
                            pal.append(h)
                        X0, X1, Y = int(x_f[i0]), int(x_f[i1 - 1]) + 1, int(y)
                        nuevos.append({"t": "poly", "l": layer, "st": "volumen", "c": idx[h], "r": [[[X0, Y], [X1, Y], [X1, Y + 1], [X0, Y + 1]]], "z": fz, "o": -1, "p": "fondo"})
                        i0 = i1
        if estatico.any():
            nuevos.append({"t": "poly", "l": layer, "st": "silueta", "c": sil_c, "r": corridas(estatico), "z": sil_z, "o": sil_o, "p": "silueta"})
        for p in out.get("parts", []):
            nom = p["name"]
            if p.get("region") and nom in T:
                p["region"] = [[[round(float(x), 3), round(float(y), 3)] for x, y in _pasar(T[nom], r)] for r in p["region"]]
                p["pivot"] = [round(float(v), 3) for v in (T[nom] @ np.array([p["pivot"][0], p["pivot"][1], 1.0]))[:2]] if p.get("pivot") else p.get("pivot")
    out["strokes"] = nuevos
    if rellenar and out.get("mode") != "painted":
        _rellenar(out, layer, base=model)
    return out


def _rellenar(model: dict, layer: str, base: dict | None = None):
    """Juntas sin costuras: las celdas encerradas dentro de la silueta que ningún trazo cubrió (el giro de una parte deja rendijas en la junta) se pintan con el color de la celda pintada más cercana. Es un trazo del
    modelo («dot» con parte «articulacion»), no un mapa de bits: el repintador lo pinta igual que a los demás."""
    from . import paint
    L = next(l for l in model["layers"] if l["name"] == layer)
    gx0, gy0, gw, gh, *_ = paint.lattice(L, model["size"])
    lienzo = paint.paint_layers(model, only_layers=[layer])[layer]
    cub = lienzo >= 0
    huecos = ndi.binary_fill_holes(ndi.binary_closing(cub, iterations=2)) & ~cub
    if base is not None:                                  # los huecos que YA eran huecos en la pose cero (el fondo entre las piernas, encerrado por la sombra del suelo) son fondo de verdad: no se rellenan
        c0 = paint.paint_layers(base, only_layers=[layer])[layer] >= 0
        huecos &= ~(ndi.binary_fill_holes(ndi.binary_closing(c0, iterations=2)) & ~c0)
    if not huecos.any():
        return
    _, (iy, ix) = ndi.distance_transform_edt(~cub, return_indices=True)
    o = max([s.get("o", 0) for s in model["strokes"]] + [0]) + 1
    for y, x in zip(*np.nonzero(huecos)):
        model["strokes"].append({"t": "dot", "l": layer, "st": "detalle", "c": int(lienzo[iy[y, x], ix[y, x]]), "x": int(x + gx0), "y": int(y + gy0), "p": "articulacion", "z": 0, "o": o})
        o += 1


# ------------------------------------------------------------------------------------------------------------------ coordenadas locales
def a_local(model: dict, layer: str = "personaje") -> dict:
    """Cada trazo de la capa con sus coordenadas respecto de la articulación de su parte: `rl` (anillos) / `pl` (pincelada, cuartos de px) / `xl,yl` (punto). Sirve para guardar «lo que es de la parte»."""
    rig = model.get("rig") or auto_rig(model, layer)
    out = copy.deepcopy(model)
    out["rig"] = rig
    for s, nom in zip(out["strokes"], partes_de_trazos(model, layer)):
        if nom not in rig:
            continue
        px, py = rig[nom]["pivot"]
        if s["t"] == "poly":
            s["rl"] = [[[round(x - px, 3), round(y - py, 3)] for x, y in r] for r in s["r"]]
        elif s["t"] == "dot":
            s["xl"], s["yl"] = round(s["x"] - px, 3), round(s["y"] - py, 3)
        elif s["t"] == "brush":
            s["pl"] = [round(v - (px if i % 2 == 0 else py) * 4.0, 3) for i, v in enumerate(s["p"])]
    return out


def de_local(model: dict, layer: str = "personaje") -> dict:
    """Inversa de `a_local`: reconstruye las coordenadas de mundo desde las locales y la articulación."""
    rig = model["rig"]
    out = copy.deepcopy(model)
    nombres = partes_de_trazos(model, layer)
    for s, nom in zip(out["strokes"], nombres):
        if nom not in rig:
            continue
        px, py = rig[nom]["pivot"]
        if "rl" in s:
            s["r"] = [[[int(round(x + px)), int(round(y + py))] for x, y in r] for r in s.pop("rl")]
        if "xl" in s:
            s["x"], s["y"] = int(round(s.pop("xl") + px)), int(round(s.pop("yl") + py))
        if "pl" in s:
            s["p"] = [int(round(v + (px if i % 2 == 0 else py) * 4.0)) for i, v in enumerate(s.pop("pl"))]
    return out


# ------------------------------------------------------------------------------------------------------------------ medidas de una pose
def medir_pose(base: dict, posado: dict, img_base: np.ndarray, img_pose: np.ndarray, layer: str = "personaje") -> dict:
    """Puertas de poses nuevas: paleta conservada por parte, largos de miembro (distancia articulación → punta de la parte), huecos dentro de la silueta."""
    from . import paint
    rig = posado.get("rig") or base.get("rig")
    T = transformaciones(rig, posado["_pose"]["angulos"], posado["_pose"].get("mover"))
    mk = mascaras(base, layer)
    pal = {}
    pintada = base.get("mode") == "painted"
    clave = "k" if pintada else "c"
    tipos = ("brush",) if pintada else ("poly", "dot")
    L0 = L1 = None if pintada else None
    if not pintada:
        L0 = paint.paint_layers(base, only_layers=[layer])[layer]
        L1 = paint.paint_layers(posado, only_layers=[layer])[layer]
    nb = partes_de_trazos(base, layer)
    quedan = [(sb, n) for sb, n in zip(base["strokes"], nb) if not (sb["l"] == layer and sb["st"] == "silueta" and sb["t"] == "poly")] if posado["_pose"]["angulos"] and any(
        v for v in posado["_pose"]["angulos"].values()) else list(zip(base["strokes"], nb))
    nombres = [n for _, n in quedan] if pintada else partes_de_trazos(posado, layer)           # pintada: los trazos conservan su orden; su parte es la de la pose cero
    # paleta conservada: de los colores que la parte usa en la pose cero, cuántos celdas de la parte posada (trazos de esa parte) siguen en esos colores
    por_parte = {}
    for s, nom in zip(posado["strokes"], nombres):
        if nom and s["t"] in tipos:
            por_parte.setdefault(nom, set()).add(int(s[clave]))
    uso0 = {}
    for s, nom in zip(base["strokes"], partes_de_trazos(base, layer)):
        if nom and s["t"] in tipos:
            uso0.setdefault(nom, set()).add(int(s[clave]))
    for n in uso0:
        a, b = uso0[n], por_parte.get(n, set())
        pal[n] = len(a & b) / max(1, len(a))
    largos = {}
    for n, m in mk.items():
        if not m.any():
            continue
        px, py = rig[n]["pivot"]
        ys, xs = np.nonzero(m)
        d = np.hypot(xs + 0.5 - px, ys + 0.5 - py)
        punta = int(np.argmax(d))
        p0 = np.array([xs[punta] + 0.5, ys[punta] + 0.5, 1.0])
        p1 = T[n] @ p0
        piv1 = T[n] @ np.array([px, py, 1.0])
        largos[n] = {"antes": float(d[punta]), "despues": float(np.hypot(p1[0] - piv1[0], p1[1] - piv1[1]))}
    if pintada:                                       # una imagen pintada no tiene celdas «vacías»: los huecos se miran en la imagen (no se cuentan acá)
        huecos, a0, a1 = None, None, None
    else:
        cub1 = L1 >= 0
        cub0 = L0 >= 0
        h0 = ndi.binary_fill_holes(ndi.binary_closing(cub0, iterations=1)) & ~cub0                  # los huecos de la pose cero son fondo de verdad (entre las piernas): no se cuentan
        huecos = int(((ndi.binary_fill_holes(ndi.binary_closing(cub1, iterations=1)) & ~cub1) & ~h0).sum())
        a0, a1 = int((L0 >= 0).sum()), int(cub1.sum())
    return {"paleta_conservada_por_parte": pal, "paleta_min": float(min(pal.values())) if pal else 1.0, "largos": largos,
            "largo_max_desvio_pct": float(max([abs(v["despues"] - v["antes"]) / max(1e-9, v["antes"]) * 100 for v in largos.values()] + [0.0])), "huecos_en_la_silueta_celdas": huecos,
            "celdas_antes": a0, "celdas_despues": a1}


# ------------------------------------------------------------------------------------------------------------------ animación
def ciclo(rig: dict, cuadros: int = 8, amplitud: float = 18.0) -> list:
    """Cuadros de un balanceo en el lugar (brazos y piernas en oposición, la cabeza y los pies acompañan). El cuadro 0 es la pose cero; el cuadro `cuadros` volvería al 0 (cierra el lazo).
    -> lista de {parte: grados}. Lo que no está en el rig se ignora; cada cuadro se pinta con el mismo procedimiento (`posar` + repintado)."""
    def lado(n):
        return -1.0 if n.endswith(("_l", "izquierda", "izquierdo")) else 1.0
    out = []
    for i in range(int(cuadros)):
        ph = 2.0 * math.pi * i / cuadros
        s = math.sin(ph)
        ang = {}
        for n in rig:
            if n.startswith("arm") or "manga" in n:
                ang[n] = amplitud * s * lado(n)
            elif n.startswith("hand") or n == "manos":
                ang[n] = 0.4 * amplitud * s * lado(n)
            elif n.startswith("leg"):
                ang[n] = 0.6 * amplitud * s * -lado(n)
            elif n.startswith("foot"):
                ang[n] = 0.3 * amplitud * s * lado(n)
            elif n in ("head", "cara"):
                ang[n] = -0.25 * amplitud * s
        out.append(ang)
    return out
