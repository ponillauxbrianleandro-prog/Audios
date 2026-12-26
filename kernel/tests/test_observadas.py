"""Prendas OBSERVADAS de los personajes pixel originales (`character/solid/observadas.py`, G6 a).

La verdad contra la que se mide es una ANOTACIÓN A MANO del soldado, hecha mirando la imagen en una grilla de letras por color de paleta ANTES de correr el detector (las celdas de cada prenda,
sin el contorno). El detector no ve esas máscaras. La vaquera no tiene anotación: se mide con controles de consistencia que pueden fallar (sin piel en la ropa, marrón en las botas, orden vertical,
sombrero más ancho que la cara) y se dice que no es una puerta contra la verdad."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import seer
from kernel_ai.character.solid import capas, observadas as O
from kernel_ai.style import cuerpo_filas, descriptores as D

REFS = Path(__file__).parent / "fixtures" / "refs_usuario"

# anotación a mano del soldado (img3): celdas INTERIORES de cada prenda como (fila, x0, x1) inclusivos. El fusil se anota solo hasta x = 27 (más atrás se mezcla con las manos y el torso).
ANOTADO = {
    "casco": [(3, 22, 30), (4, 20, 31), (5, 19, 33), (6, 19, 34), (7, 18, 34), (8, 18, 35), (9, 18, 35), (10, 18, 35), (11, 17, 25), (11, 34, 35)],
    "bolsillo": [(38, 35, 35), (39, 35, 37), (40, 35, 38), (41, 35, 38), (42, 36, 38), (43, 36, 37), (44, 35, 37), (45, 35, 37)],
    "rodilleras": [(48, 18, 20), (49, 18, 20), (50, 18, 20), (48, 31, 33), (49, 32, 33), (50, 32, 34)],
    "fusil": [(30, 18, 27), (31, 8, 9), (31, 11, 27), (32, 8, 9), (32, 11, 15), (32, 18, 22), (32, 25, 27), (33, 3, 3), (33, 8, 9), (33, 11, 12), (33, 15, 26), (34, 18, 22), (35, 19, 22),
              (36, 19, 22), (37, 19, 22), (38, 19, 22)],
}
VENTANA = {"fusil": 27}                     # columna máxima a comparar
PUERTA = 0.90


def _ver(nombre):
    return seer.see(np.asarray(Image.open(REFS / nombre).convert("RGB")))


@pytest.fixture(scope="module")
def soldado():
    a = _ver("img3_pixel_soldado_logo.jpg")
    return a, O.observar(a)


@pytest.fixture(scope="module")
def vaquera():
    a = _ver("img1_pixel_vaquera.jpg")
    return a, O.observar(a)


def _anotada(spans, shape):
    mk = np.zeros(shape, bool)
    for y, x0, x1 in spans:
        mk[y, x0:x1 + 1] = True
    return mk


def _iou(a, b):
    return float((a & b).sum() / max(1, (a | b).sum()))


def _interior(a, mask):
    idx = D._layer(a).idx
    cont, _ = O.contorno_de(idx, np.asarray(D._hex_lab(a.palette)))
    return mask & ~cont


def _iou_con(a, obs, nombre, anot=None, corrimiento=(0, 0)):
    idx = D._layer(a).idx
    t = _anotada(anot or ANOTADO[nombre], idx.shape)
    if corrimiento != (0, 0):
        t = np.roll(t, corrimiento, axis=(0, 1))
    p = _interior(a, obs["prendas"][nombre]) if nombre in obs["prendas"] else np.zeros_like(t)
    if nombre in VENTANA:
        lim = np.arange(idx.shape[1])[None, :] <= VENTANA[nombre]
        p = p & lim
        t = t & lim
    return _iou(p, t)


# ------------------------------------------------------------------------------------------------------------------ soldado: contra la anotación a mano
@pytest.mark.parametrize("nombre", sorted(ANOTADO))
def test_soldado_cada_prenda_pasa_la_puerta_contra_la_anotacion_a_mano(soldado, nombre):
    a, obs = soldado
    assert nombre in obs["prendas"], f"no se detectó {nombre}: {obs['notas']}"
    assert _iou_con(a, obs, nombre) >= PUERTA


@pytest.mark.parametrize("nombre", sorted(ANOTADO))
def test_control_negativo_la_anotacion_corrida_no_pasa_la_puerta(soldado, nombre):
    """Una comprobación que no puede fallar no prueba nada: con la anotación corrida 2 celdas la misma medida cae bajo la puerta (y con el detector sin prendas da 0)."""
    a, obs = soldado
    assert _iou_con(a, obs, nombre, corrimiento=(2, 0)) < PUERTA
    assert _iou_con(a, {"prendas": {}}, nombre) == 0.0


def test_control_negativo_con_los_hitos_del_cuerpo_equivocados_el_casco_deja_de_coincidir(soldado):
    """Si el medidor de filas se equivoca (mentón 8 filas más abajo: la «frente» baja), el casco se come la cara y la puerta falla."""
    a, _ = soldado
    c = cuerpo_filas.medir_seen(a)
    c.hitos["menton"] += 9
    mal = O.observar(a, c=c)
    nombre = next(n for n in ("casco", "sombrero") if n in mal["prendas"])                                # (con la cara «más angosta» hasta lo bautiza sombrero)
    assert _iou_con(a, mal, nombre, anot=ANOTADO["casco"]) < PUERTA


def test_soldado_lo_que_no_se_puede_separar_se_dice_y_no_se_inventa(soldado):
    a, obs = soldado
    assert not {"chaleco", "pantalon", "botas", "cinturon"} & set(obs["prendas"])                         # telas oscuras del color del contorno: no se separan
    assert any("no se distinguen del contorno" in n for n in obs["notas"])
    assert obs["contorno"]["modo"] == "contorno"


def test_las_prendas_son_disjuntas_estan_en_la_silueta_y_tienen_nombres_que_entiende_capas(soldado, vaquera):
    for a, obs in (soldado, vaquera):
        m = D._layer(a).idx >= 0
        suma = np.zeros(m.shape, int)
        for n, mk in obs["prendas"].items():
            assert n in capas.ROPA
            assert mk.dtype == bool and not (mk & ~m).any()
            suma += mk
        assert suma.max() <= 1, "dos prendas comparten celdas"


# ------------------------------------------------------------------------------------------------------------------ vaquera: consistencia (sin anotación)
def test_vaquera_prendas_observadas_y_orden_vertical(vaquera):
    a, obs = vaquera
    p = obs["prendas"]
    assert {"sombrero", "chaleco", "cinturon", "pantalon", "botas", "bolsillo", "fusil"} <= set(p)
    cy = {n: float(np.nonzero(p[n].any(1))[0].mean()) for n in ("sombrero", "chaleco", "cinturon", "pantalon", "botas")}
    assert cy["sombrero"] < cy["chaleco"] < cy["cinturon"] < cy["pantalon"] < cy["botas"]
    assert obs["contorno"]["modo"] == "familias" and "sin contorno" not in " ".join(obs["notas"]).lower()


def test_vaquera_no_hay_piel_en_la_ropa_y_las_botas_son_marrones(vaquera):
    a, obs = vaquera
    idx = D._layer(a).idx
    lab = np.asarray(D._hex_lab(a.palette))
    piel_p, vivo_p, marron_p = O._clases_de_paleta(lab, np.hypot(lab[:, 1], lab[:, 2]), lab[:, 0])
    ip = np.maximum(idx, 0)
    for n, mk in obs["prendas"].items():
        assert (mk & piel_p[ip]).sum() <= 0.02 * mk.sum(), f"{n} tiene piel"
    botas = obs["prendas"]["botas"]
    assert (botas & marron_p[ip]).sum() >= 0.95 * botas.sum()


def test_vaquera_el_sombrero_es_mas_ancho_que_la_cara_y_se_llama_sombrero(vaquera):
    a, obs = vaquera
    xs = np.nonzero(obs["prendas"]["sombrero"].any(0))[0]
    assert "sombrero" in obs["prendas"] and "casco" not in obs["prendas"]
    assert xs.max() - xs.min() + 1 >= 55                                                                  # 64 celdas contra 30 de cara


def test_control_negativo_vaquera_con_la_cintura_corrida_cambia_el_pantalon_y_rompe_el_orden(vaquera):
    """Con la cintura 30 filas más abajo, el cinturón y el pantalón cambian de lugar: el orden vertical y las celdas ya no son las mismas."""
    a, obs = vaquera
    c = cuerpo_filas.medir_seen(a)
    c.hitos["cintura"] += 30
    c.hitos["entrepierna"] += 30
    mal = O.observar(a, c=c)
    cy_bien = np.nonzero(obs["prendas"]["cinturon"].any(1))[0].mean()
    cy_mal = np.nonzero(mal["prendas"]["cinturon"].any(1))[0].mean() if "cinturon" in mal["prendas"] else -1
    assert abs(cy_mal - cy_bien) >= 20


# ------------------------------------------------------------------------------------------------------------------ el sólido en capas con las prendas observadas
def test_solido_del_soldado_con_prendas_observadas_mide_choques_y_el_control_los_encuentra(soldado):
    a, obs = soldado
    d = O.solido_observado(a, usar=("casco", "fusil", "bolsillo"), n_barrido=6)
    assert d["hecho"] and set(d["prendas_3d"]) == {"casco", "fusil", "bolsillo"}
    assert d["iou_frente_vs_2d"] >= 0.95
    assert d["choques"]["reposo"]["atraviesa"] == 0 and d["choques"]["reposo"]["restante_tras_empuje"] == 0
    c = d["control_pieza_hundida_6px"]
    assert c["atraviesa_en_su_lugar"] == 0 and c["atraviesa_hundida"] > 20 and c["ok"]
    assert not d["texturas_incompletas"]


def test_solido_sin_prendas_separables_lo_dice():
    """Una silueta lisa (sin contorno ni color vivo ni nada que sobresalga) no da prendas: el sólido dice que queda solo el cuerpo."""
    a = _ver("img3_pixel_soldado_logo.jpg")
    d = O.solido_observado(a, usar=("sombrero",))                                                          # el soldado no tiene sombrero
    assert d["hecho"] is False and "ninguna prenda" in d["motivo"] and d["prendas"] == []


@pytest.mark.slow
def test_solido_de_la_vaquera_con_siete_prendas_observadas(vaquera):
    a, obs = vaquera
    d = O.solido_observado(a, n_barrido=8, zoom=2)
    assert d["hecho"] and len(d["prendas_3d"]) >= 6
    assert d["iou_frente_vs_2d"] >= 0.95 and d["choques"]["reposo"]["atraviesa"] == 0
    assert d["control_pieza_hundida_6px"]["ok"]


def test_el_desglose_de_choques_no_cambia_lo_que_se_cuenta_y_suma_lo_mismo(soldado):
    """`penetraciones(desglose=True)` dice QUÉ parte del cuerpo choca con cada prenda sin tocar los totales (soldado, pose «paso»: las rodilleras invaden por la pantorrilla)."""
    from kernel_ai.style.resultado2_filas import POSES_3D
    seen, obs = soldado
    m, ex = capas.construir(seen, prendas={k: v for k, v in obs["prendas"].items() if k in O.PRENDAS_3D and k in capas.ROPA})
    T = capas.matrices(m, capas.pose_relativa(m, POSES_3D["paso"]), ex)
    a, b = capas.penetraciones(m, T, ex), capas.penetraciones(m, T, ex, desglose=True)
    assert (a["atraviesa"], a["invade"]) == (b["atraviesa"], b["invade"]) and b["total"] > 0, "el control: la pose «paso» del soldado SÍ tiene choques que explicar"
    dichos = 0
    for nom, v in b["por_prenda"].items():
        assert v["atraviesa"] == a["por_prenda"][nom]["atraviesa"] and v["invade"] == a["por_prenda"][nom]["invade"]
        if v["atraviesa"] + v["invade"]:
            assert sum(v["por_parte"].values()) == v["atraviesa"] + v["invade"], (nom, v)
            dichos += 1
        else:
            assert "por_parte" not in v
    assert dichos >= 1
