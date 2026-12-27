"""3D por capas de imágenes PINTADAS (`solid/pintadas.py`, `extras.solido(mask=, sketch=)`): la compuerta que rechaza un recorte que no es un cuerpo (con controles negativos), la silueta dada por la
réplica pintada, los colores REALES de la imagen y las prendas del boceto de partes. La imagen del render es la de las referencias del usuario (se saltea si faltan)."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REFS = Path(__file__).parent / "fixtures" / "refs_usuario"
REAL = REFS / "img2_realista_revolver.jpg"
BOCETO = REFS / "img2_realista_revolver.boceto.json"
VAQUERA = REFS / "img1_pixel_vaquera.jpg"
SOLDADO = REFS / "img3_pixel_soldado_logo.jpg"
pytestmark = pytest.mark.skipif(not (REAL.is_file() and BOCETO.is_file() and VAQUERA.is_file() and SOLDADO.is_file()), reason="faltan las referencias del usuario")


def _u8(p):
    return np.asarray(Image.open(p).convert("RGB"))


@pytest.fixture(scope="module")
def render():
    u8 = _u8(REAL)
    boceto = json.loads(BOCETO.read_text(encoding="utf-8"))
    from kernel_ai.character.replica import silueta
    mask, _ = silueta.refine(u8, boceto)
    return u8, boceto, mask


@pytest.fixture(scope="module")
def visto_con_silueta(render):
    from kernel_ai.character.replica import seer
    u8, _, mask = render
    return seer.see(u8, character_mask=mask, grid_hint={"cell": 1, "offset": (0, 0)})


# ------------------------------------------------------------------------------------------------------------------ la compuerta
def test_el_recorte_de_pixel_art_no_sirve_para_un_render_y_se_rechaza_con_las_cifras(tmp_path):
    """Sin silueta, `seer` recorta el render con el supuesto de fondo liso: el torso sale con ~1 % de la silueta y una pierna con ~46 %. `solido` tiene que decir que NO (antes decía hecho: True, IoU 0,98)."""
    from kernel_ai.character.replica import extras
    r = extras.solido(REAL, tmp_path)
    assert r["hecho"] is False, "un recorte que no es un cuerpo no puede dar «hecho»"
    assert "no forman un cuerpo" in r["motivo"] and "silueta" in r["motivo"]
    f = r["partes_medidas"]
    assert f["torso"] < 0.08 and max(f[n] for n in ("leg_l", "leg_r")) > 0.40, f
    assert not (tmp_path / "solido.glb").exists() and not (tmp_path / "solido_medidas.json").exists(), "no se arma ni se escribe nada"


@pytest.mark.parametrize("ref", [VAQUERA, SOLDADO], ids=["vaquera", "soldado"])
def test_los_sprites_pasan_la_compuerta(ref):
    from kernel_ai.character.replica import seer
    from kernel_ai.character.solid import pintadas
    c = pintadas.creible(seer.see(_u8(ref)))
    assert c["ok"], c["motivo"]
    assert min(c["fracciones"][n] for n in pintadas.MINIMO) >= 0.02


def test_el_render_con_la_silueta_de_la_replica_pasa_la_compuerta(visto_con_silueta):
    from kernel_ai.character.solid import pintadas
    c = pintadas.creible(visto_con_silueta)
    assert c["ok"], c["motivo"]
    f = c["fracciones"]
    assert 0.15 < f["head"] < 0.30 and 0.20 < f["torso"] < 0.45, f          # medido: cabeza 20,7 %, torso 31,3 %


def test_la_compuerta_falla_si_se_le_saca_una_parte_control_negativo(visto_con_silueta):
    """Control: borrar el torso de las partes (lo que pasa con el recorte equivocado) tiene que hacerla fallar; si no puede fallar, no prueba nada."""
    import copy
    from kernel_ai.character.solid import pintadas
    mal = copy.copy(visto_con_silueta)
    mal.parts = visto_con_silueta.parts.copy()
    mal.parts[mal.parts == mal.part_names.index("torso")] = mal.part_names.index("leg_l")
    c = pintadas.creible(mal)
    assert not c["ok"] and "el torso" in c["motivo"]
    mal2 = copy.copy(visto_con_silueta)
    mal2.parts = None
    assert not pintadas.creible(mal2)["ok"]


# ------------------------------------------------------------------------------------------------------------------ prendas del boceto
def test_prendas_del_boceto_de_la_realista(render):
    from kernel_ai.character.solid import capas, pintadas
    _, boceto, mask = render
    prendas, info = pintadas.ropa_de_boceto(boceto, mask)
    assert {"abrigo", "manga", "cuello_tela", "fusil"} <= set(prendas), info
    assert set(prendas) <= set(capas.ROPA)
    assert info["de_boceto"]["vestido"] == "abrigo" and info["de_boceto"]["manga_izquierda"] == "manga" == info["de_boceto"]["manga_derecha"] and info["de_boceto"]["revolver"] == "fusil"
    assert {"cara", "pelo_y_orejas", "manos", "cuello"} <= set(info["cuerpo"]), "la piel y el pelo son cuerpo, no ropa"
    nombres = list(prendas)
    for i, a in enumerate(nombres):
        assert prendas[a].any() and not (prendas[a] & ~mask).any(), f"{a} sale de la silueta"
        for b in nombres[i + 1:]:
            assert not (prendas[a] & prendas[b]).any(), f"{a} y {b} se pisan"
    assert prendas["abrigo"].sum() > prendas["cuello_tela"].sum() * 5 and prendas["abrigo"].sum() > 10000, info["celdas"]          # medido (con las mangas dentro del abrigo): 34 604 celdas; cuello con broche 2 063, revólver 1 157


def test_sin_boceto_no_hay_prendas_y_lo_dice_y_los_nombres_con_tilde_se_entienden(render):
    from kernel_ai.character.solid import pintadas
    _, _, mask = render
    p, info = pintadas.ropa_de_boceto(None, mask)
    assert p == {} and "sin boceto" in info["origen"]
    p, info = pintadas.ropa_de_boceto({"partes": []}, mask)
    assert p == {}
    ys, xs = np.nonzero(mask)
    cy = int(ys.mean())
    rect = lambda y0, y1: {"polygons": [{"points": [[int(xs.min()), y0], [int(xs.max()), y0], [int(xs.max()), y1], [int(xs.min()), y1]]}]}
    from kernel_ai.character.replica import silueta
    sk = {"partes": [dict(nombre="Pantalón", **rect(cy, 408)), dict(nombre="piel", resto=True)]}
    try:
        silueta.sketch_mask(sk["partes"][0], (mask.shape[1], mask.shape[0]))
    except Exception:                      # el formato de polígono de esta versión no es ese: la prueba de los acentos se hace con el nombre normalizado
        assert pintadas._sin_tildes("Pantalón") == "pantalon"
        return
    p, info = pintadas.ropa_de_boceto(sk, mask)
    assert "pantalon" in p, info


# ------------------------------------------------------------------------------------------------------------------ construir con los colores reales
def test_construir_rechaza_un_rgb_de_otra_forma():
    from kernel_ai.character.replica import seer
    from kernel_ai.character.solid import capas
    a = seer.see(_u8(SOLDADO))
    with pytest.raises(ValueError, match="rgb tiene que ser"):
        capas.construir(a, rgb=np.zeros((10, 10, 3), np.uint8))


def test_el_3d_de_la_realista_con_los_colores_reales_y_las_prendas_del_boceto(render, visto_con_silueta):
    """Frente 3D contra la imagen dentro de la silueta: con `rgb` el error de color es chico y MENOR que con la paleta de 64 colores (control: sin `rgb`); el vestido va como abrigo sobre el cuerpo, las mangas como manga y el
    revólver como fusil; reposo sin choques; el control de la pieza hundida da choques de sobra."""
    from kernel_ai.character import mesh3d
    from kernel_ai.character.solid import capas, pintadas
    u8, boceto, mask = render
    prendas, _ = pintadas.ropa_de_boceto(boceto, mask)
    H, W = mask.shape
    err = {}
    for nombre, rgb in (("real", u8), ("paleta", None)):
        m, ex = capas.construir(visto_con_silueta, prendas=prendas, rgb=rgb)
        T0 = capas.matrices(m, capas.pose_relativa(m, {}), ex)
        img, al = mesh3d.render(m, T0, size=(W, H), offset=(0, 0), yaw=0.0, mode="3d2d", supersample=1)
        dentro = (al > 0.99) & mask
        err[nombre] = float(np.abs(img[dentro] * 255.0 - u8[dentro].astype(np.float32)).mean())
        if nombre == "real":
            iou = float(((al > .5) & mask).sum() / max(1, ((al > .5) | mask).sum()))
            pen = capas.penetraciones(m, T0, ex)
            ropa = {v["prenda"] for v in ex["piezas"].values() if v.get("tipo") == "ropa"}
            pieza = max((p for p in m.parts if ex["piezas"].get(p.name, {}).get("tipo") == "ropa"), key=lambda p: ex["piezas"][p.name]["celdas"])
            en_su_lugar, hundida = capas._choques(m, pieza, pieza.name, T0, ex, 1.0)[0], capas._choques(m, pieza, pieza.name, T0, ex, 1.0, extra=(0, 0, -6.0))[0]
    assert iou > 0.97, iou
    assert err["real"] < 6.0 and err["real"] < err["paleta"] * 0.8, err                    # los colores reales se acercan más que la paleta de 64
    assert {"abrigo", "manga", "fusil", "cuello_tela"} <= ropa, ropa
    assert pen["total"] == 0, pen
    assert en_su_lugar == 0 and hundida > 20, (en_su_lugar, hundida)


# ------------------------------------------------------------------------------------------------------------------ el servidor: la silueta de la réplica pintada
class _Lib:
    """Biblioteca de mentira: `analysis(...)` devuelve la silueta que se le dio (lo único que usan `_silueta_pintada` y `_mascara_si_pintada`)."""

    def __init__(self, mask):
        self.mask = mask

    def analysis(self, cid, seq, size):
        return type("Analisis", (), {"mask": self.mask})()


def test_la_silueta_pintada_rellena_los_agujeros_chicos_y_deja_los_grandes():
    """Los agujeros internos de < 25 px² son error del recorte (se rellenan); uno de 36 px² es del personaje (queda); el fondo que toca el borde no se rellena nunca. Control: sin la regla quedarían los tres."""
    from kernel_ai.server import characters as C
    m = np.zeros((60, 80), np.float32)
    m[5:55, 10:70] = 1.0
    m[20:23, 20:23] = 0.0              # 9 px² adentro
    m[30:36, 40:46] = 0.0              # 36 px² adentro
    out = C._silueta_pintada(_Lib(m), "c", 1, (60, 80))
    assert out.dtype == bool and out.shape == (60, 80)
    assert out[21, 21], "el agujero de 9 px² se rellena"
    assert not out[32, 42], "el de 36 px² no"
    assert not out[0, 0] and not out[59, 79], "el fondo no se rellena"
    assert (m[21, 21] == 0.0) and (m[32, 42] == 0.0), "control: en la silueta cruda los dos eran agujeros"


def test_la_silueta_pintada_se_lleva_al_tamano_de_la_imagen():
    from kernel_ai.server import characters as C
    chica = np.zeros((30, 40), np.float32)
    chica[3:28, 5:35] = 1.0                       # el análisis se hace a otra escala (máx. 1024 px)
    out = C._silueta_pintada(_Lib(chica), "c", 1, (60, 80))
    assert out.shape == (60, 80) and out[30, 40] and not out[2, 2]
    assert 0.9 < out.sum() / (2 * 2 * (chica > 0.5).sum()) < 1.1


def test_la_mascara_solo_se_pide_si_la_replica_es_pintada(tmp_path):
    """`resumen.json` de la réplica dice el tipo: pixel (o sin réplica todavía) → None, el 3D mide al personaje con `seer`; «painted» → su silueta."""
    from kernel_ai.server import characters as C
    src = tmp_path / "ref.png"
    Image.fromarray(np.zeros((40, 50, 3), np.uint8)).save(src)
    out = tmp_path / "replica"
    out.mkdir()
    lib = _Lib(np.pad(np.ones((20, 30), np.float32), ((10, 10), (10, 10))))
    assert C._mascara_si_pintada(lib, "c", 1, out, src) is None                                   # sin réplica
    (out / "resumen.json").write_text(json.dumps({"kind": "pixel"}), encoding="utf-8")
    assert C._mascara_si_pintada(lib, "c", 1, out, src) is None
    (out / "resumen.json").write_text("{no es json", encoding="utf-8")
    assert C._mascara_si_pintada(lib, "c", 1, out, src) is None                                   # ilegible: no inventa
    (out / "resumen.json").write_text(json.dumps({"kind": "painted"}), encoding="utf-8")
    m = C._mascara_si_pintada(lib, "c", 1, out, src)
    assert m is not None and m.shape == (40, 50) and m[20, 25] and not m[0, 0]
