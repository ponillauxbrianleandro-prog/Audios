import json

import numpy as np
import pytest
from PIL import Image
from scipy import ndimage as ndi

from conftest import make_sprite, upscale
from kernel_ai.artistic import capsule as C, pixelart as PA
from kernel_ai.render import builders, world
from kernel_ai.vision import color, pixelgrid


@pytest.fixture(scope="module")
def cap():
    return C.fit([upscale(make_sprite(), 6)], "px")


@pytest.fixture(scope="module")
def hero():
    return builders.humanoid({"pose": "idle", "hair": "short", "outfit": "tunic", "held": "sword"})


@pytest.mark.parametrize("rgb", [(0.9, 0.5, 0.2), (0.2, 0.4, 0.8), (0.5, 0.7, 0.3), (0.85, 0.2, 0.3)])
def test_ramp_is_monotonic_in_gamut_and_shifts_hue(rgb):
    r = PA.make_ramp(rgb, 4, hue_shift=18)
    L = [float(color.rgb_to_oklab(c)[0]) for c in r]
    assert all(a < b for a, b in zip(L, L[1:]))
    assert r.min() >= 0 and r.max() <= 1
    h = [float(color.to_oklch(color.rgb_to_oklab(c))[2]) for c in r]
    base = h[2]
    dist = lambda a, b: abs(((a - b + 180) % 360) - 180)
    if float(color.to_oklch(color.rgb_to_oklab(np.array(rgb)))[1]) > 0.04:
        assert dist(h[0], PA.COOL_HUE) <= dist(base, PA.COOL_HUE) + 1e-3            # la sombra más profunda no se aleja del frío
        assert dist(h[0], base) > 1.0                                               # y efectivamente cambió de tono


def test_pixelize_basic_properties(cap, hero):
    spec = PA.PixelSpec(grid=40, n_colors=24)
    a = PA.pixelize(hero, cap, spec)
    assert a.size == (42, 42)                                      # contorno exterior = +1 px por lado
    m = PA.pixel_metrics(a, hero)
    assert m["silhouette_iou_vs_base"] > 0.97
    assert m["orphans"] == 0 and m["ramps_monotonic"]
    assert m["colors_used"] <= m["palette_size"] <= 24
    assert 0.05 < m["foreground_frac"] < 0.6
    # el contorno cubre TODA la frontera exterior: ningún relleno toca el fondo en 4-vecindad
    fill = a.kind_map == 1
    bg = a.index < 0
    touching = ndi.binary_dilation(fill, structure=ndi.generate_binary_structure(2, 1)) & bg
    assert not touching.any()
    json.dumps(a.to_dict())                                        # el registro de operaciones es serializable
    assert [s["step"] for s in a.log][-1] == "done" and any(s["step"] == "outline" for s in a.log)


def test_deterministic(cap, hero):
    s = PA.PixelSpec(grid=32, seed=3)
    a, b = PA.pixelize(hero, cap, s), PA.pixelize(hero, cap, s)
    assert np.array_equal(a.index, b.index) and np.array_equal(a.palette, b.palette)


def test_outline_modes_and_sizes(cap, hero):
    none = PA.pixelize(hero, cap, PA.PixelSpec(grid=32, outline="none"))
    outer = PA.pixelize(hero, cap, PA.PixelSpec(grid=32, outline="outer"))
    inner = PA.pixelize(hero, cap, PA.PixelSpec(grid=32, outline="inner"))
    assert none.size == (32, 32) and outer.size == (34, 34) and inner.size == (32, 32)
    assert (inner.kind_map == 2).sum() > 20 and (none.kind_map == 2).sum() == 0
    # con contorno interior la silueta total no crece
    assert abs(int((inner.index >= 0).sum()) - int((none.index >= 0).sum())) <= 2


def test_pixelgrid_detector_agrees_with_agent_output(cap, hero):
    """Verificación cruzada entre dos módulos independientes: lo que el agente dibuja, el detector lo reconoce como pixel art de esa celda."""
    a = PA.pixelize(hero, cap, PA.PixelSpec(grid=40))
    for scale in (4, 7):
        rgb, _ = a.rgba(scale, bg=(0.8, 0.85, 0.75))
        d = pixelgrid.detect(rgb)
        assert d["is_pixel_art"] and d["cell_size"] == scale, (scale, d)
        assert d["n_colors_98"] <= 2 + a.used_colors()


def test_shared_ramps_keep_palette_consistent(cap, hero):
    a = PA.pixelize(hero, cap, PA.PixelSpec(grid=40))
    fox = world.creature({"kind": "fox"})
    b = PA.pixelize(fox, cap, PA.PixelSpec(grid=40), ramps=a.ramps)
    assert np.array_equal(a.palette, b.palette)
    assert b.used_colors() <= len(b.palette) and any(s["step"] == "reuse_ramps" for s in b.log)


def test_dither_adds_band_transitions(cap, hero):
    flat = PA.pixelize(hero, cap, PA.PixelSpec(grid=48, dither=0.0, outline="none"))
    dith = PA.pixelize(hero, cap, PA.PixelSpec(grid=48, dither=1.0, outline="none"))

    def transitions(a):
        i = a.index
        return int(((i[:, 1:] != i[:, :-1]) & (i[:, 1:] >= 0) & (i[:, :-1] >= 0)).sum() + ((i[1:] != i[:-1]) & (i[1:] >= 0) & (i[:-1] >= 0)).sum())
    assert transitions(dith) > transitions(flat)


def test_color_budget_is_respected(cap, hero):
    small = PA.pixelize(hero, cap, PA.PixelSpec(grid=40, n_colors=12))
    big = PA.pixelize(hero, cap, PA.PixelSpec(grid=40, n_colors=40))
    assert len(small.palette) <= 12 and len(big.palette) <= 40
    assert small.used_colors() < big.used_colors()


def test_poses_change_sprite_but_not_palette_family(cap):
    a = PA.pixelize(builders.humanoid({"pose": "idle"}), cap, PA.PixelSpec(grid=40))
    b = PA.pixelize(builders.humanoid({"pose": "jump"}), cap, PA.PixelSpec(grid=40))
    assert not np.array_equal(a.index, b.index)
    sheet, al = PA.sprite_sheet([a, b], bg=(1, 1, 1))
    assert sheet.shape[1] >= a.size[0] + b.size[0] and al.min() == 1


def test_save_png_rgba_and_trim(tmp_path, cap, hero):
    a = PA.pixelize(hero, cap, PA.PixelSpec(grid=32))
    p = a.save_png(tmp_path / "s.png", scale=3)
    im = Image.open(p)
    assert im.mode == "RGBA" and im.size == (a.size[0] * 3, a.size[1] * 3)
    t = a.trim()
    assert t.size[0] <= a.size[0] and t.size[1] <= a.size[1] and (t.index >= 0).any(axis=0).all() and (t.index >= 0).any(axis=1).all()


# ------------------------------------------------------------------ imagen → pixel art (repintar una referencia con un estilo pixel)
def _flat_scene(side=192):
    from conftest import make_scene
    return make_scene(side, 0)


def test_pixelize_image_reduce_cuantiza_y_conserva_la_estructura(cap):
    from kernel_ai.evaluation import metrics
    img = _flat_scene()
    art = PA.pixelize_image(img, cap, PA.PixelSpec(grid=48, n_colors=16))
    assert max(art.size) == 48 and art.size[0] == art.size[1], "el lado mayor es la rejilla y se conserva la proporción"
    assert len(art.palette) <= 16 and art.used_colors() <= 16
    assert (art.index >= 0).all(), "una imagen entera no tiene píxeles transparentes"
    rgb, alpha = art.rgba(scale=4)
    assert rgb.shape[:2] == (192, 192) and alpha.min() == 1.0
    ref = np.asarray(Image.fromarray((img * 255).astype(np.uint8)).resize((192, 192), Image.BOX), np.float32) / 255
    ssim = metrics.ssim(ref, rgb)
    # control negativo: la misma cantidad de colores repartida al azar NO se parece; con la estructura real sí
    shuffled = np.random.default_rng(0).permutation(art.index.reshape(-1)).reshape(art.index.shape)
    rng_rgb, _ = PA.PixelArt(shuffled.astype(np.int16), art.palette, art.spec).rgba(scale=4)
    ssim_bad = metrics.ssim(ref, rng_rgb)
    assert ssim > 0.75 and ssim_bad < 0.3 < ssim, (ssim, ssim_bad)


def test_pixelize_image_es_nitido_determinista_y_respeta_el_tope_de_colores(cap):
    img = _flat_scene()
    a = PA.pixelize_image(img, cap, PA.PixelSpec(grid=40, n_colors=12))
    b = PA.pixelize_image(img, cap, PA.PixelSpec(grid=40, n_colors=12))
    assert np.array_equal(a.index, b.index), "misma imagen y misma configuración = mismo resultado"
    big = PA.pixelize_image(img, cap, PA.PixelSpec(grid=40, n_colors=40))
    assert a.used_colors() < big.used_colors() and len(a.palette) <= 12 and len(big.palette) <= 40
    # nítido: al agrandar por vecino más cercano no aparece ningún color nuevo (sin suavizado)
    rgb, _ = a.rgba(scale=5)
    assert len({tuple(c) for c in (rgb.reshape(-1, 3) * 255).round().astype(int)}) == a.used_colors()
    assert any(s["step"] == "reduce_to_grid" for s in a.log) and any(s["step"] == "build_ramps" for s in a.log), "el registro explica qué se hizo"


def test_pixelize_image_tramado_solo_cuando_el_estilo_lo_pide(cap):
    img = _flat_scene()
    flat = PA.pixelize_image(img, cap, PA.PixelSpec(grid=48, dither=0.0))
    dith = PA.pixelize_image(img, cap, PA.PixelSpec(grid=48, dither=1.0))
    assert not np.array_equal(flat.index, dith.index) and any(s["step"] == "ordered_dither" for s in dith.log) and not any(s["step"] == "ordered_dither" for s in flat.log)
    # el tramado agrega transiciones entre tonos vecinos: más cambios entre píxeles contiguos que sin tramado
    changes = lambda a: int((a.index[:, 1:] != a.index[:, :-1]).sum() + (a.index[1:] != a.index[:-1]).sum())
    assert changes(dith) > changes(flat)


def test_pixelize_image_rechaza_lo_que_no_es_una_imagen(cap):
    for malo in (np.zeros((0, 0, 3), np.float32), np.zeros((8,), np.float32), np.zeros((8, 8), np.float32)):
        with pytest.raises(ValueError, match="imagen"):
            PA.pixelize_image(malo, cap, PA.PixelSpec(grid=16))
