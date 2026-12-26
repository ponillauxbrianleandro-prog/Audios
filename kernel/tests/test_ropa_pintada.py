"""R2 de una imagen PINTADA por capas (`style/ropa_pintada.py`): mismo cuerpo, ropa y equipo nuevos. Personaje sintético chico (con las partes que pide el módulo) para la suite rápida y, marcada `slow`,
la realista de verdad. Cada medida tiene su control negativo: lo que no puede fallar no prueba nada."""
import gzip
import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw
from scipy import ndimage as ndi

from kernel_ai.style import ropa_pintada as RP

H, W = 170, 160


def _poli(pts):
    im = Image.new("1", (W, H), 0)
    ImageDraw.Draw(im).polygon(pts, fill=1)
    return np.asarray(im, bool)


def _elipse(cx, cy, rx, ry):
    yy, xx = np.mgrid[:H, :W]
    return (((xx - cx) / rx) ** 2 + ((yy - cy) / ry) ** 2) <= 1.0


@pytest.fixture(scope="module")
def pj():
    """Personaje sintético: cabeza con pelo, cuello, vestido de campana, dos mangas, mano con un revólver inclinado."""
    cara = _elipse(80, 26, 13, 17)
    pelo = _elipse(80, 22, 17, 20) & ~cara
    mk = {
        "cara": cara, "pelo_y_orejas": pelo,
        "cuello": np.zeros((H, W), bool), "cuello_y_broche": _poli([(60, 52), (100, 52), (100, 64), (60, 64)]),
        "vestido": _poli([(58, 50), (102, 50), (118, 169), (42, 169)]),
        "manga_izquierda": _poli([(38, 64), (54, 64), (54, 100), (38, 100)]),
        "manga_derecha": _poli([(106, 60), (122, 60), (122, 110), (106, 110)]),
        "manos": _elipse(46, 58, 8, 7),
        "revolver": _poli([(34, 18), (38, 16), (50, 60), (46, 62)]),
    }
    mk["cuello"][40:52, 74:86] = True
    for k in mk:
        mk[k] = mk[k].copy()
    mk["cuello"] &= ~cara
    rng = np.random.default_rng(1)
    A = np.empty((H, W, 3), np.float32)
    A[:] = (60, 70, 62)
    A += rng.normal(0, 2.0, (H, W, 1))
    for nombre, color in (("vestido", (150, 160, 175)), ("cuello_y_broche", (120, 125, 140)), ("manga_izquierda", (140, 150, 165)), ("manga_derecha", (140, 150, 165)), ("pelo_y_orejas", (160, 130, 70)),
                          ("cara", (205, 150, 120)), ("cuello", (200, 145, 115)), ("manos", (205, 150, 118)), ("revolver", (30, 30, 34))):
        A[mk[nombre]] = np.array(color, np.float32) + rng.normal(0, 3.0, (int(mk[nombre].sum()), 3))
    return np.clip(A, 0, 255).astype(np.uint8), mk


def _eje(mask):
    ys, xs = np.nonzero(mask)
    pts = np.stack([xs, ys], 1).astype(float)
    v = np.linalg.svd(pts - pts.mean(0), full_matrices=False)[2][0]
    return v if v[1] >= 0 else -v


def test_rasterizar_respeta_los_huecos():
    modelo = {"size": [40, 30], "parts": [{"name": "aro", "region": [[[2, 2], [38, 2], [38, 28], [2, 28]], [[10, 10], [30, 10], [30, 20], [10, 20]]]}]}
    m, (w, h) = RP.rasterizar(modelo)
    assert (w, h) == (40, 30) and m["aro"][5, 5] and not m["aro"][15, 20]                       # el anillo de adentro es un hueco


def test_el_cuerpo_queda_intacto_y_cada_prenda_es_una_sola_pieza(pj):
    A, mk = pj
    r = RP.disenar(A, mk)
    c = r["capas"]
    med = RP.medir(A, r["img"], c, mk)
    assert med["cuerpo_px"] > 500 and med["cuerpo_px_cambiados"] == 0 and med["cuerpo_de_medio"] == 0.0
    assert med["piezas"] == {"abrigo": 1, "boina": 1, "linterna": 1, "bolso": 1, "correa": 1} and med["flotantes"] == {"abrigo": 0, "boina": 0, "linterna": 0, "bolso": 0, "correa": 0}
    # el abrigo no pisa el cuerpo ni la boina la cara; el bolso y la correa tampoco
    assert not (c["abrigo"] & c["cuerpo"]).any() and not (c["boina"] & mk["cara"]).any() and not ((c["bolso"] | c["correa"]) & c["cuerpo"]).any()
    # control negativo de la medida: un cuerpo corrido 1 px SÍ se detecta
    corrido = np.roll(r["img"], 1, axis=1)
    assert RP.medir(A, corrido, c, mk)["cuerpo_px_cambiados"] > 100
    # control negativo de «flota»: una pieza suelta lejos de todo se cuenta
    suelta = c["linterna"].copy()
    suelta[150:160, 5:15] = True
    assert RP.flotantes(suelta, c["cuerpo"] | c["abrigo"]) == 1 and RP.flotantes(c["linterna"], c["cuerpo"] | c["abrigo"]) == 0


def test_la_linterna_sigue_el_eje_del_revolver(pj):
    A, mk = pj
    c = RP.disenar(A, mk)["capas"]
    a, b = _eje(mk["revolver"]), _eje(c["linterna"])
    assert np.degrees(np.arccos(abs(float(a @ b)))) < 8.0
    # la linterna no tapa los dedos: ningún píxel de la piel de la mano es de la linterna
    assert not (c["linterna"] & RP.cuerpo_intacto(A.astype(np.float32), mk)[1]).any()


def test_no_queda_vestido_viejo_donde_el_abrigo_ya_no_llega(pj):
    A, mk = pj
    r = RP.disenar(A, mk)
    c = r["capas"]
    sobrante = ndi.binary_dilation(c["ropa_vieja"], iterations=2) & ~c["abrigo"] & ~c["cuerpo"] & ~c["linterna"] & ~c["boina"]
    assert sobrante.sum() > 50                                                                    # las mangas entalladas dejan franjas
    de_vestido = np.abs(r["img"][sobrante].astype(float) - np.array([150, 160, 175])).max(-1)
    assert float(np.median(de_vestido)) > 40.0                                                    # se completó con la pared, no queda el color del vestido


def test_no_es_solo_recoloreado_y_el_control_si_lo_es(pj):
    A, mk = pj
    r = RP.disenar(A, mk)
    c = r["capas"]
    med = RP.medir(A, r["img"], c, mk)
    rec = A.copy()
    rec[c["ropa_vieja"]] = rec[c["ropa_vieja"]][:, ::-1]                                          # el mismo vestido con los canales dados vuelta
    comun = c["ropa_vieja"] & c["abrigo"] & ndi.binary_erosion(c["abrigo"], iterations=3)
    assert RP.correlacion_de_estructura(A, rec, comun) > 0.95                                     # el control recoloreado conserva TODA la estructura
    assert med["estructura_correlacion"] < 0.5                                                    # el abrigo no
    assert RP.paleta_compartida(A, c["ropa_vieja"], A, c["ropa_vieja"]) == pytest.approx(1.0)
    assert med["paleta_compartida_ropa"] < 0.35 < RP.paleta_compartida(A, c["ropa_vieja"], A, c["ropa_vieja"])


def test_el_grano_se_sintetiza_con_el_desvio_pedido_y_es_reproducible(pj):
    A, mk = pj
    region = mk["vestido"] & ~mk["cuello"]
    g1 = RP.grano_del_estilo(A.astype(np.float32), region, np.random.default_rng(3), 9.0)
    g2 = RP.grano_del_estilo(A.astype(np.float32), region, np.random.default_rng(3), 9.0)
    g3 = RP.grano_del_estilo(A.astype(np.float32), region, np.random.default_rng(4), 9.0)
    assert np.array_equal(g1, g2) and not np.array_equal(g1, g3)
    assert 7.0 <= float(g1.std()) <= 9.5 and abs(float(g1.mean())) < 1.0


def test_faltan_partes_da_un_error_que_las_nombra(pj):
    A, mk = pj
    sin = {k: v for k, v in mk.items() if k != "manga_izquierda"}
    with pytest.raises(ValueError, match="manga_izquierda"):
        RP.disenar(A, sin)


def test_ajustar_estilo_se_queda_con_el_mejor_de_la_grilla(pj):
    A, mk = pj
    aj = RP.ajustar_estilo(A, mk, grano=(0.05, 0.4), relieve=(0.5, 1.2), luz_k=(0.5, 0.9), forma=(0.0, 0.8))
    ds = [d for _, d in aj["tabla"]]
    assert len(ds) == 16 and aj["distancia"] == min(ds) and min(ds) < max(ds)                      # la grilla discrimina: no todos los diseños dan lo mismo
    assert aj["resultado"]["capas"]["abrigo"].any()
    # con una grilla de 2 valores por mando el mejor cae SIEMPRE en un extremo: se informa; con un solo valor por mando no hay borde que informar (control)
    assert aj["borde_de_la_grilla"] and all(v in ("min", "max") for v in aj["borde_de_la_grilla"].values()) and set(aj["borde_de_la_grilla"]) <= {"grano", "relieve", "luz_k", "forma"}
    uno = RP.ajustar_estilo(A, mk, grano=(0.2,), relieve=(0.9,), luz_k=(0.8,), forma=(0.8,))
    assert uno["borde_de_la_grilla"] == {} and len(uno["tabla"]) == 1 and uno["mandos"] == {"grano": 0.2, "relieve": 0.9, "luz_k": 0.8, "forma": 0.8}


def test_la_culata_del_arma_vieja_y_el_ala_del_cuello_blanco_no_son_cuerpo(pj):
    """El boceto de la mano mete la culata del revólver (mancha oscura y neutra) y el del cuello el ala clara del cuello blanco del vestido: son ropa y equipo viejos, no cuerpo, y se reemplazan.
    Control negativo: con el color de piel de siempre esos mismos píxeles SÍ son cuerpo (la regla no se come la mano ni el cuello)."""
    A, mk = pj
    base_cuerpo, base_piel = RP.cuerpo_intacto(A.astype(np.float32), mk)
    culata = np.zeros((H, W), bool)
    culata[56:63, 41:48] = True                                                                   # 7×7 = 49 px dentro de la mano
    ala = np.zeros((H, W), bool)
    ala[44:50, 82:86] = True                                                                      # 6×4 = 24 px dentro del boceto del cuello
    menta = np.zeros((H, W), bool)
    menta[43:46, 74:78] = True                                                                    # 3×4 = 12 px: borde del ala con tinte menta amarillento (r − b ≥ 25, g − r ≥ 10)
    sombra = np.zeros((H, W), bool)
    sombra[47:51, 75:78] = True                                                                   # 4×3 = 12 px, a más de 1 px de los otros bloques (la regla ensancha 1 px lo que marca) de piel del cuello en sombra verdosa (g − r = 7): SÍ es cuerpo
    assert (culata & mk["manos"]).sum() == 49 and (ala & mk["cuello"]).sum() == 24 and (menta & mk["cuello"]).sum() == 12 and (sombra & mk["cuello"]).sum() == 12
    piel_ok = A.copy()                                                                            # control negativo: la MISMA geometría con color de piel es cuerpo
    piel_ok[culata] = (205, 150, 118)
    piel_ok[ala] = (200, 145, 115)
    piel_ok[menta] = (200, 145, 115)
    c_ok = RP.cuerpo_intacto(piel_ok.astype(np.float32), mk)[0]
    assert float(c_ok[culata].mean()) > 0.9 and bool(c_ok[ala].all()) and bool(c_ok[menta].all())
    B = A.copy()
    B[culata] = (22, 22, 26)
    B[ala] = (215, 232, 196)
    B[menta] = (200, 222, 173)
    B[sombra] = (148, 155, 102)
    cuerpo, piel = RP.cuerpo_intacto(B.astype(np.float32), mk)
    assert not (cuerpo & culata).any() and not (piel & culata).any() and not (cuerpo & ala).any() and not (cuerpo & menta).any()
    assert bool(cuerpo[sombra].all())                                                             # la sombra verdosa de la piel no se confunde con el ala (control negativo del umbral g − r)
    perdido = base_cuerpo & ~cuerpo
    lejos = base_piel & ~ndi.binary_dilation(culata, iterations=3)
    assert (culata | ala | menta).sum() <= perdido.sum() <= 240 and float(piel[lejos].mean()) > 0.8          # se pierde lo marcado (y su borde), no el resto de la mano
    r = RP.disenar(B, mk)
    cambio = np.abs(r["img"].astype(float) - B.astype(float)).sum(-1)
    assert float((cambio[culata] > 12).mean()) > 0.8                                              # la culata se reemplazó (pared / linterna / puño)
    assert float(r["img"][ala].astype(float).mean()) < 120.0                                      # donde asomaba el ala blanca hay tela del abrigo
    assert RP.medir(B, r["img"], r["capas"], mk)["cuerpo_px_cambiados"] == 0


def test_un_resto_suelto_del_cuello_viejo_no_es_cuerpo_pero_una_pieza_grande_si(pj):
    """Al sacar el ala del cuello blanco puede quedar un resto del contorno viejo aislado (en la realista: 3 px de costura oscura). Una isla de cuerpo de menos de ISLA_MIN_PX píxeles no es cuerpo;
    control negativo: la MISMA geometría con una isla de 25 px sí queda."""
    A, mk = pj

    def con_isla(lado):
        ala = np.zeros((H, W), bool)
        r0, c0 = 46, 77
        ala[r0 - 2:r0 + lado + 2, c0 - 2:c0 + lado + 2] = True                                   # cuadrado de ala...
        ala[r0 - 1:r0 + lado + 1, c0 - 1:c0 + lado + 1] = False                                  # ...hueco: marco de 1 px a 2 px de la isla (la regla lo ensancha 1 px y deja 1 px de separación)
        isla = np.zeros((H, W), bool)
        isla[r0:r0 + lado, c0:c0 + lado] = True
        B = A.copy()
        B[ala] = (215, 232, 196)
        return B, isla, ala

    B, isla, ala = con_isla(2)
    assert (isla & mk["cuello"]).sum() == 4 and (ala & mk["cuello"]).sum() == ala.sum()
    cuerpo = RP.cuerpo_intacto(B.astype(np.float32), mk)[0]
    assert not (cuerpo & isla).any()                                                              # 4 px sueltos: no son cuerpo
    B2, isla2, _ = con_isla(5)
    cuerpo2 = RP.cuerpo_intacto(B2.astype(np.float32), mk)[0]
    assert isla2.sum() == 25 and bool(cuerpo2[isla2].all())                                       # control: 25 px sueltos sí son cuerpo (la regla no borra piezas reales)
    assert cuerpo.sum() > 0.8 * RP.cuerpo_intacto(A.astype(np.float32), mk)[0].sum()


def test_las_regiones_del_informe_salen_de_las_capas_y_la_hoja_de_tres_paneles_tiene_su_tamano(pj, tmp_path):
    A, mk = pj
    r = RP.disenar(A, mk)
    reg = RP.regiones_del_informe(r, mk, A.shape[:2])
    assert set(reg) == {"cara", "boina", "linterna", "bolso", "abrigo_pecho", "falda"}
    for nombre, (x0, y0, x1, y1) in reg.items():
        assert 0 <= x0 < x1 <= W and 0 <= y0 < y1 <= H, nombre
    assert reg["abrigo_pecho"][3] <= r["anclas"]["cintura"] - 20 and reg["falda"][1] >= r["anclas"]["cintura"] + 20           # el pecho está sobre la cintura y la falda debajo
    assert reg["boina"][3] <= reg["cara"][3] and reg["cara"][1] >= reg["boina"][1]
    out = tmp_path / "hoja.png"
    tam = RP.hoja_de_tres([A, r["img"], A], ["a", "b", "c"], (10, 0, 110, 120), out, k=2)
    assert tam == (3 * 200 + 16, 240 + 30) and Image.open(out).size == tam


def test_el_bolso_y_la_bandolera_son_equipo_con_silueta_propia_y_no_tocan_nada_mas(pj):
    """Equipo nuevo calculado de las anclas: baja el IoU de la silueta con la original (es lo que ninguna prenda ajustada logra con el cuerpo idéntico), cuelga del abrigo (no flota) y, apagado con
    `equipo_nuevo=False`, el resto de la imagen es EXACTAMENTE la misma (control: el interruptor aísla el cambio)."""
    A, mk = pj
    con = RP.disenar(A, mk)
    sin = RP.disenar(A, mk, equipo_nuevo=False)
    c, c0 = con["capas"], sin["capas"]
    assert c["bolso"].sum() > 300 and c["correa"].sum() > 100 and not c0["bolso"].any() and not c0["correa"].any()
    med, med0 = RP.medir(A, con["img"], c, mk), RP.medir(A, sin["img"], c0, mk)
    assert med["silueta_iou_con_la_original"] < med0["silueta_iou_con_la_original"] - 0.01              # el equipo nuevo agranda lo que NO era la silueta original
    assert med["silueta_iou_sin_bolso_ni_correa"] == pytest.approx(med0["silueta_iou_con_la_original"], abs=1e-4)
    cambio = (con["img"] != sin["img"]).any(-1)
    cerca = ndi.binary_dilation(c["bolso"] | c["correa"], iterations=40)                                  # la cola de la sombra proyectada llega a ≈ 30 px
    assert cambio.any() and not (cambio & ~cerca).any()                                                  # solo cambia donde está el equipo (y sus sombras)
    assert not (np.abs(con["img"].astype(int) - sin["img"].astype(int)).max(-1)[c["boina"] | c["linterna"]] > 0).any()        # ni la boina ni la linterna
    assert med["cuerpo_px_cambiados"] == 0 and med0["cuerpo_px_cambiados"] == 0
    assert c["bolso"][ndi.binary_dilation(c["abrigo"], iterations=2)].any() and med["flotantes"]["bolso"] == 0                 # cuelga del abrigo
    mover = dict(c)
    mover["bolso"] = np.roll(c["bolso"], 60, axis=0)                                                    # control de «flota»: un bolso lejos de todo se cuenta
    assert RP.flotantes(mover["bolso"], c["cuerpo"] | c["abrigo"]) == 1


def test_el_borde_de_las_prendas_es_antialias_a_subpixel_y_la_mascara_dura_no_lo_es():
    """El contorno de la máscara binaria tiene escalones de hasta medio píxel. `_alfa` los reparte: sobre rectas inclinadas el error de posición del borde (leído como cobertura por columna)
    baja a menos de 0,6 veces el de la máscara dura. Control: la propia máscara dura (alfa = máscara) no mejora nada."""
    H, W = 160, 200
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rng = np.random.default_rng(1)
    eb, ea, ec = [], [], []
    for _ in range(30):
        pend = rng.uniform(-0.35, 0.35)
        recta = pend * (xx + 0.5) + rng.uniform(60, 100) - pend * 100
        mask = (yy + 0.5) > recta
        a = RP._alfa(mask)
        sl = slice(12, W - 12)
        verdad = recta[0][sl]
        eb.append(np.sqrt(((H - mask.sum(0)[sl] - verdad) ** 2).mean()))
        ea.append(np.sqrt(((H - a.sum(0)[sl] - verdad) ** 2).mean()))
        ec.append(np.sqrt(((H - mask.astype(np.float32).sum(0)[sl] - verdad) ** 2).mean()))        # control: alfa = máscara dura
        assert 0.0 <= float(a.min()) and float(a.max()) <= 1.0 and 3 <= len(np.unique(np.round(a[(a > 0.02) & (a < 0.98)], 2)))
    assert np.mean(ea) < 0.6 * np.mean(eb) and np.mean(ec) > 0.9 * np.mean(eb)
    d = np.hypot(xx + 0.5 - 100, yy + 0.5 - 80) <= 30.37                                              # un disco no se encoge ni se infla: el área se conserva (±2 %)
    assert abs(float(RP._alfa(d).sum()) / float(d.sum()) - 1.0) < 0.02


@pytest.mark.slow
def test_la_realista_de_verdad_cumple_las_puertas_medibles():
    raiz = Path(__file__).resolve().parents[2] / "demo" / "replica" / "img2_realista.replica.json.gz"
    if not raiz.exists():
        pytest.skip("falta la réplica de la realista")
    from kernel_ai.character.replica import model as M
    from kernel_ai.character.replica import paint
    modelo = M.expand(json.load(gzip.open(raiz)))
    A = paint.repaint_painted(modelo)
    mk, _ = RP.rasterizar(modelo)
    aj = RP.ajustar_estilo(A, mk, grano=(0.25,), relieve=(0.4, 0.9), luz_k=(0.8,), forma=(0.9,))      # dos candidatos: la calibración tiene que elegir el de menos relieve (residuo ≈ 0,04 contra ≈ 0,1)
    assert aj["mandos"]["relieve"] == 0.4 and aj["distancia"] < min(d for m, d in aj["tabla"] if m["relieve"] == 0.9)
    r = RP.disenar(A, mk, **aj["mandos"])
    med = RP.medir(A, r["img"], r["capas"], mk)
    ctr = RP._controles(A, r["img"], r["capas"], mk)
    assert med["cuerpo_px_cambiados"] == 0 and ctr["cuerpo_px_cambiados_con_el_cuerpo_corrido_1px"] > 1000
    assert med["piezas"] == {"abrigo": 1, "boina": 1, "linterna": 1, "bolso": 1, "correa": 1} and not any(med["flotantes"].values())
    assert med["silueta_iou_con_la_original"] <= 0.85 < med["silueta_iou_sin_bolso_ni_correa"]                 # la guarda de novedad: SOLO el equipo nuevo la cumple (el primer intento, solo ropa, daba 0,87)
    assert med["estructura_correlacion"] < 0.5 and med["paleta_compartida_ropa"] <= 0.35
    assert med["retenidos"]["distancia"] < 0.08                                                   # la tela conserva los descriptores del vestido…
    assert min(ctr["retenidos_con_ruido_blanco_del_mismo_desvio"], ctr["retenidos_con_el_abrigo_liso"], ctr["retenidos_contra_otra_textura_de_la_imagen_pared"]) > 2.0 * med["retenidos"]["distancia"]   # …y los controles quedan lejos
    assert ctr["paleta_del_control_recoloreado"] > 0.35 and ctr["estructura_del_control_recoloreado"] > 0.9   # (el recoloreado SÍ se detecta: la medida puede fallar)
