"""Ponerle a un personaje la ropa o los rasgos de otro (cada uno armado por separado, desde su propio dibujo).

Los dos modelos comparten la misma anatomía y los mismos huesos: las piezas del otro se llevan de su esqueleto al de este y siguen a los mismos
huesos. Las proporciones son las del que recibe; la piel que asoma toma su tono."""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
from scipy import ndimage as ndi

from ..core.errors import UserError
from ..core.jsonio import read_json, write_json
from ..vision import color as C
from . import juez, posar
from .prueba2 import FONDO, vista_con_partes
from .tresde import escena as E
from .tresde import raster as R
from .tresde.construir import Escena

GRUPOS = {"ropa": {"torso", "vestido", "pierna", "calzado", "cinturon", "bolso", "capa", "bufanda", "sombrero", "casco", "capucha", "guante",
                   "objeto", "accesorio", "pieza"},
          "rasgos": {"cara", "ojos", "boca", "pelo", "cuello"}, "pelo": {"pelo"}, "sombrero": {"sombrero", "casco", "capucha"}, "calzado": {"calzado"},
          "torso": {"torso", "capa", "bufanda"}, "piernas": {"pierna"}, "cara": {"cara", "ojos", "boca"}}
ARTICULACIONES = ["root", "spine05", "spine04", "spine03", "spine02", "spine01", "neck01", "neck02", "head"] + [
    f"{h}{lado}" for h in ("shoulder01", "upperarm01", "lowerarm01", "wrist", "upperleg01", "lowerleg01", "foot") for lado in (".L", ".R")]
UMBRAL = {"cara_de": 2.0, "color_pieza": 6.0, "visible_min": 60}


def _ajuste(a: Escena, b: Escena) -> tuple:
    """Lleva los vértices del cuerpo de B al de A: una escala y un traslado globales, más el corrimiento de cada hueso principal (mezclado con
    los pesos, así nada se tuerce). Manos, pies y cara siguen a su hueso principal: los dedos detectados tienen ruido."""
    nombres = list(b.huesos["nombres"])
    if list(a.huesos["nombres"]) != nombres:
        raise UserError("los dos modelos no comparten los mismos huesos")
    principales = [n for n in ARTICULACIONES if n in nombres]
    idx = [nombres.index(n) for n in principales]
    pb, pa = np.asarray(b.huesos["cabeza"], float)[idx], np.asarray(a.huesos["cabeza"], float)[idx]
    cb, ca = pb.mean(0), pa.mean(0)
    escala = float(np.sum((pa - ca) * (pb - cb)) / max(np.sum((pb - cb) ** 2), 1e-9))
    mover = lambda V: ca + escala * (V - cb)                                                       # noqa: E731
    padre = [int(v) for v in b.huesos["padre"]]
    resto = np.zeros((len(nombres), 3))
    for i, nombre in enumerate(nombres):
        j = i
        while nombres[j] not in principales and padre[j] >= 0:
            j = padre[j]
        k = principales.index(nombres[j]) if nombres[j] in principales else 0
        resto[i] = pa[k] - mover(pb[k])

    def llevar(V, bi, bw):
        return mover(V) + np.einsum("nk,nkj->nj", bw.astype(float), resto[bi])

    return llevar, float(np.linalg.norm(pa - mover(pb), axis=1).mean()), escala


def _observar(run: Path) -> tuple:
    """(dibujo, figura, puntos, partes) de la corrida: lo mismo que miró su modelo 3D."""
    from . import observar
    from .tresde import modelar
    estado = read_json(run / "estado.json")
    img, _ventana, figura = modelar.lo_que_se_modela(run, estado)
    img = np.asarray(img, np.uint8)[..., :3]
    obs = observar.observar(img, modo=estado.get("modo", "pintado"))
    return img, figura if figura is not None else obs["figura"], obs["puntos"], [(n, es, m) for n, es, m in obs["partes"]]


ALINEAR = ("ojo_i", "ojo_d", "nariz", "hombro_i", "hombro_d", "cadera_i", "cadera_d", "rodilla_i", "rodilla_d", "tobillo_i", "tobillo_d")


def _alinear(pa: dict, pb: dict) -> tuple:
    """Escala y traslado que llevan los puntos de B a los de A -> (escala, (dx, dy), error mediano en anchos de hombros)."""
    n = [k for k in ALINEAR if k in pa and k in pb and pa[k][2] >= 0.3 and pb[k][2] >= 0.3]
    if len(n) < 4:
        return None
    A, B = np.array([pa[k][:2] for k in n], float), np.array([pb[k][:2] for k in n], float)
    ca, cb = np.median(A, 0), np.median(B, 0)
    ra, rb = np.linalg.norm(A - ca, axis=1), np.linalg.norm(B - cb, axis=1)
    escala = float(np.median(ra / np.maximum(rb, 1e-6)))
    if abs(escala - 1) < 0.04:
        escala = 1.0                                                  # la diferencia chica es ruido de detección, no tamaño
    d = np.median(A - escala * B, 0)
    if np.abs(d - (1 - escala) * B.mean(0)).max() < 1.5:
        d = (1 - escala) * B.mean(0)
    ancho = abs(float(A[n.index("hombro_i")][0] - A[n.index("hombro_d")][0])) if "hombro_i" in n and "hombro_d" in n else 1.0
    error = float(np.median(np.linalg.norm(escala * B + d - A, axis=1))) / max(ancho, 1.0)
    return escala, d, error


def _sobre_el_cuerpo(a_run: Path, b_run: Path, clases: set) -> tuple | None:
    """Las piezas de B armadas sobre el cuerpo de A (mismas proporciones y pose): exactas, sin deformar. None si las poses no coinciden."""
    from .tresde import construir
    _img_a, fig_a, puntos_a, _ = _observar(a_run)
    img_b, fig_b, puntos_b, vistas_b = _observar(b_run)
    al = _alinear(puntos_a, puntos_b)
    if al is None or al[2] > 0.3:
        return None
    escala, d, error = al
    h, w = fig_a.shape
    if escala != 1.0 or np.abs(d).max() > 0.5 or fig_b.shape != fig_a.shape:
        inv = lambda x, orden: ndi.affine_transform(x, np.diag([1 / escala] * 2), offset=(-d[1] / escala, -d[0] / escala),    # noqa: E731
                                                    output_shape=(h, w), order=orden, mode="nearest")
        img_b = np.stack([inv(img_b[..., k], 1) for k in range(3)], -1)
        fig_b = inv(fig_b.astype(np.uint8), 0) > 0
        vistas_b = [(n, es, inv(m.astype(np.uint8), 0) > 0) for n, es, m in vistas_b]
        puntos_b = {k: [v[0] * escala + d[0], v[1] * escala + d[1], v[2]] for k, v in puntos_b.items()}
    cuerpo = construir.ajustar_cuerpo(fig_a, puntos_a)
    esc = construir.construir(img_b, fig_b, puntos_b, vistas=vistas_b, cuerpo=cuerpo)
    mallas = [m for m in esc.mallas if "bi" in m.extra and m.extra.get("clase") in clases]
    return mallas, round(error, 4), escala


def _colores(esc: Escena) -> tuple:
    img, buf = R.dibujar(esc.mallas, esc.cam, ss=1, fondo=FONDO, buffers=True)
    return img, buf["pieza"]


def _tono_piel(esc: Escena) -> np.ndarray | None:
    img, ids = _colores(esc)
    cara = [i for i, m in enumerate(esc.mallas) if m.extra.get("clase") == "cara"]
    px = img[np.isin(ids, cara)]
    if len(px) < 30:
        return None
    lab = C.rgb_to_oklab(px.astype(np.float32) / 255.0)
    L = lab[:, 0]
    medio = lab[(L > np.percentile(L, 40)) & (L < np.percentile(L, 90))]          # sin cejas ni ojos
    return np.median(medio if len(medio) > 10 else lab, 0)


def _es_piel(rgb) -> bool:
    L, a_, b_ = [float(v) for v in C.rgb_to_oklab(np.asarray(rgb, np.float32) / 255.0)]
    return 0.45 < L < 0.93 and 0.01 < a_ < 0.11 and 0.02 < b_ < 0.12


def _retocar_piel(tex: np.ndarray, corrimiento: np.ndarray) -> np.ndarray:
    lab = C.rgb_to_oklab(tex[..., :3].astype(np.float32) / 255.0) + corrimiento.astype(np.float32)
    out = tex.copy()
    out[..., :3] = np.clip(np.rint(C.oklab_to_rgb(lab) * 255), 0, 255).astype(np.uint8)
    return out


def _rellenar_huecos(esc: Escena, huecos: np.ndarray) -> list:
    """Parches detrás de las piezas vecinas para los huecos chicos que lo nuevo no cubre (la franja de cuello entre el mentón y la prenda). Son
    cuerpo inferido: la puerta de huecos se mide antes de rellenar."""
    from scipy.spatial import cKDTree

    from .tresde import construir
    img, buf = R.dibujar(esc.mallas, esc.cam, ss=1, fondo=FONDO, buffers=True)
    ids = buf["pieza"]
    es_de = np.array(["bi" in m.extra for m in esc.mallas] + [False])                  # -1 (nada) cae en el último: falso
    personaje = es_de[ids]
    frente = np.full(ids.shape, np.nan)
    for m in esc.mallas:
        if "bi" in m.extra:
            frente = np.fmax(frente, construir.profundidades(m.V, m.F, esc.cam)[0])
    lab_, n = ndi.label(huecos, structure=np.ones((3, 3), bool))
    parches = []
    for k in range(1, n + 1):
        zona = ndi.binary_dilation(lab_ == k, structure=np.ones((3, 3), bool))
        anillo = ndi.binary_dilation(zona, iterations=2) & personaje & ~zona & ~np.isnan(frente)
        if anillo.sum() < 3:
            continue
        cerca = [int(i) for i in np.unique(ids[anillo])]
        piel = [i for i in cerca if esc.mallas[i].extra.get("clase") in ("cara", "cuello", "mano")]
        relleno = img.copy()
        de_piel = anillo & np.isin(ids, piel)
        if de_piel.sum() >= 3:
            relleno[zona] = np.median(img[de_piel], 0).astype(np.uint8)
        else:
            _, (iy, ix) = ndi.distance_transform_edt(~anillo, return_indices=True)
            relleno[zona] = img[iy, ix][zona]
        pts, tri, _borde = construir.malla_de_silueta(zona)
        if not len(tri):
            continue
        V = esc.cam.desproyectar(pts, np.full(len(pts), float(np.median(frente[anillo])) - 0.05))
        atlas, org, ancho = construir._atlas(relleno, zona, "pieza", None)
        vecinos = [esc.mallas[i] for i in cerca if "bi" in esc.mallas[i].extra]
        uv = np.concatenate([esc.cam.proyectar(m.V)[0] for m in vecinos])
        _, j = cKDTree(uv).query(pts)                                                 # se mueve con la pieza de al lado
        bi, bw = np.concatenate([m.extra["bi"] for m in vecinos])[j], np.concatenate([m.extra["bw"] for m in vecinos])[j]
        parches.append(R.Malla(V, tri, construir._uv(pts, atlas, org, ancho, False), atlas, f"relleno_{k}",
                               {"clase": "piel" if de_piel.sum() >= 3 else "pieza", "es": "relleno", "bi": bi, "bw": bw, "inferida": 1.0,
                                "area": int(zona.sum()), "relleno": True, **({"vecino": True} if vecinos and vecinos[0].extra.get("vecino") else {})}))
    return parches


def vestir(de_quien, con_quien, *, que=("ropa",), nombre: str | None = None, dimensiones=("3d2d", "2d"), aviso=None) -> dict:
    """`de_quien` (rasgos y proporciones) se pone lo de `con_quien` indicado en `que` (grupos de GRUPOS). -> informe; queda en de_quien/vestidos/."""
    a_run, b_run = Path(de_quien), Path(con_quien)
    for run in (a_run, b_run):
        if not (run / "3d" / "escena" / "escena.json").exists():
            raise UserError(f"{run}: falta el modelo 3D (kernel academia 3d)")
    faltan = [q for q in que if q not in GRUPOS]
    if faltan:
        raise UserError(f"no sé qué es {faltan}: hay {', '.join(GRUPOS)}")
    t0 = time.time()
    a, b = E.cargar(a_run / "3d" / "escena"), E.cargar(b_run / "3d" / "escena")
    clases = set().union(*(GRUPOS[q] for q in que))
    nombre = nombre or f"con_{'-'.join(que)}_de_{b_run.name}"
    salida = a_run / "vestidos" / nombre
    salida.mkdir(parents=True, exist_ok=True)

    s = float(np.linalg.norm(posar.marcas(a)["hombro_i"] - posar.marcas(a)["hombro_d"]))
    tono_a, tono_b = _tono_piel(a), _tono_piel(b)
    avisar = aviso or (lambda m: None)

    directo = _sobre_el_cuerpo(a_run, b_run, clases)
    if directo is not None:
        piezas_b, residuo, escala = directo
        metodo = "armadas sobre su cuerpo"
    else:
        avisar("vestir: las poses no coinciden; se llevan las mallas de un esqueleto al otro")
        llevar, residuo, escala = _ajuste(a, b)
        residuo /= max(s, 1e-6)
        piezas_b = [R.Malla(llevar(m.V, m.extra["bi"], m.extra["bw"]), m.F, m.UV, m.tex, m.nombre, m.extra)
                    for m in b.mallas if "bi" in m.extra and m.extra.get("clase") in clases]
        metodo = "llevadas de su esqueleto"

    quedan = [m for m in a.mallas if "bi" not in m.extra or m.extra.get("clase") not in clases]
    # cómo se ven en su propio dueño (para comparar colores): B entero con esas piezas
    img_b, ids_b = _colores(b)
    traidas, origen = [], []
    por_nombre = {m.nombre: i for i, m in enumerate(b.mallas)}
    for m in piezas_b:
        tex = m.tex
        i = por_nombre.get(m.nombre)
        px = img_b[ids_b == i] if i is not None else m.tex[..., :3][m.tex[..., 3] > 200]
        if "ropa" in que and m.extra.get("clase") not in ("cara", "ojos", "boca") and len(px) >= 6 and tono_a is not None and tono_b is not None \
                and _es_piel(np.median(px, 0)):
            tex = _retocar_piel(m.tex, tono_a - tono_b)                     # la piel que asoma es la de quien recibe
        nitida = {"vecino": True} if any(x.extra.get("vecino") for x in a.mallas) else {}          # en píxel art, sin mezclar píxeles
        traidas.append(R.Malla(m.V, m.F, m.UV, tex, f"{m.nombre}_de_{b_run.name}", {**m.extra, **nitida, "traida": True}))
        origen.append(i)
    if not traidas:
        raise UserError(f"{b_run.name} no tiene piezas de {', '.join(que)}")
    informe_a = dict(a.informe)
    informe_a["cambios"] = {"de": b_run.name, "que": list(que), "piezas": len(traidas), "metodo": metodo}
    from .tresde.construir import bordes_limpios
    # sin los anillos de un píxel que cada pieza tenía de su vecina (la de antes: una línea de otro color en el borde)
    nueva = Escena(a.cam, bordes_limpios(quedan + traidas), a.huesos, informe_a)

    # controles
    img_a, ids_a = _colores(a)
    img_n, ids_n = _colores(nueva)
    rasgo = lambda esc, ids: np.isin(ids, [k for k, m in enumerate(esc.mallas) if m.extra.get("clase") in ("cara", "ojos", "boca")])   # noqa: E731
    comun = rasgo(a, ids_a) & rasgo(nueva, ids_n)
    cara_de = float(juez.de2000(juez.lab(img_a)[comun], juez.lab(img_n)[comun]).mean()) if comun.sum() > 20 else None
    lab_b, lab_n = juez.lab(img_b), juez.lab(img_n)
    colores, perdidas = {}, []
    for k, (m, i) in enumerate(zip(traidas, origen)):
        j = len(quedan) + k
        if i is None:
            continue
        eb, en = ndi.binary_erosion(ids_b == i), ndi.binary_erosion(ids_n == j)
        if (ids_b == i).sum() < UMBRAL["visible_min"]:
            continue
        if (ids_n == j).sum() < UMBRAL["visible_min"] // 2:
            perdidas.append(m.nombre)
        elif min(eb.sum(), en.sum()) >= 12 and not _es_piel(np.median(img_b[eb], 0)):
            colores[m.nombre] = round(float(juez.de2000(np.median(lab_b[eb], 0)[None], np.median(lab_n[en], 0)[None])[0]), 2)
    # sin huecos: donde los dos eran personaje, el resultado también (un cuello o un mechón que falte se nota acá)
    figura = lambda esc, ids: ndi.binary_erosion(np.isin(ids, [k for k, m in enumerate(esc.mallas) if "bi" in m.extra]))      # noqa: E731
    ambos = figura(a, ids_a) & figura(b, ids_b) if a.cam.size == b.cam.size and escala == 1.0 else figura(a, ids_a)
    sin_nada = ambos & ~np.isin(ids_n, [k for k, m in enumerate(nueva.mallas) if "bi" in m.extra])
    huecos = ndi.binary_opening(sin_nada, structure=np.ones((2, 2), bool))           # un punto suelto no cuenta, pero igual se rellena
    frac_huecos = float(huecos.sum()) / max(1, int(ambos.sum()))
    # la cabeza de quien recibe queda entera (lo único que puede taparla es un pelo o un sombrero nuevo)
    nuevos_arriba = [len(quedan) + k for k, m in enumerate(traidas) if m.extra.get("clase") in ("pelo", "sombrero", "casco", "capucha")]
    antes = rasgo(a, ids_a) & ~np.isin(ids_n, nuevos_arriba)
    intacta = float((antes & rasgo(nueva, ids_n)).sum() / max(1, antes.sum()))
    parches = _rellenar_huecos(nueva, sin_nada) if sin_nada.any() else []
    nueva = Escena(a.cam, nueva.mallas + parches, a.huesos, informe_a)
    puertas = {"sin_huecos": frac_huecos <= 0.004,
               "cara": cara_de is None or cara_de <= UMBRAL["cara_de"] or "cara" in que or "rasgos" in que,
               "cabeza_entera": intacta >= 0.97 or "cara" in que or "rasgos" in que,
               "colores_de_la_ropa": all(v <= UMBRAL["color_pieza"] for v in colores.values()), "piezas": not perdidas}

    E.guardar(nueva, salida / "3d" / "escena")
    estado = read_json(a_run / "estado.json")
    write_json(salida / "estado.json", estado)
    out = {"que": list(que), "de": str(b_run), "piezas_traidas": [m.nombre for m in traidas], "puertas": puertas, "ok": all(puertas.values()),
           "cifras": {"cara_de2000": None if cara_de is None else round(cara_de, 3), "colores": colores, "perdidas": perdidas,
                      "huecos_pct": round(100 * frac_huecos, 3), "rellenados_px": int(sin_nada.sum()), "cabeza_entera": round(intacta, 4),
                      "metodo": metodo, "escala": round(escala, 4), "diferencia_de_poses_en_hombros": round(residuo, 4)}}
    modo = estado.get("modo", "pintado")
    img, figura, partes, z = vista_con_partes(nueva, nueva.cam, ss=1 if modo == "pixel" else 3)
    from PIL import Image
    Image.fromarray(img).save(salida / "3d2d.png")
    out["imagenes"] = {"3d2d": str(salida / "3d2d.png")}
    if "2d" in dimensiones:
        from . import pintar2d
        plana = pintar2d.pintar(img, figura=figura, partes=partes, profundidad=z, modo=modo)
        Image.fromarray(plana["imagen"]).save(salida / "2d.png")
        out["imagenes"]["2d"] = str(salida / "2d.png")
        out["2d_fidelidad"] = plana["fidelidad"]
    out["segundos"] = round(time.time() - t0, 1)
    write_json(salida / "informe_vestir.json", out)
    return out
