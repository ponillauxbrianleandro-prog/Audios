"""Armario de ARMADURA (Resultado 2 de la vaquera): la caballera sobre el cuerpo EXACTO de la vaquera (proporciones en celdas = 0), con otras prendas, otra silueta y otra paleta, pintada con las reglas de
estilo medidas de A y sellada («repetido sin la imagen»). Cada compuerta tiene su control negativo: una comprobación que no puede fallar no prueba nada."""
from __future__ import annotations

import ast
import copy
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image
from scipy import ndimage as ndi

from kernel_ai.character.mannequin import guard
from kernel_ai.character.replica import seer
from kernel_ai.style import armario_armadura as AA
from kernel_ai.style import armario_filas as AF
from kernel_ai.style import descriptores as D
from kernel_ai.style import resultado2_filas as RF
from kernel_ai.style import vestir as V

REF = Path(__file__).parent / "fixtures" / "refs_usuario"
V_IMG, S_IMG = REF / "img1_pixel_vaquera.jpg", REF / "img3_pixel_soldado_logo.jpg"


def _ver(p):
    return seer.see(np.asarray(Image.open(p).convert("RGB")))


def _con(seen, **cambios):
    d = V.seen_a_dict(seen)
    d.update(cambios)
    return V.seen_de_dict(d)


def _gris(h):
    m = (int(h[1:3], 16) + int(h[3:5], 16) + int(h[5:7], 16)) // 3
    return "#%02x%02x%02x" % (m, m, m)


@pytest.fixture(scope="module")
def trio():
    v, s = _ver(V_IMG), _ver(S_IMG)
    b, info = AA.vestir_armadura(v)
    g = RF.compuertas(v, b, info, otros=[s], control_estilo=s)
    return v, s, b, info, g


# ───────────────────────────────────────────── las compuertas del Resultado 2, frente a la vaquera Y al soldado
def test_todas_las_compuertas_contra_la_vaquera_y_el_soldado(trio):
    v, s, b, info, g = trio
    for k, val in g.items():
        if isinstance(val, dict) and "ok" in val:
            assert val["ok"], (k, val)
    assert g["ok"]
    assert all(x == 0 for x in g["proporciones_en_celdas"]["diferencia_en_celdas"].values())     # alto, ancho, cabeza, torso, piernas, hombros: 0 celdas de diferencia
    assert g["proporciones_medidor_de_A"]["ok"]
    assert len(g["novedad"]["iou_con_cada_uno"]) == 2 and max(g["novedad"]["iou_con_cada_uno"]) <= 0.85       # silueta distinta de la vaquera Y del soldado
    assert g["novedad"]["paleta_maxima"] <= 0.35
    ci = g["cuerpo_intacto"]
    assert ci["celdas_con_otra_parte"] == 0 and ci["agregadas"] > 1000 and ci["quitadas"] > 300            # el cuerpo no se movió y la silueta cambió de verdad (no solo el color)
    assert g["una_pieza"]["componentes"] == 1
    assert len(info["prendas"]) >= 30 and sum(1 for k in info["prendas"] if k in ("capa", "estandarte", "hoja", "hombrera_l", "pluma", "domo", "cofia", "tabardo")) == 8


def test_las_tres_paletas_cumplen_las_mismas_compuertas(trio):
    v, s, _, _, _ = trio
    firmas = set()
    for nombre in AA.PALETAS:
        b, info = AA.vestir_armadura(v, paleta=nombre)
        g = RF.compuertas(v, b, info, otros=[s], control_estilo=s)
        assert g["ok"], (nombre, {k: x for k, x in g.items() if isinstance(x, dict) and not x.get("ok", True)})
        firmas.add(V.firma(b))
    assert len(firmas) == 3                                                                                  # son tres personajes distintos, no el mismo con otro nombre


def test_paleta_desconocida_se_rechaza(trio):
    v = trio[0]
    with pytest.raises(ValueError, match="paleta desconocida"):
        AA.vestir_armadura(v, paleta="oro_y_fuego")


def test_es_determinista_y_la_semilla_solo_cambia_la_textura(trio):
    v, _, b, info, _ = trio
    assert V.firma(AA.vestir_armadura(v)[0]) == V.firma(b)
    b8, info8 = AA.vestir_armadura(v, semilla=8)
    assert V.firma(b8) != V.firma(b)                                                                         # la semilla se nota…
    assert np.array_equal(D._layer(b8).idx >= 0, D._layer(b).idx >= 0)                                      # …pero la silueta y el cuerpo son los mismos
    assert info8["prendas"] == info["prendas"]


def test_ida_y_vuelta_del_modelo_de_a(trio):
    v, _, b, _, _ = trio
    b2, _ = AA.vestir_armadura(V.seen_de_dict(V.seen_a_dict(v)))
    assert V.firma(b2) == V.firma(b)


def test_sin_agujeros_chicos_en_la_silueta(trio):
    """Regresión medida: cuando las celdas sin prenda tomaban el color de la celda pintada más cercana de CUALQUIER lado, 82 celdas de la silueta quedaban transparentes. Cada celda de la silueta
    tiene que estar pintada, y los agujeros chicos del interior se rellenan: quedan solo las ventanas grandes que A también tiene (entre las piernas, cerrada por la sombra del piso, y entre el yelmo y el brazo levantado)."""
    _, _, b, info, _ = trio
    m = D._layer(b).idx >= 0
    assert int(m.sum()) == info["celdas_despues"]
    lbl, n = ndi.label(ndi.binary_fill_holes(m) & ~m, structure=ndi.generate_binary_structure(2, 1))
    tamanos = sorted(int((lbl == k).sum()) for k in range(1, n + 1))
    assert 1 <= n <= 3 and all(t > 60 for t in tamanos), tamanos                                              # medido: [190, 1103]
    assert int(ndi.binary_fill_holes(D._layer(trio[0]).idx >= 0).sum() - (D._layer(trio[0]).idx >= 0).sum()) > 1000     # control: A sí tiene muchos más agujeros cerrados (1401 celdas, 13 componentes)


def test_el_contorno_es_neutro_como_el_de_a(trio):
    """El borde de A es gris y casi negro. Los marrones y naranjas que hay en el borde de A son restos de las botas y el pelo de la vaquera: copiarlos le ponía puntos de color al borde de la caballera.
    Anillo de afuera de la silueta (sin la sombra del piso, que queda como A la dibujó, ni el asta fina): croma ≤ 4,5 (medido: media 1,4, máximo 4,0)."""
    _, _, b, info, _ = trio
    idx = D._layer(b).idx
    m = idx >= 0
    anillo = m & ~ndi.binary_erosion(m, structure=ndi.generate_binary_structure(2, 1))
    anillo[204:] = False
    anillo &= ~info["mascaras_de_prendas"]["asta"]
    lab = D._hex_lab(V.seen_a_dict(b)["palette"])
    croma = np.hypot(lab[:, 1], lab[:, 2])[idx[anillo]]
    assert anillo.sum() > 700 and croma.max() <= 4.5 and croma.mean() <= 2.5, (int(anillo.sum()), float(croma.max()), float(croma.mean()))
    la = D._hex_lab(list(trio[0].palette))                                                                       # control: A tiene en su borde colores con croma > 4,5 (los restos de botas y pelo): la medida puede fallar
    ia = D._layer(trio[0]).idx
    ma = ia >= 0
    assert np.hypot(la[:, 1], la[:, 2])[ia[ma & ~ndi.binary_erosion(ma, structure=ndi.generate_binary_structure(2, 1))]].max() > 4.5


def test_la_sombra_del_piso_queda_como_la_dibujo_a(trio):
    """La sombra en el piso (las filas de abajo) no es del personaje: sus celdas conservan los colores de A, salvo el corrimiento mínimo del ajuste de estilo de toda la paleta (medido: ΔE medio 1,0, máximo 4,0)."""
    v, _, b, _, _ = trio
    la, lb = D._layer(v), D._layer(b)
    lab_a, lab_b = D._hex_lab(list(v.palette)), D._hex_lab(V.seen_a_dict(b)["palette"])
    abajo = np.zeros(la.idx.shape, bool)
    abajo[204:] = True
    sel = (la.idx >= 0) & (lb.idx >= 0) & abajo & (np.hypot(lab_a[:, 1], lab_a[:, 2])[np.maximum(la.idx, 0)] < 4.0)
    dE = np.linalg.norm(lab_a[la.idx[sel]] - lab_b[lb.idx[sel]], axis=1)
    assert sel.sum() > 400 and dE.mean() <= 2.0 and np.percentile(dE, 95) <= 3.0, (int(sel.sum()), float(dE.mean()))


def test_las_celdas_sin_prenda_se_miden_no_se_suponen(trio):
    """El informe decía 0 «celdas sin prenda» a mano. Ahora se cuenta: silueta − celdas que cubre alguna prenda − la sombra del piso (que no es ropa, queda como A la dibujó). Con la rodillera cubriendo toda la franja
    de la rodilla quedan 130 de 12402 (bordes de las ventanas y retazos); con solo el óvalo de la rodilla eran 372."""
    v, _, b, info, _ = trio
    m = D._layer(b).idx >= 0
    ma = D._layer(v).idx >= 0
    cubierto = np.logical_or.reduce(list(info["mascaras_de_prendas"].values()))
    piso = ma.copy()
    piso[:204] = False
    assert info["sombra_del_piso"] == int(piso.sum()) == 550
    assert info["celdas_sin_prenda"] == int((m & ~cubierto & ~piso).sum())
    assert 0 < info["celdas_sin_prenda"] <= 200 and info["celdas_sin_prenda"] < 0.02 * info["celdas_despues"]
    assert not (info["mascaras_de_prendas"]["rodillera_l"] & ~(D._layer(v).idx >= 0)).any()                    # la rodillera cubre cuerpo de A (la franja de la rodilla), no inventa celdas


def test_lo_que_sobresale_no_cuenta_como_cuerpo_y_se_etiqueta(trio):
    _, _, b, _, _ = trio
    for nombre in AA.NOMBRES_NUEVOS:
        assert nombre in b.part_names and int((np.asarray(b.parts) == b.part_names.index(nombre)).sum()) > 0, nombre


# ───────────────────────────────────────────── anclas: se MIDEN en el modelo, y si no calzan se dice cuál y por cuánto
def test_las_anclas_se_miden_en_el_modelo_y_calzan_con_el_diseno(trio):
    v = trio[0]
    anc = AA.anclas(v)
    assert anc["traslacion"] == {"dy": 0, "dx": 0}                                                           # la vaquera ES el cuerpo para el que se dibujó
    assert (anc["alto"], anc["ancho"]) == (AA.DISENO["alto"], AA.DISENO["ancho"])
    assert anc["mano_alta"] == "hand_r" and anc["mano_baja"] == "hand_l"
    assert set(anc["desvios_respecto_del_diseno"]) == {"puno", "mano_baja", "cara"}
    assert all(max(abs(dx), abs(dy)) <= AA.TOLERANCIA_CELDAS for dx, dy in anc["desvios_respecto_del_diseno"].values())
    assert anc["cara_celdas"] >= 60 and len(anc["ids_de_piel"]) >= 3


def test_equivariante_el_mismo_cuerpo_corrido_da_la_misma_armadura_corrida(trio):
    """Si el cuerpo de A está 7 filas más abajo y 2 columnas más a la derecha, la armadura sale corrida lo mismo (una sola traslación medida de las anclas, nada de coordenadas absolutas)."""
    v, _, b, _, _ = trio
    dy, dx = 7, 2
    d = V.seen_a_dict(v)
    corrido = _con(v, idx=AA._trasladar(np.array(d["idx"]), -dy, -dx, -1).tolist(), parts=AA._trasladar(np.array(d["parts"]), -dy, -dx, -1).tolist())
    assert AA.anclas(corrido)["traslacion"] == {"dy": dy, "dx": dx - 0}                                    # lo midió, no lo supuso
    b2, _ = AA.vestir_armadura(corrido)
    d1, d2 = V.seen_a_dict(b), V.seen_a_dict(b2)
    assert d1["palette"] == d2["palette"] and d1["part_names"] == d2["part_names"]
    for k in ("idx", "parts"):
        assert np.array_equal(AA._trasladar(np.array(d1[k]), -dy, -dx, -1), np.array(d2[k])), k
    assert not np.array_equal(np.array(d1["idx"]), np.array(d2["idx"]))                                    # control: sin correrla NO es igual (la comparación puede fallar)


def _levanta(f):
    with pytest.raises(AA.NoSeVeste) as e:
        f()
    return str(e.value)


def test_no_se_veste_a_otro_cuerpo_y_dice_por_que(trio):
    v, s, _, _, _ = trio
    d = V.seen_a_dict(v)
    idx, parts = np.array(d["idx"]), np.array(d["parts"])
    assert "57 de alto" in _levanta(lambda: AA.vestir_armadura(s)) and "190" in _levanta(lambda: AA.vestir_armadura(s))          # otro cuerpo (el soldado)
    mitad = _con(v, idx=idx[::2].tolist(), parts=parts[::2].tolist(), size=[d["size"][0], (d["size"][1] + 1) // 2])
    assert "95 de alto" in _levanta(lambda: AA.vestir_armadura(mitad))                                                           # la misma vaquera a otra escala
    assert "mira a la derecha" in _levanta(lambda: AA.vestir_armadura(_con(v, idx=idx[:, ::-1].tolist(), parts=parts[:, ::-1].tolist())))   # espejada
    assert "faltan partes" in _levanta(lambda: AA.vestir_armadura(_con(v, part_names=["manopla" if n == "hand_r" else n for n in v.part_names])))   # le falta una mano
    assert "piel desnuda" in _levanta(lambda: AA.vestir_armadura(_con(v, palette=[_gris(h) for h in d["palette"]])))              # sin color de piel no hay cara que medir
    # control: el que SÍ calza no levanta nada (el mensaje no es una respuesta fija)
    AA.vestir_armadura(v)


def test_pose_distinta_la_mano_levantada_corrida_se_detecta(trio):
    """La misma vaquera con el puño levantado 9 celdas más abajo: la ancla «puno» ya no está donde la armadura la espera y lo dice con el desvío."""
    v = trio[0]
    d = V.seen_a_dict(v)
    idx, parts = np.array(d["idx"]), np.array(d["parts"])
    hr = d["part_names"].index("hand_r")
    ys, xs = np.nonzero(parts == hr)
    idx2, parts2 = idx.copy(), parts.copy()
    idx2[ys, xs], parts2[ys, xs] = -1, -1
    idx2[ys + 9, xs], parts2[ys + 9, xs] = idx[ys, xs], parts[ys, xs]
    msg = _levanta(lambda: AA.vestir_armadura(_con(v, idx=idx2.tolist(), parts=parts2.tolist())))
    assert "puno" in msg and "otra pose" in msg


# ───────────────────────────────────────────── controles negativos de las compuertas (con esta armadura, no con otra)
def test_control_negativo_el_mismo_dibujo_recoloreado_no_pasa_la_novedad(trio):
    v = trio[0]
    assert not RF.compuertas(v, V.solo_recoloreado(v), {"mascaras_de_prendas": {}})["novedad"]["ok"]


def test_control_negativo_cuerpo_movido_y_proporciones(trio):
    v, _, b, info, _ = trio
    b2 = copy.deepcopy(b)
    t = b2.part_names.index("torso")
    ys, xs = np.nonzero(b2.parts == t)
    b2.parts[ys[:5], xs[:5]] = b2.part_names.index("leg_l")                                                  # cinco celdas del torso pasan a ser pierna: el cuerpo se movió
    g = RF.compuertas(v, b2, info)
    assert g["cuerpo_intacto"]["celdas_con_otra_parte"] == 5 and not g["cuerpo_intacto"]["ok"]
    b3 = copy.deepcopy(b)
    L = D._layer(b3)
    cabeza = np.isin(b3.parts, [b3.part_names.index(n) for n in ("head", "casco")])                              # (la punta del asta está más arriba, pero es «fusil»: no cuenta como cuerpo)
    top = int(np.nonzero(cabeza.any(1))[0].min())
    L.idx[top:top + 2, :] = -1                                                                                # se le sacan 2 filas a la cabeza: ya no mide lo mismo
    b3.parts[top:top + 2, :] = -1
    g3 = RF.compuertas(v, b3, dict(info, mascaras_de_prendas={k: m & (D._layer(b3).idx >= 0) for k, m in info["mascaras_de_prendas"].items()}))
    assert not g3["proporciones_en_celdas"]["ok"] and not g3["ok"]


def test_control_negativo_pieza_flotante_y_pocas_prendas(trio):
    v, _, b, info, _ = trio
    b2 = copy.deepcopy(b)
    L = D._layer(b2)
    L.idx[L.idx.shape[0] - 3, 1] = 0                                                                          # una celda suelta lejos del personaje
    b2.parts[L.idx.shape[0] - 3, 1] = 0
    g = RF.compuertas(v, b2, info)
    assert g["una_pieza"]["componentes"] == 2 and not g["una_pieza"]["ok"]
    assert not RF.compuertas(v, b, info, min_prendas=len(info["prendas"]) + 1)["prendas_con_silueta_propia"]["ok"]      # la compuerta de prendas con silueta propia también puede fallar


def test_el_estilo_queda_mas_cerca_de_a_que_los_controles(trio):
    v, s, b, _, g = trio
    da = D.pixel(v)
    d_b = D.distancia(da, D.pixel(b))
    assert d_b < D.distancia(da, D.pixel(s))                                                                  # más cerca de A que el soldado (otra mano): medido 0,24 contra 0,43
    assert d_b < D.distancia(da, D.pixel(RF._control_de_otro_estilo(b)))                                       # y que el mismo personaje con la paleta girada y recargada
    assert g["estilo"]["distancia_a_b"] < g["estilo"]["distancia_a_control"]


def test_el_ajuste_de_estilo_sale_de_lo_medido_en_a(trio):
    v, _, _, info, _ = trio
    aj = info["ajuste_de_estilo"]
    assert aj["despues"]["colores"] <= aj["objetivos"]["colores"] == round(AA.F_COLORES * D.pixel(v)["colores"])         # A pinta con 38; la armadura con ≤ 46 (no con 68)
    tope = max(AA.F_CROMA * D.pixel(v)["croma"], 2.5)
    assert aj["despues"]["croma"] <= 1.1 * tope and aj["despues"]["croma"] < 0.6 * aj["antes"]["croma"]                 # se ajusta a la escala de A (medido 2,52 contra 2,49 de A; antes 5,7), con la holgura de unir y separar colores


# ───────────────────────────────────────────── el vestidor no ve la imagen: la regla, medida
def test_el_sello_sin_la_imagen_y_atrapa_al_tramposo(trio, tmp_path):
    v, _, b, _, _ = trio
    r = RF.sellar_filas(v, V_IMG, tmp_path / "ok", **RF.SELLO_ARMADURA)
    assert r["ok"] and r["igual_en_las_tres"] and not r["archivos_de_imagen_abiertos"] and not r["hallazgos_ast"], r
    assert set(r["firmas"]) == {"presente", "borrada", "basura"} and r["firmas"]["presente"] == V.firma(b)       # el sello corrió ESTE vestidor, no otro
    c = RF.controles_del_sello(v, V_IMG, tmp_path / "ctl", **RF.SELLO_ARMADURA)
    assert c["ok"] and c["abre_un_archivo"]["marcado_por_el_arbol"] and c["lee_la_imagen_al_ejecutar"]["imagenes_abiertas"], c


def test_el_sello_rechaza_nombres_de_modulo_raros(trio, tmp_path):
    with pytest.raises(ValueError):
        RF.sellar_filas(trio[0], V_IMG, tmp_path, modulo="../armario_armadura", funcion="vestir_armadura")


def test_el_codigo_de_la_armadura_no_abre_ni_importa_nada_que_lea_imagenes():
    carpeta = Path(AA.__file__).parent
    for nombre in RF.SELLO_ARMADURA["escanear"]:
        assert guard.scan_source((carpeta / nombre).read_text(encoding="utf-8"), nombre) == [], nombre
    importados = {n.names[0].name.split(".")[0] for n in ast.walk(ast.parse(Path(AA.__file__).read_text(encoding="utf-8"))) if isinstance(n, ast.Import)}
    importados |= {n.module.split(".")[0] for n in ast.walk(ast.parse(Path(AA.__file__).read_text(encoding="utf-8"))) if isinstance(n, ast.ImportFrom) and n.module}
    assert "PIL" not in importados and "cv2" not in importados
    assert guard.scan_source("from PIL import Image\nIm = Image.open('x.png')\n", "tramposo.py")                    # control: la misma revisión SÍ marca a uno que abre una imagen


# ───────────────────────────────────────────── `_separar_de_a` ahora acepta uno o varios colores a conservar (el contorno de dos anillos)
def test_separar_de_a_conserva_uno_o_varios_colores_y_el_resto_se_aleja(trio):
    pal = ["#808080", "#808182", "#c04040"]                                                                    # 0 = igual a un color de A, 1 = casi igual, 2 = lejos de A
    pal_a_lab = D._hex_lab(["#808080", "#808182"])
    idx = np.array([[0, 1, 2, 2]], np.int16)
    S = np.ones_like(idx, bool)

    def correr(conservar):
        P = SimpleNamespace(pal=list(pal))
        n = AF._separar_de_a(P, idx.copy(), S, pal_a_lab, conservar)
        return n, P.pal

    base = V._to_hex(D._hex_lab(pal).astype(np.float32))
    n_dos, pal_dos = correr({0, 1})
    assert n_dos == 0 and pal_dos == base                                                                       # los dos se conservan: no se mueve nada
    n_uno, pal_uno = correr(0)                                                                                  # un entero (como antes) sigue andando
    assert n_uno == 1 and pal_uno[0] == base[0] and pal_uno[1] != base[1]
    n_ninguno, pal_ninguno = correr(set())                                                                      # control: sin conservar, los dos cercanos se corren
    assert n_ninguno == 2 and pal_ninguno[2] == base[2]
    lab = D._hex_lab(pal_ninguno)
    assert all(np.linalg.norm(pal_a_lab - lab[u], axis=1).min() >= 3.0 for u in (0, 1))                          # y quedan a ≥ ~3 de A


# ───────────────────────────────────────────── la evidencia que se publica
def test_la_demostracion_escribe_la_evidencia_y_dice_lo_mismo_que_las_compuertas(tmp_path):
    doc = RF.demo_armadura(REF, tmp_path / "armadura")
    assert doc["compuertas"]["ok"] and doc["sello_ok"] and doc["sello"]["ok"] and doc["sello_controles_negativos"]["ok"]
    for f in ("vaquera_armadura.png", "vaquera_armadura_1x.png", "vaquera_armadura_prendas.png", "vaquera_armadura_paletas.png", "vaquera_armadura.json"):
        assert (tmp_path / "armadura" / f).is_file(), f
    assert set(doc["otras_paletas"]) == set(AA.PALETAS) and all(x["ok"] for x in doc["otras_paletas"].values())          # las tres paletas cumplen las ocho compuertas (sin el sello: es el mismo código)
    assert not (tmp_path / "armadura" / "_sello").exists()                                                      # no deja la copia del paquete
    leido = json.loads((tmp_path / "armadura" / "vaquera_armadura.json").read_text(encoding="utf-8"))
    assert leido["compuertas"]["ok"] is True and leido["paleta"] == AA.PALETA_POR_DEFECTO
    with Image.open(tmp_path / "armadura" / "vaquera_armadura.png") as im:
        assert im.size[0] == 8 * (2 * 109 + 4) and im.size[1] >= 1000                                              # vaquera | separador | caballera, a ×8


# ───────────────────────────────────────────── PRODUCTO: el modo «nuevo» de la app prueba primero la armadura
def test_el_modo_nuevo_de_la_app_viste_a_la_vaquera_con_la_armadura(tmp_path):
    from kernel_ai.style import resultado2
    r = resultado2.vestir_imagen(V_IMG, tmp_path / "o", tmp_path / "t")
    assert r["hecho"] is True and r["ok"] is True and r["motivo"] is None and r["armario"] == "armadura (caballera)" and r["bitmaps"] == 0
    leido = json.loads((tmp_path / "o" / "nuevo_medidas.json").read_text(encoding="utf-8"))                      # lo que lee la interfaz: hecho / ok / motivo + la comparación
    assert leido["hecho"] is True and leido["ok"] is True and leido["sello_sin_la_imagen"]["ok"] is True and set(leido["sello_sin_la_imagen"]["firmas"]) == {"presente", "borrada", "basura"}
    assert all(x == 0 for x in leido["proporciones_en_celdas"]["diferencia_en_celdas"].values())
    with Image.open(tmp_path / "o" / "nuevo_comparacion.png") as im:
        assert im.size[0] > im.size[1] and im.size[1] >= 300                                                          # original | caballera, ampliado


def test_si_la_armadura_no_calza_o_no_cumple_se_sigue_con_el_armario_anterior_y_se_dice(tmp_path, monkeypatch):
    from kernel_ai.style import resultado2
    # 1) con otro cuerpo (el soldado) la armadura ni se prueba: el informe dice por qué, y sigue el armario por filas como antes
    r = resultado2.vestir_imagen(S_IMG, tmp_path / "s", tmp_path / "ts")
    assert r["hecho"] is True and r["armario"].startswith("por filas") and r["armadura"]["probada"] is False and "57 de alto" in r["armadura"]["motivo"]
    # 2) el cuerpo no calza con las anclas (se simula con la vaquera): sigue el armario de la vaquera (el del chat «Réplica») con el motivo en el informe
    monkeypatch.setattr(AA, "anclas", lambda a: (_ for _ in ()).throw(AA.NoSeVeste("ancla de prueba")))
    r = resultado2.vestir_imagen(V_IMG, tmp_path / "a", tmp_path / "ta")
    assert r["hecho"] is True and r.get("armario") != "armadura (caballera)" and r["armadura"] == {"probada": False, "motivo": "ancla de prueba"}
    monkeypatch.undo()
    # 3) la armadura se viste pero una compuerta no se cumple: se sigue y el informe dice cuál (primer intento medido, no escondido)
    real = RF.compuertas
    monkeypatch.setattr(RF, "compuertas", lambda *a, **k: {**real(*a, **k), "novedad": {"ok": False}, "ok": False})
    r = resultado2.vestir_imagen(V_IMG, tmp_path / "b", tmp_path / "tb")
    assert r["hecho"] is True and r.get("armario") != "armadura (caballera)" and r["armadura"]["probada"] is True and r["armadura"]["ok"] is False and "novedad" in r["armadura"]["motivo"]
    monkeypatch.undo()
    # 4) un cuerpo raro que ni se puede medir: no rompe, tampoco calza
    monkeypatch.setattr(AA, "anclas", lambda a: (_ for _ in ()).throw(KeyError("raro")))
    ok, intento = RF.vestir_con_armadura(V_IMG, tmp_path / "c", tmp_path / "tc", _ver(V_IMG))
    assert ok is None and intento["probada"] is False and "KeyError" in intento["motivo"]


def test_vestir_imagen_filas_rechaza_un_armario_desconocido(tmp_path):
    with pytest.raises(ValueError, match="armario desconocido"):
        RF.vestir_imagen_filas(V_IMG, tmp_path / "x", tmp_path / "tx", armario="oro")


def test_la_linea_de_comandos_resume_el_personaje_nuevo_con_cualquier_armario(tmp_path, capsys, monkeypatch):
    """`kernel replica-extra nuevo IMAGEN` leía claves que ningún armario escribe (`proporciones.max_pct`, `novedad.iou_max`) y terminaba en KeyError después de dejar los archivos: ahora resume lo que haya."""
    from kernel_ai import cli

    def correr(img, salida):
        capsys.readouterr()
        code = cli.main(["replica-extra", "nuevo", str(img), "--out", str(tmp_path / salida)])
        return code, capsys.readouterr().out
    code, out = correr(V_IMG, "vaquera")                                                                         # la caballera
    assert code == 0 and "Personaje nuevo (armadura (caballera)): proporciones 0 celdas de diferencia" in out and "sello sin la imagen ✓" in out and "compuertas ✓" in out and "Guardado en" in out
    code, out = correr(S_IMG, "soldado")                                                                         # el explorador
    assert code == 0 and "Personaje nuevo (por filas (explorador))" in out and "sello sin la imagen ✓" in out
    monkeypatch.setattr(AA, "anclas", lambda a: (_ for _ in ()).throw(AA.NoSeVeste("ancla de prueba")))
    code, out = correr(V_IMG, "viejo")                                                                           # el armario de la vaquera del chat «Réplica»: otras claves
    assert code == 0 and "Personaje nuevo (armario de la vaquera): proporciones ±" in out and "IoU con el original 0." in out and "sello sin la imagen" in out
    assert RF.resumen_de_lo_nuevo({"ok": False, "motivo": "no cumple: novedad", "armario": "x"}).endswith("compuertas ✗ (no cumple: novedad)")        # control: lo que no cumple se dice
