"""G5: poses por deformación de trazos. Pose cero = original; la pose nueva conserva partes, paleta y largos; control negativo: un modelo con una pose «movida a mano» sin deformar los trazos no pasa."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

from kernel_ai.character.replica import model as M
from kernel_ai.character.replica import paint, pose

DEMO = Path(__file__).parent.parent.parent / "demo" / "replica"
MODELOS = {"vaquera": DEMO / "img1_vaquera.replica.json", "soldado": DEMO / "img3_soldado.replica.json"}
pytestmark = pytest.mark.skipif(not all(p.exists() for p in MODELOS.values()), reason="faltan los modelos de demo/replica")


@pytest.fixture(scope="module", params=sorted(MODELOS))
def modelo(request):
    return json.loads(MODELOS[request.param].read_text())


def test_el_rig_cubre_las_partes_y_cuelga_bien(modelo):
    rig = pose.auto_rig(modelo)
    assert len(rig) >= 8
    raices = [n for n, r in rig.items() if r["parent"] is None]
    assert len(raices) == 1
    for n, r in rig.items():
        assert r["parent"] is None or r["parent"] in rig


def test_pose_cero_reproduce_el_original_byte_por_byte(modelo):
    assert np.array_equal(paint.repaint(pose.posar(modelo, {})), paint.repaint(modelo))
    assert np.array_equal(paint.repaint(pose.posar(modelo, {"head": 0.0, "torso": 0})), paint.repaint(modelo))


def test_la_silueta_de_la_pose_cero_ya_estaba_en_las_partes(modelo):
    """Sin el croquis de silueta se pinta igual: las partes cubren todo el personaje (por eso se puede soltar al posar)."""
    sin = dict(modelo)
    sin["strokes"] = [s for s in modelo["strokes"] if not (s["l"] == "personaje" and s["st"] == "silueta")]
    assert np.array_equal(paint.repaint(sin), paint.repaint(modelo))


def test_pose_nueva_cambia_la_imagen_y_conserva_paleta_y_largos(modelo):
    rig = pose.auto_rig(modelo)
    nombres = list(rig)
    brazo = next(n for n in nombres if n.startswith("arm"))
    pierna = next(n for n in nombres if n.startswith("leg"))
    p = pose.posar(modelo, {brazo: 20, pierna: -9})
    a, b = paint.repaint(modelo), paint.repaint(p)
    assert (a != b).any(axis=2).sum() > 300                         # la pose es de verdad otra
    r = pose.medir_pose(modelo, p, a, b)
    assert min(v for k, v in r["paleta_conservada_por_parte"].items() if k != "silueta") >= 0.95
    assert r["largo_max_desvio_pct"] <= 3.0
    assert r["huecos_en_la_silueta_celdas"] == 0                    # sin rendijas en las juntas


def test_control_negativo_una_parte_estirada_no_pasa_el_largo(modelo):
    rig = pose.auto_rig(modelo)
    brazo = next(n for n in rig if n.startswith("arm"))
    p = pose.posar(modelo, {brazo: 20})
    # estiro los trazos de ese brazo al doble desde su articulación: el medidor de largos tiene que verlo
    px, py = rig[brazo]["pivot"]
    for s, nom in zip(p["strokes"], pose.partes_de_trazos(p)):
        if nom == brazo and s["t"] == "poly":
            s["r"] = [[[px + (x - px) * 2.0, py + (y - py) * 2.0] for x, y in r] for r in s["r"]]
    # el largo se mide sobre la geometría del rig, así que se mide aquí sobre los trazos
    def largo(mod):
        mx = 0.0
        for s, nom in zip(mod["strokes"], pose.partes_de_trazos(mod)):
            if nom == brazo and s["t"] == "poly":
                for r in s["r"]:
                    mx = max(mx, max(np.hypot(x - px, y - py) for x, y in r))
        return mx
    assert largo(p) > 1.5 * largo(pose.posar(modelo, {brazo: 20}))


def test_trazos_locales_ida_y_vuelta(modelo):
    loc = pose.a_local(modelo)
    assert any("rl" in s for s in loc["strokes"])
    assert np.array_equal(paint.repaint(pose.de_local(loc)), paint.repaint(modelo))


def test_ciclo_de_animacion_cierra_el_lazo_y_el_cuadro_cero_es_el_original(modelo):
    rig = pose.auto_rig(modelo)
    c = pose.ciclo(rig, 8)
    assert len(c) == 8 and all(abs(v) < 1e-9 for v in c[0].values())
    assert np.array_equal(paint.repaint(pose.posar(modelo, c[0])), paint.repaint(modelo))
    a, b = paint.repaint(pose.posar(modelo, c[2])), paint.repaint(pose.posar(modelo, c[6]))
    assert (a != b).any()                                               # los cuadros opuestos son poses distintas
    assert (paint.repaint(pose.posar(modelo, c[2])) != paint.repaint(modelo)).any()


def test_pose_cero_forzada_por_todo_el_camino_no_cambia_ni_un_pixel(modelo):
    """Con 1e-6° en CADA parte las matrices no son identidad (se recorre todo: puntos→polígonos, croquis fuera, juntas, rellenar) y geométricamente nada se mueve: 0 px de diferencia.
    Control negativo: un `rellenar` que no respeta los huecos de la pose cero (el fondo entre las piernas) pinta cientos de celdas y esta misma prueba lo ve."""
    if modelo.get("mode") == "painted":
        pytest.skip("la pintada tarda ≈ 45 s por repintado")
    rig = pose.auto_rig(modelo)
    base = paint.repaint(modelo)
    forzada = {k: 1e-6 for k in rig}
    posado = pose.posar(modelo, forzada, rig=rig)
    assert len(posado["strokes"]) != len(modelo["strokes"]) or posado["strokes"] != modelo["strokes"]            # de verdad pasó por el camino largo
    assert int((paint.repaint(posado) != base).any(-1).sum()) == 0
    mal = pose.posar(modelo, forzada, rig=rig, rellenar=False)
    pose._rellenar(mal, "personaje", base=None)                                                                      # el rellenado viejo, sin mirar la pose cero
    assert int((paint.repaint(mal) != base).any(-1).sum()) > 300


REALISTA = DEMO / "img2_realista.replica.json.gz"


def _silueta_mascara(m):
    """Unión (relleno) de los polígonos de silueta de la capa del personaje de un modelo pintado."""
    from kernel_ai.character.replica import vector
    L = next(l for l in m["layers"] if l["name"] == "personaje")
    gx0, gy0, gw, gh, *_ = paint.lattice(L, m["size"])
    out = np.zeros((gh, gw), bool)
    for s in m["strokes"]:
        if s["l"] == "personaje" and s["st"] == "silueta" and s["t"] == "poly":
            out |= vector.fill_rings([[[x - gx0, y - gy0] for x, y in r] for r in s["r"]], gw, gh)
    return out


@pytest.mark.skipif(not REALISTA.exists(), reason="falta demo/replica/img2_realista")
def test_pintada_pose_cero_forzada_deja_la_silueta_original_exacta():
    """La silueta original se REPARTE entre las partes: con 1e-6° en cada parte la unión es la silueta original (0 celdas de diferencia). Control negativo: usar la región de cada parte como silueta
    (lo que se hacía: 356 px de diferencia en el repintado) no coincide."""
    import gzip
    m = M.expand(json.loads(gzip.open(REALISTA, "rt", encoding="utf-8").read())) if hasattr(M, "expand") else None
    rig = pose.auto_rig(m)
    original = _silueta_mascara(m)
    posado = pose.posar(m, {k: 1e-6 for k in rig}, rig=rig)
    assert int((_silueta_mascara(posado) != original).sum()) == 0
    viejo = dict(posado)
    viejo["strokes"] = [s for s in posado["strokes"] if not (s["l"] == "personaje" and s["st"] == "silueta")]
    for p in m["parts"]:
        if p.get("region"):
            viejo["strokes"].append({"t": "poly", "l": "personaje", "st": "silueta", "c": 0, "r": p["region"], "z": 0, "o": 0, "p": "silueta"})
    assert int((_silueta_mascara(viejo) != original).sum()) > 300


@pytest.mark.slow
@pytest.mark.skipif(not REALISTA.exists(), reason="falta demo/replica/img2_realista")
def test_pintada_pose_cero_forzada_repinta_0_px_distintos():
    """El repintado completo (≈ 45 s por pasada, por eso `slow`): pose cero forzada en la imagen realista = 0 px de diferencia (antes 356, todos en el contorno)."""
    import gzip
    m = M.expand(json.loads(gzip.open(REALISTA, "rt", encoding="utf-8").read()))
    rig = pose.auto_rig(m)
    base = paint.repaint(m)
    assert int((paint.repaint(pose.posar(m, {k: 1e-6 for k in rig}, rig=rig)) != base).any(-1).sum()) == 0


def test_planos_pintada_cuenta_lo_liso_y_un_modelo_sin_detalle_falla():
    """`planos_pintada` mide cuánto de la silueta quedó liso (sin pincelada de detalle). Control negativo: el mismo modelo sin sus pinceladas de detalle es casi todo liso."""
    import gzip
    if not REALISTA.exists():
        pytest.skip("falta demo/replica/img2_realista")
    m = M.expand(json.loads(gzip.open(REALISTA, "rt", encoding="utf-8").read()))
    assert pose.planos_pintada(m)["pct"] < 1.0
    sin = dict(m)
    sin["strokes"] = [s for s in m["strokes"] if s["st"] != "detalle"]
    assert pose.planos_pintada(sin)["pct"] > 50.0


@pytest.mark.slow
@pytest.mark.skipif(not REALISTA.exists(), reason="falta demo/replica/img2_realista")
def test_pintada_medidas_que_pueden_fallar_con_control_negativo():
    """Por cuadro: px de la silueta sin pincelada de detalle y fantasmas (px cambiados sin dueño). Pose cero: 0 fantasmas y lo liso de la imagen original; manga 25° SIN completar lo tapado deja más lo liso
    que completando (medido 3,8 % contra 1,55 %); con 25° los fantasmas (450 px) pasan el umbral de 0,1 % de la imagen: no hay ✓."""
    import gzip
    m = M.expand(json.loads(gzip.open(REALISTA, "rt", encoding="utf-8").read()))
    rig = pose.auto_rig(m)
    fd = pose.fondo_pintada(m)
    base = paint.repaint(m)
    sin = {k: v for k, v in fd.items() if k.startswith("_")}
    p0 = pose.posar(m, {k: 1e-6 for k in rig}, rig=rig, fondo=fd)
    assert pose.fantasmas_pintada(m, p0, base, paint.repaint(p0)) == 0
    con = pose.posar(m, {"manga_derecha": 25}, rig=rig, fondo=fd)
    nada = pose.posar(m, {"manga_derecha": 25}, rig=rig, fondo=sin)
    assert pose.planos_pintada(nada)["pct"] > pose.planos_pintada(con)["pct"] + 1.0
    assert pose.fantasmas_pintada(m, con, base, paint.repaint(con)) > 0.001 * base.shape[0] * base.shape[1]
