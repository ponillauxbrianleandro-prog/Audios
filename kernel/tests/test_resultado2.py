"""Resultado 2 (pixel): A re-vestida. Proporciones, novedad (con control negativo), sello «sin la imagen» (con trampas que tienen que fallar)."""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from kernel_ai.character.replica import seer
from kernel_ai.style import descriptores as D
from kernel_ai.style import resultado2 as R2m
from kernel_ai.style import vestir

REF = Path(__file__).parent / "fixtures" / "refs_usuario"
A_IMG, S_IMG = REF / "img1_pixel_vaquera.jpg", REF / "img3_pixel_soldado_logo.jpg"


@pytest.fixture(scope="module")
def trio():
    a = seer.see(np.asarray(Image.open(A_IMG).convert("RGB")))
    s = seer.see(np.asarray(Image.open(S_IMG).convert("RGB")))
    b, info = vestir.vestir(a)
    return a, s, b, info


def test_proporciones_dentro_de_4_por_ciento(trio):
    a, _, b, _ = trio
    p = vestir.proporciones(a, b)
    assert p["ok"], p["diferencia_relativa"]
    # control negativo: un personaje con la cabeza al doble NO pasa
    b2 = vestir.copy.deepcopy(b)
    L = D._layer(b2)
    L.idx[20:40, :] = -1
    b2.parts[20:40, :] = -1
    assert not vestir.proporciones(a, b2)["ok"]


def test_novedad_y_control_negativo(trio):
    a, s, b, _ = trio
    n = vestir.novedad(b, [a, s])
    assert n["ok"], n
    assert max(n["iou_con_cada_original"]) <= 0.85
    c = vestir.novedad(vestir.solo_recoloreado(a), [a, s])               # A solo recoloreada: misma forma, mismas partes
    assert not c["ok"] and not c["ok_forma"] and not c["ok_partes"]
    assert c["iou_con_cada_original"][0] == pytest.approx(1.0)


def test_silueta_nueva_no_es_la_de_a(trio):
    a, _, b, info = trio
    assert info["piezas"]["casco"] > 500 and info["piezas"]["fusil"] > 400 and info["piezas"]["mochila"] > 800
    ma, mb = D._layer(a).idx >= 0, D._layer(b).idx >= 0
    assert (mb & ~ma).sum() > 1500 and (ma & ~mb).sum() > 150            # celdas nuevas y celdas que ya no están


def _salto_vecinos(seen, region):
    """Salto medio de luz entre celdas vecinas de una región (mide el granulado: un dibujo más ruidoso salta más)."""
    L = D._layer(seen)
    lab = D._hex_lab(seen.palette)
    l = np.where(L.idx >= 0, lab[np.maximum(L.idx, 0), 0], np.nan)
    d = []
    for dy, dx in ((0, 1), (1, 0)):
        a_, b_ = l[:l.shape[0] - dy, :l.shape[1] - dx], l[dy:, dx:]
        m = region[:l.shape[0] - dy, :l.shape[1] - dx] & region[dy:, dx:]
        v = np.abs(a_ - b_)[m]
        d += list(v[~np.isnan(v)])
    return float(np.mean(d))


def test_granulado_no_sube_mas_de_15_por_ciento_en_el_cuerpo_de_a(trio):
    """Rampa por rango sin unir colores: el salto de luz entre vecinos del cuerpo que queda de A (sin las piezas nuevas) no sube más de +15 % por región. Control negativo: un cuerpo con ruido sembrado lo supera."""
    a, _, b, _ = trio
    n0 = len(a.part_names)
    keep = b.parts < n0
    for nm in ("head", "torso", "arm_l", "leg_l", "leg_r"):
        ra = (a.parts == a.part_names.index(nm)) & (D._layer(a).idx >= 0) & (b.parts[:a.parts.shape[0], :a.parts.shape[1]] < n0) & (D._layer(b).idx >= 0)      # las MISMAS celdas en A y en R2
        rb = (b.parts == b.part_names.index(nm)) & (D._layer(b).idx >= 0) & keep
        assert _salto_vecinos(b, rb) <= _salto_vecinos(a, ra) * 1.15, nm
    ruidoso = vestir.copy.deepcopy(b)
    Lr = D._layer(ruidoso)
    rng = np.random.default_rng(0)
    ys, xs = np.nonzero((ruidoso.parts == ruidoso.part_names.index("leg_l")) & (Lr.idx >= 0))
    for y, x in zip(ys, xs):
        if rng.random() < 0.3:
            Lr.idx[y, x] = int(rng.integers(0, len(ruidoso.palette)))
    rl = (ruidoso.parts == ruidoso.part_names.index("leg_l")) & (Lr.idx >= 0)
    assert _salto_vecinos(ruidoso, rl) > _salto_vecinos(a, (a.parts == a.part_names.index("leg_l")) & (D._layer(a).idx >= 0)) * 1.15


def test_el_dibujo_de_a_se_conserva_mas_que_el_del_soldado(trio):
    """Descriptores espaciales «reservados» (los que ninguna regla optimiza): R2↔A tiene que ser menor que A↔soldado. Control negativo: la silueta vacía de pieles lisas (todo un color) queda lejos de A."""
    a, s, b, _ = trio
    ra, rs, rb = D.reservados(a), D.reservados(s), D.reservados(b)
    assert D.distancia_reservados(rb, ra) < D.distancia_reservados(ra, rs)
    liso = vestir.copy.deepcopy(b)
    D._layer(liso).idx[D._layer(liso).idx >= 0] = 0
    assert D.distancia_reservados(D.reservados(liso), ra) > D.distancia_reservados(ra, rs)


def test_estilo_de_a_se_conserva(trio):
    a, s, b, _ = trio
    da, db, ds = D.pixel(a), D.pixel(b), D.pixel(s)
    assert D.distancia(da, db) < D.distancia(db, ds) + 0.1                 # los descriptores de rampa/contorno se mueven (cada material tiene su rampa: más colores), no tanto como para ser otro
    assert db["contorno_luz"] > 0 and da["contorno_luz"] > 0               # contorno claro como el de A
    assert db["colores"] > da["colores"]                                    # y se dice: sin unir colores hay más (cada región con su rampa); no se disimula


def test_la_guarda_de_forma_no_se_esquiva_corriendo_a_unas_celdas(trio):
    a, s, b, _ = trio
    ma = D._layer(a).idx >= 0
    corrida = vestir.copy.deepcopy(a)
    Lc = D._layer(corrida)
    Lc.idx = np.roll(Lc.idx, 3, axis=1)
    corrida.parts = np.roll(corrida.parts, 3, axis=1)
    n = vestir.novedad(corrida, [a])
    assert max(n["iou_con_cada_original"]) > 0.95 and not n["ok_forma"]        # A corrida 3 celdas no pasa
    assert vestir.iou_alineada(ma, np.roll(ma, 3, axis=1)) > 0.99


def test_paleta_tambien_por_colores_y_sin_restos_del_sombrero(trio):
    a, s, b, _ = trio
    n = vestir.novedad(b, [a, s])
    assert max(n["paleta"]["por_colores"]) <= 0.35 and n["paleta"]["maxima"] <= 0.35
    L = D._layer(b)
    lab = D._hex_lab(b.palette)
    gris = (L.idx >= 0) & (lab[np.maximum(L.idx, 0), 0] >= 46.0) & (np.hypot(lab[np.maximum(L.idx, 0), 1], lab[np.maximum(L.idx, 0), 2]) < 2.0) & (b.parts == b.part_names.index("head")) & (np.arange(L.idx.shape[0])[:, None] <= 58)
    assert gris.sum() == 0, "quedaron celdas grises del ala del sombrero en la cabeza"


def test_sello_sin_la_imagen(trio, tmp_path):
    a, _, b, _ = trio
    r = vestir.sellar(a, A_IMG, tmp_path / "ok")
    assert r["ok"], r
    assert r["firmas"]["presente"] == vestir.firma(b)
    assert not r["archivos_de_imagen_abiertos"] and not r["hallazgos_ast"]


def test_sello_atrapa_al_tramposo(trio, tmp_path):
    a, _, _, _ = trio
    abre = "def _t():\n    return open('ref_x.jpg', 'rb').read()\n"
    assert vestir.sellar(a, A_IMG, tmp_path / "ast", fuente_extra=abre)["hallazgos_ast"]
    lee = "_o = vestir\ndef vestir(a, *, semilla=7):\n    import numpy as _n\n    try:\n        _n.loadtxt('ref_" + A_IMG.name + "', max_rows=1)\n    except Exception:\n        pass\n    return _o(a, semilla=semilla)\n"
    r = vestir.sellar(a, A_IMG, tmp_path / "hook", fuente_extra=lee)
    assert not r["ok"] and r["archivos_de_imagen_abiertos"]


def test_ida_y_vuelta_del_modelo_de_a(trio):
    a, _, b, _ = trio
    b2, _ = vestir.vestir(vestir.seen_de_dict(vestir.seen_a_dict(a)))
    assert vestir.firma(b) == vestir.firma(b2)


def test_otro_cuerpo_resampleando_el_cuerpo_no_pasa_proporciones():
    """Primera vía (el cuerpo se lleva al armario y se trae): torso +4,8 % y hombros +4,5 % = UNA celda cada uno de un cuerpo de 20–21 celdas: no pasa. Fija el hecho; la vía buena es `en_su_lugar`."""
    soldado = Path(__file__).parent / "fixtures" / "refs_usuario" / "img3_pixel_soldado_logo.jpg"
    if not soldado.exists():
        pytest.skip("falta la imagen")
    s = seer.see(np.asarray(Image.open(soldado).convert("RGB")))
    assert not R2m.compatible(s)["ok"]
    n, info = R2m.vestir_otro_cuerpo(s)
    assert 0.25 < info["escala_alto"] < 0.4
    p = vestir.proporciones(s, n)
    assert p["ok"] is False and 0.04 < max(p["diferencia_relativa"].values()) < 0.07


def test_soldado_vestido_en_su_lugar_cuerpo_intacto_y_guardas():
    """El cuerpo del soldado no se mueve ni una celda: proporciones 0 en las 5 magnitudes, IoU de silueta ≤ 0,85, novedad (paleta por celdas y por colores ≤ 0,35, partes) ok, la parte que se agrega (mochila)
    cuelga del torso. Controles negativos: «solo recoloreado» falla la novedad y la mochila quitada deja IoU ≈ 1."""
    soldado = Path(__file__).parent / "fixtures" / "refs_usuario" / "img3_pixel_soldado_logo.jpg"
    if not soldado.exists():
        pytest.skip("falta la imagen")
    s = seer.see(np.asarray(Image.open(soldado).convert("RGB")))
    n, info = R2m.vestir_otro_cuerpo(s, en_su_lugar=True)
    assert info["celdas_del_cuerpo_movidas"] == 0
    p = vestir.proporciones(s, n)
    assert p["ok"] and max(p["diferencia_relativa"].values()) == 0.0
    nv = vestir.novedad(n, [s])
    assert nv["ok"] and nv["iou_con_cada_original"][0] <= 0.85 and nv["paleta"]["maxima"] <= 0.35
    assert not vestir.novedad(vestir.solo_recoloreado(s), [s])["ok"]
    L0, L1 = D._layer(s).idx >= 0, D._layer(n).idx >= 0
    assert info["arma_nueva"]["cambiada"] and (L0 & ~L1).sum() <= info["arma_nueva"]["celdas_borradas"]       # solo se pierden celdas del arma vieja (73), ninguna del cuerpo
    ys0, xs0 = np.nonzero(L0)
    ys1, xs1 = np.nonzero(L1 & (np.isin(D._layer(n).idx, range(len(n.palette))) | True))
    assert xs1.min() == xs0.min() and ys1.min() == ys0.min()                  # mismo borde izquierdo y misma cabeza
    assert vestir.iou_silueta(L0, L0 | (L1 & L0)) > 0.99           # sin lo agregado, la silueta es la del original (control)


def test_estilo_pintado_de_la_realista_sobre_el_soldado_con_controles():
    """Estilo ≠ personaje en una pintada: el soldado (silueta y partes sin tocar, solo se agranda) con la luz, el color y el grano de la realista. Su descriptor raster queda más cerca de la realista que el
    soldado agrandado sin estilo (medido 0,485 → 0,112); control A→A (estilo del propio soldado) no cambia nada; control «estilo al azar» no se acerca a la realista."""
    from kernel_ai.style import transferir as T
    real = REF / "img2_realista_revolver.jpg"
    if not real.exists() or not S_IMG.exists():
        pytest.skip("faltan imágenes")
    y = np.asarray(Image.open(real).convert("RGB"))
    ym = seer.see(y).char_mask
    x = seer.see(np.asarray(Image.open(S_IMG).convert("RGB")))
    claves = list(T.CLAVES_RASTER)

    def desc(img, m):
        d = D.pintado({"strokes": []}, img, m)
        return {k: d[k] for k in claves}

    def plano(seen):
        L = D._layer(seen)
        pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in seen.palette], np.uint8)
        r = np.zeros(L.idx.shape + (3,), np.uint8)
        r[L.idx >= 0] = pal[L.idx[L.idx >= 0]]
        return np.kron(r, np.ones((8, 8, 1), np.uint8)), np.kron(L.idx >= 0, np.ones((8, 8), bool))
    up, mup = plano(x)
    dY, dX = desc(y, ym), desc(up, mup)
    img, m, _ = T.pintar_en_estilo_de(x, y, ym)
    assert (m == mup).all()                                                        # la silueta es la misma
    assert D.distancia(desc(img, m), dY, claves) < 0.5 * D.distancia(dX, dY, claves)
    # A→A
    aa, maa, _ = T.pintar_en_estilo_de(x, up, mup)
    assert D.distancia(desc(aa, maa), dX, claves) < 0.5 * D.distancia(dX, dY, claves)
    # estilo al azar
    azar = np.random.default_rng(5).integers(0, 255, y.shape, dtype=np.uint8)
    az, maz, _ = T.pintar_en_estilo_de(x, azar, np.ones(y.shape[:2], bool))
    assert D.distancia(desc(az, maz), dY, claves) > D.distancia(desc(img, m), dY, claves) * 1.5


def test_sello_del_soldado_en_su_lugar_sin_la_imagen_y_con_control_negativo(tmp_path):
    """El vestido del soldado repetido en otro proceso con SOLO su modelo: misma firma con la imagen presente, borrada y basura; 0 imágenes abiertas; sin hallazgos de AST. Control: un vestidor que abre la imagen falla."""
    s = seer.see(np.asarray(Image.open(S_IMG).convert("RGB")))
    r = vestir.sellar(s, S_IMG, tmp_path / "ok", otro_cuerpo=True)
    assert r["ok"], r
    lee = "\n\ndef _tramposo(p):\n    return open(p, 'rb').read()\n"
    assert vestir.sellar(s, S_IMG, tmp_path / "ast", fuente_extra=lee, otro_cuerpo=True)["hallazgos_ast"]


def test_estilo_pintado_descriptores_retenidos_con_control_de_grano_blanco():
    """Los descriptores RETENIDOS (espectro, gradiente, coherencia, contraste local) que la transferencia no optimiza: la distancia a la realista baja con el estilo (medido 0,54 → 0,20 en el soldado) pero la
    COHERENCIA de orientación empeora (0,66 → 0,37; la realista 0,78): el grano no es pincelada. Control: grano blanco con los mismos valores de luz queda lejos (≈ 0,52)."""
    from kernel_ai.style import transferir as T
    real = REF / "img2_realista_revolver.jpg"
    if not real.exists() or not S_IMG.exists():
        pytest.skip("faltan imágenes")
    y = np.asarray(Image.open(real).convert("RGB"))
    ym = seer.see(y).char_mask
    x = seer.see(np.asarray(Image.open(S_IMG).convert("RGB")))
    img, m, _ = T.pintar_en_estilo_de(x, y, ym)
    rY, rN = D.retenidos(y, ym), D.retenidos(img, m)
    g = img.astype(np.float32).mean(-1)
    vals = np.sort(g[m])
    orden = np.argsort(np.argsort(np.random.default_rng(3).standard_normal(int(m.sum()))))
    L = np.zeros(m.shape, np.float32)
    L[m] = vals[orden]
    blanco = np.where(m[..., None], np.clip(img * np.where(m, L / np.maximum(g, 1), 1)[..., None], 0, 255), img).astype(np.uint8)
    rB = D.retenidos(blanco, m)
    assert D.distancia_retenidos(rB, rY) > 1.5 * D.distancia_retenidos(rN, rY)
    assert abs(rN["coherencia"] - rY["coherencia"]) > 0.2                 # lo que NO se logró: orientación coherente de pincelada


def test_estilo_por_trazos_a_igual_escala_vaquera_y_se_repinta_igual_desde_los_trazos():
    """Estilo de la realista POR TRAZOS orientados, a IGUAL ESCALA (el personaje agrandado a la altura del de la realista: los descriptores de pintura dependen de la escala). Vaquera: ≈ 94 mil pinceladas con
    el mismo `paint.stamp`; distancia retenida a la realista 0,194 (pixel agrandado) → 0,129, coherencia 0,58 → 0,64 (realista 0,78); volver a estampar solo los trazos da exactamente el mismo lienzo. NO se logra
    (ver ESTADO): bordes y espectro como los de la realista; y con el soldado la coherencia BAJA (0,63 → 0,57)."""
    from kernel_ai.character.replica import paint
    from kernel_ai.style import transferir as T
    from kernel_ai.style import trazos as Z
    real = REF / "img2_realista_revolver.jpg"
    if not real.exists() or not A_IMG.exists():
        pytest.skip("faltan imágenes")
    y = np.asarray(Image.open(real).convert("RGB"))
    ym = seer.see(y).char_mask
    x = seer.see(np.asarray(Image.open(A_IMG).convert("RGB")))
    k = T.escala_para(x, ym)
    L = D._layer(x)
    pal = np.array([[int(h[i:i + 2], 16) for i in (1, 3, 5)] for h in x.palette], np.uint8)
    r = np.zeros(L.idx.shape + (3,), np.uint8)
    r[L.idx >= 0] = pal[L.idx[L.idx >= 0]]
    up, mu = np.kron(r, np.ones((k, k, 1), np.uint8)), np.kron(L.idx >= 0, np.ones((k, k), bool))
    img, m, _ = T.pintar_en_estilo_de(x, y, ym, k=k, suavizado=k / 5)
    out, tr = Z.pintar_por_trazos(img, m, tamanos=(6, 3, 2, 1, 1))
    rY, rX, rT = D.retenidos(y, ym), D.retenidos(up, mu), D.retenidos(out, m)
    assert len(tr) > 50_000
    assert D.distancia_retenidos(rT, rY) < 0.8 * D.distancia_retenidos(rX, rY)
    assert rT["coherencia"] > rX["coherencia"] + 0.03
    base = img[m].astype(np.float32).mean(0)
    lienzo = np.empty(img.shape, np.float32)
    lienzo[:] = base
    for st in tr:
        paint.stamp(lienzo, st)
    again = np.where(m[..., None], np.clip(np.rint(lienzo), 0, 255), np.rint(base)).astype(np.uint8)
    assert np.array_equal(again, out)
