"""Verdad de cuerpo (`character/solid/verdad.py`): una malla humana real (CC0) como referencia para medir el 3D por capas con una vista que `capas.construir` no usó.
Cada comprobación tiene su control negativo: un 3D sin grosor, un ángulo equivocado, un perfil de otro hueso, y un cuerpo de cabeza grande que el perfil absoluto no puede seguir."""
import hashlib

import numpy as np
import pytest

from kernel_ai.character.solid import verdad as VD

pytestmark = pytest.mark.skipif(not VD.RUTA_DATOS.exists(), reason="falta tests/fixtures/cuerpo_cc0/humano_cc0.npz")

NO_VISTOS = ("hombre_flaco", "mujer_robusta")


@pytest.fixture(scope="module")
def perfil():
    return VD.perfil_relativo(("hombre", "mujer"))


@pytest.fixture(scope="module")
def base_hombre():
    return VD.evaluar(VD.inflado, cuerpo="hombre", yaws=(90,))


def test_los_datos_son_una_malla_humana_con_estatura_de_persona():
    est = {}
    for c in VD.CUERPOS:
        m = VD.cargar(c)
        est[c] = float(m["V"][:, 1].max() - m["V"][:, 1].min())
        assert m["V"].shape == (13380, 3) and m["T"].shape == (26756, 3)
        assert set(np.unique(m["lab"])) == set(range(len(VD.PARTES))), c                  # las 10 partes existen
        assert m["T"].max() < len(m["V"])
    assert 17.1 <= est["hombre"] <= 17.5 and 15.7 <= est["mujer"] <= 16.1                 # 1,73 m y 1,59 m (1 unidad = 1 dm)
    assert est["hombre_flaco"] == pytest.approx(est["hombre"], abs=0.02)                  # el peso cambia el volumen, no la estatura
    ancho = lambda c, a: float(np.ptp(VD.cargar(c)["V"][:, a]))                          # noqa: E731
    assert ancho("hombre", 0) > ancho("mujer", 0)
    with np.load(VD.RUTA_DATOS) as z:
        H = hashlib.sha256(np.ascontiguousarray(z["V_hombre"]).tobytes()).hexdigest()
    assert H == "44ea654c05461c6fedfce1a771c4830db3a5415b9186e92b57202fc06ac85dc1", "el dato cambió: ¿se regeneró desde otro commit de MakeHuman? (actualizar README y FUENTE)"
    assert "CC0" in VD.FUENTE["licencia_de_los_datos"]
    assert "CC0 1.0" in (VD.RUTA_DATOS.parent / "README.md").read_text(encoding="utf-8")


def test_de_frente_el_3d_es_la_silueta_y_el_arnes_no_inventa(base_hombre):
    v0 = base_hombre["vistas"][0]
    assert v0["iou_mejor_traslacion"] >= 0.97 and v0["dx_px"] == 0                       # lo que se le da es lo que sale: la comparación de costado parte de una vista idéntica
    assert 0.95 <= v0["razon_de_area"] <= 1.02
    assert v0["sin_brazos"]["iou_mejor_traslacion"] >= 0.94                              # y sin brazos también (si el cuerpo «sin brazos» real conservara los brazos, esto caería a ≈ 0,6)


def test_controles_negativos_sin_grosor_y_angulo_equivocado_dan_mal(base_hombre):
    real = base_hombre["vistas"][90]["iou_mejor_traslacion"]
    assert real >= 0.55                                                                  # el 3D por capas parece un cuerpo de costado (no se pide más: lo que mejore queda por encima)
    plano = base_hombre["controles"]["plano_sin_grosor"]["iou_mejor_traslacion"]
    assert plano < 0.05 and real > plano + 0.5                                           # el MISMO 3D sin grosor desaparece de costado
    otro = base_hombre["controles"]["otro_angulo"]["iou_mejor_traslacion"]
    assert otro < 0.45 and real > otro + 0.2                                             # el costado del 3D contra el FRENTE del cuerpo real: la medida distingue ángulos


def test_sin_brazos_separa_lo_que_falla_en_los_brazos(base_hombre):
    """A-pose: los brazos salen hacia adelante y de frente no se ve cuánto. A 60° el 3D sin brazos tiene que parecerse al cuerpo real sin brazos claramente más que con brazos."""
    r = VD.evaluar(VD.inflado, cuerpo="hombre", yaws=(60,))["vistas"][60]
    assert r["sin_brazos"]["iou_traslacion_0"] > r["iou_traslacion_0"] + 0.04, r


def test_el_perfil_relativo_sube_el_costado_en_cuerpos_que_no_vio(perfil):
    assert perfil["cuerpos"] == ["hombre", "mujer"] and not set(perfil["cuerpos"]) & set(NO_VISTOS)
    for c in NO_VISTOS:
        r = VD.evaluar(VD.con_perfil(perfil), cuerpo=c, yaws=(90,))
        assert r["vistas"][90]["iou_traslacion_0"] >= 0.78, (c, r["vistas"][90])
        assert r["vistas"][0]["iou_mejor_traslacion"] >= 0.96                            # de frente no se movió nada
        razones = {k: v["modelo_sobre_real"] for k, v in r["grosor_de_costado"].items()}
        assert all(0.75 <= x <= 1.3 for x in razones.values()), razones                 # las 8 estaciones (pie … cabeza) dentro de la banda
        base = VD.evaluar(VD.inflado, cuerpo=c, yaws=(90,))
        fuera = {k for k, v in base["grosor_de_costado"].items() if not 0.75 <= v["modelo_sobre_real"] <= 1.3}
        assert {"pie", "cadera", "cabeza"} <= fuera                                      # control: el inflado SÍ queda fuera de la banda (pie ≈ 0,3, cadera ≈ 0,66, cabeza ≈ 0,72)


def test_un_perfil_de_otro_hueso_empeora(perfil):
    mal = dict(perfil)
    mal["head"], mal["torso"], mal["thigh"], mal["shin"] = perfil["shin"], perfil["thigh"], perfil["head"], perfil["torso"]
    bien = VD.evaluar(VD.con_perfil(perfil), cuerpo="mujer_robusta", yaws=(90,))["vistas"][90]["iou_traslacion_0"]
    peor = VD.evaluar(VD.con_perfil(mal), cuerpo="mujer_robusta", yaws=(90,))["vistas"][90]["iou_traslacion_0"]
    assert peor < bien - 0.05, (bien, peor)


def test_cabeza_grande_el_perfil_relativo_se_adapta_y_el_absoluto_no(perfil):
    """Un dibujo tiene la cabeza grande y el tronco corto. Con la MISMA malla y la cabeza ×2,4 (se conoce su costado) el perfil medido en fracción de la estatura deja la cabeza fina; el medido en anchos
    locales del hueso la sigue."""
    deformar = lambda m: VD.cabezona(m, 2.4)                                             # noqa: E731
    rel = VD.evaluar(VD.con_perfil(perfil), cuerpo="hombre_robusto", yaws=(90,), deformar=deformar)
    ab = VD.evaluar(VD.con_perfil(VD.perfil_absoluto(("hombre", "mujer"))), cuerpo="hombre_robusto", yaws=(90,), deformar=deformar)
    assert rel["vistas"][90]["iou_traslacion_0"] >= 0.74
    assert ab["grosor_de_costado"]["cabeza"]["modelo_sobre_real"] < 0.7 < 0.85 < rel["grosor_de_costado"]["cabeza"]["modelo_sobre_real"]
    assert rel["vistas"][90]["iou_traslacion_0"] > ab["vistas"][90]["iou_traslacion_0"] + 0.08


def test_aplicar_perfil_solo_mueve_la_profundidad_del_cuerpo(perfil):
    from kernel_ai.character.solid import capas
    malla = VD.cargar("hombre")
    mask, parts, _ = VD.vista(malla, 0.0)
    modelo, ex = capas.construir(VD.seen_de_frente(mask, parts))
    nuevo = VD.aplicar_perfil(modelo, perfil)
    assert [p.name for p in nuevo.parts] == [p.name for p in modelo.parts]
    movidas = 0
    for a, b in zip(modelo.parts, nuevo.parts):
        assert np.array_equal(a.verts[:, :2], b.verts[:, :2]), a.name                    # la silueta de frente es la misma: solo cambia z
        if a.name.startswith(("upperarm", "forearm")):
            assert np.array_equal(a.verts, b.verts), a.name                             # brazos y ropa no se tocan
        elif a.name.startswith(("head", "torso", "thigh", "shin")):
            movidas += int(not np.allclose(a.verts[:, 2], b.verts[:, 2]))
    assert movidas == 6                                                                  # cabeza, torso, 2 muslos y 2 pantorrillas


def test_la_linea_de_base_pide_el_perfil_inflado_si_existe(monkeypatch):
    """Si `capas.construir` gana una opción `perfil` y cambia su valor por defecto, la línea de base de la comparación tiene que seguir siendo el cuerpo inflado."""
    from kernel_ai.character.solid import capas
    llamadas = []
    monkeypatch.setattr(capas, "construir", lambda seen, perfil="otro": llamadas.append(perfil) or ("m", "ex"))
    assert VD.inflado(object()) == ("m", "ex") and llamadas == ["inflado"]
    llamadas.clear()
    monkeypatch.setattr(capas, "construir", lambda seen: llamadas.append("sin opcion") or ("m", "ex"))
    assert VD.inflado(object()) == ("m", "ex") and llamadas == ["sin opcion"]


def test_la_hoja_de_superposicion_se_escribe(tmp_path):
    r = VD.evaluar(cuerpo="mujer", yaws=(90,), alto_px=120, devolver_imagenes=True)
    ruta = VD.hoja(r["_imagenes"], tmp_path / "x.png", titulo="prueba")
    assert ruta.exists() and ruta.stat().st_size > 500


def test_regenerar_repite_el_dato_si_hay_un_checkout_de_makehuman(tmp_path):
    from pathlib import Path
    mh = Path("/home/user/makehumancommunity/makehuman")
    if not (mh / "makehuman" / "data" / "3dobjs" / "base.obj").exists():
        pytest.skip("no hay un checkout de MakeHuman en esta máquina")
    r = VD.regenerar(mh, tmp_path / "h.npz")
    assert r["hombre"]["vertices"] == 13380
    with np.load(tmp_path / "h.npz") as a, np.load(VD.RUTA_DATOS) as b:
        assert all(np.array_equal(a[k], b[k]) for k in b.files) and set(a.files) == set(b.files)
