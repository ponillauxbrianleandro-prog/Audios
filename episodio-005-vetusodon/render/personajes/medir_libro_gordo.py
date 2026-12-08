#!/usr/bin/env python3
"""Mide la FORMA del libro gordo de la mascota (ronda 3) con renders ortográficos del propio modelo — no con CLIP — y la compara con la foto del autor.

Qué se mide (todo sobre la silueta alfa de render ortográfico, 1 px = 1 mm; patas, ojos, cejas y cinta ocultos):
  · corte de cabeza (mirando desde +x): grosor máx / ancho, grosor de la punta / grosor máx, ajuste parabólico de cada tapa (R² y residuo máximo en mm: un arco liso
    deja < 2–3 mm; las tapas en S de la ronda 2 dejaban ≈ 30 mm);
  · vista del canto largo (mirando desde +y): lo mismo a lo largo del libro;
  · que ningún vértice del bloque de hojas sobresalga de las tapas (sin hojas que asomen);
  · líneas de hoja visibles en el canto (valles del perfil de intensidad en el render ortográfico del canto, a 1 mm/px).
Referencia (foto del autor, assets/ref/libro_gordo_autor.png, panel superior derecho, medida a ojo sobre píxeles ±0,03): grosor/ancho ≈ 0,40–0,45 incluyendo
las tapas, grosor de la punta / máx ≈ 0,45–0,70 según el panel (el tomo no es un lente perfecto: las puntas son romas).
Uso: .venv_bpy/bin/python render/personajes/medir_libro_gordo.py [salida.json]
"""
import json
import sys
from pathlib import Path

import numpy as np

AQUI = Path(__file__).resolve().parent
sys.path.insert(0, str(AQUI))
import bpy  # noqa: E402
import cv2  # noqa: E402
import importlib  # noqa: E402
import os  # noqa: E402
M3 = importlib.import_module(os.environ.get("MASCOTA_MOD", "mascota_3d"))  # noqa: E402

SALIDA = Path(sys.argv[1]) if len(sys.argv) > 1 else AQUI.parents[1] / "informes" / "informe_libro_gordo.json"
PX_M = 1000.0           # px por metro en el render ortográfico (1 mm/px)


def render_ortografico(m, giro, ruta):
    pose = dict(cam=(0.0, giro, 3.2, 70.0), patas_local=[(0.255, -0.165, -0.38), (0.255, 0.165, -0.38), (-0.255, -0.165, -0.38), (-0.255, 0.165, -0.38)])
    m.render(pose, ruta)
    im = cv2.imread(str(ruta), cv2.IMREAD_UNCHANGED)
    return im


def silueta(im):
    """Columnas de la silueta alfa: (primera columna, borde de arriba, borde de abajo) de la tira contigua más larga."""
    a = im[..., 3] > 127
    hay = a.any(0)
    mejor, ini = (0, 0), None
    for c, h in enumerate(list(hay) + [False]):
        if h and ini is None:
            ini = c
        if not h and ini is not None:
            if c - ini > mejor[1] - mejor[0]:
                mejor = (ini, c)
            ini = None
    top, bot = [], []
    for c in range(mejor[0], mejor[1]):
        r = np.where(a[:, c])[0]
        top.append(r.min())
        bot.append(r.max())
    return mejor[0], np.array(top, float), np.array(bot, float)


def parabola(x, y):
    """Ajuste parabólico; devuelve (coeficientes, R², residuo máximo en mm). Una S o una onda de unos mm sobre el arco se ve en el residuo máximo."""
    p = np.polyfit(x, y, 2)
    res = y - np.polyval(p, x)
    r2 = 1 - (res ** 2).sum() / max(((y - y.mean()) ** 2).sum(), 1e-9)
    return p, float(r2), float(np.abs(res).max())


def medir_corte(im, nombre):
    x0, top, bot = silueta(im)
    n = len(top)
    xs = np.arange(n, dtype=float)
    alto = bot - top
    ancho = float(n)
    hmax = float(alto.max())
    # punta: altura a 4 % del extremo (la silueta incluye el vuelo de la tapa que se curva)
    i_p = int(0.06 * n)
    punta = float(min(alto[i_p], alto[n - 1 - i_p]))
    # arco de cada tapa en el 80 % central
    a, b = int(0.10 * n), int(0.90 * n)
    pt, r2t, rest = parabola(xs[a:b], -top[a:b])
    pb, r2b, resb = parabola(xs[a:b], bot[a:b])
    return dict(
        vista=nombre,
        ancho_mm=round(ancho, 1), grosor_max_mm=round(hmax, 1),
        grosor_sobre_ancho=round(hmax / ancho, 3),
        punta_sobre_max=round(punta / hmax, 3),
        r2_tapa_superior=round(r2t, 4), r2_tapa_inferior=round(r2b, 4),
        convexa_superior=bool(pt[0] < 0), convexa_inferior=bool(pb[0] < 0),
        residuo_max_mm_tapa_superior=round(rest, 2), residuo_max_mm_tapa_inferior=round(resb, 2),
    )


def bbox_mundo(ob, deps):
    ev = ob.evaluated_get(deps)
    me = ev.to_mesh()
    co = np.array([ob.matrix_world @ v.co for v in me.vertices])
    ev.to_mesh_clear()
    return co.min(0), co.max(0)


def main():
    out_dir = SALIDA.parent / "libro_gordo"
    out_dir.mkdir(parents=True, exist_ok=True)
    m = M3.Mascota(px=1000, muestras=24, sombra=False, hilos=4, ortho_ancho=1.0)
    for o in bpy.data.objects:
        n = o.name.split(".")[0]
        if n.startswith(("pata", "pie", "rodilla", "ojo", "brillo", "ceja", "cinta", "Plane")):
            o.hide_render = True
    res = dict(parametros={k: getattr(M3, k, None) for k in ("T_C", "FB", "GB", "RIZO", "BOM", "BOM_LOMO", "SOBRE", "TAPA", "LINEAS_CANTO", "AW", "ONDA")})
    cab = render_ortografico(m, 90.0, out_dir / "corte_cabeza.png")
    res["corte_cabeza"] = medir_corte(cab, "cabeza (desde +x): lomo → canto")
    can = render_ortografico(m, 0.0, out_dir / "corte_canto.png")
    res["corte_canto"] = medir_corte(can, "canto largo (desde +y): cabeza → cola")
    # bloque de hojas dentro de las tapas
    deps = bpy.context.evaluated_depsgraph_get()
    bp0, bp1 = bbox_mundo(bpy.data.objects["paginas"], deps)
    bs0, bs1 = bbox_mundo(bpy.data.objects["tapa_sup"], deps)
    bi0, bi1 = bbox_mundo(bpy.data.objects["tapa_inf"], deps)
    c0 = np.minimum(bs0, bi0)
    c1 = np.maximum(bs1, bi1)
    sobresale = float(max((bp1 - c1)[:2].max(), (c0 - bp0)[:2].max()))
    # alto real de la cara de hojas (malla «paginas») en el medio del canto largo y en el medio de la cabeza
    ev = bpy.data.objects["paginas"].evaluated_get(deps)
    me = ev.to_mesh()
    co = np.array([bpy.data.objects["paginas"].matrix_world @ v.co for v in me.vertices])
    ev.to_mesh_clear()
    canto = co[(np.abs(co[:, 0]) < 0.03) & (co[:, 1] > 0.2)]
    cabeza = co[(co[:, 0] > M3.HX - 0.03) & (np.abs(co[:, 1]) < 0.05)]
    hmax_m = res["corte_cabeza"]["grosor_max_mm"] / 1000.0
    res["cara_de_hojas"] = dict(
        canto_largo_mm=round(1000 * float(canto[:, 2].max() - canto[:, 2].min()), 1),
        cabeza_mm=round(1000 * float(cabeza[:, 2].max() - cabeza[:, 2].min()), 1),
        canto_sobre_grosor_total=round(float((canto[:, 2].max() - canto[:, 2].min()) / hmax_m), 3),
        cabeza_sobre_grosor_total=round(float((cabeza[:, 2].max() - cabeza[:, 2].min()) / hmax_m), 3),
    )
    res["bloque_dentro_de_tapas"] = dict(max_sobresale_mm=round(1000 * sobresale, 1), holgura_tapa_mm=round(1000 * float(min((c1 - bp1)[:2].min(), (bp0 - c0)[:2].min())), 1))
    # líneas de hoja en el canto: franja vertical al medio del canto largo (render ortográfico, 1 mm/px)
    g = cv2.cvtColor(can[..., :3], cv2.COLOR_BGR2GRAY).astype(np.float32)
    a = can[..., 3] > 127
    cols = np.where(a.any(0))[0]
    cuentas = []
    for c0_ in np.linspace(cols.min() + 0.25 * (cols.max() - cols.min()), cols.min() + 0.75 * (cols.max() - cols.min()), 5).astype(int):
        banda = g[:, c0_: c0_ + 16].mean(1)
        filas = np.where(a[:, c0_ + 8])[0]
        perfil = banda[filas.min(): filas.max() + 1]
        alto = perfil - cv2.GaussianBlur(perfil[:, None], (0, 0), 4.0)[:, 0]
        valles = [i for i in range(2, len(alto) - 2) if alto[i] < alto[i - 1] and alto[i] <= alto[i + 1] and alto[i] < -1.5]
        cuentas.append(len(valles))
    res["lineas_de_hoja_visibles_canto"] = dict(por_franja=cuentas, mediana=int(np.median(cuentas)), esperadas=getattr(M3, "LINEAS_CANTO", None))
    SALIDA.parent.mkdir(parents=True, exist_ok=True)
    SALIDA.write_text(json.dumps(res, indent=1, ensure_ascii=False))
    print(json.dumps(res, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
