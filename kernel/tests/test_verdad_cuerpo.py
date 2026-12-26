"""Verdad de cuerpo (`character/solid/verdad.py`): una malla humana real (CC0) como referencia para medir el 3D por capas con una vista que `capas.construir` no usó.
Cada comprobación tiene su control negativo: un 3D sin grosor, un ángulo equivocado, un perfil de otro hueso, y un cuerpo de cabeza grande que el perfil absoluto no puede seguir."""
import copy
import dataclasses
import hashlib
from pathlib import Path

import numpy as np
import pytest

from kernel_ai.character.solid import verdad as VD

REFS = Path(__file__).parent / "fixtures" / "refs_usuario"

pytestmark = pytest.mark.skipif(not VD.RUTA_DATOS.exists(), reason="falta tests/fixtures/cuerpo_cc0/humano_cc0.npz")

NO_VISTOS = ("hombre_flaco", "mujer_robusta")


@pytest.fixture(scope="module")
def perfil():
    return VD.perfil_relativo(("hombre", "mujer"))


def _cuerpo(nombre, malla=None):
    """El 3D inflado (el de la app) de un cuerpo real armado SOLO con su silueta de frente y sus partes."""
    malla = malla or VD.cargar(nombre)
    img, partes = VD.vista(malla, 0.0)[:2]
    return VD.inflado(VD.seen_de_frente(img, partes))[0]


@pytest.fixture(scope="module")
def dibujos():
    """Los personajes pixel de las referencias del usuario, armados como los arma la app (3D inflado)."""
    from PIL import Image

    from kernel_ai.character.replica import seer
    out = {}
    for n, f in (("vaquera", "img1_pixel_vaquera.jpg"), ("soldado", "img3_pixel_soldado_logo.jpg")):
        out[n] = VD.inflado(seer.see(np.asarray(Image.open(REFS / f).convert("RGB"))))[0]
    return out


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


def test_grosor_por_altura_dice_donde_se_separa_el_3d(perfil):
    r = VD.evaluar(VD.inflado, cuerpo="hombre_robusto", yaws=(90,), por_altura=True)
    g = r["grosor_por_altura"]
    assert len(g) == 40 and g[0]["altura"] > 0.97 and g[-1]["altura"] < 0.03
    assert "grosor_por_altura" not in VD.evaluar(VD.inflado, cuerpo="hombre_robusto", yaws=(90,))
    pie = [x["modelo_sobre_real"] for x in g if x["altura"] < 0.05]
    assert pie and max(pie) < 0.5                                                        # el inflado: el pie casi no tiene largo (≈ 0,3 del real)
    mejor = VD.evaluar(VD.con_perfil(perfil), cuerpo="hombre_robusto", yaws=(90,), por_altura=True)["grosor_por_altura"]
    pie2 = [x["modelo_sobre_real"] for x in mejor if x["altura"] < 0.05]
    assert min(pie2) > 0.8                                                               # con el perfil medido, el pie llega al largo real
    # coherencia con la tabla de estaciones: en la altura de la cabeza el promedio de los tramos vecinos coincide con la estación
    est = r["grosor_de_costado"]["cabeza"]["modelo_sobre_real"]
    cerca = [x["modelo_sobre_real"] for x in g if abs(x["altura"] - 0.93) < 0.02]
    assert abs(float(np.mean(cerca)) - est) < 0.08, (cerca, est)


def test_las_cotas_y_la_franja_humana_salen_de_los_seis_cuerpos_reales(perfil):
    prof, desp, asp = {}, [], {}
    for c in VD.CUERPOS:
        m0 = _cuerpo(c)
        for p in m0.parts:
            if p.name.startswith(VD._PIEZAS_DE_CUERPO):
                asp.setdefault(VD._tipo_de_pieza(p.name), []).append(VD.aspecto(p))
        for nombre, r in VD.plausibilidad(VD.aplicar_perfil(m0, perfil))["piezas"].items():
            prof.setdefault(VD._tipo_de_pieza(nombre), []).append(r["profundidad_sobre_altura"])
            desp.append(r["desplazamiento_sobre_estatura"])
    for t, cota in VD.COTAS.items():
        assert 1.2 <= cota / max(prof[t]) <= 1.45, (t, cota, max(prof[t]))                # cota = máximo medido con el perfil × ≈ 1,25 (si cambia el corte de piezas de capas.py: volver a medir)
    assert 1.2 <= VD.COTA_DESPLAZAMIENTO / max(desp) <= 1.45
    for t, (lo, hi) in VD.ASPECTO_HUMANO.items():
        assert lo == pytest.approx(0.7 * min(asp[t]), abs=0.02) and hi == pytest.approx(1.3 * max(asp[t]), abs=0.02), (t, min(asp[t]), max(asp[t]))


def test_la_guarda_deja_pasar_a_los_seis_cuerpos_con_inflado_y_con_perfil(perfil):
    for c in VD.CUERPOS:
        m0 = _cuerpo(c)
        assert all(VD.piezas_humanas(m0).values()), c
        for m in (m0, VD.aplicar_perfil(m0, perfil)):
            assert VD.plausibilidad(m)["violaciones"] == [], c
    grande = _cuerpo(None, VD.cabezona(VD.cargar("hombre_robusto"), 2.4))                  # una cabeza grande sigue siendo una cabeza: la franja mira proporciones, no un tamaño
    assert VD.piezas_humanas(grande)["head"]


def test_acotar_no_cambia_el_resultado_en_un_cuerpo_real(perfil):
    a = VD.evaluar(VD.con_perfil(perfil, acotar=False), cuerpo="mujer_robusta", yaws=(90, 45))
    b = VD.evaluar(VD.con_perfil(perfil, acotar=True), cuerpo="mujer_robusta", yaws=(90, 45))
    for y in (90, 45):
        assert b["vistas"][y]["iou_traslacion_0"] == pytest.approx(a["vistas"][y]["iou_traslacion_0"], abs=1e-9)


def test_un_perfil_exagerado_se_acota_y_la_guarda_lo_detecta(perfil):
    ex = copy.deepcopy(perfil)
    ex["head"]["profundidad_sobre_ancho"] = [3 * x for x in ex["head"]["profundidad_sobre_ancho"]]
    ex["head"]["centro_sobre_ancho"] = [4 * x for x in ex["head"]["centro_sobre_ancho"]]
    m0 = _cuerpo("hombre")
    sin = VD.plausibilidad(VD.aplicar_perfil(m0, ex, acotar=False))["violaciones"]
    assert any(v.startswith("head: profundidad") for v in sin) and any(v.startswith("head: centro corrido") for v in sin)          # control: sin acotar la guarda salta
    con = VD.plausibilidad(VD.aplicar_perfil(m0, ex))
    assert con["violaciones"] == []
    assert con["piezas"]["head"]["profundidad_sobre_altura"] > 0.9 * VD.COTAS["head"]      # el tope se usa: la cabeza se achica hasta la cota, no desaparece
    assert con["piezas"]["head"]["desplazamiento_sobre_estatura"] > 0.9 * VD.COTA_DESPLAZAMIENTO


def test_la_guarda_puede_fallar_una_pieza_corrida_o_muy_gruesa_la_delata():
    m = _cuerpo("hombre")
    est = float(np.ptp(np.concatenate([p.verts[:, 1] for p in m.parts if p.name.startswith(VD._PIEZAS_DE_CUERPO)])))
    movida = dataclasses.replace(m, parts=[dataclasses.replace(p, verts=p.verts + np.array([0.0, 0.0, 0.2 * est])) if p.name == "torso" else p for p in m.parts])
    gorda = dataclasses.replace(m, parts=[dataclasses.replace(p, verts=p.verts * np.array([1.0, 1.0, 3.0])) if p.name == "head" else p for p in m.parts])
    assert VD.plausibilidad(m)["violaciones"] == []
    assert any(v.startswith("torso: centro corrido") for v in VD.plausibilidad(movida)["violaciones"])
    assert any(v.startswith("head: profundidad") for v in VD.plausibilidad(gorda)["violaciones"])
    assert VD.plausibilidad(gorda, omitir=("head",))["violaciones"] == []                  # `omitir` saca la pieza de la cuenta (las «piernas» de un vestido)


def test_el_perfil_no_se_aplica_a_piezas_sin_proporciones_humanas(perfil, dibujos):
    soldado, vaquera = dibujos["soldado"], dibujos["vaquera"]
    assert not any(VD.piezas_humanas(soldado).values())                                    # ninguna pieza del soldado tiene proporciones de cuerpo humano
    hv = VD.piezas_humanas(vaquera)
    assert hv["torso"] and not hv["head"] and not hv["shin_L"] and not hv["thigh_L"]       # la cabeza lleva sombrero y melena; las piernas, botas y la sombra del piso
    for m0 in (soldado, vaquera):
        m1 = VD.aplicar_perfil(m0, perfil)
        humanas = VD.piezas_humanas(m0)
        for p0, p1 in zip(m0.parts, m1.parts):
            if humanas.get(p0.name) is False:
                assert np.array_equal(p0.verts, p1.verts), p0.name                         # lo que no parece humano queda como el inflado de su silueta
    t0 = next(p for p in vaquera.parts if p.name == "torso")
    t1 = next(p for p in VD.aplicar_perfil(vaquera, perfil).parts if p.name == "torso")
    assert not np.array_equal(t0.verts, t1.verts)                                          # y lo que sí parece humano se mueve
    for m0 in (soldado, vaquera):
        assert VD.plausibilidad(m0)["violaciones"] == []                                   # el inflado que hoy va en la app no tiene excesos
        assert VD.plausibilidad(VD.aplicar_perfil(m0, perfil))["violaciones"] == []
    sin = VD.plausibilidad(VD.aplicar_perfil(vaquera, perfil, acotar=False))["violaciones"]
    assert len(sin) >= 5 and any(v.startswith("head: profundidad") for v in sin)           # CONTROL: el mismo perfil sin franja ni cotas deforma a la vaquera (seta: 1,7 veces la altura de la cabeza)


def test_medir_un_perfil_junta_todo_y_coincide_con_evaluar(perfil):
    from PIL import Image

    from kernel_ai.character.replica import seer
    seen = seer.see(np.asarray(Image.open(REFS / "img1_pixel_vaquera.jpg").convert("RGB")))
    f = VD.con_perfil(perfil)
    r = VD.medir_un_perfil(f, etiqueta="relativo", cuerpos=("hombre_robusto", "mujer_robusta"), no_vistos=("mujer_robusta",), cabezas=(2.4,), dibujos={"vaquera": seen})
    ev = VD.evaluar(f, cuerpo="mujer_robusta", por_altura=True)
    assert r["no_vistos"] == ["mujer_robusta"] and r["etiqueta"] == "relativo"
    for y in (90, 60, 45, 30):
        assert r["iou_media_en_no_vistos"][str(y)] == pytest.approx(ev["vistas"][y]["iou_traslacion_0"], abs=1e-4)           # con un solo cuerpo no visto la media ES su IoU
    assert set(r["grosor_por_estacion_modelo_sobre_real"]) == set(VD.ESTACIONES)
    assert len(r["grosor_por_altura"]) == 40 and len(r["peores_tramos"]) == 6
    peor = [abs(t["modelo_sobre_real"] - 1.0) for t in r["peores_tramos"]]
    assert peor == sorted(peor, reverse=True) and peor[0] == max(abs(t["modelo_sobre_real"] - 1.0) for t in r["grosor_por_altura"])        # los peores tramos vienen ordenados y son los peores
    assert r["error_medio_por_altura"] == pytest.approx(float(np.mean([abs(t["modelo_sobre_real"] - 1.0) for t in r["grosor_por_altura"]])), abs=1e-3)
    assert set(r["cabeza_grande_en_hombre_robusto"]) == {"1.0", "2.4"} and r["cabeza_grande_en_hombre_robusto"]["2.4"]["iou_90"] > 0.7
    d = r["dibujos"]["vaquera"]
    assert d["violaciones"] == [] and d["piezas_humanas"]["torso"] and not d["piezas_humanas"]["head"]
    assert "dibujos" not in VD.medir_un_perfil(VD.inflado, etiqueta="x", cuerpos=("hombre_robusto",), no_vistos=("hombre_robusto",), cabezas=())          # sin dibujos no hay sección de dibujos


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
