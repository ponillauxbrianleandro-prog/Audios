"""Armario por FILAS (Resultado 2, pixel): hitos del cuerpo por filas, proporciones en celdas, cuerpo intacto, novedad, una sola pieza, estilo y sello «sin la imagen».
Cada compuerta tiene su control negativo: una comprobación que no puede fallar no prueba nada."""
from __future__ import annotations

import copy
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import seer
from kernel_ai.style import armario_filas as AF
from kernel_ai.style import cuerpo_filas as CF
from kernel_ai.style import descriptores as D
from kernel_ai.style import resultado2_filas as RF
from kernel_ai.style import vestir as V

REF = Path(__file__).parent / "fixtures" / "refs_usuario"
S_IMG, A_IMG = REF / "img3_pixel_soldado_logo.jpg", REF / "img1_pixel_vaquera.jpg"


def _ver(p):
    return seer.see(np.asarray(Image.open(p).convert("RGB")))


@pytest.fixture(scope="module")
def trio():
    s, v = _ver(S_IMG), _ver(A_IMG)
    b, info = AF.vestir_filas(s)
    return s, v, b, info


def _espejar(seen):
    d = V.seen_a_dict(seen)
    d["idx"] = np.array(d["idx"])[:, ::-1].tolist()
    d["parts"] = np.array(d["parts"])[:, ::-1].tolist()
    return V.seen_de_dict(d)


def test_hitos_por_filas_son_coherentes_en_los_dos_cuerpos(trio):
    s, v, _, _ = trio
    for seen, mira in ((s, -1), (v, -1)):
        c = CF.medir_seen(seen)
        h = c.hitos
        assert h["corona"] < h["menton"] < h["hombro"] <= h["cintura"] < h["entrepierna"] < h["rodilla"] <= h["tobillo"] <= h["suelo"], h
        assert c.mira == mira and c.x0 <= c.eje <= c.x1
    assert CF.medir_seen(_espejar(s)).mira == 1                                   # control: el mismo cuerpo espejado mira para el otro lado
    c = CF.medir_seen(s)
    assert (c.hitos["menton"] - c.hitos["corona"] + 1, c.alto) == (18, 57)        # el soldado: cabeza de 18 filas en 57 (fijado a mano mirando la imagen)


def test_todas_las_compuertas_del_soldado(trio):
    s, v, b, info = trio
    g = RF.compuertas(s, b, info, otros=[v], control_estilo=v)
    for k, val in g.items():
        if isinstance(val, dict) and "ok" in val:
            assert val["ok"], (k, val)
    assert g["ok"]
    assert all(x == 0 for x in g["proporciones_en_celdas"]["diferencia_en_celdas"].values())
    assert max(g["novedad"]["iou_con_cada_uno"]) <= 0.85 and g["novedad"]["paleta_maxima"] <= 0.35
    assert g["cuerpo_intacto"]["agregadas"] > 150 and g["cuerpo_intacto"]["quitadas"] > 40        # la silueta cambió de verdad, no solo el color


def test_control_negativo_proporciones_en_celdas(trio):
    s, _, b, info = trio
    b2 = copy.deepcopy(b)
    L = D._layer(b2)
    top = int(np.nonzero((L.idx >= 0).any(1))[0].min())
    L.idx[top:top + 2, :] = -1                                                      # se le saca la coronilla (2 filas): el cuerpo ya no mide lo mismo
    b2.parts[top:top + 2, :] = -1
    g = RF.compuertas(s, b2, dict(info, mascaras_de_prendas={k: v & (D._layer(b2).idx >= 0) for k, v in info["mascaras_de_prendas"].items()}))
    assert not g["proporciones_en_celdas"]["ok"] and not g["ok"]


def test_control_negativo_cuerpo_movido(trio):
    s, _, b, info = trio
    b2 = copy.deepcopy(b)
    t = b2.part_names.index("torso")
    ys, xs = np.nonzero(b2.parts == t)
    b2.parts[ys[:5], xs[:5]] = b2.part_names.index("leg_l")                       # cinco celdas del torso pasan a ser pierna: el cuerpo se movió
    g = RF.compuertas(s, b2, info)
    assert g["cuerpo_intacto"]["celdas_con_otra_parte"] == 5 and not g["cuerpo_intacto"]["ok"]


def test_control_negativo_pieza_flotante_y_solo_recoloreado(trio):
    s, _, b, info = trio
    b2 = copy.deepcopy(b)
    L = D._layer(b2)
    L.idx[L.idx.shape[0] - 3, 1] = 0                                              # una celda suelta lejos del personaje
    b2.parts[L.idx.shape[0] - 3, 1] = 0
    g = RF.compuertas(s, b2, info)
    assert g["una_pieza"]["componentes"] == 2 and not g["una_pieza"]["ok"]
    rec = V.solo_recoloreado(s)                                                    # el mismo dibujo con otros colores no pasa la novedad
    assert not RF.compuertas(s, rec, {"mascaras_de_prendas": {}})["novedad"]["ok"]


def test_estilo_mas_cerca_que_un_control_de_otro_estilo(trio):
    s, v, b, info = trio
    da = D.pixel(s)
    d_b = D.distancia(da, D.pixel(b))
    assert d_b < 0.6 * D.distancia(da, D.pixel(v))                                # más cerca de A que la vaquera (otro estilo, de otra mano) por un margen: 0,18 contra 0,43
    assert d_b < D.distancia(da, D.pixel(RF._control_de_otro_estilo(b)))           # y que el mismo personaje con la paleta girada y recargada (control más flojo: solo cambia luz y color: 0,26)


def test_el_estilo_se_toma_de_lo_medido_en_a(trio):
    s, _, b, info = trio
    aj = info["ajuste_de_estilo"]
    assert aj["despues"]["colores"] <= aj["objetivos"]["colores"] <= 1.5 * D.pixel(s)["colores"] + 1       # A pinta con 16 colores; el nuevo con ≤ 24 (no con 60)
    assert aj["despues"]["contraste"] <= aj["antes"]["contraste"]


def test_el_espejo_da_el_mismo_personaje_espejado(trio):
    s, _, b, _ = trio
    bf, _ = AF.vestir_filas(_espejar(s))
    assert V.firma(_espejar(bf)) == V.firma(b)


def test_ida_y_vuelta_del_modelo_de_a(trio):
    s, _, b, _ = trio
    b2, _ = AF.vestir_filas(V.seen_de_dict(V.seen_a_dict(s)))
    assert V.firma(b2) == V.firma(b)


def test_limite_medido_la_vaquera_no_pasa_y_las_compuertas_lo_dicen(trio):
    """LÍMITE honesto: los hitos salen de las etiquetas de parte de `seer`. En la vaquera (brazo levantado hasta el sombrero, «cabeza» de 60 filas) el mentón cae en la fila 79 y la receta del
    soldado (de pie, arma al frente) no sirve: queda mal a ojo. Esto fija que las compuertas lo MARCAN (control negativo con una salida real): proporciones de hombros ✗ y cuerpo movido ✗."""
    s, v, _, _ = trio
    b, info = AF.vestir_filas(v)
    g = RF.compuertas(v, b, info, otros=[s], control_estilo=s)
    assert not g["ok"] and not g["proporciones_en_celdas"]["ok"] and not g["cuerpo_intacto"]["ok"]
    assert g["proporciones_en_celdas"]["diferencia_en_celdas"]["hombros_ancho"] >= 4
    assert g["una_pieza"]["ok"] and g["novedad"]["paleta_maxima"] <= 0.35             # lo que sí se cumple: una pieza y paleta nueva


def test_para_3d_el_cuerpo_es_el_de_a_y_cada_prenda_tiene_su_silueta(trio):
    s, _, b, info = trio
    b3, prendas = AF.para_3d(s, b, info)
    ma, mb = D._layer(s).idx >= 0, D._layer(b3).idx >= 0
    names, lab = list(b3.part_names), np.asarray(b3.parts)
    cuerpo = np.isin(lab, [names.index(n) for n in ("head", "torso", "arm_l", "arm_r", "hand_l", "hand_r", "leg_l", "leg_r", "foot_l", "foot_r")])
    assert not (cuerpo & ~ma).any()                                              # ninguna celda de cuerpo fuera de la silueta de A: lo agregado no es cuerpo
    cubiertas = cuerpo | np.isin(lab, [names.index(n) for n in ("cuello_tela", "mochila")]) | np.any(list(prendas.values()), axis=0)
    assert not (mb & ~cubiertas).any()                                           # y no queda una celda pintada sin cuerpo ni prenda
    assert set(prendas) == {"sombrero", "abrigo", "pantalon", "botas", "guantes", "fusil", "bolsillo"}
    assert all(m.sum() >= 12 for m in prendas.values())
    assert (prendas["sombrero"] & ~ma).sum() > 0 and (prendas["abrigo"] & ~ma).sum() > 0         # el ala y el vuelo del abrigo salen de la silueta del cuerpo


def test_capas_acepta_prendas_superpuestas_y_no_cambia_lo_de_antes(trio):
    from kernel_ai.character.solid import capas
    s, _, b, info = trio
    m0, ex0 = capas.construir(s)                                                  # el original, sin prendas: igual que antes (solo cuerpo)
    assert all(v["tipo"] == "cuerpo" for v in ex0["piezas"].values()) and len(m0.parts) == 10
    b3, prendas = AF.para_3d(s, b, info)
    m, ex = capas.construir(b3, prendas=prendas)
    ropa = {v["prenda"] for v in ex["piezas"].values() if v["tipo"] == "ropa"}
    assert {"sombrero", "abrigo", "pantalon", "botas", "guantes", "fusil", "bolsillo", "cuello_tela", "mochila"} <= ropa
    with pytest.raises(ValueError):
        capas.construir(b3, prendas={"capa_magica": prendas["abrigo"]})            # solo prendas conocidas (ROPA)


def test_solido_filas_choques_y_control_negativo(trio):
    s, _, b, info = trio
    d = RF.solido_filas(s, b, info)
    assert d["ok"], d
    assert d["iou_frente_vs_2d"] >= 0.97
    assert d["choques"]["reposo"]["atraviesa"] == 0 and d["choques"]["inclinado"]["restante_tras_empuje"] == 0
    assert d["control_abrigo_hundido_6px"]["atraviesa_hundido"] > 50 and d["control_abrigo_hundido_6px"]["atraviesa_en_su_lugar"] == 0       # la medida PUEDE fallar
    assert d["barrido_de_poses"]["n"] == 30 and 0.5 <= d["barrido_de_poses"]["tasa"] <= 1.0                  # medido 0,70: sin ocultar la mala (las piernas cruzadas en el paso)
    assert not d["texturas_incompletas"]
    assert d["origen_de_texturas"]["pct_espalda_derivada_del_frente"] > 80                                  # la espalda sale del frente: ninguna imagen la muestra (se dice)


@pytest.mark.slow
def test_sello_sin_la_imagen_y_atrapa_al_tramposo(trio, tmp_path):
    s, _, _, _ = trio
    r = RF.sellar_filas(s, S_IMG, tmp_path / "ok")
    assert r["ok"] and r["igual_en_las_tres"] and not r["archivos_de_imagen_abiertos"] and not r["hallazgos_ast"], r
    c = RF.controles_del_sello(s, S_IMG, tmp_path / "ctl")
    assert c["ok"], c


# ───────────────────────────────────────────── PRODUCTO: el modo «nuevo» de la app con el armario por filas
def _seen_con(s, **cambios):
    d = V.seen_a_dict(s)
    d.update(cambios)
    return V.seen_de_dict(d)


def test_vestir_imagen_filas_viste_al_soldado_y_escribe_lo_que_lee_la_interfaz(tmp_path):
    r = RF.vestir_imagen_filas(S_IMG, tmp_path / "o", tmp_path / "t", ruta="prueba")
    assert r["hecho"] is True and r["ok"] is True and r["motivo"] is None and r["bitmaps"] == 0
    leido = __import__("json").loads((tmp_path / "o" / "nuevo_medidas.json").read_text(encoding="utf-8"))
    assert leido["hecho"] is True and leido["ok"] is True and leido["sello_sin_la_imagen"]["ok"] is True and set(leido["sello_sin_la_imagen"]["firmas"]) == {"presente", "borrada", "basura"}
    assert all(x == 0 for x in leido["proporciones_en_celdas"]["diferencia_en_celdas"].values())
    with Image.open(tmp_path / "o" / "nuevo_comparacion.png") as im:
        assert im.size[0] > 1.2 * im.size[1] and im.size[1] >= 300                       # original | nuevo, ampliado


def test_vestir_imagen_filas_dice_por_que_no_en_vez_de_romper(trio, tmp_path, monkeypatch):
    s, v, _, _ = trio
    assert RF.no_se_puede_vestir(s) is None and RF.no_se_puede_vestir(v) is None
    # 1) le faltan partes del cuerpo
    sin_brazo = _seen_con(s, part_names=["brazo" if n == "arm_l" else n for n in s.part_names])
    r = RF.vestir_imagen_filas("x.png", tmp_path / "a", tmp_path / "ta", a=sin_brazo, ruta="el otro no calza")
    assert r["hecho"] is False and "arm_l" in r["motivo"] and r["motivo"].startswith("el otro no calza: ") and not (tmp_path / "a" / "nuevo_comparacion.png").exists()
    assert (tmp_path / "a" / "nuevo_medidas.json").is_file()                                   # y lo dice en el archivo que lee la interfaz
    # 2) es demasiado chico: el mismo soldado a la mitad de las filas (todas las partes siguen ahí)
    d = V.seen_a_dict(s)
    chico = _seen_con(s, idx=np.array(d["idx"])[::2].tolist(), parts=np.array(d["parts"])[::2].tolist(), size=[d["size"][0], (d["size"][1] + 1) // 2])
    assert "demasiado chico" in RF.no_se_puede_vestir(chico)
    # 3) el vestidor revienta con ESTE cuerpo: se dice el error, no se esconde
    monkeypatch.setattr(AF, "vestir_filas", lambda a, **k: (_ for _ in ()).throw(ValueError("boom")))
    r = RF.vestir_imagen_filas(S_IMG, tmp_path / "b", tmp_path / "tb", a=s)
    assert r["hecho"] is False and "ValueError" in r["motivo"] and "boom" in r["motivo"]
    monkeypatch.undo()
    # 4) el sello no puede correr (sin intérprete): la compuerta NO se da por cumplida
    def sin_interprete(*a, **k):
        raise FileNotFoundError("no hay python")
    monkeypatch.setattr(RF, "sellar_filas", sin_interprete)
    r = RF.vestir_imagen_filas(S_IMG, tmp_path / "c", tmp_path / "tc", a=s)
    assert r["hecho"] is True and r["ok"] is False and "sello_sin_la_imagen" in r["motivo"] and "no se pudo correr el sello" in r["sello_sin_la_imagen"]["motivo"]
    monkeypatch.undo()
    # 5) una compuerta que no se cumple deja ok=False y la nombra (control de que el «ok» del archivo puede ser falso)
    real = RF.compuertas
    monkeypatch.setattr(RF, "compuertas", lambda *a, **k: {**real(*a, **k), "novedad": {"ok": False}, "ok": False})
    r = RF.vestir_imagen_filas(S_IMG, tmp_path / "d", tmp_path / "td", a=s)
    assert r["hecho"] is True and r["ok"] is False and "novedad" in r["motivo"]
